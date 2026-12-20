"""Text cleaning and normalisation for job postings.

Everything here is a pure function (input -> output, no database, no
network), so each one is tested directly with small examples.
"""

import hashlib
import json
import re
from html import unescape
from html.parser import HTMLParser

# --- HTML -> plain text -------------------------------------------------------

_BLOCK_TAGS = {"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "tr"}


class _TextExtractor(HTMLParser):
    """Collects text, turning block elements into line breaks and <li> into bullets."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)  # &amp; -> & etc.
        self.parts: list[str] = []
        self._skip = 0  # depth inside <script>/<style>, whose text we drop

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip += 1
        elif tag == "li":
            self.parts.append("\n- ")
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._skip = max(0, self._skip - 1)
        elif tag in _BLOCK_TAGS and tag != "li":  # the next <li> or </ul> adds the break
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)


# Real tags only, so text such as "a < b" or "List<String>" is left alone.
_LEFTOVER_HTML = re.compile(
    r"</?(?:p|div|br|li|ul|ol|h[1-6]|strong|b|em|i|u|span|a|table|tr|td)(?:\s[^<>]*)?/?>",
    re.IGNORECASE,
)


def _strip_tags(html: str) -> str:
    parser = _TextExtractor()
    parser.feed(html)
    parser.close()
    return "".join(parser.parts)


def html_to_text(html: str) -> str:
    # Some sources double-escape their HTML ("&lt;p&gt;"), so unescape first
    # when the input has no real tags.
    if "<" not in html and "&lt;" in html:
        html = unescape(html)
    text = _strip_tags(html)
    if _LEFTOVER_HTML.search(text):
        # Only part of the posting was double-escaped: the first pass turned that
        # part into tags, so remove those too.
        text = _strip_tags(text)
    text = re.sub(r"[ \t\r\f\v\xa0]+", " ", text)  # collapse runs of spaces, including &nbsp;
    text = re.sub(r" *\n *", "\n", text)  # trim spaces around line breaks
    text = re.sub(r"\n{3,}", "\n\n", text)  # at most one blank line
    return text.strip()


# --- Normalisation for matching and dedup ---------------------------------------

# Legal-entity suffixes that don't distinguish companies ("Acme Inc" == "Acme").
_COMPANY_SUFFIXES = {
    "inc", "incorporated", "llc", "ltd", "limited", "corp", "corporation", "co",
    "gmbh", "ag", "kg", "sa", "sas", "sarl", "bv", "nv", "plc", "pty", "oy", "ab", "srl", "spa",
}  # fmt: skip


def normalize_company_name(name: str) -> str:
    """'ACME, Inc.' -> 'acme'; 'Foo Bar GmbH & Co. KG' -> 'foo bar'.

    Suffixes are removed only from the end, and never the last remaining
    word ("Co" alone stays "co"), so real names aren't eaten.
    """
    words = re.sub(r"[^\w\s]", " ", name.lower()).split()
    while len(words) > 1 and words[-1] in _COMPANY_SUFFIXES:
        words.pop()
    return " ".join(words)


_TITLE_ABBREVIATIONS = {
    "sr": "senior", "jr": "junior", "eng": "engineer", "engr": "engineer",
    "dev": "developer", "mgr": "manager", "swe": "software engineer",
}  # fmt: skip

# Gender markers common in German postings: "(m/w/d)", "(f/m/x)", "(all genders)".
_GENDER_MARKER = re.compile(r"\((?:[mwfdx]\s*/\s*)+[mwfdx]\)|\(all genders?\)", re.IGNORECASE)


def normalize_title(title: str) -> str:
    """'Sr. Backend Eng (m/w/d)' -> 'senior backend engineer'."""
    title = _GENDER_MARKER.sub(" ", title.lower())
    words = re.sub(r"[^\w\s+#]", " ", title).split()  # keep c++ / c#
    return " ".join(_TITLE_ABBREVIATIONS.get(w, w) for w in words)


def title_overlap(a: str, b: str) -> float:
    """Share of distinct words two titles have in common, 0 to 1 (Jaccard similarity)."""
    words_a, words_b = set(normalize_title(a).split()), set(normalize_title(b).split())
    union = words_a | words_b
    return len(words_a & words_b) / len(union) if union else 0.0


def normalize_location(location: str | None) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", (location or "").lower()).split())


# --- Seniority stated in the title ------------------------------------------------

# `lead` means leading people or setting technical direction. "Manager" alone is an
# occupation (Product Manager, Account Manager) and says nothing about the level.
_TITLE_LEVELS = {
    "intern": re.compile(
        r"\bintern(?:s|ships?)?\b|praktik(?:um|ant)|\bwerkstudent|\bworking student\b"
        r"|\bstagiair|\balternan(?:ce|t)\b"
        # French and Dutch for internship; not "early-stage" or "stage manager".
        r"|(?<!early[ -])(?<!late[ -])\b(?:afstudeer)?stage\b(?! manager)"
    ),
    "junior": re.compile(r"\b(?:junior|jr|entry[- ]level|graduate)\b"),
    # Not "mid-market" or "mid-Atlantic".
    "mid": re.compile(r"\b(?:mid[- ](?:level|senior)|medior|intermediate)\b"),
    "senior": re.compile(r"\b(?:senior|sr)\b"),
    "lead": re.compile(
        r"\blead\b(?![- ]gen)|(?<!chief of )\bstaff\b(?! (?:accountant|nurse))|\bhead of\b"
        r"|(?<!account )(?<!art )(?<!creative )\bdirector\b|\bvp\b|\bvice president\b"
        r"|\bteamleit|\bleiter\b|\bleitung\b|\bleitende"
        r"|\bengineering manager\b|\bmanager(?: i+)?, engineering\b"
    ),
    "principal": re.compile(r"\b(?:principal|distinguished)\b"),
}
# "(Senior) Consultant" is open to two levels, not one.
_OPTIONAL_LEVELS = [
    ({"mid", "senior"}, re.compile(r"\((?:senior|sr\.?)\)")),
    ({"junior", "mid"}, re.compile(r"\((?:junior|jr\.?)\)")),
]
_LEVEL_WORD = r"(?:junior|jr|mid|senior|sr|lead|staff|principal|head of)"
_ALTERNATIVES = re.compile(rf"\b{_LEVEL_WORD}\.?\s*(?:/|-|–|\bor\b|\boder\b)\s*{_LEVEL_WORD}\b")


def title_levels(title: str) -> set[str]:
    """The levels a title names: empty = it says nothing, several = it is ambiguous."""
    lowered = title.lower()
    for levels, pattern in _OPTIONAL_LEVELS:
        if pattern.search(lowered):
            return set(levels)
    levels = {level for level, pattern in _TITLE_LEVELS.items() if pattern.search(lowered)}
    if "intern" in levels:
        return {"intern"}  # "Praktikum Leitung ...": the topic, not the level
    if len(levels) > 1 and not _ALTERNATIVES.search(lowered):
        levels.discard("senior")  # "Senior Staff Engineer" is one level: the higher one
    return levels


# --- Change detection -----------------------------------------------------------


def content_hash(fields: dict[str, object]) -> str:
    """SHA-256 of the fields that feed embedding and extraction.

    Canonical JSON (sorted keys, fixed separators) so the same content always
    gives the same hash, whatever order the fields were collected in.
    """
    canonical = json.dumps(fields, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
