# TRQA — what other branches are worth having?

Run 2026-11-29. Free: existing indexes, 20 bake-off queries, no LLM, no spend.
**No TRQA content here.**

The repo has three branches -- `bm25`, `embedding`, `exact` -- and metadata was
specced as *an amplify move, not a free branch* (`endterm_plan.md:251`). This asks
what else is worth a branch slot on TRQA. Recall is over **entities examined**,
the campaign's own currency, at a budget of 1,000.

## 1. Metadata / category branch — not viable

TRQA's corpus records carry only `id`, `title`, `contents`, and `title` is a
product code, not an attribute. There is no price, size or colour to filter on.
The only metadata is the category in the entity id: **64 categories**, median
2,795 entities (0.59% of the collection).

```
category purity of BM25 top-100      98.8%   (median 100.0%)
category purity of BM25 top-1000     79.3%   (median  96.4%)
BM25 recall@1000 entities            82.27
+ ORACLE category filter             84.54   (+2.3)
```

**BM25 already retrieves the right category 98.8% of the time**, because the
category is carried by the question's own vocabulary. An oracle filter adds 2.3
points; a real branch would have to infer the category first and would still have
to displace a branch earning 1.18-2.08 finds per 100. It cannot.

This also resolves the leakage worry from the other direction: the metadata we
feared would act like the answer key turns out to be information lexical search
already has.

## 2. RM3 / pseudo-relevance feedback — measured, it hurts

```
bm25           82.27
bm25 + RM3     79.45   (-2.8)
```

Dropped.

## 3. Passage-to-entity aggregation — not a branch, and the biggest free win

The engine ranks an entity by its **first** matching passage. Entities have ~7
passages each (3,282,927 over 476,790), so that discards most of the evidence.
Scoring an entity by summing over its passages instead:

```
arm / aggregation       recall@1000 ent     gain
bm25  / first                     82.27
bm25  / max                       82.27     0.00   (identical to first, as expected)
bm25  / aggregated                86.24    +3.97
dense / first                     77.66
dense / aggregated                78.07    +0.41
RRF   / first                     86.48
RRF   / aggregated                87.76    +1.28
```

Three consequences.

1. **The honest baseline rises to 87.76** (RRF, aggregated). Use that, not 86.48.
2. **Our bm25 branch stands to gain ~4 points**, three times what the baseline
   gains. Lexical scores accumulate over an entity's passages; dense cosines are
   already saturated, so dense barely moves. Net, this favours the campaign.
3. **One retriever plus aggregation (86.24) matches fusing two (86.48).** Worth
   reporting on its own: on an entity-level find-all task, aggregating evidence
   within an entity is worth about as much as adding a second retriever.

`max` being identical to `first` is a sanity check -- the highest-scoring passage
of an entity *is* the one encountered first in a score-ordered list.

## 4. A fused RRF branch — plausible, probably redundant

RRF beats both components, so a branch fusing bm25 and dense per query would
dominate either alone. But aggregation delivers nearly the same gain on a single
retriever at a fraction of the cost, so this is second in line, not first.

## What to do

Adopt **passage-to-entity aggregation in the engine** before the main campaign:
it is free, it is the largest effect available, and it applies to every branch.
Re-cost the baselines against it (RRF aggregated = 87.76). Do not build a metadata
branch or an RM3 branch.

Caveat: 20 queries, one collection. Aggregation changes the **order entities are
judged in**, which is exactly what sets recall at a given budget, so it must be
re-measured inside a real campaign and not assumed to transfer from this
retrieval-only test.
