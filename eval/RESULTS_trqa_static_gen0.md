# TRQA — the static-ensemble control: what breeding actually contributes

Run 2026-11-30, **free** (no API calls), 50 held-out main queries. **No TRQA content here.**

"Evolution beats RRF" was established. "Evolution beats a static ensemble of the same
12 LLM-written queries" was not -- the headline compared them at different budgets.
This builds that control: take the cached generation-0 population, fuse the queries'
entity rankings exactly as the loop's consensus allocation does, and keep going down
the fused list to 1,000 instead of stopping at generation 0's allowance.

The replay reproduces the loop's generation-0 step exactly (`engine.search` at
`search_k`, `first_rank_per_filing`, RRF at k0=60). It excludes the amplify step,
which spends 25 judgments inside generation 0, so this arm is strictly the 12 fused
queries.

## 1. Breeding pays, and the control proves itself

```
budget   static  evolution     diff   wins  loss  ties   sign p      RRF  static-RRF
   100    35.12    35.12    +0.00      0     0    50   1.0000    31.21      +3.92
   200    49.19    52.39    +3.21     28    13     9   0.0275    44.13      +5.06
   400    63.81    68.83    +5.02     26    12    12   0.0336    59.26      +4.55
   600    72.98    76.88    +3.90     25    14    11   0.1081    69.07      +3.91
   800    77.59    81.70    +4.10     24    12    14   0.0652    76.49      +1.11
  1000    82.35    86.33    +3.98     18     9    23   0.1221    80.72      +1.64
```

**The k=100 row is the correctness check**: 50 of 50 queries tie, because the
campaign's first 100 judgments *are* the top 100 of this fused list. Verified
independently -- every judgment at seq<=100 is generation 0, `via: search`, and
generation 1's first judgment lands at seq 101-126.

Evolution beats the static ensemble at every budget past 100, significantly at 200
and 400. The later budgets hold the same ~+4 but lose significance to saturation
ties, not to a shrinking effect.

## 2. The headline gap decomposes, and the split flips with budget

```
vs RRF at    ensemble    breeding     total
   k=200    +5.06 61%   +3.21 39%    +8.27
   k=400    +4.55 48%   +5.02 52%    +9.57
   k=800    +1.11 21%   +4.10 79%    +5.21
  k=1000    +1.64 29%   +3.98 71%    +5.61
```

At low budget most of the advantage is **12 LLM-written queries beating one
human-written one**. By high budget the static ensemble has nearly converged to RRF
(+1.11 at 800) and **breeding carries almost the whole advantage**. Neither component
is the story on its own.

## 3. Breeding re-ranks. It does not explore.

The prediction on record was that evolution wins because a fixed 12-query pool runs
out of reachable entities. **That is wrong.**

```
entities reachable by the fused gen0 population:
    median 4,850   min 2,112   max 11,284        (the budget is 1,000)

relevant entities REACHABLE by the gen0 population: 97.8% of the answer set

relevant entities evolution found that static's top-1,000 missed:  110
  already reachable by gen0, just ranked too low  (RE-RANK):  109   99.1%
  not reachable by gen0 at all                    (EXPLORE):    1    0.9%
```

The static arm was never starved -- it had ~4.85x more candidates than it could
afford to judge. And **97.8% of every answer set is already reachable by 12 queries
written before any feedback at all.**

So breeding contributes essentially no new reach. Of the 110 relevant entities it
recovered, 109 were sitting in generation 0's own candidate pool, ranked below the
budget. **Evolution's entire measured contribution on this collection is re-ranking.**

## 4. What that means

1. **Retrieval is not the bottleneck; ranking is.** Twelve pre-feedback queries narrow
   476,790 entities to a median 4,850 -- about 1% of the collection -- containing 97.8%
   of the answers. The remaining task is ordering ~4,850 candidates so that ~22 answers
   surface within 1,000 judgments.

2. **"Evolutionary search" is doing iterative re-ranking under judged feedback**, not
   search over a candidate space. That is a more accurate description of the algorithm
   than the name suggests, and it should be stated rather than left implicit.

3. **It explains the four elite-selection nulls.** If the job is re-ranking a pool that
   is already almost complete, which queries survive matters far less than how the
   fused ranking is assembled. That is consistent with arm A, the tiebreak test, Lane
   A's global-elite null, and the `fitness_mode` ablation all moving turnover and not
   recall.

4. **It locates the remaining headroom.** At budget 1,000 the method reaches 86.33%
   while 97.8% is reachable. Roughly **11.5 points sit in the reachable pool, unjudged,
   purely because of ranking** -- recoverable in principle without writing a single new
   query. Better allocation over the existing population is where the next gain is.

## Caveats

This is a TRQA property, not a general one. 97.8% reachability follows from this
collection's structure: ~22 relevant entities among 476,790, each with ~6.89 passages
and strong lexical signal. On PubMed, with 451-1,840 relevant per question, 12 queries
would not come close, which is consistent with consensus allocation reversing sign
there (Lane B: +2.0 at 250, -1.6 at 4,000). The density account and this result are
the same story seen from two ends.

Saturation still limits the comparison: 9-23 of 50 pairs tie depending on budget, and
the informative region is k<=400.

Reproduce (free):
`scripts/trqa/replay_gen0_static.py --subset collections/trqa/main50_ids.txt
 --gen0-dir collections/trqa/gen0_main50 --against main_campaign --baselines <json>`
