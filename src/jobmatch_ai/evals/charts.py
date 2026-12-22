"""Charts of saved Phase 7B results, as static SVG with the numbers beside them as CSV.

  uv run python -m jobmatch_ai.evals.charts SEARCH_RESULT.json RECOMMENDATION_RESULT.json

Every value is read from the saved result files given; nothing is computed or filled in here.
Writes docs/experiments/charts/<name>.svg and <name>.csv. No plotting library: two chart
forms (grouped horizontal bars, and differences with 95% intervals) are enough.
"""

import argparse
import csv
import json
import textwrap
from html import escape
from pathlib import Path
from typing import Any

OUT = Path("docs/experiments/charts")
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]  # validated slots
TEXT, MUTED, GRID = "#191919", "#666666", "#dddddd"
ROW, LEFT, WIDTH = 22, 230, 760


def _svg(height: int, body: list[str], title: str, note: str) -> str:
    """A long note wraps onto a second line, and everything below moves down to make room."""
    lines = textwrap.wrap(note, 118) or [""]
    shift = 14 * (len(lines) - 1)
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height + shift}" '
        f'viewBox="0 0 {WIDTH} {height + shift}" font-family="system-ui, sans-serif" '
        'font-size="12">',
        f"<title>{escape(title)}</title>",
        f'<rect width="{WIDTH}" height="{height + shift}" fill="#ffffff"/>',
        f'<text x="12" y="22" font-size="15" font-weight="600" fill="{TEXT}">'
        f"{escape(title)}</text>",
        *(f'<text x="12" y="{40 + 14 * i}" fill="{MUTED}">{escape(line)}</text>'
          for i, line in enumerate(lines)),
        f'<g transform="translate(0 {shift})">',
        *body,
        "</g>",
        "</svg>",
    ])  # fmt: skip


def bars(
    name: str,
    title: str,
    note: str,
    rows: list[tuple[str, dict[str, float | None]]],
    series: list[str],
    top: float = 1.0,
    digits: int = 3,
) -> None:
    """Grouped horizontal bars, one group per row label, one bar per series."""
    span = WIDTH - LEFT - 70
    y, body = 70, []
    legend_x = LEFT
    for i, s in enumerate(series):
        body.append(
            f'<rect x="{legend_x}" y="50" width="10" height="10" rx="2" fill="{SERIES[i]}"/>'
        )
        body.append(f'<text x="{legend_x + 14}" y="59" fill="{TEXT}">{escape(s)}</text>')
        legend_x += 24 + 7 * len(s)
    for label, values in rows:
        body.append(
            f'<text x="{LEFT - 8}" y="{y + 4 + 7 * (len(series) - 1)}" text-anchor="end" '
            f'fill="{TEXT}">{escape(label)}</text>'
        )
        for i, s in enumerate(series):
            value = values.get(s)
            if value is None:
                body.append(f'<text x="{LEFT}" y="{y + 9}" fill="{MUTED}">not measured</text>')
            else:
                w = max(1.0, span * value / top)
                body.append(
                    f'<rect x="{LEFT}" y="{y}" width="{w:.1f}" height="12" rx="3" '
                    f'fill="{SERIES[i]}"><title>{escape(f"{label}, {s}: {value:.{digits}f}")}'
                    "</title></rect>"
                )
                body.append(
                    f'<text x="{LEFT + w + 4:.1f}" y="{y + 10}" fill="{MUTED}">'
                    f"{value:.{digits}f}</text>"
                )
            y += 14
        y += 10
    body.append(f'<line x1="{LEFT}" x2="{LEFT}" y1="64" y2="{y - 6}" stroke="{GRID}"/>')
    _write(
        name,
        _svg(y + 10, body, title, note),
        [["row", *series], *[[label, *(values.get(s) for s in series)] for label, values in rows]],
    )


def intervals(
    name: str, title: str, note: str, rows: list[tuple[str, float, float, float]]
) -> None:
    """Mean differences with 95% intervals around a zero line."""
    low = min([r[2] for r in rows] + [0.0])
    high = max([r[3] for r in rows] + [0.0])
    pad = (high - low) * 0.08 or 0.05
    low, high = low - pad, high + pad
    span = WIDTH - LEFT - 190  # room on the right for the printed interval

    def x(v: float) -> float:
        return LEFT + span * (v - low) / (high - low)

    y, body = 72, []
    body.append(f'<text x="{x(0):.1f}" y="60" text-anchor="middle" fill="{MUTED}">0</text>')
    for label, diff, lo, hi in rows:
        body.append(
            f'<text x="{LEFT - 8}" y="{y + 4}" text-anchor="end" fill="{TEXT}">'
            f"{escape(label)}</text>"
        )
        body.append(
            f'<line x1="{x(lo):.1f}" x2="{x(hi):.1f}" y1="{y}" y2="{y}" stroke="{SERIES[0]}" '
            'stroke-width="2" stroke-linecap="round"/>'
        )
        body.append(
            f'<circle cx="{x(diff):.1f}" cy="{y}" r="4" fill="{SERIES[0]}" stroke="#ffffff" '
            f'stroke-width="2"><title>{escape(f"{label}: {diff:+.3f} [{lo:+.3f}, {hi:+.3f}]")}'
            "</title></circle>"
        )
        body.append(
            f'<text x="{WIDTH - 8}" y="{y + 4}" text-anchor="end" fill="{MUTED}">'
            f"{diff:+.3f} [{lo:+.3f}, {hi:+.3f}]</text>"
        )
        y += ROW
    body.insert(
        0,
        f'<line x1="{x(0):.1f}" x2="{x(0):.1f}" y1="64" y2="{y - 10}" stroke="{MUTED}" '
        'stroke-dasharray="3 3"/>',
    )
    _write(
        name,
        _svg(y + 6, body, title, note),
        [["comparison", "difference", "ci_low", "ci_high"], *[list(r) for r in rows]],
    )


def _write(name: str, svg: str, table: list[list[Any]]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.svg").write_text(svg + "\n")
    with (OUT / f"{name}.csv").open("w", newline="") as handle:
        csv.writer(handle).writerows(table)


def _ci(c: dict[str, Any]) -> tuple[float, float, float]:
    return c["difference"], c["ci95"][0], c["ci95"][1]


def search_charts(result: dict[str, Any], source: str) -> None:
    agg = result["aggregate"]
    methods = agg["summary"]["final"]["methods"]
    order = ["fulltext", "vector", "hybrid", "hybrid_rerank"]
    bars(
        "search_methods",
        "Search: NDCG@10 and Precision@10 on the 36 final queries",
        f"AI labels, preliminary. From {source}.",
        [
            (
                m,
                {
                    "NDCG@10": methods[m]["ndcg@10"],
                    "P@10": methods[m]["precision@10"],
                    "MRR": methods[m]["mrr"],
                },
            )
            for m in order
            if m in methods
        ],
        ["NDCG@10", "P@10", "MRR"],
    )
    rows = []
    for split, pairs in agg["comparisons"].items():
        for name, c in pairs.items():
            if "difference" in c:
                rows.append((f"{split.split()[0][:5]}: {name}", *_ci(c)))
    intervals(
        "search_differences",
        "Search: paired NDCG@10 differences (95% bootstrap over queries)",
        f"Development is exploratory, final confirmatory. From {source}.",
        rows,
    )
    lat = dict(agg["latency_ms"])
    slow = lat.pop("hybrid_rerank", None)
    aside = (
        f" hybrid_rerank is left out of the bars to keep the scale readable: median "
        f"{slow['median']:,.0f} ms, p95 {slow['p95']:,.0f} ms."
        if slow
        else ""
    )
    bars(
        "search_latency",
        "Search: latency per query (ms, model loaded, warm database)",
        f"Median and 95th percentile over every timed call.{aside} From {source}.",
        [(m, {"median": v["median"], "p95": v["p95"]}) for m, v in lat.items()],
        ["median", "p95"],
        top=max(v["p95"] for v in lat.values()),
        digits=0,
    )


def recommendation_charts(result: dict[str, Any], source: str) -> None:
    agg = result["aggregate"]
    systems = agg["summary"]["all"]["systems"]
    main = ["vector", "original formula", "weighted"]
    dims = {
        "role (A)": "ndcg_role@10",
        "practical (B)": "ndcg_practical@10",
        "qualified (C)": "ndcg_qualified@10",
    }
    bars(
        "recommendation_dimensions",
        "Recommendations: NDCG@10 by kind of relevance, 25 candidates",
        f"Work relevance vs practical suitability vs qualification. AI labels. From {source}.",
        [(s, {d: systems[s][m] for d, m in dims.items()}) for s in main],
        list(dims),
    )
    rows = [
        (name.replace(" - weighted", ""), *_ci(c["practical"]))
        for name, c in agg["ablations_all_profiles"].items()
        if "difference" in c["practical"]
    ]
    intervals(
        "recommendation_ablations_practical",
        "Ablations: change in NDCG@10 practical against the full weighted ranking",
        f"25 candidates, exploratory, many comparisons. From {source}.",
        rows,
    )
    rows = [
        (name.replace(" - weighted", ""), *_ci(c["role"]))
        for name, c in agg["ablations_all_profiles"].items()
        if "difference" in c["role"]
    ]
    intervals(
        "recommendation_ablations_role",
        "Ablations: change in NDCG@10 role against the full weighted ranking",
        f"25 candidates, exploratory, many comparisons. From {source}.",
        rows,
    )
    div = agg["diversity"]
    bars(
        "recommendation_diversity",
        "Recommendations: relevance against diversity",
        f"NDCG@10 practical, share of distinct jobs over all candidates, companies per list / 10. "
        f"From {source}.",
        [
            (
                s,
                {
                    "NDCG@10 practical": systems[s]["ndcg_practical@10"],
                    "distinct jobs": div[s]["distinct_share"],
                    "companies / 10": (div[s]["companies_in_10"] or 0) / 10,
                },
            )
            for s in [*main, "similarity only", "similarity + skills", "similarity + preferences"]
        ],
        ["NDCG@10 practical", "distinct jobs", "companies / 10"],
    )
    lat = agg["latency_ms"]
    bars(
        "recommendation_latency",
        "Recommendations: latency per request (ms)",
        f"Whole rank_jobs call, warm. From {source}.",
        [(s, {"median": v["median"], "p95": v["p95"]}) for s, v in lat.items() if v["median"]],
        ["median", "p95"],
        top=max(v["p95"] or 0 for v in lat.values()),
        digits=0,
    )
    masks: list[tuple[str, dict[str, float | None]]] = []
    for feature, settings in agg["masking"].items():
        for s in settings:
            if s["kind"] == "random" and s["strategy"] == "production":
                masks.append(
                    (
                        f"{feature} {int(s['rate'] * 100)}%",
                        {"overlap@10": s["overlap@10"], "NDCG@10 practical": s["ndcg_practical"]},
                    )
                )
    bars(
        "masking_sensitivity",
        "Missing data: hiding a feature on known jobs (production treatment)",
        "Overlap with the unmasked top 10, and NDCG@10 practical. Mean of 5 random seeds "
        f"(one draw at 100%). From {source}.",
        masks,
        ["overlap@10", "NDCG@10 practical"],
    )
    rows = []
    for condition, c in agg["personalisation"].items():
        for d in ("role", "practical"):
            k = f"personalised - control, ndcg_{d}@10"
            if "difference" in c[k]:
                rows.append((f"{condition}, {d}", *_ci(c[k])))
    intervals(
        "personalisation",
        "Personalisation: NDCG@10 after simulated decisions minus control",
        f"Held-out judgements; control = cold ranking without the same jobs. From {source}.",
        rows,
    )
    cov = agg.get("coverage_comparison")
    if cov:
        rows = [
            (f"{s}, {d}", *_ci(cov[s][f"after - before, ndcg_{d}@10"]))
            for s in main
            for d in ("role", "practical", "qualified")
            if "difference" in cov[s][f"after - before, ndcg_{d}@10"]
        ]
        intervals(
            "extraction_coverage",
            "Extraction coverage: NDCG@10 after minus before the backfill",
            f"Same jobs, labels, embeddings, weights and candidates rules. From {source}.",
            rows,
        )


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.evals.charts")
    parser.add_argument("search", type=Path)
    parser.add_argument("recommendations", type=Path)
    args = parser.parse_args()
    search_charts(json.loads(args.search.read_text()), args.search.name)
    recommendation_charts(json.loads(args.recommendations.read_text()), args.recommendations.name)
    print(sorted(p.name for p in OUT.glob("*.svg")))


if __name__ == "__main__":
    main()
