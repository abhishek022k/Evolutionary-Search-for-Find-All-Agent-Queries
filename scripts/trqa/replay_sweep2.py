"""Two more free questions about archive fusion, on the cached rankings.

7 BUDGET SCHEDULE. `generation_allowance` [100,150,150,...] was fitted when 12
  queries voted every generation. Under archive fusion the consensus is WEAKEST at
  generation 0 (12 voters) and strongest at generation 6 (~62), which argues for
  spending less early and more late. Never tested.

8 DIVERSITY-SELECTED VOTERS. Does consensus work because of coverage or because of
  redundancy? Pick a maximally diverse subset of the archive by greedy max-min on
  query embeddings and let only those vote. Compared against a RANDOM subset of the
  same size, which is the control that separates "fewer voters" from "worse chosen
  voters", and against the full archive.

Both reuse the pickle written by replay_fusion_sweep.py, so neither re-searches.

  .venv/bin/python scripts/trqa/replay_sweep2.py --subset ... --cache <ranks.pkl>
"""
import argparse
import collections
import json
import os
import pickle
import random
import statistics
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

from engine import TrqaEngine                                     # noqa: E402
from report_campaign import campaign_curve, sign_p                # noqa: E402

BUDGETS = (100, 200, 400, 600, 800, 1000)
TOP = max(BUDGETS)
K0 = 60


def fuse(rows):
    score = collections.defaultdict(float)
    for r in rows:
        for ent, rank in r["ranks"]:
            score[ent] += 1.0 / (K0 + rank)
    return sorted(score, key=lambda e: -score[e])


def progressive(rows, allowance):
    """At generation g, fuse the archive SO FAR and spend that generation's quota."""
    gens = sorted({r["generation"] for r in rows})
    order, seen = [], set()
    for i, g in enumerate(gens):
        pool = [r for r in rows if r["generation"] <= g]
        quota = allowance[i] if i < len(allowance) else allowance[-1]
        for ent in fuse(pool):
            if len(order) >= TOP or quota <= 0:
                break
            if ent not in seen:
                seen.add(ent)
                order.append(ent)
                quota -= 1
        if len(order) >= TOP:
            break
    for ent in fuse(rows):                       # finish on the full archive
        if len(order) >= TOP:
            break
        if ent not in seen:
            seen.add(ent)
            order.append(ent)
    return order


def scale(sched, total=TOP):
    s = sum(sched)
    out = [max(1, round(x * total / s)) for x in sched]
    out[-1] += total - sum(out)
    return out


SCHEDULES = {
    "current  100/150*6": scale([100, 150, 150, 150, 150, 150, 150]),
    "flat":               scale([1] * 7),
    "back-loaded":        scale([40, 90, 140, 170, 185, 185, 190]),
    "hard back-loaded":   scale([20, 60, 110, 170, 200, 220, 220]),
    "front-loaded":       scale([200, 200, 170, 140, 110, 90, 90]),
}


def diverse_subset(V, k, seed=0):
    """Greedy max-min: repeatedly add the query furthest from everything chosen."""
    n = len(V)
    if k >= n:
        return list(range(n))
    rng = random.Random(seed)
    chosen = [rng.randrange(n)]
    sim = V @ V[chosen[0]]
    while len(chosen) < k:
        j = int(np.argmin(sim))
        chosen.append(j)
        sim = np.maximum(sim, V @ V[j])
    return chosen


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default=os.path.join(ROOT, "collections/trqa/config.json"))
    p.add_argument("--subset", required=True)
    p.add_argument("--cache", required=True)
    p.add_argument("--against", default="main_campaign")
    args = p.parse_args()

    cfg = json.load(open(args.config))
    if os.environ.get("TRQA_DIR"):
        cfg["trqa_dir"] = os.environ["TRQA_DIR"]
    cdir = cfg.get("trqa_cache") or os.path.join(cfg["trqa_dir"], "cache")
    key = {}
    for line in open(os.path.join(cdir, "labels.jsonl")):
        row = json.loads(line)
        key[row["query_id"]] = set(row["relevant"])

    qids = [l.strip() for l in open(args.subset) if l.strip()]
    data = pickle.load(open(args.cache, "rb"))
    engine = TrqaEngine(cfg)

    sched_arms = list(SCHEDULES)
    sizes = (12, 24, 36)
    div_arms = ["full archive"] + [f"diverse {k}" for k in sizes] \
                                + [f"random {k}" for k in sizes]
    sch, div = collections.defaultdict(dict), collections.defaultdict(dict)

    for qid in qids:
        rows = data.get(qid) or []
        if not rows:
            continue
        rel = key[qid]
        n = len(rel)
        for name, a in SCHEDULES.items():
            o = progressive(rows, a)
            sch[name][qid] = {b: len(rel & set(o[:b])) / n for b in BUDGETS}
        V = np.asarray(engine.embedder.encode_queries([r["text"] for r in rows]),
                       dtype="float32")
        V /= np.linalg.norm(V, axis=1, keepdims=True) + 1e-9
        orders = {"full archive": fuse(rows)}
        rng = random.Random(hash(qid) % 10000)
        for k in sizes:
            orders[f"diverse {k}"] = fuse([rows[i] for i in diverse_subset(V, k)])
            pick = rng.sample(range(len(rows)), min(k, len(rows)))
            orders[f"random {k}"] = fuse([rows[i] for i in pick])
        for name, o in orders.items():
            div[name][qid] = {b: len(rel & set(o[:b])) / n for b in BUDGETS}

    evo = campaign_curve(args.against, BUDGETS)
    qs = sorted(sch[sched_arms[0]])

    def table(title, store, arms, base):
        print(f"\n\n{title}  ({len(qs)} campaigns)\n")
        print(f"{'arm':>20}" + "".join(f"{b:>8}" for b in BUDGETS)
              + f"{'d@400':>8}{'p@400':>8}{'d@1000':>9}{'p@1000':>9}")
        for a in arms:
            row = f"{a:>20}" + "".join(
                f"{100*statistics.mean(store[a][q][b] for q in qs):>8.2f}" for b in BUDGETS)
            for b in (400, 1000):
                d = [store[a][q][b] - store[base][q][b] for q in qs]
                w = sum(v > 1e-9 for v in d)
                l = sum(v < -1e-9 for v in d)
                row += (f"{100*statistics.mean(d):>+8.2f}{sign_p(w, w+l):>8.4f}" if b == 400
                        else f"{100*statistics.mean(d):>+9.2f}{sign_p(w, w+l):>9.4f}")
            print(row)

    print(f"evolution @1000 = {100*statistics.mean(evo[q][1000] for q in qs if q in evo):.2f}")
    print(f"schedules (each sums to {TOP}): "
          + "; ".join(f"{k} -> {v}" for k, v in list(SCHEDULES.items())[:2]))
    table("7  BUDGET SCHEDULE, progressive arm", sch, sched_arms, sched_arms[0])
    table("8  DIVERSITY-SELECTED VOTERS, full-archive fusion", div, div_arms,
          "full archive")
    print("\nMULTIPLE COMPARISONS still apply: same 50 campaigns, more variants.")


if __name__ == "__main__":
    main()
