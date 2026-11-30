"""Yield by branch over a run family, split into thirds of each run. Free: reads logs only.

    .venv/bin/python eval/branch_yield.py lb_haiku_ctl pubmed_hist_haiku

Needs queries.jsonl (restore with `find eval/runs -name '*.jsonl.xz' -exec xz -dk {} +`).
Generation 0 and amplify are left out: the question is how bred slots should be split.
"""
import collections
import json
import os
import sys

RUNS = "eval/runs"
BRANCHES = ("bm25", "embedding", "exact")
THIRDS = ("early", "mid", "late")


def third(generation, last):
    return THIRDS[min(2, 3 * (generation - 1) // max(last, 1))]


assert [third(g, 9) for g in (1, 3, 4, 6, 7, 9)] == ["early"] * 2 + ["mid"] * 2 + ["late"] * 2


def tally(family):
    """{(branch, third): [found, judged, queries, queries that judged 0]}, run count."""
    out, runs = collections.defaultdict(lambda: [0, 0, 0, 0]), 0
    for run in sorted(os.listdir(RUNS)):
        path = os.path.join(RUNS, run, "queries.jsonl")
        if not run.startswith(family) or not os.path.exists(path):
            continue
        runs += 1
        rows = [json.loads(line) for line in open(path)]
        rows = [r for r in rows if r["branch"] in BRANCHES and r["generation"] > 0]
        last = max(r["generation"] for r in rows)
        for r in rows:
            v = out[(r["branch"], third(r["generation"], last))]
            v[0] += r["new_found"]
            v[1] += r["judgments_spent"]
            v[2] += 1
            v[3] += r["judgments_spent"] == 0
    return out, runs


def main(families):
    print("| runs | branch | share of bred queries | share of judgments | "
          + " | ".join(f"{t}: per 100 / judged per query / judged 0" for t in THIRDS) + " |")
    print("|---|---|---:|---:|" + "---|" * len(THIRDS))
    for family in families:
        t, runs = tally(family)
        queries = sum(v[2] for v in t.values()) or 1
        judged = sum(v[1] for v in t.values()) or 1
        for b in BRANCHES:
            cells = [t[(b, x)] for x in THIRDS]
            print(f"| {family} ({runs}) | {b} | {100 * sum(c[2] for c in cells) / queries:.0f}% | "
                  f"{100 * sum(c[1] for c in cells) / judged:.0f}% | "
                  + " | ".join(f"{100 * c[0] / max(c[1], 1):.1f} / {c[1] / max(c[2], 1):.1f} / "
                               f"{100 * c[3] / max(c[2], 1):.0f}%" for c in cells) + " |")


if __name__ == "__main__":
    main(sys.argv[1:] or ["lb_haiku_ctl", "pubmed_hist_haiku", "paid_sonnet_hist"])
