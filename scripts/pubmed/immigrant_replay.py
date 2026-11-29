"""Would stratified immigrants pay on PubMed? Replay finished campaigns, free.

The honest version of the question (after scripts/trqa/immigrant_replay.py): rank
cells using only what a campaign had found by judgment CUT, then measure what an
immigrant drawn there would earn -- relevant abstracts the campaign NEVER found,
over abstracts it never judged. The key is used only to score, never to choose,
except in the `oracle` rows, which bound what any cell chooser could reach.

The bar: what the campaign's own branches delivered after CUT (finds per 100).

Run from the project root:
  .venv/bin/python scripts/pubmed/immigrant_replay.py
"""
import collections
import hashlib
import json
import os
import sys

import faiss
import numpy as np

ROOT = "collections/pubmed"
CUT = 2000                  # immigrants would start here: half the budget, branches slowing
TOPS = (1, 3, 10)
KS = (40, 256, 1024)
RUNS = {"water_pollutants": "paid_sonnet_old_water_pollutants",
        "susceptibility_testing": "paid_sonnet_old_susceptibility_testing",
        "antibacterials": "paid_sonnet_antibacterials",
        "combination_chemo": "paid_sonnet_old_combination_chemo"}


def yield_in(cells, cell_of, misses, unjudged):
    """Finds per 100 for a uniform draw over the unjudged abstracts in `cells`, the
    share of all misses those cells hold, and the pool size and misses in it."""
    cells = set(cells)
    pool = [f for f in unjudged if cell_of[f] in cells]
    hit = sum(f in misses for f in pool)
    return ((100 * hit / len(pool) if pool else 0.0), (100 * hit / max(len(misses), 1)),
            len(pool), hit)


assert yield_in(["a"], {1: "a", 2: "a", 3: "b"}, {1, 3}, [1, 2, 3]) == (50.0, 50.0, 2, 1)


def net_gain(pool, hit, bar):
    """Extra finds from judging the whole pool as immigrants instead of giving those
    judgments to the branches at `bar` finds per 100."""
    return hit - bar * pool / 100


assert net_gain(200, 10, 2.0) == 6.0


def main():
    ids, journal, texts = [], {}, []
    for line in open(f"{ROOT}/data/filings.jsonl"):
        row = json.loads(line)
        ids.append(row["filing_id"])
        journal[row["filing_id"]] = row["journal"]
        texts.append(row["abstract"])
    tag = hashlib.sha1("\0".join(texts).encode()).hexdigest()[:12]
    vectors = np.load(f"{ROOT}/index/bge-small-{tag}.npy")   # fails if not in this order
    assert len(vectors) == len(ids)
    del texts

    partitions = {"journal": journal}
    for k in KS:
        km = faiss.Kmeans(vectors.shape[1], k, niter=20, seed=0)
        km.train(vectors)
        _, assign = km.index.search(vectors, 1)
        partitions[f"kmeans{k}"] = dict(zip(ids, assign[:, 0].tolist()))

    labels = {}
    for line in open(f"{ROOT}/data/labels_mesh.jsonl"):
        row = json.loads(line)
        labels[row["filing_id"]] = {q: v["answer"] for q, v in row["labels"].items()}

    out = {}
    for q, run in RUNS.items():
        rows = [json.loads(l) for l in open(f"eval/runs/{run}/judgments.jsonl")]
        relevant = {f for f in ids if labels[f][q]}
        judged = {r["filing_id"] for r in rows}
        found_by_cut = [r["filing_id"] for r in rows[:CUT] if r["relevant"]]
        judged_by_cut = [r["filing_id"] for r in rows[:CUT]]
        misses = relevant - judged
        unjudged = [f for f in ids if f not in judged]
        tail = rows[CUT:]
        bar = 100 * sum(r["relevant"] for r in tail) / max(len(tail), 1)
        last = rows[-1000:]
        bar_last = 100 * sum(r["relevant"] for r in last) / len(last)
        uniform = 100 * len(misses) / len(unjudged)
        print(f"\n{q}: {len(misses)} never found, {len(unjudged):,} never judged; "
              f"branches after {CUT}: {bar:.1f}/100, last 1,000: {bar_last:.1f}/100; "
              f"uniform immigrant {uniform:.2f}/100")
        res = {"misses": len(misses), "bar_after_cut": bar, "bar_last_1000": bar_last,
               "uniform": uniform, "cells": {}}
        print(f"  {'partition':10s} {'ranker':10s} " + " ".join(f"top{t:<3d}" for t in TOPS)
              + "   (finds/100, % of misses covered)")
        for name, cell_of in partitions.items():
            size = collections.Counter(cell_of.values())
            found_n = collections.Counter(cell_of[f] for f in found_by_cut)
            judged_n = collections.Counter(cell_of[f] for f in judged_by_cut)
            miss_n = collections.Counter(cell_of[f] for f in misses)
            rankers = {
                "finds": sorted(found_n, key=lambda c: (-found_n[c], str(c))),
                "rate": sorted(found_n, key=lambda c: (-found_n[c] / size[c], str(c))),
                # what a sampler learns: precision among the cell's judged abstracts
                "precision": sorted(judged_n, key=lambda c: (
                    -(found_n[c] + 1) / (judged_n[c] + 2), str(c))),
                "oracle": sorted(miss_n, key=lambda c: (-miss_n[c], str(c))),
            }
            for rname, order in rankers.items():
                cols = [yield_in(order[:t], cell_of, misses, unjudged) for t in TOPS]
                res["cells"][f"{name}/{rname}"] = cols
                print(f"  {name:10s} {rname:10s} "
                      + " ".join(f"{y:5.1f} {c:3.0f}%" for y, c, _p, _h in cols))
        # Net of the branches' last-1,000 yield, chooser rows only (oracle is a bound).
        best = {}
        for key, cols in res["cells"].items():
            for t, (_y, _c, pool, hit) in zip(TOPS, cols):
                g = net_gain(pool, hit, bar_last)
                kind = "oracle" if key.endswith("/oracle") else "real"
                if kind not in best or g > best[kind][0]:
                    best[kind] = (g, f"{key} top{t}", pool, hit)
        rel = len(relevant)
        for kind, (g, where, pool, hit) in sorted(best.items(), reverse=True):
            print(f"  best net gain, {kind:6s}: {g:+6.1f} finds = {100 * g / rel:+.2f} recall "
                  f"points ({where}: {hit} misses in a pool of {pool:,})")
        res["best_net"] = {k: v for k, v in best.items()}
        out[q] = res
    with open("eval/immigrant_replay_pubmed.json", "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    sys.exit(main())
