"""BM25 baseline scored at a budget of ENTITIES EXAMINED, not passages retrieved.

Why this exists. TRQA's published protocol is `R@k = k retrieved passages, scored
as entity recall` (endterm_plan.md:307), which is how 72.05 is produced. An
evolution campaign at budget N spends N judgments on N *entities*. Those are
different units: 1,000 passages dedupe to far fewer than 1,000 distinct entities,
so comparing a budget-1,000 campaign against R@1000 = 72.05 hands the campaign
several times the baseline's examination, in our favour.

This script gives BM25 the same currency the campaign spends: retrieve deep, dedupe
to entities in rank order, and report recall after the first N distinct entities.
It also reports how many passages were needed to reach each N, which is the number
that shows how large the unit mismatch actually is.

  JAVA_HOME=... .venv/bin/python scripts/trqa/baseline_by_entity.py \
      <index> <queries.jsonl> <trec_qrels.txt> [depth]
"""
import collections
import json
import statistics
import sys
import time

from pyserini.search.lucene import LuceneSearcher

INDEX, QUERIES, QRELS = sys.argv[1], sys.argv[2], sys.argv[3]
DEPTH = int(sys.argv[4]) if len(sys.argv) > 4 else 8000
BUDGETS = (100, 200, 300, 500, 1000)

gold = collections.defaultdict(set)
for line in open(QRELS):
    q, _, d, _ = line.split()
    gold[q].add(d.rsplit("-", 1)[0])

queries = [json.loads(l) for l in open(QUERIES)]
searcher = LuceneSearcher(INDEX)
print(f"{len(queries)} queries, {searcher.num_docs:,} passages, depth {DEPTH}", flush=True)

rec = {n: [] for n in BUDGETS}
passages_needed = {n: [] for n in BUDGETS}
short = collections.Counter()
t0 = time.time()
for i, q in enumerate(queries, 1):
    rel = gold.get(q["id"])
    if not rel:
        continue
    hits = searcher.search(q["question"], k=DEPTH)
    seen, order, cost = set(), [], []
    for pos, h in enumerate(hits, 1):
        e = h.docid.rsplit("-", 1)[0]
        if e not in seen:
            seen.add(e)
            order.append(e)
            cost.append(pos)          # passages consumed to reach this entity
    for n in BUDGETS:
        rec[n].append(len(rel & set(order[:n])) / len(rel))
        if len(order) >= n:
            passages_needed[n].append(cost[n - 1])
        else:
            short[n] += 1             # depth ran out before n entities
    if i % 150 == 0:
        print(f"  {i}/{len(queries)}  [{time.time()-t0:.0f}s]", flush=True)

print(f"\n{'entities':>9}{'BM25 recall %':>15}{'median passages':>18}{'depth-limited':>15}")
print("-" * 57)
for n in BUDGETS:
    r = 100 * sum(rec[n]) / len(rec[n])
    med = statistics.median(passages_needed[n]) if passages_needed[n] else float("nan")
    print(f"{n:>9}{r:>15.2f}{med:>18.0f}{short[n]:>15}")
print(f"\n[{time.time()-t0:.0f}s]  depth-limited = queries whose top-{DEPTH} passages "
      f"held fewer than that many distinct entities")
