# Does a cheap generation 0 starve the breeder?

`scripts/trqa/replay_starvation.py`, 50 held-out campaigns, **no API calls**.
Aggregates only. **No TRQA content here.**

## Why

`RESULTS_trqa_sweep2.md` found that back-loading `generation_allowance` is worth
**+9.55 recall at k=100** — in replay, which holds the archive fixed at what a run
spending 100 judgments in generation 0 actually bred. A live back-loaded run enters
generation 1 having spent 20 judgments at a ~7% hit rate. The replay is blind to
what that does to breeding, by construction, so the finding was registered as a
hypothesis with a named failure mode rather than a result.

`breeder.py:89` `build_prompt` shows there are **two** channels, not one:

| channel | what it is |
| --- | --- |
| `found_excerpts` | `evolve.py:544` passes up to **6** excerpts of text judged relevant. Starve it and the breeder loses its in-domain vocabulary. |
| fitness signal | every elite and dropped query renders as `-> N new in M judgments`. Spread 20 judgments over 12 queries and nearly all read `0 new in 1`, which tells the breeder nothing **and** leaves `select_elites` (`evolve.py:466`) picking among ties. |

## 1. Observational: does bred-query quality track what was available?

290 (campaign, generation) breeding events. Quality is **realized precision**,
`(new_found + rediscovered) / judgments_spent` — not `new_found`, which
`RESULTS_trqa_fitness_ablation.md` showed collapses through judgment *order*.

```
  positives before     n  bred prec  gen0 prec    lift  mean gen  excerpts
               0-2    11       1.80       0.82   +0.98      2.45      0.82
               3-5    31       5.78       2.71   +3.07      2.48      3.35
              6-10    44       9.98       5.66   +4.32      2.59      4.93
             11-20   118      14.37       7.35   +7.02      3.53      4.59
               21+    86      23.88      12.56  +11.32      4.14      4.56
```

The raw gradient is 13x, but `gen0 prec` — the campaign's own pre-breeding quality —
moves almost in lockstep, so most of it is difficulty, not starvation. Controlling
for it and for generation:

```
OLS  prec ~ pos_before  + generation dummies + gen0_prec   +0.00154  (se 0.00146, t +1.05)
OLS  prec ~ n_excerpts  + generation dummies + gen0_prec   -0.00144  (se 0.00473, t -0.30)
FE   prec ~ pos_before  + gen dummies + campaign dummies   +0.00411  (se 0.00282, t +1.46)
FE   prec ~ n_excerpts  + gen dummies + campaign dummies   -0.00640  (se 0.00541, t -1.18)
```

Nothing is significant, and the excerpt channel — the one with a clear causal story —
is **signed the wrong way** in both specifications.

**The bias runs toward finding starvation, which makes the null stronger.** Realized
precision counts `rediscovered`, and a campaign that has already found more entities
rediscovers more mechanically. So `pos_before` inflates the outcome through a route
that has nothing to do with breeding, and even with that help the coefficient is
1.05 standard errors from zero.

Where the starved cell can be observed directly, breeding still worked. The 5
campaigns whose generation 0 produced ≤2 positives bred at **3.82%** against their
own generation-0 **1.40%** — the same ~2.7x lift the other 45 got (15.51% against
8.62%). n=5, descriptive only.

## 2. Exact: what a truncated generation 0 would actually hand the breeder

Not an extrapolation. Consensus allocation judges strictly top-down a fused ranking,
and generation 0's fusion is the same 12 queries whatever the schedule, so a
back-loaded run's first 20 judgments are **literally the first 20 rows** of
`judgments.jsonl`. The budget-prefix property, one level in.

```
 gen-0 budget  positives  excerpts  queries with  campaigns with
                (median)      of 6    a positive     0 positives
           20        2.0       2.0           1.0              11
           40        3.0       3.0           3.0               5
           60        5.0       5.0           4.0               4
          100        7.0       6.0           5.0               1
```

**This is the real finding, and it kills the fixed schedule.** At 20 judgments,
**11 of 50 campaigns find nothing at all** — `found_this_gen or ledger.found()`
resolves to empty, the prompt loses its excerpt section entirely, and every query
reads `0 new`. The breeder writes generation 1 blind. One campaign in 50 is in that
state under the current schedule; hard back-loading puts 22% there.

The median campaign is nearly as bad in the second channel: **one** query of twelve
has a positive to be ranked on.

Note also that selection is *already* mostly uninformative — at a full 150-judgment
generation only 1.79–2.92 of 13 live queries have `new_found > 0` (13.8–22.5%). So
cutting spend does not destroy a signal that was ever sharp; it destroys the little
that exists exactly when the population is largest.

## 3. What to do instead: make generation 0 adaptive

The fixed schedule is answering the wrong question. Generation 0 should spend until
it has something to breed from, not a number chosen in advance — and that is
**label-free in the sense that matters**: it reads the judge's own returns, which
the ledger already exposes, not the answer key.

Judgments needed to reach k positives in generation 0:

```
 stop after k positives  median judgments    mean    p90  capped at 100
                      1                 6    15.0     43              1
                      2                17    28.4     77              2
                      3                30    41.4    100              8
                      4                44    49.3    100             10
                      5                54    57.5    100             14
```

**`k=3`, cap 100** is the candidate. The median campaign spends **30** instead of
the 125 a generation 0 actually costs (100 search plus the amplify step's 25) and
releases ~95 judgments into the generations where the archive is large —
which is most of what back-loading was buying. The 8 campaigns that cannot reach 3
positives keep the full 100 and are never starved below where they are today, so the
22% blind-breeding case does not arise.

It is strictly better than any fixed schedule for the same reason adaptive anything
is: it spends little where generation 0 is productive and a lot where it is not, and
a fixed number cannot do both.

`RESULTS_trqa_adaptive_gen0.md` tests whether `k` is a tuned constant in disguise.

## Status

Section 1 is observational and confounded; it is reported as a bound, not a result.
Section 2 is exact arithmetic on the logged judgment order and is the basis for
rejecting the hard back-loaded schedule. Section 3 is a **proposal**, not yet
measured: the replay for it is free (the gen-0 judgment stream fixes the stopping
point, and the cached rankings fix what the freed budget buys), but the breeding it
implies is different from anything in the logs, so the same blindness that limited
`RESULTS_trqa_sweep2.md` applies to its recall estimate. The live confirmation
remains the only honest test.
