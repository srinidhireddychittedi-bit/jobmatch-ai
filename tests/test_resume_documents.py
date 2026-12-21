"""Reading résumé files: both formats, hostile and broken files, contact details."""

import io
import zipfile

import pytest
from docx import Document

from jobmatch_ai.profile import documents
from jobmatch_ai.profile.documents import ResumeError, read_resume, remove_contact_details
from tests.resume_files import (
    RESUME_LINES,
    blank_pdf,
    content_control,
    docx_bytes,
    make_docx,
    make_pdf,
    text_box,
)

FILLER = "This paragraph only makes the document long enough to be accepted."


@pytest.mark.parametrize("make", [make_pdf, make_docx])
def test_both_formats_give_the_same_lines(make) -> None:  # type: ignore[no-untyped-def]
    resume = read_resume(make(RESUME_LINES))

    assert resume.text.split("\n") == RESUME_LINES
    assert not resume.truncated


def test_docx_keeps_tables_boxes_and_fields_in_reading_order() -> None:
    document = Document()
    document.add_paragraph("first " + FILLER)
    table = document.add_table(rows=2, cols=2)
    for row, values in enumerate([("Python", "5 years"), ("merged", "")]):
        for column, value in enumerate(values):
            table.cell(row, column).text = value
    table.cell(1, 0).merge(table.cell(1, 1))
    document.add_paragraph("middle")
    body = document.element.body
    body.insert(len(body) - 1, content_control("from a form field"))
    body.insert(len(body) - 1, text_box("from a text box"))
    document.add_paragraph("last")

    lines = read_resume(docx_bytes(document)).text.split("\n")

    assert lines == [
        "first " + FILLER,
        "Python | 5 years",
        "merged",
        "middle",
        "from a form field",
        "from a text box",
        "last",
    ]


def _zip(files: dict[str, bytes]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return out.getvalue()


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", "PDF or DOCX"),
        (b"just text", "PDF or DOCX"),
        (_zip({"notes.txt": b"hello"}), "PDF or DOCX"),
        (bytes.fromhex("d0cf11e0a1b11ae1") + b"0" * 100, "old .doc file"),
        (b"%PDF-1.4 and then nonsense", "couldn't be read"),
        (b"PK\x03\x04 and then nonsense", "couldn't be read"),
        (make_docx(RESUME_LINES)[:3000], "couldn't be read"),
        (_zip({"word/document.xml": b"<broken"}), "couldn't be read"),
        (_zip({"word/document.xml": b"0" * (51 * 1024 * 1024)}), "too large once unpacked"),
        (blank_pdf(password="secret"), "password"),
        (blank_pdf(pages=11), "at most 10 pages"),
        (blank_pdf(), "scan or a picture"),
        (b"%PDF-" + b"0" * (5 * 1024 * 1024), "too large"),
    ],
)
def test_unusable_files_get_a_clear_message(data: bytes, message: str) -> None:
    with pytest.raises(ResumeError, match=message):
        read_resume(data)


def test_a_huge_pdf_page_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(documents, "MAX_PAGE_BYTES", 100)

    with pytest.raises(ResumeError, match="page of this PDF is too large"):
        read_resume(make_pdf(RESUME_LINES))


def test_long_text_is_cut_and_reported() -> None:
    resume = read_resume(make_docx([FILLER] * 400))

    assert len(resume.text) == documents.MAX_TEXT_CHARS
    assert resume.truncated


def test_control_characters_and_ligatures_are_cleaned() -> None:
    assert documents.clean("pro\ufb01le\x00 \u200b  two\n\n \n three") == "profile two\nthree"


def test_contact_details_are_removed() -> None:
    text = remove_contact_details(
        "Mira Testperson\nmira@example.com | +49 151 0000 0000 | www.mira.example/cv\n"
        "Tel. (030) 555 0100 22\nlinkedin.com/in/mira\nDate of birth: 1 Feb 1993\n"
        "Address: Example Street 1, 12345 Berlin\nNationality | Example\nPython"
    )

    for gone in ("@", "0000", "0100", "www", "linkedin", "1993", "Street", "Nationality"):
        assert gone not in text
    assert "Python" in text


@pytest.mark.parametrize(
    "line",
    [
        "Developer, 2019 - 2021",
        "01/2019 - 03/2021",
        "12.2018 – 01.2020",
        "Address customer issues every day",
        "Managed 1200 servers and 350 000 users",
    ],
)
def test_dates_and_ordinary_lines_are_kept(line: str) -> None:
    assert remove_contact_details(line) == line


# --- Phase 6B: more redaction, bounded reading ------------------------------------------------


def test_names_and_addresses_are_removed_but_the_city_stays() -> None:
    redacted = documents.redact(
        "Mira Testperson\nExample Street 12, 10115 Berlin\nName: Mira Testperson\n"
        "Senior Python Developer, Beispiel GmbH, 2021 - Present\nBerlin, Germany"
    )

    assert "Testperson" not in redacted.text
    assert "Example Street" not in redacted.text and "10115" not in redacted.text
    assert "Berlin, Germany" in redacted.text
    assert "Senior Python Developer, Beispiel GmbH, 2021 - Present" in redacted.text
    assert set(redacted.removed) >= {"possible name", "street address", "postcode",
                                     "labelled personal line"}  # fmt: skip
    assert all("×" in item for item in redacted.summary())


@pytest.mark.parametrize(
    "line",
    [
        "Senior Data Engineer",  # a job title at the top is not a name
        "Curriculum Vitae",
        "Built the way we deploy 3 services",
        "Ring 5 of the stack",
        "Worked at Dr. Oetker for 2 years",
        "Python Django Docker Kubernetes",
    ],
)
def test_professional_lines_are_not_taken_for_names_or_addresses(line: str) -> None:
    assert documents.redact(line).text == line


def test_a_name_further_down_is_left_alone() -> None:
    """Only the top lines are checked: a reference or a company name later on stays."""
    text = "Backend Engineer\nPython\nDocker\nJohn Example\nPostgres"
    assert "John Example" in documents.redact(text).text


def test_resume_lines_lose_the_name() -> None:
    text = documents.redact("\n".join(RESUME_LINES)).text
    assert "Mira" not in text and "Testperson" not in text
    assert "Berlin, Germany" in text


def test_docx_with_too_many_parts_is_refused() -> None:
    data = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(make_docx(RESUME_LINES))) as source, \
            zipfile.ZipFile(data, "w") as target:  # fmt: skip
        for item in source.infolist():
            target.writestr(item, source.read(item))
        for i in range(documents.MAX_ZIP_ENTRIES):
            target.writestr(f"extra/part{i}.xml", "<a/>")

    with pytest.raises(ResumeError, match="too many parts"):
        read_resume(data.getvalue())


def test_a_highly_compressed_part_is_refused() -> None:
    data = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(make_docx(RESUME_LINES))) as source, \
            zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as target:  # fmt: skip
        for item in source.infolist():
            target.writestr(item, source.read(item))
        target.writestr("word/media/padding.bin", b"\0" * (4 * 1024 * 1024))

    with pytest.raises(ResumeError, match="too large once unpacked"):
        read_resume(data.getvalue())


def test_bounded_reading_gives_the_same_text() -> None:
    assert (
        documents.read_resume_bounded(make_docx(RESUME_LINES), 30).text
        == read_resume(make_docx(RESUME_LINES)).text
    )


def test_bounded_reading_passes_on_the_files_own_problem() -> None:
    with pytest.raises(ResumeError, match="PDF or DOCX"):
        documents.read_resume_bounded(b"plain text", 30)


def test_a_file_that_takes_too_long_is_stopped() -> None:
    # A real slow file is hard to build; a limit too short to start a process stands in.
    with pytest.raises(ResumeError, match="took too long"):
        documents.read_resume_bounded(make_pdf(RESUME_LINES), 0.001)


def test_no_reader_process_is_left_behind() -> None:
    """After a success, a file's own error and a timeout, every worker has been stopped."""
    import multiprocessing

    before = set(multiprocessing.active_children())
    documents.read_resume_bounded(make_pdf(RESUME_LINES), 30)
    for data, seconds in ((b"plain text", 30.0), (make_pdf(RESUME_LINES), 0.001)):
        with pytest.raises(ResumeError):
            documents.read_resume_bounded(data, seconds)
    assert set(multiprocessing.active_children()) - before == set()
    taken = [documents._slots.acquire(blocking=False) for _ in range(documents.MAX_PARALLEL)]
    for _ in taken:
        documents._slots.release()
    assert all(taken)  # every slot was given back


def test_too_many_files_at_once_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    import threading

    monkeypatch.setattr(documents, "_slots", threading.BoundedSemaphore(1))
    documents._slots.acquire()
    with pytest.raises(documents.ResumeBusy):
        documents.read_resume_bounded(make_pdf(RESUME_LINES), 0.01)
