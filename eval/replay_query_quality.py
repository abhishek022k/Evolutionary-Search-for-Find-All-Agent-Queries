"""Whose queries are better, the rewriter's or evolution's? Free: re-runs searches only.

    .venv/bin/python eval/replay_query_quality.py            # Haiku, 10 questions x 3 seeds
    .venv/bin/python eval/replay_query_quality.py sonnet     # Sonnet, 4 questions, seed 2020

The PubMed counterpart of eval/RESULTS_trqa_rewriter.md section 2. Live, each arm judges
in its own order, so a gap mixes query quality with allocation. Here every query a run
wrote (gen0, bred / rewritten; replays and amplify excluded, repeats counted once) is
fused by RRF and judged top-down, identically for both arms. Allocation is held
constant, so what is left is the queries. Uses the whole run's queries: look-ahead, so
this compares query sets, not a deployable arm.
"""
import collections
import json
import os
import statistics as st
import sys

sys.path[:0] = [".", "eval"]
from search import SearchEngine  # noqa: E402  (before anything that imports torch)
from judge import load_labels  # noqa: E402
from ledger import first_rank_per_filing  # noqa: E402
from paired_ci import BUDGETS, QUESTIONS, RUNS, SEEDS, cluster_ci, runs_of, sign_flip_p  # noqa: E402

RRF_K = 60
PRESETS = {
    "haiku": {"questions": QUESTIONS, "seeds": SEEDS, "evolution": "haiku_ctl", "rewriter": "rw3_logged"},
    "sonnet": {"questions": ("water_pollutants", "susceptibility_testing", "antibacterials",
                             "combination_chemo"), "seeds": (2020,), "evolution": "sonnet",
               "rewriter": "sonnet_rw3"},
}


def query_set(run):
    """Distinct (branch, query) a run wrote itself."""
    rows = map(json.loads, open(os.path.join(RUNS, run, "queries.jsonl")))
    return {(r["branch"], r["query"]) for r in rows if r.get("origin") in ("gen0", "bred", "rewritten")}


def fuse(rankings):
    score = collections.defaultdict(float)
    for ranks in rankings:
        for rank, doc in enumerate(ranks, start=1):
            score[doc] += 1.0 / (RRF_K + rank)
    return sorted(score, key=lambda d: (-score[d], d))


assert fuse([["a", "b"], ["b"]]) == ["b", "a"]


def run_of(arm, q, s):
    runs = runs_of(arm, q)           # {seed: run}, or {None: run} for single-run arms
    return runs[s] if s in runs else runs[None]


def main(preset):
    p = PRESETS[preset]
    cfg = json.load(open("collections/pubmed/config.json"))
    engine = SearchEngine(cfg)
    cache = {}

    def ranks(bq):
        if bq not in cache:
            cache[bq] = list(first_rank_per_filing(engine.search(bq[0], bq[1], cfg["search_k"])))
        return cache[bq]

    recall = {}                       # (arm, q, s) -> {budget: %}
    sizes = collections.defaultdict(list)
    for q in p["questions"]:
        rel = {f for f, v in load_labels(cfg["labels_path"], q).items() if v is True or v == 1}
        for s in p["seeds"]:
            for arm in ("evolution", "rewriter"):
                qs = query_set(run_of(p[arm], q, s))
                sizes[arm].append(len(qs))
                order = fuse(ranks(bq) for bq in sorted(qs))
                recall[(arm, q, s)] = {b: 100 * sum(d in rel for d in order[:b]) / len(rel) for b in BUDGETS}
            print(f"  {q} s{s}", file=sys.stderr, flush=True)

    print(f"Queries fused per run: evolution {st.fmean(sizes['evolution']):.1f}, "
          f"rewriter {st.fmean(sizes['rewriter']):.1f}\n")
    print(f"| {preset}: rewriter's queries minus evolution's, same fusion | budget | mean | 95% CI | "
          f"p (sign-flip over q) | pairs ahead |")
    print("|---|---:|---:|---|---:|---:|")
    for b in BUDGETS:
        diffs = {q: [recall[("rewriter", q, s)][b] - recall[("evolution", q, s)][b] for s in p["seeds"]]
                 for q in p["questions"]}
        flat = [d for v in diffs.values() for d in v]
        lo, hi = cluster_ci(diffs)
        print(f"| | {b:,} | {st.fmean(flat):+.1f} | [{lo:+.1f}, {hi:+.1f}] | "
              f"{sign_flip_p([st.fmean(v) for v in diffs.values()]):.3f} | {sum(d > 0 for d in flat)}/{len(flat)} |")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "haiku")
