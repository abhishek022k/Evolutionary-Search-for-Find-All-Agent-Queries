"""Partition the TRQA corpus into k-means cells over the embedding space.

Why. Every campaign converges: 20 of 20 hit an exhausted generation and 31.6% of
all judgments are spent after the last generation that found anything. Random
immigrants are the standard answer to that, but uniform immigrants are hopeless
here -- about 22 relevant entities among 476,790 is ~0.005 finds per 100 judged.
The only immigrant worth having is one drawn from a region likely to hold
relevant entities, which needs a partition of the collection.

The partition must come from the vectors, never from the labels: cells derived
from the answer key would leak it into the search loop. k-means over the
embeddings is label-free, and the cell assignment produced here is usable inside
a campaign. Labels are used only afterwards, to MEASURE whether the partition
concentrates anything (see analyse_kmeans.py) -- that measurement is an offline
go/no-go, not part of any loop.

Vectors are L2-normalised, so the k-means is spherical (cosine, not Euclidean).

  JAVA_HOME=... TRQA_DIR=... .venv/bin/python scripts/trqa/build_kmeans.py [--k 40 256]
"""
import argparse
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

TRAIN_TARGET = 400_000      # training sample; k-means does not need all 3.28M
CHUNK = 200_000             # rows reconstructed at a time (~300 MB at d=384)


def reconstruct_chunks(index, total, chunk=CHUNK):
    """Yield (start, vectors) over the whole index, a chunk at a time.

    All 3.28M vectors at once would be ~5 GB on top of the 5.6 GB index, on an
    11 GB machine. Chunking keeps the peak at a few hundred MB.
    """
    for start in range(0, total, chunk):
        n = min(chunk, total - start)
        yield start, index.reconstruct_n(start, n)


def main():
    import faiss

    p = argparse.ArgumentParser()
    p.add_argument("--config", default=os.path.join(ROOT, "collections/trqa/config.json"))
    p.add_argument("--k", type=int, nargs="+", default=[40, 256],
                   help="Cell counts to build. 40 matches the PubMed analysis; "
                        "256 is finer, for actually targeting immigrants.")
    p.add_argument("--niter", type=int, default=25)
    p.add_argument("--seed", type=int, default=0)
    args = p.parse_args()

    cfg = json.load(open(args.config))
    if os.environ.get("TRQA_DIR"):
        cfg["trqa_dir"] = os.environ["TRQA_DIR"]
    cache = cfg.get("trqa_cache") or os.path.join(cfg["trqa_dir"], "cache")

    meta = np.load(os.path.join(cache, "meta.npz"))
    ent_start, ent_names = meta["ent_start"], meta["ent_names"]

    t0 = time.time()
    index = faiss.read_index(os.path.join(cfg["trqa_dir"], cfg["trqa_hnsw"]))
    total, dim = index.ntotal, index.d
    print(f"index up in {time.time()-t0:.0f}s: {total:,} passages, d={dim}, "
          f"{len(ent_start):,} entities", flush=True)
    if ent_start[-1] >= total:
        sys.exit("meta.npz entity offsets do not fit the index; rebuild the collection")

    # --- training sample: every stride-th row, so every region is represented ---
    stride = max(1, total // TRAIN_TARGET)
    t = time.time()
    train = []
    for start, vecs in reconstruct_chunks(index, total):
        train.append(vecs[::stride])
    train = np.ascontiguousarray(np.concatenate(train), dtype="float32")
    print(f"training sample {train.shape} (stride {stride}) in {time.time()-t:.0f}s",
          flush=True)

    for k in args.k:
        t = time.time()
        km = faiss.Kmeans(dim, k, niter=args.niter, seed=args.seed, spherical=True,
                          verbose=False)
        km.train(train)
        print(f"k={k}: trained in {time.time()-t:.0f}s", flush=True)

        t = time.time()
        cell = np.empty(total, dtype="int16" if k <= 32767 else "int32")
        for start, vecs in reconstruct_chunks(index, total):
            _, assign = km.index.search(np.ascontiguousarray(vecs), 1)
            cell[start:start + len(vecs)] = assign[:, 0]
        print(f"k={k}: assigned {total:,} passages in {time.time()-t:.0f}s", flush=True)

        # --- entity -> cell, by majority over the entity's own passages ---
        # Entities are contiguous row ranges (verified: 476,790 runs for 476,790
        # entities), so this is a slice per entity, not a gather.
        bounds = np.append(ent_start, total)
        ent_cell = np.empty(len(ent_start), dtype=cell.dtype)
        for i in range(len(ent_start)):
            counts = np.bincount(cell[bounds[i]:bounds[i + 1]], minlength=k)
            ent_cell[i] = counts.argmax()

        out = os.path.join(cache, f"kmeans{k}.npz")
        np.savez_compressed(out, passage_cell=cell, entity_cell=ent_cell,
                            centroids=km.centroids.reshape(k, dim), k=k,
                            seed=args.seed, niter=args.niter)
        sizes = np.bincount(ent_cell, minlength=k)
        print(f"k={k}: entity cells -> {out}", flush=True)
        print(f"       entities per cell: min {sizes.min():,} median "
              f"{int(np.median(sizes)):,} max {sizes.max():,} "
              f"(uniform would be {len(ent_cell)//k:,})", flush=True)

    print(f"\ndone in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
