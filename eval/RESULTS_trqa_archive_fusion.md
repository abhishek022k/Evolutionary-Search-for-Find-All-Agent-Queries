# The queries we threw away: archive fusion

`scripts/trqa/replay_archive.py`, 50 held-out TRQA campaigns, **no API calls**.
Aggregates only; per-query outputs stay local.

## The defect

A campaign writes a median of **74 search queries and fuses 12**. Each generation
`select_elites` keeps one elite per branch and drops the rest, and a dropped
query's votes leave the consensus permanently.

It drops them because `novelty` fitness scores a query by how many *new* entities
it found. Across the 50 campaigns that rate collapses by generation:

```
gen     new   redisc   spent   new rate   new+redisc
  0     429      306    6225      6.89%       11.81%
  1     305     1149    8650      3.53%       16.81%
  2     140     1068    8450      1.66%       14.30%
  3      83      958    8150      1.02%       12.77%
  4      65      924    8200      0.79%       12.06%
  5      61     1412   10325      0.59%       14.27%
```

The collapse is an artifact of judgment order, not query quality. Counting
*rediscovered* entities -- relevant entities the query ranked highly that the
budget had already reached -- true precision is **flat at 12-17%, and generation 1+
beats generation 0**. Of the 79.5% of queries that found nothing new, 59.6% had
rediscovered > 0; only 32.2% were genuinely blind.

So the loop discards 62 queries per campaign that rank relevant entities about as
well as the 12 it keeps. This is the same defect `RESULTS_trqa_fitness_ablation.md`
identified in `novelty` fitness, measured where it costs recall.

## Arms

All free, all judged to the full budget of 1,000 entities, none including the
amplify step (which spends 150 judgments in a real run).

| arm | what |
| --- | --- |
| `gen0` | fuse the generation-0 queries only. Control: must reproduce `replay_gen0_static.py`. |
| `archive` | fuse **every** query ever written, unweighted. No labels, no model, no extra API calls. |
| `archive_w` | same, weighted by realized precision `(new_found + rediscovered) / judgments_spent`, shrunk toward the corpus rate. |
| `progressive` | at generation *g*, fuse the archive **so far** and spend that generation's allowance. The implementable online version. |
| `specialist` | consensus, but every tenth judgment goes to one individual query's best unjudged entity, round-robin. |

`queries.jsonl` writes one row per generation a query was **alive**, so a long-lived
elite appears up to six times. Fusing rows directly lets it vote once per
generation survived; the `gen0` control read 53.52 instead of 46.44 at k=100 until
this was deduplicated by `query_id`. After the fix `gen0` reproduces the static
replay exactly at every budget.

## Result

Recall at entities examined, 50 paired campaigns:

| budget | gen0 | archive | archive_w | progressive | specialist | evolution |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 35.12 | 47.39 | **54.71** | 35.12 | 46.21 | 35.12 |
| 200 | 49.19 | 63.06 | **69.21** | 52.82 | 62.81 | 52.39 |
| 400 | 63.81 | 76.10 | **79.96** | 71.60 | 74.96 | 68.83 |
| 600 | 72.98 | 82.85 | **86.01** | 81.19 | 82.45 | 76.88 |
| 800 | 77.59 | 86.62 | **88.80** | 85.06 | 86.37 | 81.70 |
| 1000 | 82.35 | 89.02 | **90.84** | 88.80 | 88.94 | 86.33 |

Paired sign tests:

```
archive - evolution                      archive_w - evolution
 budget    diff  wins loss ties  sign p   budget    diff  wins loss ties  sign p
    100 +12.27    37    6    7  0.0000      100 +19.59    45    1    4  0.0000
    200 +10.66    38    3    9  0.0000      200 +16.81    43    1    6  0.0000
    400  +7.26    33    4   13  0.0000      400 +11.13    37    1   12  0.0000
    600  +5.98    27    3   20  0.0000      600  +9.13    31    1   18  0.0000
    800  +4.92    29    3   18  0.0000      800  +7.11    34    1   15  0.0000
   1000  +2.70    22    4   24  0.0005     1000  +4.51    25    2   23  0.0000

progressive - evolution                  archive - gen0  (pure zero-label change)
 budget    diff  wins loss ties  sign p   budget    diff  wins loss ties  sign p
    100  +0.00     0    0   50  1.0000      100 +12.27    37    6    7  0.0000
    200  +0.43    19   12   19  0.2810      200 +13.87    37    2   11  0.0000
    400  +2.77    23    7   20  0.0052      400 +12.28    38    3    9  0.0000
    600  +4.31    29    5   16  0.0000      600  +9.87    37    4    9  0.0000
    800  +3.36    25    5   20  0.0003      800  +9.03    35    3   12  0.0000
   1000  +2.47    22    4   24  0.0005     1000  +6.67    26    2   22  0.0000
```

## What it means

**The zero-label change alone is the single largest gain in the project.**
`archive` needs no labels, no model, no training and not one extra API call --
the queries were already paid for. It beats the gen-0 fusion by +6.67 to +13.87
and the full evolutionary loop by +2.70 to +12.27, p <= 0.0005 everywhere.

**It reaches the feature ceiling without a reranker.** `RESULTS_trqa_feature_ceiling.md`
put an oracle in-sample linear fit at 91.78 at k=1,000; `archive_w` reaches 90.84
with no model at all, and *beats* that ceiling at k=100 (+8.24, p=0.0025) and
k=200 (+7.51, p=0.0096). Not a contradiction: the ceiling was fit over generation
0's candidate pool using features derived from it. More voters carry information
those fourteen features did not. The reranker was the wrong key.

**The specialist reservation is a null.** 88.94 against plain `archive`'s 89.02,
and worse at the head. Reserving budget for entities that only one query ranks
highly neither helps nor hurts. Random sampling over the pool would be worse
still: prevalence there is 0.53% against roughly 7% for a judgment at the head,
so a random draw is ~13x less productive per judgment.

## What to believe, and what not to

1. **`archive_w`'s weights use end-of-run yields.** At generation *g* a real loop
   knows yields only up to *g*. 90.84 is therefore optimistic -- an upper bound on
   what weighting buys, not a shippable number.
2. **`progressive` is the faithful arm.** Query availability respects the
   generation schedule and it is unweighted. **+2.47 to +4.31 from k=400 onward**,
   p <= 0.005, tying at k=100 by construction. This is the number that survives,
   and it is a change to which queries vote -- not new machinery.
3. **Counterfactual caveat**, the same class as `replay_gen0_static.py`: the
   archive is the one this run bred. A run that judged in this order would write
   different queries. This measures the value of the votes we discarded, given the
   queries we actually wrote.

## Not yet run

* **`progressive_w`** -- faithful availability plus weights-known-so-far. The
  actual shippable algorithm with weighting; sits somewhere in 88.80..90.84. Free.
* **Whether this transfers.** TRQA answer sets are 4-50 entities at 0.005%
  density. Sid's PubMed consensus test already showed a sign reversal with budget
  (+2.0 at 250, -1.6 at 4,000), so archive fusion should be tested there before
  anyone claims it is general.
