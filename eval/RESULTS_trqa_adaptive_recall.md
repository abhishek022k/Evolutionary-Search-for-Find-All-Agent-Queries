# What the freed budget is worth, and where hard back-loading's gain came from

`scripts/trqa/replay_adaptive_recall.py`, 50 held-out campaigns, **no API calls**.
Reuses the fusion-sweep pickle. Aggregates only. **No TRQA content here.**

## Setup

`RESULTS_trqa_starvation.md` rejected the fixed back-loaded schedule — at 20
judgments, 22% of campaigns hand generation 1 **zero positives** — and proposed
ending generation 0 on evidence instead: stop at k positives, capped. This measures
what that is worth in recall.

The stop is computed on **this replay's own generation-0 fused order**, not on the
logged run's: the replay walks its own list and stops on the k-th relevant entity.
That is exactly the information the live loop has, since the judge returns
relevant/not for every entity it pays for. It reads no answer key for an entity it
has not paid to judge.

Two risk columns are reported beside recall, because a rule that buys recall by
starving the breeder is the thing we just rejected: **`blind`** is the share of
campaigns handing over with zero positives, **`<3`** the share handing over with
fewer than three — half the excerpt slots (`EXCERPT_CAP` 6, `evolve.py:544`) empty.

## Result

```
                 arm   gen0  blind   <3     100     200     400    1000   d@100   p@100   d@400   p@400
  current  100/150*6    100      2   16   35.12   52.82   71.60   88.80   +0.00  1.0000   +0.00  1.0000
         back-loaded     40     10   40   40.00   58.61   72.79   89.02   +4.87  0.0003   +1.19  0.3616
    hard back-loaded     20     22   60   44.67   59.34   74.04   89.02   +9.54  0.0000   +2.44  0.0351

        adaptive k=1      6      2  100   39.69   56.36   72.90   88.80   +4.57  0.0003   +1.30  0.1686
        adaptive k=3     30      2   16   38.83   55.04   72.23   88.80   +3.70  0.0014   +0.63  0.6476
  adaptive k=3 cap60     30      8   26   40.12   55.04   72.81   88.80   +5.00  0.0002   +1.21  0.1516
  adaptive k=3 cap20     20     22   60   40.00   56.36   72.80   89.02   +4.87  0.0003   +1.20  0.2295

       k=1 +backload      6      2  100   43.22   59.72   74.26   89.02   +8.10  0.0000   +2.66  0.0135
       k=2 +backload     17      2  100   42.71   59.73   74.15   89.02   +7.58  0.0000   +2.55  0.0351
       k=3 +backload     30      2   16   41.27   58.71   73.74   89.02   +6.15  0.0000   +2.13  0.0351
 k=3 cap60 +backload     30      8   26   42.57   59.18   73.98   89.02   +7.44  0.0000   +2.38  0.0410
       k=4 +backload     44      2   16   40.80   58.28   73.74   89.02   +5.68  0.0001   +2.13  0.0351

full archive (bound)      -      -    -   47.39   63.06   76.10   89.02
    evolution (paid)      -      -    -   35.12   52.39   68.83   86.33
```

## 1. Hard back-loading's +9.54 was never a generation-0 effect

`adaptive k=3 cap20` spends **at most 20** judgments in generation 0, the same as
`hard back-loaded`, and carries the identical risk profile (22% blind, 60% under
three). It gains **+4.87**, about half.

So roughly half of hard back-loading's advantage comes from what it does to
generations **1 and 2** — 60 and 110 judgments against a flat ~163 — pushing budget
into generations 4-6 where the archive is largest. That half is nearly free of
starvation risk: `evolve.py:544` falls back to `ledger.found()`, so once generation
0 has found anything at all the excerpt slots stay filled whatever a later
generation spends. The dangerous starving and the profitable starving are
**different generations**, and the fixed schedule conflated them.

## 2. Separating them recovers most of the gain at the status quo's risk

**`k=3 +backload`** — stop generation 0 at 3 positives (cap 100), back-load the
remainder — gives **+6.15 at k=100 (p<0.0001)** and **+2.13 at k=400 (p=0.0351)**
at **2% blind and 16% under three: exactly the current schedule's risk profile.**
It is not a tradeoff against today's configuration; it is strictly better on recall
at identical exposure.

The frontier above it costs safety for recall in a legible way: `k=1 +backload`
reaches +8.10, 85% of hard back-loading's gain, still at 2% blind, but hands the
breeder 1-2 excerpts in **every** campaign. `k=3 cap60 +backload` reaches +7.44 at
8% blind. Which point to take is a judgment about how much the excerpt channel
matters, and `RESULTS_trqa_starvation.md` could not measure that — its regression
was a null with the bias pointing the wrong way.

**The conservative reading is `k=3 +backload`**: it is the only arm that improves on
the current schedule without increasing either risk column by a single campaign.

## 3. At the headline budget this is worth nothing

Every arm converges to 88.80-89.02 at k=1,000, against the current 88.80. **+0.22
at best.** TRQA answer sets are 4-50 entities, so 1,000 judgments is far past what
most queries need and the schedule has stopped mattering long before then.

This is a result about **budget efficiency at small k**, which is the regime a
realistic agent operates in, not about the headline number. Stated plainly because
the k=100 column is where every one of these arms looks impressive and the k=1,000
column is where the project's main claim lives.

## Status

Hypothesis, not result, and now from a sweep with **fourteen arms** over the same 50
campaigns — the multiple-comparisons warning in `RESULTS_trqa_fusion_sweep.md`
applies with more force, not less.

The frozen-archive caveat is also unchanged and is the binding one: an early stop
would change what the breeder writes, and no log contains that counterfactual.
Section 1 is the exception — it compares two arms that both spend ≤20 judgments in
generation 0, so the archive is equally wrong for both and the *decomposition*
survives even though the levels do not.

The live confirmation is a run with `k=3 +backload` on the 10 `progressive_n10` ids,
paired against a campaign already paid for.
