"""Archive fusion on PubMed: fuse every query a run ever wrote. Free: re-runs searches only.

    .venv/bin/python eval/replay_archive_pubmed.py          # PubMed, lb_haiku_ctl, 10 questions
    .venv/bin/python eval/replay_archive_pubmed.py sec      # SEC, lb_sec_ctl, seeds 1-10

The PubMed counterpart of scripts/trqa/replay_archive.py (eval/RESULTS_trqa_archive_fusion.md,
+2.5 to +4.3 from k=400 for the shippable arm on TRQA). For each run, every distinct gen0 and
bred query is re-searched (top search_k) and its abstracts ranked; then four judging orders,
each read against the labels at every budget:

  gen0         RRF over the gen0 queries only. Must reproduce cmp_rrf_gen0_<q>.
  archive      RRF over every query the run wrote (birth = first generation it appears).
  archive_w    same, each query weighted by realized precision (new + rediscovered) / spent,
               shrunk toward 2% over 20 judgments, as on TRQA. Uses end-of-run yields:
               optimistic.
  progressive  the shippable one: at generation g, fuse the queries born by g and judge the
               top unjudged, as many as the run itself spent on search in generation g.

All are pure search: the run spent ~17% of its judgments on amplify, which these arms
redistribute to search. Same counterfactual caveat as TRQA: a run judging in this order
would have bred different queries.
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
from paired_ci import ARMS as RUN_SETS, BUDGETS, QUESTIONS, RUNS, SEEDS, cluster_ci, sign_flip_p  # noqa: E402

PRESETS = {
    "pubmed": {"config": "collections/pubmed/config.json", "questions": QUESTIONS, "seeds": SEEDS,
               "run": "lb_haiku_ctl_{q}_s{s}", "rrf": "cmp_rrf_gen0_{q}", "budgets": BUDGETS},
    "sec": {"config": "collections/sec/config.json", "questions": ("stay_home_boom",),
            "seeds": range(1, 11), "run": "lb_sec_ctl_s{s}", "rrf": "sec_rrf_gen0",
            "budgets": (100, 200, 300, 500, 750, 1000)},
    # the 4 Sonnet evolution runs (seed 2020) paired_ci.py calls "sonnet"
    "pubmed_sonnet": {"config": "collections/pubmed/config.json", "questions": tuple(RUN_SETS["sonnet"]),
                      "seeds": (2020,), "run": RUN_SETS["sonnet"], "rrf": "cmp_rrf_gen0_{q}",
                      "budgets": BUDGETS},
}
RRF_K = 60
PRIOR_N, PRIOR_P = 20.0, 0.02
ARMS = ("gen0", "archive", "archive_w", "progressive")
TOP = max(BUDGETS)


def load_archive(run):
    """Distinct gen0/bred queries: birth generation and summed yield (rows repeat per
    generation a query was alive, so group by query_id or elites vote several times)."""
    agg = {}
    for r in map(json.loads, open(os.path.join(RUNS, run, "queries.jsonl"))):
        if r.get("origin") not in ("gen0", "bred"):
            continue
        q = agg.setdefault(r["query_id"], {"branch": r["branch"], "query": r["query"],
                                           "origin": r["origin"], "generation": r["generation"],
                                           "spent": 0, "good": 0})
        q["generation"] = min(q["generation"], r["generation"])
        q["spent"] += r["judgments_spent"]
        q["good"] += r["new_found"] + r.get("rediscovered", 0)
    for q in agg.values():
        q["w"] = (q["good"] + PRIOR_N * PRIOR_P) / (q["spent"] + PRIOR_N)
    return list(agg.values())


def fuse(ranked, weighted=False):
    score = collections.defaultdict(float)
    for q, ranks in ranked:
        w = q["w"] if weighted else 1.0
        for doc, rank in ranks.items():
            score[doc] += w / (RRF_K + rank)
    return sorted(score, key=lambda d: (-score[d], d))


def progressive(ranked, allowance):
    """allowance: [search judgments the run spent in generation g] for g = 0, 1, ..."""
    order, seen = [], set()
    for g, quota in enumerate(allowance):
        for doc in fuse([(q, r) for q, r in ranked if q["generation"] <= g]):
            if quota <= 0 or len(order) >= TOP:
                break
            if doc not in seen:
                seen.add(doc); order.append(doc); quota -= 1
    for doc in fuse(ranked):              # budget left after the last generation
        if len(order) >= TOP:
            break
        if doc not in seen:
            seen.add(doc); order.append(doc)
    return order


_q = lambda g, w=0.1: {"generation": g, "w": w}
assert fuse([(_q(0), {"a": 1, "b": 2}), (_q(0), {"b": 1})]) == ["b", "a"]
assert fuse([(_q(0, 1.0), {"a": 1}), (_q(0, 0.01), {"b": 1})], True) == ["a", "b"]
assert progressive([(_q(0), {"a": 1, "b": 2}), (_q(1), {"c": 1})], [1, 1]) == ["a", "c", "b"]


def main(preset):
    p = PRESETS[preset]
    budgets, top = p["budgets"], max(p["budgets"])
    cfg = json.load(open(p["config"]))
    engine = SearchEngine(cfg)
    labels = {q: {f for f, v in load_labels(cfg["labels_path"], q).items() if v is True or v == 1}
              for q in p["questions"]}
    cache = {}

    def ranks(branch, text):
        if (branch, text) not in cache:
            # position among filings, as baseline.py's RRF (equals chunk rank on PubMed)
            cache[(branch, text)] = {f: i for i, f in enumerate(
                first_rank_per_filing(engine.search(branch, text, cfg["search_k"])), start=1)}
        return cache[(branch, text)]

    recall = collections.defaultdict(dict)   # (arm, q) -> {seed: {budget: recall %}}
    for q in p["questions"]:
        rel = labels[q]
        rrf = [json.loads(l) for l in open(os.path.join(RUNS, p["rrf"].format(q=q), "judgments.jsonl"))]
        for s in p["seeds"]:
            run = p["run"][q] if isinstance(p["run"], dict) else p["run"].format(q=q, s=s)
            if not os.path.exists(os.path.join(RUNS, run, "judgments.jsonl")):
                continue
            judged = [json.loads(l) for l in open(os.path.join(RUNS, run, "judgments.jsonl"))]
            ranked = [(a, ranks(a["branch"], a["query"])) for a in load_archive(run)]
            spent = collections.Counter(j["generation"] for j in judged if j["via"] == "search")
            orders = {"gen0": fuse([(a, r) for a, r in ranked if a["origin"] == "gen0"]),
                      "archive": fuse(ranked), "archive_w": fuse(ranked, True),
                      "progressive": progressive(ranked, [spent[g] for g in range(max(spent) + 1)])}
            curve = lambda found: {b: 100 * sum(found[:b]) / len(rel) for b in budgets}
            recall[("evolution", q)][s] = curve([j["relevant"] for j in judged])
            for arm, order in orders.items():
                recall[(arm, q)][s] = curve([d in rel for d in order])
            if s == p["seeds"][0]:            # gen0 is the same in every seed
                want = curve([j["relevant"] for j in rrf])
                assert abs(recall[("gen0", q)][s][top] - want[top]) < 0.5, (q, recall[("gen0", q)][s], want)
            print(f"  {run}: {len(ranked)} queries archived", file=sys.stderr, flush=True)

    qs = [q for q in p["questions"] if recall[("evolution", q)]]
    # One question (SEC): the seeds are the units, for the interval and the sign test.
    unit = "q" if len(qs) > 1 else "seeds"
    print(f"| {preset}: arm minus evolution | budget | mean | 95% CI | p (sign-flip over {unit}) | pairs ahead |")
    print("|---|---:|---:|---|---:|---:|")
    for arm in ARMS:
        for b in budgets:
            diffs = {(q, s): [recall[(arm, q)][s][b] - recall[("evolution", q)][s][b]]
                     for q in qs for s in recall[("evolution", q)]}
            if len(qs) > 1:
                diffs = {q: [d for (q2, _), v in diffs.items() if q2 == q for d in v] for q in qs}
            flat = [d for v in diffs.values() for d in v]
            lo, hi = cluster_ci(diffs)
            print(f"| {arm} | {b:,} | {st.fmean(flat):+.1f} | [{lo:+.1f}, {hi:+.1f}] | "
                  f"{sign_flip_p([st.fmean(v) for v in diffs.values()]):.3f} | {sum(d > 0 for d in flat)}/{len(flat)} |")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "pubmed")
