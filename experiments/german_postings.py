"""How well does the English-only embedding model handle German postings?

    uv run python experiments/german_postings.py

Ten invented jobs, each written in English and in German with the same meaning,
are searched with English and German queries. Because every job exists in both
languages, any difference in the ranks comes from the language alone.
"""

from statistics import mean

from jobmatch_ai.llm.embeddings import FastEmbedEmbedder

# (English query, German query, English posting, German posting)
JOBS = [
    ("nurse", "Pflegefachkraft",
     "Registered nurse caring for patients on a hospital ward.",
     "Examinierte Pflegefachkraft zur Betreuung von Patienten auf einer Krankenhausstation."),
    ("electrician", "Elektriker",
     "Electrician installing wiring and lighting in new buildings.",
     "Elektriker für die Installation von Leitungen und Beleuchtung in Neubauten."),
    ("accountant", "Buchhalter",
     "Accountant preparing monthly accounts and tax returns.",
     "Buchhalter für Monatsabschlüsse und Steuererklärungen."),
    ("software developer", "Softwareentwickler",
     "Software developer building web applications in Java.",
     "Softwareentwickler für die Entwicklung von Webanwendungen in Java."),
    ("truck driver", "Lkw-Fahrer",
     "Truck driver delivering goods to shops in the region.",
     "Lkw-Fahrer für die Auslieferung von Waren an Geschäfte in der Region."),
    ("kindergarten teacher", "Erzieher",
     "Kindergarten teacher looking after young children.",
     "Erzieher für die Betreuung kleiner Kinder im Kindergarten."),
    ("lawyer", "Rechtsanwalt",
     "Lawyer advising companies on employment contracts.",
     "Rechtsanwalt für die Beratung von Unternehmen zu Arbeitsverträgen."),
    ("warehouse worker", "Lagerarbeiter",
     "Warehouse worker picking and packing customer orders.",
     "Lagerarbeiter zum Kommissionieren und Verpacken von Kundenbestellungen."),
    ("cook", "Koch",
     "Cook preparing hot meals in a hotel restaurant.",
     "Koch für die Zubereitung warmer Speisen in einem Hotelrestaurant."),
    ("recruiter", "Personalvermittler",
     "Recruiter finding and interviewing job candidates.",
     "Personalvermittler für die Suche nach Bewerbern und Vorstellungsgespräche."),
]  # fmt: skip


def rank_of(target: int, query: list[float], documents: list[list[float]]) -> int:
    # The vectors have length 1, so the dot product is the cosine similarity.
    scores = [sum(q * d for q, d in zip(query, doc, strict=True)) for doc in documents]
    return 1 + sum(score > scores[target] for score in scores)


def main() -> None:
    embedder = FastEmbedEmbedder()
    documents = {
        "English": embedder.embed_documents([job[2] for job in JOBS]),
        "German": embedder.embed_documents([job[3] for job in JOBS]),
    }
    print("Rank of the right job among 10 postings of one language (1 is best)")
    print(f"{'query':>8} {'postings':>9} {'found first':>12} {'mean rank':>10}")
    for name, column in (("English", 0), ("German", 1)):
        queries = [embedder.embed_query(job[column]) for job in JOBS]
        for language, vectors in documents.items():
            ranks = [rank_of(i, query, vectors) for i, query in enumerate(queries)]
            found = f"{ranks.count(1)}/{len(ranks)}"
            print(f"{name:>8} {language:>9} {found:>12} {mean(ranks):>10.1f}")

    both = documents["English"] + documents["German"]
    queries = [embedder.embed_query(job[0]) for job in JOBS]
    english = [rank_of(i, query, both) for i, query in enumerate(queries)]
    german = [rank_of(i + len(JOBS), query, both) for i, query in enumerate(queries)]
    print("\nEnglish queries over all 20 postings mixed together")
    print(f"   mean rank of the right English posting: {mean(english):.1f}")
    print(f"   mean rank of the right German posting:  {mean(german):.1f}")


if __name__ == "__main__":
    main()
