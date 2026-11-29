"""Is a k-means partition of TRQA worth drawing immigrants from?

The go/no-go for random immigrants, run offline before any campaign spends on
them. Labels are used here only to MEASURE; nothing in this file runs inside a
search loop.

The bar is not "do relevant entities cluster". It is **finds per 100 judged**,
because an immigrant competes for budget against the retrieval branches, whose
measured yields over 20 Sonnet campaigns are:

    bm25 1.96    embedding 1.61    exact 1.18    amplify 2.08   (per 100 judged)

and against uniform sampling, which is ~22 relevant among 476,790 entities, i.e.
about **0.005 per 100** -- three orders of magnitude short. An immigrant strategy
is worth having only if it lands near the branches, not merely above uniform.

Two views are reported.

**Oracle.** Rank cells by how many relevant entities they hold, using the key.
This is the best case no real sampler can achieve; it bounds what is available.

**Blind (split-half).** Hide half of each query's relevant entities. Rank cells
using only the visible half -- which is what a campaign knows, since it has
judged some entities and found some of them relevant -- then measure the yield on
the hidden half in those cells. This is the number an actual immigrant would get,
and it is the one that decides the question.

  .venv/bin/python scripts/trqa/analyse_kmeans.py [--k 40 256] [--trials 20]
"""
import argparse
import collections
import json
import os
import statistics

import numpy as np


def load_entity_cells(cache, k):
    z = np.load(os.path.join(cache, f"kmeans{k}.npz"))
    return z["entity_cell"], int(z["k"])


def cover_half(counts):
    """Cells needed, taken richest first, to hold half the relevant entities."""
    total = counts.sum()
    if total == 0:
        return 0, 0
    order = np.argsort(-counts)
    run = 0
    for i, c in enumerate(order, 1):
        run += counts[c]
        if run * 2 >= total:
            return i, order[:i]
    return len(order), order


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default=os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "collections/trqa/config.json"))
    p.add_argument("--k", type=int, nargs="+", default=[40, 256])
    p.add_argument("--trials", type=int, default=20,
                   help="Split-half repetitions per query.")
    p.add_argument("--top-cells", type=int, default=3,
                   help="How many cells a blind sampler is allowed to target.")
    p.add_argument("--seed", type=int, default=0)
    args = p.parse_args()

    cfg = json.load(open(args.config))
    if os.environ.get("TRQA_DIR"):
        cfg["trqa_dir"] = os.environ["TRQA_DIR"]
    cache = cfg.get("trqa_cache") or os.path.join(cfg["trqa_dir"], "cache")

    meta = np.load(os.path.join(cache, "meta.npz"))
    names = [n.decode() for n in meta["ent_names"]]
    row_of = {n: i for i, n in enumerate(names)}
    n_ent = len(names)

    key = {}
    for line in open(os.path.join(cache, "labels.jsonl")):
        r = json.loads(line)
        rows = [row_of[e] for e in r["relevant"] if e in row_of]
        if len(rows) >= 4:
            key[r["query_id"]] = np.array(rows)
    print(f"{len(key)} queries, {n_ent:,} entities")
    print(f"uniform yield: {100*statistics.mean(len(v) for v in key.values())/n_ent:.4f} "
          f"finds per 100 judged\n")

    rng = np.random.default_rng(args.seed)
    for k in args.k:
        ent_cell, k = load_entity_cells(cache, k)
        sizes = np.bincount(ent_cell, minlength=k).astype(float)

        # --- random null: same cell sizes, membership shuffled ---
        null_cell = ent_cell.copy()
        rng.shuffle(null_cell)

        for label, cells in (("kmeans", ent_cell), ("random null", null_cell)):
            oracle_cells, oracle_share, blind_yield, blind_lift = [], [], [], []
            blind_pool = []
            for qid, rows in key.items():
                counts = np.bincount(cells[rows], minlength=k)
                n_cells, chosen = cover_half(counts)
                oracle_cells.append(n_cells)
                oracle_share.append(sizes[chosen].sum() / n_ent)

                for _ in range(args.trials):
                    perm = rng.permutation(len(rows))
                    seen, hidden = rows[perm[:len(rows) // 2]], rows[perm[len(rows) // 2:]]
                    if len(hidden) == 0:
                        continue
                    seen_counts = np.bincount(cells[seen], minlength=k)
                    top = np.argsort(-seen_counts)[:args.top_cells]
                    pool = sizes[top].sum() - len(seen)          # entities left to draw
                    hit = np.isin(cells[hidden], top).sum()
                    if pool > 0:
                        blind_yield.append(100 * hit / pool)
                        blind_lift.append((hit / pool) / (len(hidden) / n_ent))
                        blind_pool.append(pool)

            print(f"k={k:<4} {label:<12} "
                  f"cover-half: {statistics.mean(oracle_cells):.1f} cells, "
                  f"{100*statistics.mean(oracle_share):.1f}% of collection   |   "
                  f"blind top-{args.top_cells}: "
                  f"{statistics.mean(blind_yield):.3f} finds/100, "
                  f"{statistics.mean(blind_lift):.0f}x uniform, "
                  f"pool {statistics.mean(blind_pool):,.0f}")
        print()

    print(f"Compare blind finds/100 against the branches: bm25 1.96, embedding 1.61, "
          f"exact 1.18, amplify 2.08.\nAn immigrant below ~1.0 cannot justify taking "
          f"their budget.")
    print("`pool` is how many unjudged entities the targeted cells actually hold. A "
          "campaign\nspending 25 immigrants a generation over ~7 generations needs ~175 "
          "draws, so a pool\nbelow that exhausts and the yield above it is unreachable "
          "in practice.")


if __name__ == "__main__":
    main()
