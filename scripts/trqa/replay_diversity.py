"""Does random sampling hand the BREEDER more diverse positives than consensus?

The sampling sweep (RESULTS_trqa_random_sampling.md) is a reordering experiment
with the archive frozen, so it is blind to any effect on breeding. Amplify's
findings already feed the breeder's context, so the proposed mechanism -- sampled
positives shape later queries, which pay back indirectly -- has precedent and is
untested.

The straightforward form of it is already contradicted: the mix is BEHIND at every
budget, so at the moment generation 1 or 2 breeds it has handed the breeder fewer
confirmed positives, not more. What survives is diversity: the same or fewer
positives, but spread over more of the space, giving better raw material per
example. That is what this measures, before anyone spends money on a live run.

Diversity of the positives found by judgment k, in embedding space:

  spread    mean pairwise cosine DISTANCE among the found positives
  radius    mean distance from the found positives to their own centroid

Both rise with the number of positives, and the mix finds fewer, so a matched-n
control is reported alongside: consensus's positives randomly subsampled down to
the mix's count. The honest comparison is `mix` against `cons@n`, not `cons`.

  JAVA_HOME=... TRQA_DIR=... .venv/bin/python scripts/trqa/replay_diversity.py \
      --subset collections/trqa/main50_ids.txt --run main_campaign [--limit N]
"""
import argparse
import collections
import json
import os
import random
import statistics
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

from engine import TrqaEngine                                     # noqa: E402
from feature_ceiling import entity_rows                           # noqa: E402
from ledger import first_rank_per_filing                          # noqa: E402
from replay_archive import load_archive                           # noqa: E402
from replay_sampling import MIXES, fuse, mixed_order, pool_at     # noqa: E402

KS = (200, 400)


def vectors(engine, ents):
    """Unit-norm centroid vector per entity."""
    if not ents:
        return np.zeros((0, 1), dtype="float32")
    out = []
    for s, t in entity_rows(engine, ents):
        V = np.asarray(engine._vectors[s:t], dtype="float32")
        V /= np.linalg.norm(V, axis=1, keepdims=True) + 1e-9
        c = V.mean(axis=0)
        out.append(c / (np.linalg.norm(c) + 1e-9))
    return np.vstack(out)


def diversity(E):
    """(spread, radius). Needs at least two points."""
    if len(E) < 2:
        return None, None
    S = E @ E.T
    iu = np.triu_indices(len(E), k=1)
    spread = float(1.0 - S[iu].mean())
    c = E.mean(axis=0)
    c /= np.linalg.norm(c) + 1e-9
    radius = float(1.0 - (E @ c).mean())
    return spread, radius


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default=os.path.join(ROOT, "collections/trqa/config.json"))
    p.add_argument("--subset", required=True)
    p.add_argument("--run", default="main_campaign")
    p.add_argument("--limit", type=int)
    p.add_argument("--seed", type=int, default=0)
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
    names = ["cons"] + [f"mix D{d} {int(100*f)}%" for d, f in MIXES]
    acc = {k: {n: collections.defaultdict(list) for n in names + ["cons@n"]} for k in KS}
    unique = {k: collections.defaultdict(list) for k in KS}

    t0 = time.time()
    for i, qid in enumerate(qids, 1):
        ranked = []
        for q in load_archive(args.run, qid):
            if q["origin"] != "gen0":
                continue                       # the case the question was about
            hits = engine.search(q["branch"], q["query"], cfg["search_k"])
            if hits:
                ranked.append((q, first_rank_per_filing(hits)))
        if not ranked:
            continue
        rel = key[qid]
        cons = fuse(ranked)
        orders = {"cons": cons}
        for d, f in MIXES:
            rng = random.Random(args.seed * 1000003 + hash(qid) % 1000 + d)
            orders[f"mix D{d} {int(100*f)}%"] = mixed_order(cons, pool_at(ranked, d), f, rng)

        for k in KS:
            pos = {n: [e for e in o[:k] if e in rel] for n, o in orders.items()}
            allpos = sorted({e for v in pos.values() for e in v})
            E = vectors(engine, allpos)
            idx = {e: j for j, e in enumerate(allpos)}
            for n in names:
                s, r = diversity(E[[idx[e] for e in pos[n]]]) if len(pos[n]) >= 2 else (None, None)
                acc[k][n]["n"].append(len(pos[n]))
                if s is not None:
                    acc[k][n]["spread"].append(s)
                    acc[k][n]["radius"].append(r)
            # matched-n control: consensus subsampled to the best mix's count
            m = max(len(pos[n]) for n in names[1:]) if len(names) > 1 else 0
            cp = pos["cons"]
            if 2 <= m <= len(cp):
                rng = random.Random(args.seed + 7)
                sub = rng.sample(cp, m)
                s, r = diversity(E[[idx[e] for e in sub]])
                acc[k]["cons@n"]["n"].append(m)
                acc[k]["cons@n"]["spread"].append(s)
                acc[k]["cons@n"]["radius"].append(r)
            for n in names[1:]:
                unique[k][n].append(len(set(pos[n]) - set(pos["cons"])))
        if i % 10 == 0:
            print(f"  {i}/{len(qids)}  [{time.time()-t0:.0f}s]", flush=True)

    for k in KS:
        print(f"\n\npositives found by judgment {k}  ({len(qids)} campaigns, gen0 voters)\n")
        print(f"{'arm':>15}{'n pos':>8}{'spread':>10}{'radius':>9}"
              f"{'uniq vs cons':>14}")
        for n in names + ["cons@n"]:
            a = acc[k][n]
            if not a["spread"]:
                continue
            u = (f"{statistics.mean(unique[k][n]):>13.2f}" if n in unique[k] else f"{'-':>13}")
            print(f"{n:>15}{statistics.mean(a['n']):>8.2f}"
                  f"{statistics.mean(a['spread']):>10.4f}{statistics.mean(a['radius']):>9.4f}{u}")
    print("\nCompare each mix to cons@n (matched count), not to cons.")
    print("uniq vs cons = relevant entities the mix found by this k that consensus did not.")


if __name__ == "__main__":
    main()
