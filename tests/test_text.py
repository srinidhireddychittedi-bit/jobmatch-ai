"""Tests for text cleaning and normalisation (pure functions)."""

import pytest

from jobmatch_ai.ingest.text import (
    content_hash,
    html_to_text,
    normalize_company_name,
    normalize_location,
    normalize_title,
    title_levels,
)


def test_html_to_text_keeps_structure() -> None:
    html = "<p>We build <strong>tools</strong>.</p><ul><li>Python</li><li>SQL &amp; AWS</li></ul>"

    assert html_to_text(html) == "We build tools.\n\n- Python\n- SQL & AWS"


def test_html_to_text_handles_double_escaped_html() -> None:
    assert html_to_text("&lt;p&gt;Hello &lt;b&gt;world&lt;/b&gt;&lt;/p&gt;") == "Hello world"


def test_html_to_text_drops_scripts() -> None:
    assert html_to_text("<p>Hi</p><script>alert(1)</script>") == "Hi"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("ACME, Inc.", "acme"),
        ("Acme", "acme"),
        ("Foo Bar GmbH & Co. KG", "foo bar"),
        ("Co", "co"),  # never strip the whole name
    ],
)
def test_normalize_company_name(raw: str, expected: str) -> None:
    assert normalize_company_name(raw) == expected


def test_normalize_title() -> None:
    assert normalize_title("Sr. Backend Eng (m/w/d)") == "senior backend engineer"
    assert normalize_title("C++ Developer (all genders)") == "c++ developer"


def test_normalize_location() -> None:
    assert normalize_location("  Berlin, Germany ") == "berlin germany"
    assert normalize_location(None) == ""


@pytest.mark.parametrize(
    ("title", "levels"),
    [
        ("Senior Python Engineer", {"senior"}),
        ("Sr. Data Analyst", {"senior"}),
        ("Junior Developer", {"junior"}),
        ("Werkstudent Marketing", {"intern"}),
        ("Stage Software Engineer - Paris", {"intern"}),
        ("Backend Engineer", set()),
        # "Manager" is an occupation, not a level.
        ("Social Media Manager", set()),
        ("Senior Product Manager", {"senior"}),
        ("Junior Marketing Manager", {"junior"}),
        ("Principal Product Manager", {"principal"}),
        ("Account Director", set()),
        # Leading people or setting technical direction.
        ("Engineering Manager", {"lead"}),
        ("Manager I, Engineering", {"lead"}),
        ("Staff Engineer", {"lead"}),
        ("Head of Sales", {"lead"}),
        ("Teamleiter Vertrieb (m/w/d)", {"lead"}),
        # One level written with two words: the higher one.
        ("Senior Staff Software Engineer", {"lead"}),
        ("Senior Director, Product", {"lead"}),
        # Several levels: ambiguous.
        ("(Senior) Consultant", {"mid", "senior"}),
        ("Staff/Senior Data Engineer", {"lead", "senior"}),
        ("Red Team Operator (junior - senior)", {"junior", "senior"}),
        # Words that only look like a level.
        ("Mid-Market Account Executive", set()),
        ("Chief of Staff", set()),
        ("Lead Generation Specialist", set()),
        ("Early-Stage Investor", set()),
        ("Internal Auditor", set()),
    ],
)
def test_title_levels(title: str, levels: set[str]) -> None:
    assert title_levels(title) == levels


def test_content_hash_ignores_key_order_but_not_values() -> None:
    assert content_hash({"a": 1, "b": "x"}) == content_hash({"b": "x", "a": 1})
    assert content_hash({"a": 1}) != content_hash({"a": 2})


def test_partly_double_escaped_html_is_cleaned() -> None:
    html = "<p>About us</p>&lt;ul&gt;&lt;li&gt;Python&amp;nbsp;3&lt;/li&gt;&lt;/ul&gt;"

    assert html_to_text(html) == "About us\n\n- Python 3"


def test_code_like_text_is_not_mistaken_for_html() -> None:
    assert html_to_text("<p>Use List&lt;String&gt; when a &lt; b</p>") == (
        "Use List<String> when a < b"
    )
