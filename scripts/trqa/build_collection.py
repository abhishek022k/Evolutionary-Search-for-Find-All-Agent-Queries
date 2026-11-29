"""Build the metadata cache the TRQA engine needs, plus the entity-level answer key.

TRQA does not go through our normal pipeline. The corpus is 3.28M passages / 2.2 GB
and we already have a Lucene index and a FAISS HNSW index built over it, so running
chunk.py and build_index.py again would cost hours and ~10 GB for nothing. Instead
`engine.py` wraps the indexes we have, and this script builds the small bits of
bookkeeping it needs:

  docids      (N,)  'S28'   passage id per FAISS row == per corpus line
  ent_names   (M,)  'S24'   entity (product) id, in corpus order
  ent_start   (M,)  int64   first row of each entity
  offsets     (N,)  int64   byte offset of each corpus line, for lazy text reads

Entity passages are contiguous in the corpus -- verified, 476,790 runs for 476,790
entities -- so an entity is a row range, not a list. That keeps the whole cache
under ~130 MB, which matters: the HNSW index alone is 5.6 GB of an 11 GB machine.

The answer key is written separately, entity-level, from the TREC qrels. Use the
TREC file, not the .jsonl: the jsonl carries a different doc_id space that does NOT
line up with the run files.

  TRQA_DIR=/path/to/trqa_work python scripts/trqa/build_collection.py
"""
import json
import os
import sys
import time

import numpy as np

D = os.environ.get("TRQA_DIR", "collections/trqa/data")
OUT = os.environ.get("TRQA_CACHE", os.path.join(D, "cache"))
CORPUS = os.path.join(D, "corpus_ecommerce_rewritten.jsonl")
IDS = os.path.join(D, "docids.txt")
QRELS = os.path.join(D, "trec_qrels_ecommerce_test.txt")
QUERIES = os.path.join(D, "queries_ecommerce_test.jsonl")


def entity_of(docid):
    """Passage id -> product id. Matches repro_bm25.py, which reproduced 72.05."""
    return docid.rsplit("-", 1)[0]


def main():
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()

    ids = open(IDS).read().split("\n")
    if ids and ids[-1] == "":
        ids.pop()
    n = len(ids)
    print(f"{n:,} passages", flush=True)

    # Fixed-width bytes truncate SILENTLY, and a truncated id would map to the wrong
    # row forever. Check rather than trust the widths measured on this corpus.
    widest = max(len(i) for i in ids)
    if widest > 28:
        sys.exit(f"passage ids are up to {widest} bytes; widen docids past S28")
    docids = np.array(ids, dtype="S28")

    ent_names, ent_start = [], []
    prev = None
    for row, docid in enumerate(ids):
        ent = entity_of(docid)
        if ent != prev:
            ent_names.append(ent)
            ent_start.append(row)
            prev = ent
    widest_ent = max(len(e) for e in ent_names)
    if widest_ent > 24:
        sys.exit(f"entity ids are up to {widest_ent} bytes; widen ent_names past S24")
    ent_names = np.array(ent_names, dtype="S24")
    ent_start = np.array(ent_start, dtype="int64")
    print(f"{len(ent_names):,} entities  [{time.time()-t0:.0f}s]", flush=True)

    # Byte offsets, so get_text() can seek instead of holding 2.2 GB of strings.
    offsets = np.empty(n, dtype="int64")
    with open(CORPUS, "rb") as fh:
        pos = 0
        for row in range(n):
            offsets[row] = pos
            line = fh.readline()
            if not line:
                sys.exit(f"corpus ended at line {row:,}, expected {n:,}")
            pos += len(line)
    print(f"offsets built  [{time.time()-t0:.0f}s]", flush=True)

    # Check alignment rather than trust it: docids.txt was written in corpus order
    # by build_dense.py, and the FAISS rows follow the same order.
    with open(CORPUS, "rb") as fh:
        for row in (0, n // 2, n - 1):
            fh.seek(offsets[row])
            got = json.loads(fh.readline())["id"]
            if got != ids[row]:
                sys.exit(f"ALIGNMENT BROKEN at row {row}: corpus {got!r} != docids {ids[row]!r}")
    print("alignment verified at 3 rows", flush=True)

    np.savez(os.path.join(OUT, "meta.npz"), docids=docids, ent_names=ent_names,
             ent_start=ent_start, offsets=offsets)

    # Entity-level answer key, one line per query.
    gold = {}
    for line in open(QRELS):
        qid, _, docid, rel = line.split()
        if int(rel) > 0:
            gold.setdefault(qid, set()).add(entity_of(docid))
    questions = {}
    for line in open(QUERIES):
        row = json.loads(line)
        questions[row["id"]] = row["question"]
    missing = [q for q in gold if q not in questions]
    if missing:
        sys.exit(f"{len(missing)} queries have qrels but no question text")
    with open(os.path.join(OUT, "labels.jsonl"), "w") as out:
        for qid in sorted(gold):
            out.write(json.dumps({"query_id": qid, "relevant": sorted(gold[qid])}) + "\n")
    sizes = [len(v) for v in gold.values()]
    print(f"answer key: {len(gold):,} queries, "
          f"{sum(sizes)/len(sizes):.1f} entities each (median "
          f"{sorted(sizes)[len(sizes)//2]})", flush=True)
    print(f"cache in {OUT}  [{time.time()-t0:.0f}s]")


if __name__ == "__main__":
    main()
