# TRQA — the step-3 bundle re-tested at n=20, and where the method now stands

Run 2026-11-29. Two arms over the 20 bake-off queries, Sonnet, budget 1,000,
oracle judge. $2.86. **No TRQA content here.**

Both arms use entity aggregation and the corrected `exact` branch guidance. The
treatment adds the step-3 bundle: the question seeded verbatim on `bm25` and
`embedding`, the dedicated generation-0 prompt, the recency elite tiebreak, and
branch-yield plus budget shown to the breeder. Arm settings are recorded in each
`summary.json` as `config_overrides`.

## 1. The bundle is not distinguishable from the control, at any budget

```
budget   control   treat     diff   treat wins   ties       p
   100    0.3336  0.3427  +0.0091       9/17       3   1.0000
   200    0.5232  0.5509  +0.0277      10/16       4   0.4545
   300    0.6369  0.6490  +0.0120       6/13       7   1.0000
   500    0.7974  0.8000  +0.0026       6/11       9   1.0000
  1000    0.8980  0.9213  +0.0233        3/5      15   1.0000
```

Ahead in the mean everywhere, significant nowhere. The five rows come from the
same two runs, so their agreement is not five pieces of evidence.

**This supersedes the n=5 result**, which put the bundle at -0.047 and read as a
clear loss. Both readings were inside the noise; n=5 simply could not resolve a
difference this size. The bundle stays **off** -- not because it loses, but
because it does not demonstrably win and carries three pieces of machinery. All
of it remains implemented and gated for a larger re-test.

## 2. Against the baselines, the method now ties

Baselines recomputed per query with the same aggregation, from raw passage
rankings (the engine's own aggregation is disabled for that computation, or the
baseline would be aggregated twice).

```
budget      bm25    dense     RRF   control   treatment
   100    0.3692   0.2873  0.3940    0.3336      0.3427
   200    0.5665   0.4576  0.5438    0.5232      0.5509
   300    0.6613   0.5567  0.6682    0.6369      0.6490
   500    0.7594   0.6841  0.8087    0.7974      0.8000
  1000    0.8624   0.7807  0.8776    0.8980      0.9213
```

Paired against RRF, control:

```
budget      RRF      evo     diff   evo wins   RRF   ties   sign p
   100   0.3940   0.3336  -0.0603          4    10      6   0.1796
   200   0.5438   0.5232  -0.0207          7    10      3   0.6291
   300   0.6682   0.6369  -0.0313          6    11      3   0.3323
   500   0.8087   0.7974  -0.0113          5     5     10   1.0000
  1000   0.8776   0.8980  +0.0204          5     5     10   1.0000
```

**Evolution is statistically indistinguishable from RRF at every budget.** Behind
on the means below 500, ahead at 1,000, significant nowhere.

A caution about the +0.0204 at budget 1,000: it is a *mean*. The paired record is
5-5 with 10 ties, and for the treatment arm the larger mean (+0.0437) comes with a
**losing** paired record of 4-5. A few large wins are carrying the average while
the median query is unchanged. The mean on its own would have been reported as
"we beat the baseline", and it does not support that.

## 3. What did improve, and it is the thing that was broken

The original finding was that the method was **significantly worse than RRF at low
budget** -- the opening population retrieved far less than simply handing the
question to a retriever.

```
                               k=100 vs RRF        verdict
first-occurrence, Haiku gen0     -0.1485   p=0.0044   significantly worse
aggregation, Sonnet gen0         -0.0603   p=0.1796   no longer distinguishable
```

**0.088 of the opening deficit is closed and the loss is no longer significant.**
That came from entity aggregation and from letting Sonnet write generation 0 --
not from the step-3 bundle, which was aimed at the same problem and did not move
it.

## 4. Measurement, honestly

Ten of twenty queries tie at budget 1,000 because both arms saturate; TRQA answer
sets are 4-50 entities (median 20) and 1,000 judgments is ~50x the median. Every
comparison at that budget is therefore low-powered, which is why the whole curve
is reported rather than one point. The informative region is k<=300, and there the
method is behind on the mean.

n=20 with 10 ties leaves little resolution. A 100-query campaign roughly halves
the standard error and is the next thing worth paying for.

## Standing

Adopted: **Sonnet breeder, Sonnet-written generation 0, entity aggregation on,
corrected exact guidance.** Seeding, recency tiebreak and progress signals are
implemented and off.

Lane C spend to date **$5.3361**.
