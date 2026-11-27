"""Test 2: build our own dense index over TRQA-ecommerce (3.28M passages).

Resumable by design -- the laptop has already died mid-run once. Vectors go to
a float16 memmap on disk as they are produced, with a progress marker; a restart
picks up where it stopped.

float16 keeps the whole index at ~2.5 GB so it fits comfortably in 11 GB of RAM,
and costs nothing that matters for ranking.
"""
import json, os, sys, time
import numpy as np
os.environ["HF_HUB_OFFLINE"] = "1"
from sentence_transformers import SentenceTransformer

D = os.environ.get("TRQA_DIR", "collections/trqa/data")
CORPUS = f"{D}/corpus_ecommerce_rewritten.jsonl"
VECS, IDS, PROG = f"{D}/vecs.f16", f"{D}/docids.txt", f"{D}/progress.txt"
DIM, BATCH, MAXLEN = 384, 512, 160

if not os.path.exists(IDS):
    print("indexing doc ids...", flush=True)
    n = 0
    with open(IDS, "w") as out:
        for line in open(CORPUS):
            out.write(json.loads(line)["id"] + "\n"); n += 1
            if n % 500_000 == 0:
                print(f"  {n:,}", flush=True)
    print(f"total passages: {n:,}", flush=True)

N = sum(1 for _ in open(IDS))
done = int(open(PROG).read().strip()) if os.path.exists(PROG) else 0
print(f"corpus {N:,} passages; already embedded {done:,}", flush=True)

mm = np.memmap(VECS, dtype="float16", mode="r+" if os.path.exists(VECS) else "w+",
               shape=(N, DIM))

if done < N:
    model = SentenceTransformer("BAAI/bge-small-en-v1.5")
    model.max_seq_length = MAXLEN          # passages are ~100 words; 512 is wasteful
    t0, buf, start = time.time(), [], done
    with open(CORPUS) as fh:
        for i, line in enumerate(fh):
            if i < done:
                continue
            buf.append(json.loads(line)["contents"])
            if len(buf) == BATCH:
                v = model.encode(buf, batch_size=BATCH, normalize_embeddings=True,
                                 show_progress_bar=False)
                mm[i - BATCH + 1:i + 1] = np.asarray(v, dtype="float16")
                buf = []
                if (i + 1) % (BATCH * 40) == 0:
                    mm.flush()
                    open(PROG, "w").write(str(i + 1))
                    el = time.time() - t0
                    rate = (i + 1 - start) / el
                    print(f"  {i+1:,}/{N:,}  {rate:.0f}/s  "
                          f"eta {(N-i-1)/rate/3600:.1f}h", flush=True)
    if buf:
        v = model.encode(buf, batch_size=BATCH, normalize_embeddings=True,
                         show_progress_bar=False)
        mm[N - len(buf):N] = np.asarray(v, dtype="float16")
    mm.flush(); open(PROG, "w").write(str(N))
    print(f"embedding done in {(time.time()-t0)/3600:.2f}h", flush=True)

print("\n### evaluating the dense arm against published numbers", flush=True)
import collections
gold = collections.defaultdict(set)
for line in open(f"{D}/trec_qrels_ecommerce_test.txt"):
    q, _, d, _ = line.split()
    gold[q].add(d.rsplit("-", 1)[0])
docids = [l.strip() for l in open(IDS)]
ents = np.array([d.rsplit("-", 1)[0] for d in docids])

model = SentenceTransformer("BAAI/bge-small-en-v1.5")
model.max_seq_length = MAXLEN
V = np.asarray(mm, dtype="float16")
KS = (3, 10, 100, 1000)
rec = {k: [] for k in KS}
qs = [json.loads(l) for l in open(f"{D}/queries_ecommerce_test.jsonl")]
t0 = time.time()
for n, q in enumerate(qs, 1):
    rel = gold.get(q["id"])
    if not rel:
        continue
    qv = np.asarray(model.encode(
        ["Represent this sentence for searching relevant passages: " + q["question"]],
        normalize_embeddings=True), dtype="float16")[0]
    scores = V @ qv                                  # 3.28M x 384 matmul
    top = np.argpartition(-scores, max(KS))[:max(KS)]
    top = top[np.argsort(-scores[top])]
    e = ents[top]
    for k in KS:
        rec[k].append(len(rel & set(e[:k])) / len(rel))
    if n % 150 == 0:
        print(f"  {n}/{len(qs)}  [{time.time()-t0:.0f}s]", flush=True)

pub = {"E5": {3: 2.07, 10: 5.23, 100: 23.13, 1000: 65.91},
       "BGE-base": {3: 2.08, 10: 5.23, 100: 23.90, 1000: 67.88},
       "BM25 (we reproduced)": {3: 2.33, 10: 6.08, 100: 27.31, 1000: 72.05}}
print(f"\n{'cutoff':>8} {'ours(bge-small)':>16} " +
      " ".join(f"{k:>20}" for k in pub))
print("-" * 90)
for k in KS:
    ours = 100 * sum(rec[k]) / len(rec[k])
    print(f"{'R@'+str(k):>8} {ours:>16.2f} " +
          " ".join(f"{pub[m][k]:>20.2f}" for m in pub))
print(f"\n[search {time.time()-t0:.0f}s for {len(qs)} queries]")
