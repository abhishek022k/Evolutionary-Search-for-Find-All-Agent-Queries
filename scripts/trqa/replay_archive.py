"""Fuse every query the loop ever wrote, not just the twelve still alive.

A campaign writes a median of 74 search queries and fuses 12. The other 62 are
dropped by `select_elites` and their votes vanish from the consensus. The loop
drops them because `novelty` fitness scores a query by how many NEW entities it
found, and by generation 5 that rate has collapsed to 0.59% -- but the same
queries' TRUE precision (relevant entities ranked highly, found or not) is flat at
12-17% and generation 1+ beats generation 0. So the archive is not dead weight;
it is misvalued by a fitness that confounds query quality with judgment order.

Four arms, all free (no API calls), all judged to the full budget:

  gen0        fuse the generation-0 queries only. Must reproduce the 82.35 that
              replay_gen0_static.py reports, or the reconstruction is wrong.
  archive     fuse every query ever written, unweighted.
  archive_w   same, each query weighted by its realized precision,
              (new_found + rediscovered) / judgments_spent. Uses only judgments
              the run already paid for -- no model, no training, no extra labels.
  progressive the shippable version: at generation g, fuse the archive SO FAR and
              spend that generation's allowance on the top unjudged entities.
  specialist  consensus, but every tenth judgment goes to the top unjudged entity
              of ONE individual query, round-robin over the archive. Consensus
              concentrates on entities many queries agree on, so an entity that
              exactly one strong query ranks #3 holds a single vote and may never
              be judged at all. This reserves budget for that region. No labels,
              no model -- only a different order over the same candidates.

What this does NOT include is the amplify step, which spends 150 of the 1,000
judgments in a real run; like the gen0 replay, these arms are pure fused search.

Caveat, same class as replay_gen0_static.py: the archive is the one the real run
produced. A counterfactual run that judged in this order would breed different
queries. This measures the value of the votes we threw away, given the queries we
actually wrote.

  JAVA_HOME=... TRQA_DIR=... .venv/bin/python scripts/trqa/replay_archive.py \
      --subset collections/trqa/main50_ids.txt --run main_campaign \
      [--against main_campaign] [--out ...]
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
TOP = max(BUDGETS)
ARMS = ("gen0", "archive", "archive_w", "progressive", "specialist")
PRIOR_N, PRIOR_P = 20.0, 0.02      # smoothing for the realized-precision weight


def load_archive(run, qid):
    """Every DISTINCT search query this campaign wrote, with its realized precision.

    queries.jsonl writes one row per generation a query was ALIVE, so a long-lived
    elite appears up to six times. Fusing the rows directly lets it vote once per
    generation survived, which silently reweights the consensus toward whatever
    `novelty` fitness happened to keep -- the gen0 arm scored 53.52 instead of the
    46.44 the static replay reports. Group by query_id: birth generation, and the
    yield counters summed over every generation it was credited in.
    """
    agg = {}
    for line in open(os.path.join(ROOT, "eval", "runs", run, qid, "queries.jsonl")):
        r = json.loads(line)
        if r.get("origin") not in ("gen0", "bred"):
            continue                      # amplify word-queries are a different step
        q = agg.get(r["query_id"])
        if q is None:
            q = agg[r["query_id"]] = {
                "branch": r["branch"], "query": r["query"], "origin": r["origin"],
                "generation": r.get("generation", 0), "spent": 0, "good": 0,
            }
        q["generation"] = min(q["generation"], r.get("generation", 0))
        q["spent"] += r.get("judgments_spent") or 0
        q["good"] += (r.get("new_found") or 0) + (r.get("rediscovered") or 0)
    for q in agg.values():
        # Laplace-style shrink toward the corpus-wide rate, so a query credited
        # with 5 judgments cannot outweigh one credited with 300.
        q["w"] = (q["good"] + PRIOR_N * PRIOR_P) / (q["spent"] + PRIOR_N)
    return list(agg.values())


def fuse(ranked, weighted):
    """RRF over per-query entity rankings -> an entity order."""
    score = collections.defaultdict(float)
    for q, ranks in ranked:
        w = q["w"] if weighted else 1.0
        for ent, rank in ranks.items():
            score[ent] += w / (RRF_K + rank)
    return sorted(score, key=lambda e: -score[e])


def specialist_order(ranked, every=10):
    """Consensus order, with every `every`-th slot given to a single query's own
    best unjudged entity, round-robin. Covers what the pooled vote structurally
    misses without spending a judgment on anything the pool cannot reach."""
    cons = fuse(ranked, False)
    own = [[e for e in sorted(r, key=r.get)] for _q, r in ranked]
    cursor = [0] * len(own)
    order, seen = [], set()
    ci, turn = 0, 0
    while len(order) < TOP:
        pick = None
        if own and (len(order) + 1) % every == 0:
            for _ in range(len(own)):                 # next query with anything left
                j = turn % len(own)
                turn += 1
                while cursor[j] < len(own[j]) and own[j][cursor[j]] in seen:
                    cursor[j] += 1
                if cursor[j] < len(own[j]):
                    pick = own[j][cursor[j]]
                    cursor[j] += 1
                    break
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


def progressive_order(ranked, allowance):
    """At each generation, re-fuse the archive so far and judge the top unjudged."""
    gens = sorted({q["generation"] for q, _ in ranked})
    order, seen = [], set()
    for i, g in enumerate(gens):
        pool = [(q, r) for q, r in ranked if q["generation"] <= g]
        quota = allowance[i] if i < len(allowance) else allowance[-1]
        for ent in fuse(pool, False):
            if len(order) >= TOP or quota <= 0:
                break
            if ent not in seen:
                seen.add(ent)
                order.append(ent)
                quota -= 1
        if len(order) >= TOP:
            break
    if len(order) < TOP:                  # ran out of generations; finish on the full archive
        for ent in fuse(ranked, False):
            if len(order) >= TOP:
                break
            if ent not in seen:
                seen.add(ent)
                order.append(ent)
    return order


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default=os.path.join(ROOT, "collections/trqa/config.json"))
    p.add_argument("--subset", required=True)
    p.add_argument("--run", default="main_campaign", help="campaign whose archive to replay")
    p.add_argument("--against", help="campaign run id to pair against")
    p.add_argument("--limit", type=int)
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
    allowance = cfg["generation_allowance"]

    qids = [l.strip() for l in open(args.subset) if l.strip()][: args.limit]
    engine = TrqaEngine(cfg)
    print(f"{len(qids)} campaigns, replaying the archive of {args.run}", flush=True)

    per_query = {a: {} for a in ARMS}
    sizes, g0sizes = [], []
    t0 = time.time()
    for i, qid in enumerate(qids, 1):
        arch = load_archive(args.run, qid)
        ranked = []
        for q in arch:
            hits = engine.search(q["branch"], q["query"], cfg["search_k"])
            if hits:
                ranked.append((q, first_rank_per_filing(hits)))
        rel = key[qid]
        n = len(rel)
        g0 = [(q, r) for q, r in ranked if q["origin"] == "gen0"]
        orders = {
            "gen0": fuse(g0, False),
            "archive": fuse(ranked, False),
            "archive_w": fuse(ranked, True),
            "progressive": progressive_order(ranked, allowance),
            "specialist": specialist_order(ranked),
        }
        for a in ARMS:
            per_query[a][qid] = {b: len(rel & set(orders[a][:b])) / n for b in BUDGETS}
        sizes.append(len(ranked))
        g0sizes.append(len(g0))
        if i % 5 == 0:
            print(f"  {i}/{len(qids)}  [{time.time()-t0:.0f}s]", flush=True)

    print(f"\narchive: median {statistics.median(sizes):.0f} queries fused "
          f"(gen0 alone: median {statistics.median(g0sizes):.0f})")

    qs = sorted(qids)
    evo = None
    if args.against:
        evo = campaign_curve(args.against, BUDGETS)
        qs = sorted(set(qs) & set(evo))
    print(f"\nrecall @ entities examined  ({len(qs)} campaigns)\n")
    head = f"{'budget':>7}" + "".join(f"{a:>12}" for a in ARMS)
    if evo:
        head += f"{'evolution':>11}{'best-evo':>10}{'wins':>6}{'loss':>6}{'sign p':>9}"
    print(head)
    for b in BUDGETS:
        row = f"{b:>7}" + "".join(
            f"{100*statistics.mean(per_query[a][q][b] for q in qs):>12.2f}" for a in ARMS)
        if evo:
            best = max(ARMS[1:], key=lambda a: statistics.mean(per_query[a][q][b] for q in qs))
            d = [per_query[best][q][b] - evo[q][b] for q in qs]
            w = sum(v > 1e-9 for v in d)
            l = sum(v < -1e-9 for v in d)
            row += (f"{100*statistics.mean(evo[q][b] for q in qs):>11.2f}"
                    f"{100*statistics.mean(d):>+10.2f}{w:>6}{l:>6}"
                    f"{sign_p(w, w + l):>9.4f}")
        print(row)
    print("\ngen0 must reproduce replay_gen0_static.py (82.35 at k=1000).")
    print("best-evo compares the strongest archive arm at that budget to evolution.")

    if args.out:
        json.dump(per_query, open(args.out, "w"), indent=2)
        print(f"per-query -> {args.out}")


if __name__ == "__main__":
    main()
