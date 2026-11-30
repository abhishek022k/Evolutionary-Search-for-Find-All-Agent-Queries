"""How should ~59 query rankings be combined? Nobody ever tuned this.

Archive fusion (eval/RESULTS_trqa_archive_fusion.md) made the consensus step fuse
a median of 59 rankings instead of 12. Every constant in that step was chosen when
it fused far fewer, and none has been revisited:

  1 RRF k0        60 is Cormack et al.'s default for fusing two or three TREC runs.
                  It sets the breadth/depth tradeoff: small k0 sharpens toward each
                  query's very top hits, large k0 flattens toward vote counting.
  2 vote weight   votes predict relevance enormously (1 vote 0.05% relevant, 7 votes
                  17.00%) but RRF score is not vote count -- a 2-vote entity at
                  ranks 1,2 scores 0.033 and beats a 5-vote entity near rank 100 at
                  0.031. min_votes=3 as a HARD threshold was a null, but at 12
                  voters where counts are coarse; at 59 they are well resolved.
  3 ballot depth  every query votes on all ~2,000 entities it retrieved. With 59
                  voters the tails are mostly noise voting on everything.
  4 branch mix    the archive drifts exact-heavy with generation (35.1% -> 39.6%)
                  while embedding shrinks (32.5% -> 27.1%), so flat fusion silently
                  reweights the branches over time. Nobody chose that.
  5 duplicates    6.5% of archive queries are EXACT-text duplicates within a
                  campaign and currently vote twice -- the same failure mode as the
                  queries.jsonl elite-row double counting, one level up.

All five are scoring functions over the SAME cached rankings, so after the searches
each costs seconds. Free: no API calls.

MULTIPLE COMPARISONS. This sweeps many variants over the same 50 campaigns that
have been mined repeatedly. Something will clear p=0.05 by chance. Treat any winner
as a hypothesis; the honest confirmation is a live run on the held-out 40 ids.

  JAVA_HOME=... TRQA_DIR=... .venv/bin/python scripts/trqa/replay_fusion_sweep.py \
      --subset collections/trqa/main50_ids.txt --run main_campaign \
      --cache <scratch>/ranks.pkl [--limit N]
"""
import argparse
import collections
import json
import math
import os
import pickle
import statistics
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

from engine import TrqaEngine                                     # noqa: E402
from ledger import first_rank_per_filing                          # noqa: E402
from replay_archive import load_archive                           # noqa: E402
from report_campaign import campaign_curve, sign_p                # noqa: E402

BUDGETS = (100, 200, 400, 600, 800, 1000)
TOP = max(BUDGETS)
BASE = "archive k0=60"
NEAR_DUP = 0.95


# -- the cache --------------------------------------------------------------

def build_cache(engine, run, qids, path):
    """Search every archived query once. Rankings never change, so this is reusable."""
    data = {}
    t0 = time.time()
    for i, qid in enumerate(qids, 1):
        rows = []
        for q in load_archive(run, qid):
            hits = engine.search(q["branch"], q["query"], engine.cfg["search_k"])
            if not hits:
                continue
            rows.append({"branch": q["branch"], "text": q["query"],
                         "origin": q["origin"], "generation": q["generation"],
                         "ranks": list(first_rank_per_filing(hits).items())})
        data[qid] = rows
        if i % 5 == 0:
            print(f"  cached {i}/{len(qids)}  [{time.time()-t0:.0f}s]", flush=True)
    with open(path, "wb") as fh:
        pickle.dump(data, fh, protocol=5)
    print(f"  ranks cached -> {path}", flush=True)
    return data


def embed_queries(engine, rows):
    """Unit vectors for query TEXT, for near-duplicate clustering."""
    vecs = engine.embedder.encode_queries([r["text"] for r in rows])
    V = np.asarray(vecs, dtype="float32")
    return V / (np.linalg.norm(V, axis=1, keepdims=True) + 1e-9)


# -- scoring variants -------------------------------------------------------

def order(rows, weights, k0=60, depth=None, alpha=0.0):
    score = collections.defaultdict(float)
    votes = collections.Counter()
    for w, r in zip(weights, rows):
        if w <= 0:
            continue
        for ent, rank in r["ranks"]:
            if depth and rank > depth:
                continue
            score[ent] += w / (k0 + rank)
            votes[ent] += 1
    if alpha:
        for e in score:
            score[e] *= votes[e] ** alpha
    return sorted(score, key=lambda e: -score[e])


def branch_balanced(rows, k0=60):
    """Fuse WITHIN each branch first, then fuse the branch rankings equally, so a
    branch that happens to hold more queries cannot dominate by count alone."""
    per = collections.defaultdict(list)
    for r in rows:
        per[r["branch"]].append(r)
    score = collections.defaultdict(float)
    for brows in per.values():
        inner = order(brows, [1.0] * len(brows), k0=k0)
        for pos, ent in enumerate(inner, start=1):
            score[ent] += 1.0 / (k0 + pos)
    return sorted(score, key=lambda e: -score[e])


def dup_weights(rows, V, exact_only):
    """1.0 each, except duplicates share one vote between them."""
    w = [1.0] * len(rows)
    if exact_only:
        seen = {}
        for i, r in enumerate(rows):
            key = (r["branch"], r["text"].lower().strip())
            if key in seen:
                w[i] = 0.0
            else:
                seen[key] = i
        return w
    # near-duplicate clusters, within a branch only: the same text on bm25 and on
    # exact are genuinely different voters and must not be merged.
    cluster = list(range(len(rows)))
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            if rows[i]["branch"] == rows[j]["branch"] and float(V[i] @ V[j]) >= NEAR_DUP:
                cluster[j] = cluster[i]
    size = collections.Counter(cluster)
    return [1.0 / size[c] for c in cluster]


def variants(rows, V):
    n = len(rows)
    flat = [1.0] * n
    out = {BASE: order(rows, flat)}
    for k0 in (5, 10, 20, 120, 300, 1000, 3000, 10000):
        out[f"archive k0={k0}"] = order(rows, flat, k0=k0)
    for a in (0.25, 0.5, 1.0):
        out[f"votes^{a}"] = order(rows, flat, alpha=a)
    for d in (50, 100, 200, 500):
        out[f"ballot top-{d}"] = order(rows, flat, depth=d)
    # The k0 -> infinity limit: pure vote counting, RRF score only as tie-break.
    sc = collections.defaultdict(float)
    vt = collections.Counter()
    for r in rows:
        for ent, rank in r["ranks"]:
            sc[ent] += 1.0 / (60 + rank)
            vt[ent] += 1
    out["pure votes"] = sorted(sc, key=lambda e: (-vt[e], -sc[e]))
    out["branch-balanced"] = branch_balanced(rows)
    out["dedup exact"] = order(rows, dup_weights(rows, V, True))
    out["dedup near"] = order(rows, dup_weights(rows, V, False))
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default=os.path.join(ROOT, "collections/trqa/config.json"))
    p.add_argument("--subset", required=True)
    p.add_argument("--run", default="main_campaign")
    p.add_argument("--against", default="main_campaign")
    p.add_argument("--cache", required=True)
    p.add_argument("--limit", type=int)
    args = p.parse_args()

    cfg = json.load(open(args.config))
    if os.environ.get("TRQA_DIR"):
        cfg["trqa_dir"] = os.environ["TRQA_DIR"]
    cache_dir = cfg.get("trqa_cache") or os.path.join(cfg["trqa_dir"], "cache")
    key = {}
    for line in open(os.path.join(cache_dir, "labels.jsonl")):
        row = json.loads(line)
        key[row["query_id"]] = set(row["relevant"])

    qids = [l.strip() for l in open(args.subset) if l.strip()][: args.limit]
    engine = TrqaEngine(cfg)
    engine.cfg = cfg
    if os.path.exists(args.cache):
        print(f"reusing cached rankings from {args.cache}", flush=True)
        data = pickle.load(open(args.cache, "rb"))
    else:
        print(f"{len(qids)} campaigns, searching the archive once", flush=True)
        data = build_cache(engine, args.run, qids, args.cache)

    per, names = collections.defaultdict(dict), None
    sizes = []
    for qid in qids:
        rows = data.get(qid) or []
        if not rows:
            continue
        V = embed_queries(engine, rows)
        rel = key[qid]
        orders = variants(rows, V)
        names = list(orders)
        sizes.append(len(rows))
        for name, o in orders.items():
            per[name][qid] = {b: len(rel & set(o[:b])) / len(rel) for b in BUDGETS}

    qs = sorted(per[BASE])
    evo = campaign_curve(args.against, BUDGETS)
    print(f"\n{len(qs)} campaigns, median {statistics.median(sizes):.0f} queries fused")
    print(f"baseline = {BASE}; evolution @1000 = "
          f"{100*statistics.mean(evo[q][1000] for q in qs if q in evo):.2f}\n")
    print(f"{'variant':>18}" + "".join(f"{b:>8}" for b in BUDGETS)
          + f"{'d@400':>8}{'p@400':>8}{'d@1000':>9}{'p@1000':>9}")
    for name in names:
        row = f"{name:>18}" + "".join(
            f"{100*statistics.mean(per[name][q][b] for q in qs):>8.2f}" for b in BUDGETS)
        for b in (400, 1000):
            d = [per[name][q][b] - per[BASE][q][b] for q in qs]
            w = sum(v > 1e-9 for v in d)
            l = sum(v < -1e-9 for v in d)
            row += f"{100*statistics.mean(d):>+8.2f}{sign_p(w, w+l):>8.4f}" if b == 400 \
                else f"{100*statistics.mean(d):>+9.2f}{sign_p(w, w+l):>9.4f}"
        print(row)
    print("\nd/p are against the baseline row. MULTIPLE COMPARISONS: 20 variants on "
          "campaigns\nalready mined repeatedly -- treat any winner as a hypothesis, "
          "not a result.")


if __name__ == "__main__":
    main()
