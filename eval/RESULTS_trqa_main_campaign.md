# TRQA — main campaign: evolutionary search vs the baselines

Run 2026-11-29. 50 queries, budget 1,000, Sonnet, oracle judge (TRQA qrels).
$4.9204, 351 calls, **zero breeder fallbacks**. **No TRQA content here.**

## The queries

Drawn at random (seed 0) from the **880 queries never used for tuning** — all 20
tuning queries excluded, then 50 sampled at random from the frozen 100. 35 of 49
categories, 5–48 relevant entities per query, median 24. Nothing in this set was
seen by any of the eleven improvement arms, the development set or the holdout.

The other 50 of the frozen 100 are recorded in `main50_rest_ids.txt`; extending
is a rerun with `--resume`, which pays only for the missing half.

## Result

Paired per query. Both sides scored on **entities examined** and with the same
passage-to-entity aggregation.

```
 budget     BM25    dense      RRF  evolution   vs RRF   wins  loss  ties   sign p
    100    30.34    21.38    31.21      35.12    +3.92     27    13    10   0.0385
    200    44.42    31.38    44.13      52.39    +8.27     34     8     8   0.0001
    400    59.31    45.30    59.26      68.83    +9.57     33    10     7   0.0006
    600    68.75    55.18    69.07      76.88    +7.80     28     8    14   0.0012
    800    74.72    63.19    76.49      81.70    +5.21     24    12    14   0.0652
   1000    79.39    69.03    80.72      86.33    +5.61     19     9    22   0.0872
```

**Evolution beats RRF at every budget, significantly at four of six**, peaking at
**+9.57 points at k=400 (33-10, p=0.0006)**. At full budget, 86.33 against 80.72.

k=800 and k=1,000 fall short of significance because saturation leaves 14 and 22
ties; the effect there is still +5 points. This is the same ceiling that has
limited every comparison in this lane — TRQA answer sets are 4-50 entities, so
1,000 judgments is far past what most queries need.

## Configuration

Every element was measured, not assumed:

| setting | why |
|---|---|
| Sonnet breeder, Sonnet-written gen0 | 12-1 at k=300 over 20 queries against Haiku |
| `entity_aggregation: rrf` | +4.6 points: an entity has ~6.89 passages and ranking it by its best one discards the rest |
| corrected `exact` guidance | the shared guide called the branch COMPLETE; here it is cut at k, and the four phrases the config offered as examples were 72-97.6% truncated |
| `fuse_population: all` | +0.074 at k=100, p=0.0034, replicated three times |
| population 12 + `generation_allowance [100, 150, ...]` + mechanism note | 14-0 at k=200 pooled, p=0.0001; selected on 10 queries and confirmed on a held-out 10 |

Off, all measured as nulls: question seeding, elite tiebreak, `elites_per_branch=0`,
free branch choice, query history (twice), minimum-agreement threshold.

## Fairness of the comparison

Two errors found during this work would each have inflated the result, and both
are fixed:

1. **Passage versus entity budgeting.** TRQA's published protocol scores baselines
   over k retrieved *passages*; a campaign budget buys k *entities*. Re-scored in
   the campaign's currency, BM25 at 1,000 is 76.18 rather than the published
   72.05 — 4.13 points of unearned advantage, removed.
2. **Unaggregated baselines.** The baseline script still ranked entities by first
   occurrence after the engine had moved to summed passage evidence, worth about
   another 4 points. Both sides now aggregate identically.

## Caveats

- n=50. The effects at k=200-600 are large (t well above 2), but the k>=800 rows
  are tie-limited rather than small.
- One collection. The configuration is TRQA-specific and known to be: Arnav's
  PubMed finding that batch size beats selection does not transfer here, and
  stratified immigrants work on PubMed and fail here. Answer-set density (0.005%
  against 0.6-2.5%) predicts both. See `RESULTS_trqa_immigrants.md`.
- Oracle judge throughout. The believed-versus-actual run with an LLM judge is a
  separate, still-outstanding deliverable.
