"""BM25 / dense / RRF baselines scored at a budget of ENTITIES EXAMINED.

The companion to baseline_by_entity.py, which does BM25 only. RRF is the honest
baseline for this project (endterm_plan.md:131), so the headline comparison needs
RRF in the campaign's own currency: entities examined, not passages retrieved.

Fusion is on the PASSAGE ranking (standard RRF, k0=60), after which the fused list
is deduped to entities in rank order, exactly as a campaign would judge them.

  JAVA_HOME=... TRQA_DIR=... .venv/bin/python scripts/trqa/baseline_rrf_by_entity.py \
      [--queries <ids file>] [--depth 8000]
"""
import argparse
import collections
import json
import os
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

from engine import TrqaEngine                                      # noqa: E402

DEFAULT_BUDGETS = (100, 200, 400, 600, 800, 1000)
K0 = 60


def dedup(ranked):
    """Passage ranking -> entity ranking, summing each entity's evidence.

    Not first-occurrence. An entity has ~6.89 passages, and ranking it by its single
    best one discards the rest; summing RRF weight over all of its retrieved passages
    is worth +4 recall points on bm25 and is what the campaign engine now does, so the
    baseline has to be scored the same way or the comparison is unfair in our favour.
    """
    score = collections.defaultdict(float)
    for _, ent, rank in ranked:
        score[ent] += 1.0 / (K0 + rank)
    return sorted(score, key=lambda e: -score[e])


def rrf(*rankings):
    """Reciprocal rank fusion over passage rankings, returned as (id, ent, rank)."""
    score, ent_of = collections.defaultdict(float), {}
    for ranking in rankings:
        for cid, ent, rank in ranking:
            score[cid] += 1.0 / (K0 + rank)
            ent_of[cid] = ent
    fused = sorted(score, key=lambda c: -score[c])
    return [(c, ent_of[c], i) for i, c in enumerate(fused, 1)]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default=os.path.join(ROOT, "collections/trqa/config.json"))
    p.add_argument("--queries", help="File of query ids; default is all of them.")
    p.add_argument("--depth", type=int, default=8000)
    p.add_argument("--budgets", type=int, nargs="+", default=list(DEFAULT_BUDGETS),
                   help="Entity budgets to score at. Must match the campaign's.")
    p.add_argument("--out", help="Write per-query recalls here (JSON).")
    args = p.parse_args()

    budgets = tuple(args.budgets)
    cfg = json.load(open(args.config))
    if os.environ.get("TRQA_DIR"):
        cfg["trqa_dir"] = os.environ["TRQA_DIR"]

    gold = collections.defaultdict(set)
    for line in open(os.path.join(cfg["trqa_dir"], "trec_qrels_ecommerce_test.txt")):
        q, _, d, _ = line.split()
        gold[q].add(d.rsplit("-", 1)[0])
    qtext = {}
    for line in open(os.path.join(cfg["trqa_dir"], "queries_ecommerce_test.jsonl")):
        row = json.loads(line)
        qtext[row["id"]] = row["question"]

    qids = ([l.strip() for l in open(args.queries) if l.strip()] if args.queries
            else sorted(gold))
    # Baselines are built from RAW passage rankings and aggregated explicitly below,
    # so the engine's own entity aggregation is switched OFF here. Leaving it on would
    # aggregate twice and the numbers would not match the published comparison.
    cfg["entity_aggregation"] = "first"
    engine = TrqaEngine(cfg)
    print(f"{len(qids)} queries, depth {args.depth}", flush=True)

    arms = ("bm25", "dense", "rrf")
    rec = {a: {n: [] for n in budgets} for a in arms}
    per_query = {a: {} for a in arms}      # arm -> qid -> {budget: recall}
    t0 = time.time()
    for i, qid in enumerate(qids, 1):
        rel = gold[qid]
        b = engine.search("bm25", qtext[qid], k=args.depth)
        d = engine.search("embedding", qtext[qid], k=args.depth)
        for name, ranking in (("bm25", b), ("dense", d), ("rrf", rrf(b, d))):
            order = dedup(ranking)
            per_query[name][qid] = {}
            for n in budgets:
                r = len(rel & set(order[:n])) / len(rel)
                rec[name][n].append(r)
                per_query[name][qid][n] = r
        if i % 25 == 0:
            print(f"  {i}/{len(qids)}  [{time.time()-t0:.0f}s]", flush=True)

    print(f"\n{'entities':>9}" + "".join(f"{a.upper():>10}" for a in arms))
    print("-" * (9 + 10 * len(arms)))
    for n in budgets:
        print(f"{n:>9}" + "".join(
            f"{100*sum(rec[a][n])/len(rec[a][n]):>10.2f}" for a in arms))
    print(f"\n[{time.time()-t0:.0f}s]  RRF k0={K0}, fused on the passage ranking "
          f"then deduped to entities")
    if args.out:
        # Per-query, so the comparison against a campaign can be PAIRED. Contains
        # TRQA query ids: keep it off the public repo.
        json.dump(per_query, open(args.out, "w"), indent=2)
        print(f"per-query recalls -> {args.out}")


if __name__ == "__main__":
    main()
