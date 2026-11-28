"""Stage 1 of the union measurement: dump BM25 top-1000 passage IDs per query."""
import json, os, time
from pyserini.search.lucene import LuceneSearcher

D = os.environ.get("TRQA_DIR", "collections/trqa/data")
K = 1000
qs = [json.loads(l) for l in open(f"{D}/queries_ecommerce_test.jsonl")]
s = LuceneSearcher(f"{D}/idx/indices/ecommerce/bm25")
print(f"index opened: {s.num_docs:,} documents; {len(qs)} queries", flush=True)
t0 = time.time()
with open(f"{D}/run_bm25.jsonl", "w") as out:
    for n, q in enumerate(qs, 1):
        hits = s.search(q["question"], k=K)
        out.write(json.dumps({"id": q["id"], "docids": [h.docid for h in hits]}) + "\n")
        if n % 300 == 0:
            print(f"  {n}/{len(qs)}  [{time.time()-t0:.0f}s]", flush=True)
print(f"wrote run_bm25.jsonl [{time.time()-t0:.0f}s]", flush=True)
