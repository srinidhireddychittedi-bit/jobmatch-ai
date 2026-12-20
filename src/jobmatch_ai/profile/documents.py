"""Get plain text out of an uploaded résumé (PDF or DOCX).

Uploads are untrusted, so every step has a limit: file size, unpacked size (a DOCX is a
zip file, and a tiny zip can unpack to gigabytes), PDF pages, size of one PDF page, and
length of the text.

A scanned résumé is a picture: it contains no text, and reading it would need OCR. That
is reported as an error, so nobody gets an empty profile without knowing why.

Docs: https://pypdf.readthedocs.io/en/stable/user/extract-text.html
      https://pypdf.readthedocs.io/en/stable/user/security.html
      https://python-docx.readthedocs.io/en/latest/
"""

import io
import re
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
MAX_PDF_PAGES = 10
MAX_PAGE_BYTES = 5 * MB
MAX_TEXT_CHARS = 16_000  # about 4,000 tokens, half of what our LLM plan allows per minute
MIN_TEXT_CHARS = 50
OLD_OFFICE = bytes.fromhex("d0cf11e0")  # also wraps a DOCX that has a password


class ResumeError(ValueError):
    """The file can't be used. The message is shown to the user, so it never quotes the file."""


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
        # Each entry declares its size. One that lies fails a check when it is read.
        if sum(entry.file_size for entry in archive.infolist()) > MAX_UNZIPPED_BYTES:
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
    r"^(?:address|anschrift|adresse|adres|date of birth|birth ?date|dob|born|geburtsdatum"
    r"|geboren|date de naissance|geboortedatum|nationality|nationalität|nationalité"
    r"|marital status|familienstand|gender|geschlecht|religion)\s*[:|–-].*$",
    re.IGNORECASE | re.MULTILINE,
)


def remove_contact_details(text: str) -> str:
    """Drop email, phone, links and labelled personal lines. None of it describes a skill.

    A name or an address without a label can't be recognised by a simple rule and stays.
    """
    text = _PERSONAL_LINE.sub("", text)
    text = _EMAIL.sub("", text)
    text = _LINK.sub("", text)
    text = _PHONE.sub(_unless_dates, text)
    return clean(text)


def _unless_dates(match: re.Match[str]) -> str:
    number = match.group()
    digits = sum(c.isdigit() for c in number)
    is_phone = digits >= 8 if number.startswith("+") else digits >= 9 and not _YEAR.search(number)
    return "" if is_phone else number
