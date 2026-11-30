"""Does reserving budget for RANDOM draws from the retrieved pool ever pay?

Consensus allocation judges strictly top-down a fused ranking. Two objections to
that, which this measures rather than argues:

  * an entity ranked #3 by exactly one query holds one vote and loses to an entity
    ranked #200 by seven, so consensus structurally buries lone-expert picks;
  * the pool each query retrieves is deduplicated into one array, and spending a
    slice of the budget sampling it uniformly covers regions the head never reaches.

The second depends entirely on POOL DEPTH, which an earlier note got wrong by
quoting one number. Prevalence over the full reachable pool (search_k=2000 per
query, deduped) is 0.53%, but the union of each query's top-100 is a far smaller
and denser pool. So the depth is swept, and the prevalence table is reported
alongside the recall, because it is the thing that decides the question.

Allocation: every (1/frac)-th judgment goes to an unjudged entity drawn uniformly
from the depth-D pool; the rest follow consensus order. frac=0 is pure consensus,
the arm to beat. Deterministic given the seed, and nothing is drawn that consensus
could not also reach -- only the ORDER changes.

Both voter sets are reported: the generation-0 population (12 queries, which is
what the question was asked about) and the full archive (~59, the current best).

  JAVA_HOME=... TRQA_DIR=... .venv/bin/python scripts/trqa/replay_sampling.py \
      --subset collections/trqa/main50_ids.txt --run main_campaign \
      [--against main_campaign] [--limit N] [--out ...]
"""
import argparse
import collections
import json
import os
import random
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

from engine import TrqaEngine                                     # noqa: E402
from ledger import first_rank_per_filing                          # noqa: E402
from replay_archive import load_archive                           # noqa: E402
from report_campaign import campaign_curve, sign_p                # noqa: E402

RRF_K = 60
BUDGETS = (100, 200, 400, 600, 800, 1000)
TOP = max(BUDGETS)
DEPTHS = (100, 200, 1000, 2000)          # "top-D entities per query", deduped
MIXES = ((200, 0.10), (200, 0.25), (2000, 0.10), (2000, 0.25))
VOTERS = ("gen0", "archive")


def fuse(ranked):
    score = collections.defaultdict(float)
    for _q, ranks in ranked:
        for ent, rank in ranks.items():
            score[ent] += 1.0 / (RRF_K + rank)
    return sorted(score, key=lambda e: -score[e])


def pool_at(ranked, depth):
    """Union of each query's top-`depth` entities, deduplicated. The user's array."""
    out = set()
    for _q, ranks in ranked:
        out.update(e for e, r in ranks.items() if r <= depth)
    return out


def mixed_order(cons, pool, frac, rng):
    """Consensus order with every (1/frac)-th slot given to a uniform draw."""
    step = max(2, round(1.0 / frac))
    bag = sorted(pool)
    rng.shuffle(bag)
    order, seen = [], set()
    ci = pi = 0
    while len(order) < TOP:
        pick = None
        if (len(order) + 1) % step == 0:
            while pi < len(bag) and bag[pi] in seen:
                pi += 1
            if pi < len(bag):
                pick = bag[pi]
                pi += 1
        if pick is None:
            while ci < len(cons) and cons[ci] in seen:
                ci += 1
            if ci >= len(cons):
                break
            pick = cons[ci]
            ci += 1
        seen.add(pick)
        order.append(pick)
    return order


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default=os.path.join(ROOT, "collections/trqa/config.json"))
    p.add_argument("--subset", required=True)
    p.add_argument("--run", default="main_campaign")
    p.add_argument("--against")
    p.add_argument("--limit", type=int)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--out")
    args = p.parse_args()

    cfg = json.load(open(args.config))
    if os.environ.get("TRQA_DIR"):
        cfg["trqa_dir"] = os.environ["TRQA_DIR"]
    cache = cfg.get("trqa_cache") or os.path.join(cfg["trqa_dir"], "cache")
    key = {}
    for line in open(os.path.join(cache, "labels.jsonl")):
        row = json.loads(line)
        key[row["query_id"]] = set(row["relevant"])

    qids = [l.strip() for l in open(args.subset) if l.strip()][: args.limit]
    engine = TrqaEngine(cfg)
    print(f"{len(qids)} campaigns, sampling sweep, seed {args.seed}", flush=True)

    arms = ["consensus"] + [f"mix D{d} {int(100*f)}%" for d, f in MIXES]
    per = {v: {a: {} for a in arms} for v in VOTERS}
    prev = {v: {d: [] for d in DEPTHS} for v in VOTERS}
    size = {v: {d: [] for d in DEPTHS} for v in VOTERS}

    t0 = time.time()
    for i, qid in enumerate(qids, 1):
        ranked = []
        for q in load_archive(args.run, qid):
            hits = engine.search(q["branch"], q["query"], cfg["search_k"])
            if hits:
                ranked.append((q, first_rank_per_filing(hits)))
        rel = key[qid]
        n = len(rel)
        sets = {"gen0": [(q, r) for q, r in ranked if q["origin"] == "gen0"],
                "archive": ranked}
        for v, R in sets.items():
            if not R:
                continue
            cons = fuse(R)
            for d in DEPTHS:
                pl = pool_at(R, d)
                size[v][d].append(len(pl))
                prev[v][d].append(len(rel & pl) / len(pl) if pl else 0.0)
            orders = {"consensus": cons}
            for d, f in MIXES:
                rng = random.Random(args.seed * 1000003 + hash(qid) % 1000 + d)
                orders[f"mix D{d} {int(100*f)}%"] = mixed_order(cons, pool_at(R, d), f, rng)
            for a in arms:
                per[v][a][qid] = {b: len(rel & set(orders[a][:b])) / n for b in BUDGETS}
        if i % 5 == 0:
            print(f"  {i}/{len(qids)}  [{time.time()-t0:.0f}s]", flush=True)

    print("\npool depth -> size and prevalence (the number that decides this)\n")
    print(f"{'voters':>9}{'depth':>8}{'pool size':>12}{'prevalence':>13}"
          f"{'vs head 7%':>12}")
    for v in VOTERS:
        for d in DEPTHS:
            if not size[v][d]:
                continue
            pv = 100 * statistics.mean(prev[v][d])
            print(f"{v:>9}{d:>8}{statistics.median(size[v][d]):>12.0f}{pv:>12.2f}%"
                  f"{7.0/pv if pv else float('nan'):>11.1f}x")

    qs = sorted(qids)
    evo = None
    if args.against:
        evo = campaign_curve(args.against, BUDGETS)
        qs = sorted(set(qs) & set(evo))
    for v in VOTERS:
        qq = [q for q in qs if q in per[v]["consensus"]]
        print(f"\n\nvoters = {v}  ({len(qq)} campaigns)\n")
        print(f"{'budget':>7}" + "".join(f"{a:>15}" for a in arms)
              + ("" if not evo else f"{'evolution':>11}"))
        for b in BUDGETS:
            row = f"{b:>7}" + "".join(
                f"{100*statistics.mean(per[v][a][q][b] for q in qq):>15.2f}" for a in arms)
            if evo:
                row += f"{100*statistics.mean(evo[q][b] for q in qq):>11.2f}"
            print(row)
        print(f"\n{'arm':>15}{'vs consensus @1000':>21}{'wins':>7}{'loss':>6}{'sign p':>9}")
        for a in arms[1:]:
            for b in (400, 1000):
                d = [per[v][a][q][b] - per[v]["consensus"][q][b] for q in qq]
                w = sum(x > 1e-9 for x in d)
                l = sum(x < -1e-9 for x in d)
                print(f"{a:>15}{'@'+str(b):>8}{100*statistics.mean(d):>+13.2f}"
                      f"{w:>7}{l:>6}{sign_p(w, w + l):>9.4f}")

    if args.out:
        json.dump(per, open(args.out, "w"), indent=2)
        print(f"\nper-query -> {args.out}")


if __name__ == "__main__":
    main()
