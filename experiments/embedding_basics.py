"""How text becomes a 384-dimensional vector, and how similarity is calculated.

    uv run python experiments/embedding_basics.py

Uses the project's real embedding model on five invented job descriptions.
The first run downloads the model. Nothing is trained and nothing is stored.
"""

import math

from jobmatch_ai.llm.embeddings import FastEmbedEmbedder

JOBS = {
    "python backend": "Backend engineer building REST APIs in Python with PostgreSQL.",
    "server-side": "Server-side developer creating web services using Django and SQL databases.",
    "ml engineer": "Machine learning engineer training and deploying PyTorch models.",
    "nurse": "Registered nurse caring for patients in a hospital intensive care unit.",
    "snake keeper": "Zoo keeper looking after pythons and other snakes.",
}
QUERY = "python web developer"


def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def main() -> None:
    embedder = FastEmbedEmbedder()
    tokenizer = embedder._load().model.tokenizer  # type: ignore[attr-defined]

    print("1. Tokenization: text -> word pieces -> integer ids")
    encoding = tokenizer.encode("Kubernetes engineer, PostgreSQL")
    print("  ", [t for t in encoding.tokens if t != "[PAD]"])
    print("  ", [i for i, t in zip(encoding.ids, encoding.tokens, strict=True) if t != "[PAD]"])

    vectors = dict(zip(JOBS, embedder.embed_documents(list(JOBS.values())), strict=True))
    first = vectors["python backend"]
    print("\n2. One description -> one vector")
    print(f"   dimensions: {len(first)}")
    print(f"   first five numbers: {[round(x, 4) for x in first[:5]]}")
    print(f"   length (norm): {math.sqrt(sum(x * x for x in first)):.4f}")

    print("\n3. Cosine similarity between every pair")
    print(" " * 16 + "".join(f"{name:>16}" for name in JOBS))
    for name, vector in vectors.items():
        row = "".join(f"{cosine_similarity(vector, other):16.3f}" for other in vectors.values())
        print(f"{name:>16}{row}")

    print(f"\n4. Ranking the jobs for the query {QUERY!r}")
    query = embedder.embed_query(QUERY)
    scores = {name: cosine_similarity(query, vector) for name, vector in vectors.items()}
    for name, score in sorted(scores.items(), key=lambda item: -item[1]):
        print(f"   {score:.3f}  {name}")


if __name__ == "__main__":
    main()
