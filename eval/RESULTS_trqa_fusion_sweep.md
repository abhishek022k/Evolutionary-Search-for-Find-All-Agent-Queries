# How should ~59 rankings be combined? Mostly: the way we already do.

`scripts/trqa/replay_fusion_sweep.py`, 50 held-out campaigns, **no API calls**.
Aggregates only. 20 variants; the per-campaign rankings are cached so later
variants cost seconds.

## Why

Archive fusion made the consensus step fuse a median of **59** rankings instead of
12. Every constant in that step was chosen when it fused far fewer, and none had
been revisited. Five knobs, all free to sweep because they are scoring functions
over the same cached rankings.

## Result

```
           variant     100     200     400     600     800    1000   d@400   p@400  d@1000  p@1000
     archive k0=60   47.39   63.06   76.10   82.85   86.62   89.02   +0.00  1.0000   +0.00  1.0000
      archive k0=5   46.96   62.00   73.90   80.85   84.41   87.25   -2.19  0.0192   -1.77  0.0003
     archive k0=10   47.69   62.53   74.66   81.52   85.11   87.68   -1.44  0.0639   -1.35  0.0023
     archive k0=20   48.28   63.16   75.37   82.22   85.76   88.24   -0.73  0.1153   -0.78  0.0063
    archive k0=120   47.83   62.98   76.12   83.52   86.72   89.97   +0.02  0.4807   +0.94  0.0020
    archive k0=300   47.79   62.50   76.62   83.58   87.62   89.91   +0.52  0.1892   +0.88  0.0768
   archive k0=1000   48.43   61.08   76.55   83.70   87.36   89.87   +0.45  1.0000   +0.85  0.0309
   archive k0=3000   48.32   61.75   75.42   83.88   87.21   90.00   -0.68  0.5966   +0.98  0.1671
  archive k0=10000   47.11   61.10   74.65   83.17   86.90   89.88   -1.44  0.2962   +0.86  0.3833
        votes^0.25   48.58   63.70   76.86   83.30   86.82   89.60   +0.77  0.0352   +0.57  0.0703
         votes^0.5   48.79   63.75   76.85   83.29   87.15   90.01   +0.75  0.0768   +0.99  0.0654
         votes^1.0   48.94   64.23   77.12   83.82   87.68   90.07   +1.02  0.0192   +1.05  0.1460
     ballot top-50   45.74   58.34   69.72   74.63   77.85   80.48   -6.37  0.0000   -8.54  0.0000
    ballot top-100   45.93   60.19   71.94   78.70   81.74   84.66   -4.15  0.0000   -4.36  0.0000
    ballot top-200   46.25   61.05   73.40   80.19   83.52   86.47   -2.70  0.0000   -2.55  0.0000
    ballot top-500   47.57   62.64   74.86   82.43   85.17   88.23   -1.23  0.0129   -0.79  0.0923
        pure votes   47.18   60.85   74.49   83.16   86.94   89.83   -1.60  0.2153   +0.81  0.3833
   branch-balanced   46.09   61.06   74.35   81.16   85.75   88.84   -1.75  0.0023   -0.19  0.4807
       dedup exact   46.90   62.76   75.53   82.97   86.39   89.14   -0.57  1.0000   +0.12  0.7266
        dedup near   46.98   62.27   75.15   83.03   86.42   89.20   -0.95  0.3323   +0.18  1.0000
```

## Findings

**`k0=60` was well chosen.** Every smaller value is significantly worse
(k0=5: -1.77 at k=1,000, p=0.0003; the trend is monotone through k0=20). Larger
values buy about +0.9 at k=1,000 and nothing at k=400. There is no free recall in
this constant, which is a mildly surprising vindication of a default imported from
a setting that fused two or three rankings rather than 59.

**Truncating ballots is badly harmful, and I predicted the opposite.** The
hypothesis was that with 59 voters each query's deep tail is noise voting on
everything. It is not: top-50 costs **-8.54** at k=1,000 (p<0.0001) and the damage
is monotone in how much is cut. Broad, low-rank agreement across many queries is
carrying real signal. This is the clearest result in the sweep and it is a negative
one about an idea of mine.

**Branch balancing hurts** at k=400 (-1.75, p=0.0023), so the archive's drift
toward exact-heavy queries (35.1% -> 39.6% across generations) is not a defect to
correct.

**Duplicates cost nothing.** Both exact-text dedup and near-duplicate cluster
down-weighting are nulls, so the 6.5% literal duplicates in the archive are
harmless.

**The one candidate is `votes^1.0`.** Score multiplied by vote count is positive at
every budget by about the same amount -- **+1.55 / +1.17 / +1.02 / +0.97 / +1.06 /
+1.05** -- which is more persuasive than its p-value (0.0192 at k=400). Note it
beats `pure votes` by 2.6 points at k=400: the *product* of RRF score and vote
count helps, vote count *replacing* score does not. Both signals carry information,
which is consistent with the measured vote-count spread (1 vote 0.05% relevant,
7 votes 17.00%) and with why `min_votes` as a hard threshold was a null.

## What to believe

Very little of this, yet. **20 variants swept over 50 campaigns that have been
mined repeatedly.** A Bonferroni threshold would be 0.05/20 = 0.0025, which
`votes^1.0` does not meet at either budget. What survives that bar are the
negatives: ballot truncation (p<0.0001) and small k0 (p=0.0003), both of which
confirm the current configuration rather than improve on it.

`votes^1.0` is a **hypothesis worth one confirmation**, and the honest place to
confirm it is the 40 held-out ids that no live run has touched -- not this sweep,
and not another pass over the same 50.
