"""Test 5: the index gap at 3.28M -- exact (flat) search vs approximate (HNSW).

PubMed at 72k could not measure this: flat and HNSW agreed within +/-1 point,
which is rounding noise. 3.28M is the first collection we have that is large
enough for approximate search to actually cost something.

The flat half is already paid for -- Test 2 scored it at R@1000 = 63.74. This
script only needs the HNSW half, then the difference IS the index gap.

Reported as a curve, not a number: efSearch trades recall against speed, so the
honest question is "at the speed a real system would run, how much does the
shortcut lose?" Rebuilding is expensive, so the index is saved to disk.
"""
import json, os, time, collections
import numpy as np
os.environ["HF_HUB_OFFLINE"] = "1"
import faiss
from sentence_transformers import SentenceTransformer

D = os.environ.get("TRQA_DIR", "collections/trqa/data")
VECS, IDS = f"{D}/vecs.f16", f"{D}/docids.txt"
INDEX = f"{D}/hnsw_m32.faiss"
DIM, MAXLEN, CHUNK = 384, 160, 100_000
M, EFC = 32, 200
KS = (3, 10, 100, 1000)
EF_SWEEP = (1000, 2000, 4000)          # efSearch must be >= k to be meaningful

# Test 2's exact-search result -- the baseline this test is measured against.
FLAT = {3: 1.79, 10: 4.52, 100: 21.53, 1000: 63.74}

N = sum(1 for _ in open(IDS))
mm = np.memmap(VECS, dtype="float16", mode="r", shape=(N, DIM))
print(f"corpus {N:,} passages x {DIM} dims", flush=True)

if os.path.exists(INDEX):
    print("loading saved HNSW index...", flush=True)
    index = faiss.read_index(INDEX)
    print(f"  loaded, {index.ntotal:,} vectors", flush=True)
else:
    print(f"building HNSW (M={M}, efConstruction={EFC}) -- the slow part", flush=True)
    index = faiss.IndexHNSWFlat(DIM, M)
    index.hnsw.efConstruction = EFC
    t0 = time.time()
    for i in range(0, N, CHUNK):
        index.add(np.asarray(mm[i:i + CHUNK], dtype="float32"))
        el = time.time() - t0
        done = min(i + CHUNK, N)
        print(f"  {done:,}/{N:,}  [{el:.0f}s, eta {el/done*(N-done):.0f}s]", flush=True)
    print(f"built in {(time.time()-t0)/60:.1f} min; saving", flush=True)
    faiss.write_index(index, INDEX)

# ---- gold + entity map: identical to Test 2 so the comparison is like-for-like
gold = collections.defaultdict(set)
for line in open(f"{D}/trec_qrels_ecommerce_test.txt"):
    q, _, d, _ = line.split()
    gold[q].add(d.rsplit("-", 1)[0])
ents = np.array([l.strip().rsplit("-", 1)[0] for l in open(IDS)])

qs = [json.loads(l) for l in open(f"{D}/queries_ecommerce_test.jsonl")]
qs = [q for q in qs if gold.get(q["id"])]
print(f"\n{len(qs)} queries with qrels; encoding", flush=True)
model = SentenceTransformer("BAAI/bge-small-en-v1.5")
model.max_seq_length = MAXLEN
QV = np.asarray(model.encode(
    ["Represent this sentence for searching relevant passages: " + q["question"] for q in qs],
    batch_size=128, normalize_embeddings=True, show_progress_bar=False), dtype="float32")

rows = []
for ef in EF_SWEEP:
    index.hnsw.efSearch = ef
    t0 = time.time()
    _, I = index.search(QV, max(KS))
    el = time.time() - t0
    rec = {}
    for k in KS:
        rec[k] = float(np.mean([len(gold[q["id"]] & set(ents[I[n][:k]])) / len(gold[q["id"]])
                                for n, q in enumerate(qs)]) * 100)
    rows.append((ef, el, rec))
    print(f"  efSearch={ef:<5} {el:6.1f}s  ({len(qs)/el:5.1f} q/s)  "
          + "  ".join(f"R@{k}={rec[k]:.2f}" for k in KS), flush=True)

print("\n" + "=" * 86)
print(f"{'arm':<22}{'q/s':>8}" + "".join(f"{'R@'+str(k):>12}" for k in KS) + f"{'gap@1000':>11}")
print("=" * 86)
print(f"{'flat (exact, Test 2)':<22}{0.22:>8.2f}"
      + "".join(f"{FLAT[k]:>12.2f}" for k in KS) + f"{'--':>11}")
for ef, el, rec in rows:
    print(f"{'HNSW efSearch='+str(ef):<22}{len(qs)/el:>8.1f}"
          + "".join(f"{rec[k]:>12.2f}" for k in KS)
          + f"{rec[1000]-FLAT[1000]:>+11.2f}")
print("=" * 86)
print("gap@1000 = what approximate search loses against exact search.")
print("Negative = the index gap: relevant passages the shortcut never returned.")
