# TRQA — does the breeder's own generation 0 help?

Run 2026-11-28. **No TRQA content here.**

## What was tested

The bake-off held gen0 fixed at Haiku's for both arms, so Sonnet had never written
an opening query. This run gives Sonnet its own gen0 on **5 queries selected
because evolution lost on them**, budget 1,000, everything else unchanged.

One variable moves: **who writes generation 0.** This is *not* the separate
proposal to seed gen0 with the question text, which remains untested.

## Result

```
query        rel    BM25     RRF  haiku g0  sonnet g0   delta
1053_TE       35   0.743   0.686     0.657      0.686  +0.029
1145_DCV      43   0.907   0.884     0.791      0.884  +0.093
1165_WMC       8   0.000   0.375     0.250      0.375  +0.125
235_CFE       12   0.917   0.917     0.667      0.750  +0.083
962_Socks     20   0.950   0.950     0.750      0.700  -0.050
MEAN               0.703   0.762     0.623      0.679  +0.056
```

Curve, mean over the 5:

```
     k     BM25      RRF  haiku g0  sonnet g0
   100    0.240    0.251     0.043      0.174
   200    0.340    0.311     0.163      0.247
   300    0.422    0.414     0.241      0.328
   500    0.618    0.570     0.366      0.500
  1000    0.703    0.762     0.623      0.679
```

Cost: 34 calls, **$0.2913**, 211 s.

## Reading it

**The opening is four times better.** At k=100 — where no breeding has happened
and the number measures gen0 alone — Sonnet's openers score **0.174 against
Haiku's 0.043**. That is the largest single effect measured in this lane and it
confirms gen0 was the binding problem. It also means the bake-off's Sonnet margin
was a floor: it was measured with Sonnet's hands tied.

**It is not enough.** Sonnet's gen0 still opens below both baselines at k=100
(0.174 vs BM25 0.240, RRF 0.251) and finishes below both at k=1,000 (0.679 vs
0.703 and 0.762). Four of five queries improved, one got worse.

## Three reasons not to count this as a win yet

1. **The 5 were selected for being our worst.** Regression to the mean predicts
   improvement on re-run regardless of what changed. This is the single biggest
   threat to the +0.056.
2. **Run-to-run variance has never been measured.** The breeder samples; two runs
   of identical configuration will differ. Without that number, +0.056 cannot be
   distinguished from noise.
3. **n=5.** Four wins of five is p = 0.375 by sign test — no significance.

## The control that settles it

Re-run the same 5 with the same configuration and a fresh gen0 (~$0.29). The
spread between two identical-configuration runs *is* the noise floor. If it is
comparable to 0.056, this result says nothing; if it is much smaller, the gen0
author effect is real.

That control is owed before any of this reaches the report, and it is owed
independently anyway — **every number in this lane is currently a single sample.**
