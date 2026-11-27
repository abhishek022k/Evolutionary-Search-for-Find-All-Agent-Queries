"""Test 1: reproduce TRQA's published BM25 numbers on the ecommerce subset.

Target (paper Table 4, full corpus, recall % over relevant ENTITIES):
    R@3 = 2.33   R@10 = 6.08   R@100 = 27.31   R@1000 = 72.05

If we match these, we can query their index, the doc ids line up with the
qrels, and our evaluation arithmetic agrees with theirs. Everything else we
want to do on TRQA depends on that.

Their cutoff convention is ambiguous (k passages, or k entities after dedup),
so compute both and report which one matches.
"""
import json, sys, time, collections
from pyserini.search.lucene import LuceneSearcher

INDEX = sys.argv[1]
QUERIES = sys.argv[2]
QRELS = sys.argv[3]
KS = (3, 10, 100, 1000)

gold = collections.defaultdict(set)
for line in open(QRELS):
    q, _, d, _ = line.split()
    gold[q].add(d.rsplit("-", 1)[0])

queries = [json.loads(l) for l in open(QUERIES)]
print(f"{len(queries)} queries, {len(gold)} with qrels", flush=True)

searcher = LuceneSearcher(INDEX)
print(f"index opened: {searcher.num_docs:,} documents", flush=True)

by_pass = {k: [] for k in KS}
by_ent = {k: [] for k in KS}
t0 = time.time()
for n, q in enumerate(queries, 1):
    rel = gold.get(q["id"])
    if not rel:
        continue
    hits = searcher.search(q["question"], k=max(KS))
    ents = [h.docid.rsplit("-", 1)[0] for h in hits]
    seen, dedup = set(), []
    for e in ents:
        if e not in seen:
            seen.add(e); dedup.append(e)
    for k in KS:
        by_pass[k].append(len(rel & set(ents[:k])) / len(rel))
        by_ent[k].append(len(rel & set(dedup[:k])) / len(rel))
    if n % 150 == 0:
        print(f"  {n}/{len(queries)}  [{time.time()-t0:.0f}s]", flush=True)

pub = {3: 2.33, 10: 6.08, 100: 27.31, 1000: 72.05}
print(f"\n{'cutoff':>8} {'published':>10} {'k=passages':>12} {'k=entities':>12}")
print("-" * 46)
for k in KS:
    p = 100 * sum(by_pass[k]) / len(by_pass[k])
    e = 100 * sum(by_ent[k]) / len(by_ent[k])
    print(f"{'R@'+str(k):>8} {pub[k]:>10.2f} {p:>12.2f} {e:>12.2f}")
print(f"\n[{time.time()-t0:.0f}s]")
