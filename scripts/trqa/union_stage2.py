"""Stage 2: dense top-1000 from the saved HNSW index, then the union measurement.

The question Test 3 left open: BM25 and the dense arm each miss ~28-36%, but do
they miss the SAME things? If they miss different things, their combination --
not either one alone -- is the baseline evolution actually has to beat, and
nobody has published that number for TRQA.
"""
import json, os, time, collections
import numpy as np
os.environ["HF_HUB_OFFLINE"] = "1"
import faiss
from sentence_transformers import SentenceTransformer

D = os.environ.get("TRQA_DIR", "collections/trqa/data")
K, RRF_K, DIM, MAXLEN = 1000, 60, 384, 160

gold = collections.defaultdict(set)
for line in open(f"{D}/trec_qrels_ecommerce_test.txt"):
    q, _, d, _ = line.split()
    gold[q].add(d.rsplit("-", 1)[0])

docids = [l.strip() for l in open(f"{D}/docids.txt")]
ent_of = {d: d.rsplit("-", 1)[0] for d in docids}

qs = [json.loads(l) for l in open(f"{D}/queries_ecommerce_test.jsonl")]
qs = [q for q in qs if gold.get(q["id"])]
bm25 = {}
for l in open(f"{D}/run_bm25.jsonl"):
    o = json.loads(l); bm25[o["id"]] = o["docids"]

print("loading HNSW index (5.6 GB)...", flush=True)
index = faiss.read_index(f"{D}/hnsw_m32.faiss")
index.hnsw.efSearch = 2000
model = SentenceTransformer("BAAI/bge-small-en-v1.5"); model.max_seq_length = MAXLEN
QV = np.asarray(model.encode(
    ["Represent this sentence for searching relevant passages: " + q["question"] for q in qs],
    batch_size=128, normalize_embeddings=True, show_progress_bar=False), dtype="float32")
t0 = time.time(); _, I = index.search(QV, K)
print(f"dense search done [{time.time()-t0:.0f}s]\n", flush=True)

def recall(found, g):
    return len(found & g) / len(g) * 100

r = collections.defaultdict(list)
only_b, only_d, both_c, union_c = [], [], [], []
for n, q in enumerate(qs):
    g = gold[q["id"]]
    bl = bm25.get(q["id"], [])[:K]                 # BM25 passage ids
    dl = [docids[i] for i in I[n][:K]]             # dense passage ids -- same key space
    eb, ed = {ent_of[d] for d in bl}, {ent_of[d] for d in dl}
    r["bm25"].append(recall(eb, g))
    r["dense"].append(recall(ed, g))
    r["union"].append(recall(eb | ed, g))

    # RRF over passages, truncated to the SAME 1,000-passage budget as each arm
    sc = collections.defaultdict(float)
    for rank, d in enumerate(bl, 1): sc[d] += 1.0 / (RRF_K + rank)
    for rank, d in enumerate(dl, 1): sc[d] += 1.0 / (RRF_K + rank)
    top = sorted(sc, key=sc.get, reverse=True)[:K]
    r["rrf"].append(recall({ent_of[d] for d in top}, g))

    fb, fd = eb & g, ed & g
    only_b.append(len(fb - fd)); only_d.append(len(fd - fb))
    both_c.append(len(fb & fd)); union_c.append(len(fb | fd))

print("=" * 74)
print(f"{'arm':<34}{'passages':>10}{'R@1000':>10}{'headroom':>13}")
print("=" * 74)
for key, label, budget in [("bm25", "BM25 alone", "1,000"),
                           ("dense", "dense (bge-small) alone", "1,000"),
                           ("rrf", "RRF fusion, same budget", "1,000"),
                           ("union", "UNION (oracle ceiling)", "2,000")]:
    m = float(np.mean(r[key]))
    print(f"{label:<34}{budget:>10}{m:>10.2f}{100-m:>12.2f}%")
print("=" * 74)
ob, od, bo, un = (float(np.mean(x)) for x in (only_b, only_d, both_c, union_c))
tot = float(np.mean([len(gold[q["id"]]) for q in qs]))
print(f"\nComplementarity, per query (mean relevant entities found):")
print(f"  found by BM25 only    {ob:6.2f}   ({ob/un*100:5.1f}% of what the union finds)")
print(f"  found by dense only   {od:6.2f}   ({od/un*100:5.1f}%)")
print(f"  found by both         {bo:6.2f}   ({bo/un*100:5.1f}%)")
print(f"  union total           {un:6.2f}   of {tot:.2f} relevant per query")
print(f"  never found by either {tot-un:6.2f}   <- the room evolution has to win in")
