"""Whose QUERIES are better: ours or the rewriter's? Allocation held constant.

eval/RESULTS_trqa_rewriter.md: the rewriter ties evolution at every budget on TRQA.
That can happen two ways and they mean opposite things.

  its queries are as good as ours        -> population + novelty selection buys nothing
  its queries are worse but its
  allocation happens to compensate       -> the arms differ on two axes at once

This separates them the way RESULTS_trqa_static74.md separated evolved queries from
blind ones: take each arm's full set of written queries, fuse them under the SAME
archive fusion (RRF k0=60 over entity rankings), judge top-down, and score. No loop,
no selection, no round-robin -- only the queries differ.

Free: no API calls. Both query sets are already in the logs.

CAVEAT, the same one every replay in this lane carries. The rewriter wrote its queries
while being fed round-robin feedback, and we wrote ours while being fed consensus
feedback. Fusing both afterwards holds allocation constant at SCORING time, not at
WRITING time. It bounds the query-quality question; it does not settle it.

  JAVA_HOME=... TRQA_DIR=... .venv/bin/python scripts/trqa/replay_rewriter_fusion.py \
      --subset collections/trqa/abl25_ids.txt --rewriter rewriter_n25 \
      --campaign main_campaign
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

from engine import TrqaEngine                                     # noqa: E402
from ledger import first_rank_per_filing                          # noqa: E402
from report_campaign import campaign_curve, sign_p                # noqa: E402

RRF_K = 60
BUDGETS = (100, 200, 400, 600, 800, 1000)
ORIGINS = {"campaign": ("gen0", "bred"), "rewriter": ("gen0", "rewritten", "replayed")}


def queries_of(run, qid, kinds):
    """Every DISTINCT query that run wrote for this campaign, by query_id."""
    seen, out = set(), []
    path = os.path.join(ROOT, "eval", "runs", run, qid, "queries.jsonl")
    for line in open(path):
        r = json.loads(line)
        if r.get("origin") in kinds and r["query_id"] not in seen:
            seen.add(r["query_id"])
            out.append({"branch": r["branch"], "query": r["query"]})
    return out


def fuse(engine, queries, search_k):
    score = collections.defaultdict(float)
    for q in queries:
        hits = engine.search(q["branch"], q["query"], search_k)
        if not hits:
            continue
        for ent, rank in first_rank_per_filing(hits).items():
            score[ent] += 1.0 / (RRF_K + rank)
    return sorted(score, key=lambda e: -score[e])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default=os.path.join(ROOT, "collections/trqa/config.json"))
    p.add_argument("--subset", required=True)
    p.add_argument("--rewriter", required=True)
    p.add_argument("--campaign", default="main_campaign")
    args = p.parse_args()

    cfg = json.load(open(args.config))
    if os.environ.get("TRQA_DIR"):
        cfg["trqa_dir"] = os.environ["TRQA_DIR"]
    cache = cfg.get("trqa_cache") or os.path.join(cfg["trqa_dir"], "cache")
    key = {}
    for line in open(os.path.join(cache, "labels.jsonl")):
        row = json.loads(line)
        key[row["query_id"]] = set(row["relevant"])

    qids = [l.strip() for l in open(args.subset) if l.strip()]
    engine = TrqaEngine(cfg)
    arms = {"rewriter": (args.rewriter, ORIGINS["rewriter"]),
            "campaign": (args.campaign, ORIGINS["campaign"])}
    rec = {a: {} for a in arms}
    counts = {a: [] for a in arms}
    t0 = time.time()
    for i, qid in enumerate(qids, 1):
        rel = key[qid]
        for arm, (run, kinds) in arms.items():
            qs = queries_of(run, qid, kinds)
            counts[arm].append(len(qs))
            order = fuse(engine, qs, cfg["search_k"])
            rec[arm][qid] = {b: len(rel & set(order[:b])) / len(rel) for b in BUDGETS}
        print(f"  {i}/{len(qids)}  rewriter {counts['rewriter'][-1]} q, "
              f"campaign {counts['campaign'][-1]} q  [{time.time()-t0:.0f}s]", flush=True)

    evo = campaign_curve(args.campaign, BUDGETS)
    qs = sorted(rec["rewriter"])
    print(f"\nFUSED, allocation held constant -- {len(qs)} campaigns")
    print(f"queries fused: rewriter mean {statistics.mean(counts['rewriter']):.1f}, "
          f"campaign mean {statistics.mean(counts['campaign']):.1f}\n")
    print(f"{'budget':>7}{'rewriter_f':>12}{'campaign_f':>12}{'evolution':>11}"
          f"{'diff':>9}{'wins':>6}{'loss':>6}{'ties':>6}{'sign p':>9}")
    for b in BUDGETS:
        r = [rec["rewriter"][q][b] for q in qs]
        c = [rec["campaign"][q][b] for q in qs]
        d = [x - y for x, y in zip(c, r)]
        w = sum(v > 1e-9 for v in d)
        l = sum(v < -1e-9 for v in d)
        print(f"{b:>7}{100*statistics.mean(r):>12.2f}{100*statistics.mean(c):>12.2f}"
              f"{100*statistics.mean(evo[q][b] for q in qs):>11.2f}"
              f"{100*statistics.mean(d):>+9.2f}{w:>6}{l:>6}{len(qs)-w-l:>6}"
              f"{sign_p(w, w+l):>9.4f}")
    print("\ndiff = OUR queries minus THE REWRITER'S, both fused identically.")
    print("Positive means the evolutionary loop writes better queries.")


if __name__ == "__main__":
    main()
