# TRQA — evolution vs a correctly-costed BM25 baseline

Run 2026-11-28, free (no LLM: oracle judge, existing campaign logs, BM25 retrieval).
**No TRQA content here.**

## The unit problem, and its size

TRQA's published protocol is `R@k = k retrieved **passages**, scored as entity
recall` (`endterm_plan.md:307`); that is what produces BM25 = 72.05. An evolution
campaign at budget N spends N judgments on N **entities**. Those are different
currencies, and the published number is the cheaper one.

`scripts/trqa/repro_bm25.py` reproduces the published figures exactly
(2.33 / 6.08 / 27.31 / 72.05 under `k=passages`), so nothing has drifted.

`scripts/trqa/baseline_by_entity.py` re-scores BM25 at a budget of *entities
examined*, over all 900 queries, retrieving to depth 8,000:

```
entities   BM25 recall %   median passages needed   depth-limited
     100          28.87                      106               0
     200          41.70                      218               0
     300          50.61                      336               0
     500          62.15                      584               0
    1000          76.18                     1260               0
```

**The correctly-costed baseline at budget 1,000 is 76.18, not 72.05.** The
mismatch is modest in passages — 1,000 entities costs a median of 1,260 passages,
about 1.26x — but it is worth **+4.13 recall points to the baseline**, all of it in
our favour if left uncorrected.

## Head to head, same 20 queries, same budgets

The 20 bake-off queries, evolution = the Sonnet arms, paired sign test.

```
budget     BM25   evolution      diff   evo wins   ties        p
   100   0.3358      0.2101   -0.1257       4/17      3   0.0490
   200   0.4988      0.4028   -0.0960       7/17      3   0.6291
   300   0.6117      0.5958   -0.0159      10/19      1   1.0000
   500   0.7282      0.7462   +0.0180       8/14      6   0.7905
  1000   0.8227      0.8660   +0.0433       9/13      7   0.2668
```

**On these 20 queries, evolutionary search does not beat a correctly-costed BM25
at any budget, and is significantly worse at small budgets** (-12.6 points at
k=100, p=0.049). It draws level around k=300 and is nominally ahead at k=500 and
k=1,000, but neither lead is significant at n=20.

This is the headline finding and it should not be softened. It is also *not* the
same claim as "the method does not work" — see the diagnosis below.

## Diagnosis: generation 0 is the problem, and it is measurable

At k=100 **no breeding has happened yet** — both breeder arms are bit-identical
for the first 125–175 judgments, which is all of generation 0. So the k=100 row is
a clean, direct measurement of one thing: **the six breeder-written gen0 queries
retrieve 12.6 recall points worse than simply issuing the question text to BM25.**

The campaign therefore starts ~13 points behind and spends its budget climbing
back to level. Everything the evolution loop earns after generation 0 is real —
the curve closes a 12.6-point deficit and ends 4.3 points ahead — but it is
spending most of its budget undoing its own opening move.

## The fix, and why it is legitimate

**Seed generation 0 with the question text itself**, on the BM25 and embedding
branches, alongside the breeder's queries. The question is what a real agent is
handed, so this reads no label and breaks no leakage rule; it is strictly the
baseline's own move, made available to the method. It is close to free.

Not yet done, and it should be tested before any headline campaign:

1. Add the raw question to the gen0 population.
2. Re-run the same 20 queries with Sonnet, compare against this table.
3. Only then run the 100-query main campaign.

## Also still owed before a headline

- **RRF is the honest baseline, not BM25** (`endterm_plan.md:131`: RRF 73.04 vs
  BM25 72.05 under the passage protocol). The equal-entity RRF number has not been
  computed and will be *higher* than 76.18. The bar is tougher than this page shows.
- n=20 is underpowered for the differences at k>=500: per-query recall sd is ~25
  points, so +4.3 at n=20 is well inside the noise.

Reproduce:
`scripts/trqa/baseline_by_entity.py <index> <queries> <qrels> 8000`
`scripts/trqa/analyse_runs.py <haiku_run> <sonnet_run>`
