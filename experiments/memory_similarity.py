"""Can embedding similarity tell two memories apart, and find the memory a question needs?

    uv run python experiments/memory_similarity.py

The original project merged two memories when their cosine similarity was above 0.92. Here,
invented sentence pairs with the same meaning and with different meanings are compared. If
the two groups overlap, no threshold can merge duplicates without merging different facts.
Then four questions are matched against four memories, as the assistant does.
Saves evals/results/memory_similarity_*. Runs locally; no API.
"""

from typing import Any

import numpy as np

from jobmatch_ai.config import get_settings
from jobmatch_ai.evals import results
from jobmatch_ai.llm.factory import make_embedder

PAIRS = [
    ("same", "I prefer remote work", "I only want remote work"),
    ("same", "I'm moving to Lisbon in March", "I will move to Lisbon in March"),
    ("same", "No fintech companies", "I don't want to work in fintech"),
    ("same", "I have a EU work visa", "I have a work permit for the EU"),
    ("different", "I speak French", "I speak Spanish"),
    ("different", "I have a work visa for Germany", "I have a work visa for France"),
    ("different", "I'm moving to Lisbon in March", "I'm moving to Berlin in March"),
    ("different", "I prefer small companies", "I prefer large companies"),
    ("different", "I want remote work", "I don't want remote work"),
    ("different", "No fintech companies", "No gambling companies"),
]
MEMORIES = [
    "I'm moving to Lisbon in March",
    "I speak French and German",
    "I have a work visa for the EU",
    "My dog needs walks at noon",
]
# Each question and the memory it needs (None: none of them).
QUESTIONS = [
    ("Which jobs could I do in Portugal?", MEMORIES[0]),
    ("Are there jobs where languages help?", MEMORIES[1]),
    ("Do I need sponsorship for this job?", MEMORIES[2]),
    ("Find python jobs", None),
]


def main() -> None:
    settings = get_settings()
    embedder = make_embedder(settings)
    pairs: list[dict[str, Any]] = []
    for kind, a, b in PAIRS:
        x, y = map(np.array, embedder.embed_documents([a, b]))
        pairs.append({"kind": kind, "a": a, "b": b, "cosine": round(float(x @ y), 3)})
    vectors = np.array(embedder.embed_documents(MEMORIES))
    questions: list[dict[str, Any]] = []
    for question, wanted in QUESTIONS:
        scores = vectors @ np.array(embedder.embed_query(question))
        ranked = sorted(zip(scores, MEMORIES, strict=True), reverse=True)
        questions.append(
            {
                "question": question,
                "wanted": wanted,
                "ranked": [{"memory": m, "cosine": round(float(s), 2)} for s, m in ranked],
            }
        )
    same = [p["cosine"] for p in pairs if p["kind"] == "same"]
    different = [p["cosine"] for p in pairs if p["kind"] == "different"]
    report = results.stamp(
        "memory_similarity",
        model=settings.embedding_model,
        dataset="the invented sentences in experiments/memory_similarity.py",
        same_meaning=[min(same), max(same)],
        different_meaning=[min(different), max(different)],
        separable=min(same) > max(different),
        pairs=pairs,
        questions=questions,
    )
    lines = [f"# Memory similarity: {report['generated_at']}", ""]
    lines += [f"Commit `{report['commit']}`, model `{report['model']}`.", ""]
    lines += results.table(
        ["Kind", "Cosine", "A", "B"], [[p["kind"], p["cosine"], p["a"], p["b"]] for p in pairs]
    )
    lines += ["", f"A threshold separates them: {report['separable']}.", ""]
    rows = []
    for q in questions:
        first = q["ranked"][0]
        rows.append([q["question"], q["wanted"] or "-", f"{first['memory']} ({first['cosine']})"])
    lines += results.table(["Question", "Needs", "Ranked first"], rows)
    print("wrote", results.save(report, "\n".join(lines) + "\n"))
    print(lines[-6:])


if __name__ == "__main__":
    main()
