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
