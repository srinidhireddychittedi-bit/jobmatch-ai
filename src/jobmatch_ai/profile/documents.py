"""Get plain text out of an uploaded résumé (PDF or DOCX).

Uploads are untrusted, so every step has a limit: file size, unpacked size and number of
parts (a DOCX is a zip file, and a tiny zip can unpack to gigabytes), PDF pages, size of one
PDF page, length of the text, and time: `read_resume_bounded` reads the file in a separate
process that is stopped after a few seconds, because a crafted PDF can keep a parser busy
far longer than its size suggests, and a thread can't be stopped from outside.

A scanned résumé is a picture: it contains no text, and reading it would need OCR. That
is reported as an error, so nobody gets an empty profile without knowing why.

Docs: https://pypdf.readthedocs.io/en/stable/user/extract-text.html
      https://pypdf.readthedocs.io/en/stable/user/security.html
      https://python-docx.readthedocs.io/en/latest/
"""

import io
import multiprocessing
import re
import threading
import unicodedata
import zipfile
from dataclasses import dataclass
from typing import Any

from docx import Document
from docx.oxml.ns import qn
from pypdf import PdfReader

MB = 1024 * 1024
MAX_FILE_BYTES = 5 * MB
MAX_UNZIPPED_BYTES = 50 * MB
MAX_ZIP_ENTRIES = 300  # a résumé has a few dozen parts
MAX_ZIP_RATIO = 200  # unpacked / packed size of one part; text compresses about 5 to 20 times
MAX_PARALLEL = 2  # résumés read at the same time by one API process
MAX_PDF_PAGES = 10
MAX_PAGE_BYTES = 5 * MB
MAX_TEXT_CHARS = 16_000  # about 4,000 tokens, half of what our LLM plan allows per minute
MIN_TEXT_CHARS = 50
OLD_OFFICE = bytes.fromhex("d0cf11e0")  # also wraps a DOCX that has a password


class ResumeError(ValueError):
    """The file can't be used. The message is shown to the user, so it never quotes the file."""


class ResumeBusy(Exception):
    """Too many résumés are being read at once; try again shortly."""


@dataclass
class ResumeText:
    text: str
    truncated: bool


def read_resume(data: bytes) -> ResumeText:
    if len(data) > MAX_FILE_BYTES:
        raise ResumeError(f"The file is too large (at most {MAX_FILE_BYTES // MB} MB).")
    # The first bytes decide. The file name and declared type come from the client.
    if data.startswith(b"%PDF-"):
        read = _pdf_text
    elif data.startswith(b"PK"):
        read = _docx_text
    elif data.startswith(OLD_OFFICE):
        raise ResumeError(
            "This is an old .doc file or a DOCX with a password. Please save it as an open "
            "DOCX or PDF."
        )
    else:
        raise ResumeError("Please upload a PDF or DOCX file.")
    try:
        raw = read(data)
    except ResumeError:
        raise
    except Exception as exc:  # a damaged or hostile file can fail anywhere in a parser
        raise ResumeError("This file couldn't be read. Is it damaged?") from exc

    text = clean(raw)
    if len(text) < MIN_TEXT_CHARS:
        raise ResumeError(
            "No text was found in this file. If it is a scan or a picture, please upload a "
            "PDF or DOCX with selectable text."
        )
    return ResumeText(text[:MAX_TEXT_CHARS], truncated=len(text) > MAX_TEXT_CHARS)


_slots = threading.BoundedSemaphore(MAX_PARALLEL)


def _limit_memory() -> None:
    """In the worker process: at most 1 GB of memory, where the system enforces it (Linux)."""
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (1024 * MB, 1024 * MB))
    except (ImportError, ValueError, OSError):
        pass  # macOS ignores RLIMIT_AS; the time limit still applies


def read_resume_bounded(data: bytes, seconds: float) -> ResumeText:
    """read_resume in a fresh process, stopped after `seconds`. Raises ResumeError for a bad
    file and ResumeBusy when MAX_PARALLEL files are already being read."""
    if not _slots.acquire(timeout=seconds):
        raise ResumeBusy
    try:
        # "spawn" starts a clean interpreter: no copied database connections or threads.
        context = multiprocessing.get_context("spawn")
        with context.Pool(1, initializer=_limit_memory) as pool:
            job = pool.apply_async(read_resume, (data,))
            try:
                return job.get(timeout=seconds)
            except multiprocessing.TimeoutError:
                raise ResumeError(
                    "Reading this file took too long. Please upload a simpler PDF or DOCX."
                ) from None
            except ResumeError:
                raise
            except Exception as exc:  # the worker died, e.g. out of memory
                raise ResumeError("This file couldn't be read. Is it damaged?") from exc
        # Leaving the block terminates the worker, also when it is still busy.
    finally:
        _slots.release()


def clean(raw: str) -> str:
    """One line per line of text, without control characters or empty lines."""
    text = unicodedata.normalize("NFKC", raw)  # the single character "ﬁ" -> "fi"
    text = "".join(c for c in text if c in "\n\t" or unicodedata.category(c)[0] != "C")
    lines = (" ".join(line.split()) for line in text.split("\n"))
    return "\n".join(line for line in lines if line)


# --- PDF ------------------------------------------------------------------------------


def _pdf_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        raise ResumeError("This PDF is protected with a password. Please upload an open copy.")
    if len(reader.pages) > MAX_PDF_PAGES:
        raise ResumeError(f"The résumé is too long (at most {MAX_PDF_PAGES} pages).")
    pages = []
    for page in reader.pages:
        contents = page.get_contents()
        # Extraction parses the whole page, and can need far more memory than its size.
        if contents is not None and len(contents.get_data()) > MAX_PAGE_BYTES:
            raise ResumeError("A page of this PDF is too large to read.")
        pages.append(page.extract_text())
    return "\n".join(pages)


# --- DOCX -----------------------------------------------------------------------------

_TEXT, _TAB, _PARAGRAPH, _ROW, _CELL = (qn(f"w:{n}") for n in ("t", "tab", "p", "tr", "tc"))
_BREAKS = {qn("w:br"), qn("w:cr")}
# Word stores a text box twice (the fallback is for old versions), and keeps moved text in
# its old place while changes are tracked. Tab stops in paragraph settings aren't text.
_SKIP = {
    "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback",
    qn("w:moveFrom"),
    qn("w:pPr"),
}


def _docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if "word/document.xml" not in archive.namelist():
            raise ResumeError("Please upload a PDF or DOCX file.")  # a plain zip, or Excel
        entries = archive.infolist()
        if len(entries) > MAX_ZIP_ENTRIES:
            raise ResumeError("This DOCX file has too many parts to be a résumé.")
        # Each entry declares its size. One that lies fails a check when it is read.
        if sum(entry.file_size for entry in entries) > MAX_UNZIPPED_BYTES:
            raise ResumeError("This DOCX file is too large once unpacked.")
        if any(e.file_size > MAX_ZIP_RATIO * max(e.compress_size, 1) and e.file_size > MB
               for e in entries):  # fmt: skip
            raise ResumeError("This DOCX file is too large once unpacked.")
    return _walk(Document(io.BytesIO(data)).element.body)


def _walk(element: Any) -> str:
    """All text inside an XML element, in reading order.

    Document.paragraphs would miss tables, text boxes and form fields, which many résumé
    templates use for everything.
    """
    if element.tag in _SKIP:
        return ""
    if element.tag == _TEXT:
        return element.text or ""
    if element.tag == _TAB:
        return "\t"
    if element.tag in _BREAKS:
        return "\n"
    if element.tag == _ROW:
        cells = [_walk(cell).strip() for cell in element.iter(_CELL) if _row_of(cell) is element]
        # "Python | 5 years" keeps short cells together. Long cells are columns of a layout.
        separator = "\n" if any("\n" in cell for cell in cells) else " | "
        return separator.join(filter(None, cells)) + "\n"
    inner = "".join(_walk(child) for child in element)
    return f"\n{inner}\n" if element.tag == _PARAGRAPH else inner


def _row_of(cell: Any) -> Any:
    return next(cell.iterancestors(_ROW), None)


# --- Privacy --------------------------------------------------------------------------

_EMAIL = re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}\.[\w.-]{1,100}")
_LINK = re.compile(r"(?:https?://|www\.)\S+|\b(?:linkedin|github|gitlab|xing)\.com/\S+")
_PHONE = re.compile(r"(?<!\w)\+?\(?\d[\d ()/.\-]{6,18}\d(?!\w)")
_YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")
_PERSONAL_LINE = re.compile(
    r"^(?:name|full name|vorname|nachname|address|anschrift|adresse|adres|date of birth"
    r"|birth ?date|dob|born|geburtsdatum|geboren|date de naissance|geboortedatum|nationality"
    r"|nationalität|nationalité|marital status|familienstand|gender|geschlecht|religion"
    r"|place of birth|geburtsort)\s*[:|–-].*$",
    re.IGNORECASE | re.MULTILINE,
)
# A street name with a house number: "Example Street 1", "12 Baker Street", "Hauptstraße 5a".
# Case-sensitive, so ordinary words such as "way" or "drive" in a sentence are left alone.
_STREET_WORD = (
    r"(?:Street|St\.|Road|Rd\.|Avenue|Ave\.?|Lane|Boulevard|Blvd\.?|Drive|Way|Close|Court"
    r"|Place|Square|Rue|Avenida|Calle|Via|Viale)"
)
_STREET_SUFFIX = r"(?:straße|strasse|str\.|weg|allee|platz|gasse|damm|straat|laan|gracht|plein)"
_CAPS = r"[A-ZÄÖÜÉ][\w'’.-]*"
_STREET = re.compile(
    rf"(?:(?:{_CAPS}[ \t]+){{0,3}}{_STREET_WORD}|{_CAPS}{_STREET_SUFFIX})[ \t]+\d{{1,5}}[a-zA-Z]?\b"
    rf"|\b\d{{1,5}}[a-zA-Z]?[ \t]+(?:{_CAPS}[ \t]+){{1,3}}{_STREET_WORD}(?!\w)"
)
# A five-digit postcode before a capitalised place name: "12345 Berlin" keeps "Berlin".
_POSTCODE = re.compile(r"\b\d{5}[ \t]+(?=[A-ZÄÖÜ][a-zäöüß])")
# Words that make a top line a heading or a job title rather than a person's name.
_NOT_A_NAME = re.compile(
    r"\b(?:curriculum|vitae|resume|résumé|lebenslauf|cv|profile|summary|engineer|developer"
    r"|manager|analyst|designer|scientist|consultant|specialist|intern|student|architect"
    r"|administrator|assistant|lead|senior|junior|software|data|web|python|java)\b",
    re.IGNORECASE,
)
_ONLY_SEPARATORS = re.compile(r"^[\s|,;·•]*$")
_NAME_LINE = re.compile(r"^(?:[A-ZÄÖÜÉÈ][\w'’.-]*\s+){1,3}[A-ZÄÖÜÉÈ][\w'’-]+$")


@dataclass
class Redacted:
    text: str
    removed: dict[str, int]  # what was taken out, e.g. {"email": 1, "possible name": 1}

    def summary(self) -> list[str]:
        return [f"{count} × {what}" for what, count in self.removed.items() if count]


def redact(text: str) -> Redacted:
    """Drop contact details and personal lines before the text leaves this server.

    Removed: emails, links, phone numbers, labelled personal lines (name, address, birth,
    nationality, ...), street addresses with a house number, five-digit postcodes, and a line
    near the top that looks like a person's name. Kept: cities and countries (needed to match
    jobs), employers and schools. These are rules, not anonymisation: a name written in an
    unusual way or inside a sentence can remain.
    """
    removed: dict[str, int] = {}

    def drop(what: str, pattern: re.Pattern[str], value: str, keep: str = "") -> str:
        value, count = pattern.subn(keep, value)
        removed[what] = removed.get(what, 0) + count
        return value

    text = drop("labelled personal line", _PERSONAL_LINE, text)
    text = drop("email address", _EMAIL, text)
    text = drop("link", _LINK, text)
    before = text
    text = _PHONE.sub(_unless_dates, text)
    removed["phone number"] = sum(1 for _ in _PHONE.finditer(before)) - sum(
        1 for _ in _PHONE.finditer(text)
    )
    text = drop("street address", _STREET, text)
    text = drop("postcode", _POSTCODE, text)
    lines = [
        line.lstrip(" ,;|") for line in clean(text).split("\n") if not _ONLY_SEPARATORS.match(line)
    ]
    for i, line in enumerate(lines[:3]):
        if _NAME_LINE.match(line) and not _NOT_A_NAME.search(line):
            del lines[i]
            removed["possible name"] = 1
            break
    return Redacted("\n".join(lines), {k: v for k, v in removed.items() if v})


def remove_contact_details(text: str) -> str:
    return redact(text).text


def _unless_dates(match: re.Match[str]) -> str:
    number = match.group()
    digits = sum(c.isdigit() for c in number)
    is_phone = digits >= 8 if number.startswith("+") else digits >= 9 and not _YEAR.search(number)
    return "" if is_phone else number
