"""How much of a job description should the LLM see? Compares ways to shorten it.

    uv run python experiments/description_limits.py

Offline: no LLM call. It counts which salary mentions and vocabulary skills survive each
way of cutting. The patterns that find them are simple and miss some, so compare the rows
with each other; don't read them as extraction quality.
"""

import re
import statistics
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import Job
from jobmatch_ai.db.session import get_engine
from jobmatch_ai.evals import results
from jobmatch_ai.ingest.skills import load_vocabulary

Cut = Callable[[str], str]

CURRENCY = r"(?:[€$£]|\b(?:EUR|USD|GBP|CHF)\b)"
NUMBER = r"\d[\d.,]*\s?k?"
MONEY = re.compile(rf"{CURRENCY}\s?{NUMBER}|{NUMBER}\s?{CURRENCY}", re.IGNORECASE)
PAY = re.compile(
    r"salar|compensation|\bpay\b|gehalt|vergütung|remuneration|rémunération|\bOTE\b|wage|"
    r"per (?:year|annum|month|hour)|hourly|pro (?:jahr|monat|stunde)|brutto",
    re.IGNORECASE,
)
NAMES = {
    name.lower(): str(entry["name"])
    for entry in load_vocabulary()
    for name in [entry["name"], *entry["aliases"]]
    if len(name) > 2
}
SKILL = re.compile(
    r"(?<![\w+#.-])("
    + "|".join(re.escape(name) for name in sorted(NAMES, key=len, reverse=True))
    + r")(?![\w+#-])",
    re.IGNORECASE,
)


def salaries(text: str) -> set[str]:
    """Amounts of money with a word about pay nearby."""
    return {
        match.group().lower()
        for match in MONEY.finditer(text)
        if PAY.search(text[max(0, match.start() - 120) : match.end() + 120])
    }


def skills(text: str) -> set[str]:
    return {NAMES[match.group(1).lower()] for match in SKILL.finditer(text)}


def first(size: int) -> Cut:
    return lambda text: text[:size]


def both_ends(head: int, tail: int) -> Cut:
    return lambda text: text if len(text) <= head + tail else text[:head] + "\n" + text[-tail:]


def relevant_paragraphs(size: int) -> Cut:
    """The opening, then the paragraphs with the most pay and skill mentions."""

    def cut(text: str) -> str:
        if len(text) <= size:
            return text
        paragraphs = text.split("\n")
        score = [6 * bool(salaries(p)) + min(3, len(skills(p))) for p in paragraphs]
        kept, used = set(), 0
        order = sorted(range(len(paragraphs)), key=lambda i: (i > 5, -score[i], i))
        for i in order:
            if used + len(paragraphs[i]) < size:
                kept.add(i)
                used += len(paragraphs[i]) + 1
        return "\n".join(paragraphs[i] for i in sorted(kept))

    return cut


CUTS: dict[str, Cut] = {
    "first 6,000 (before)": first(6000),
    "first 8,000": first(8000),
    "first 10,000 (chosen)": first(10_000),
    "first 12,000": first(12_000),
    "first 4,500 + last 1,500": both_ends(4500, 1500),
    "first 3,000 + last 3,000": both_ends(3000, 3000),
    "first 8,000 + last 2,000": both_ends(8000, 2000),
    "relevant paragraphs, 6,000": relevant_paragraphs(6000),
}


def main() -> None:
    with Session(get_engine()) as session:
        texts = list(session.scalars(select(Job.description).where(Job.status == "active")))
        dataset = results.dataset_version(session)
    rows = {}
    for name, cut in CUTS.items():
        kept = [cut(text) for text in texts]
        pairs = [(salaries(full), salaries(part)) for full, part in zip(texts, kept, strict=True)]
        pairs = [(full, part) for full, part in pairs if full]
        found = sum(len(skills(f) & skills(k)) for f, k in zip(texts, kept, strict=True))
        rows[name] = {
            "postings_with_every_salary_mention": sum(full <= part for full, part in pairs),
            "postings_with_a_salary_mention": len(pairs),
            "share_of_skill_mentions_kept": found / sum(len(skills(text)) for text in texts),
            "postings_shortened": sum(f != k for f, k in zip(texts, kept, strict=True)),
            "mean_characters": round(statistics.mean(map(len, kept))),
        }
    report = results.stamp(
        "description_limits", dataset_version=dataset, postings=len(texts), cuts=rows
    )
    lines = [f"# Shortening descriptions: {report['generated_at']}", ""]
    lines += [f"Commit `{report['commit']}`, dataset `{dataset}`, {len(texts)} postings.", ""]
    lines += [
        '"Relevant paragraphs" selects with the same patterns that this table counts, so its '
        "row is flattered.",
        "",
    ]
    lines += results.table(
        ["What the model sees", "All salary mentions kept", "Skills kept", "Cut", "Mean length"],
        [
            [
                name,
                f"{row['postings_with_every_salary_mention']} of "
                f"{row['postings_with_a_salary_mention']}",
                results.fmt(row["share_of_skill_mentions_kept"]),
                row["postings_shortened"],
                row["mean_characters"],
            ]
            for name, row in rows.items()
        ],
    )
    print("wrote", results.save(report, "\n".join(lines) + "\n"))


if __name__ == "__main__":
    main()
