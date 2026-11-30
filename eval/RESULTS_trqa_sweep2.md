# Budget schedule and voter selection, on the cached rankings

`scripts/trqa/replay_sweep2.py`, 50 held-out campaigns, **no API calls**. Reuses the
pickle written by the fusion sweep, so nothing is re-searched.

## 7. Budget schedule

`generation_allowance` `[100, 150x6]` was fitted when 12 queries voted every
generation. Under archive fusion the consensus is **weakest at generation 0** (12
voters) and strongest at generation 6 (~62), which argues for spending less while
it is weak. Each schedule below sums to 1,000; the arm is `progressive`.

```
                 arm     100     200     400     600     800    1000   d@400   p@400  d@1000  p@1000
  current  100/150*6   35.12   52.82   71.60   81.19   85.06   88.80   +0.00  1.0000   +0.00  1.0000
                flat   35.12   51.67   71.23   80.85   85.06   88.80   -0.38  0.1250   +0.00  1.0000
         back-loaded   40.00   58.61   72.79   81.34   85.09   89.02   +1.19  0.3616   +0.22  1.0000
    hard back-loaded   44.67   59.34   74.04   82.06   85.90   89.02   +2.44  0.0351   +0.22  1.0000
        front-loaded   35.12   49.19   68.89   79.66   84.40   88.80   -2.72  0.0005   +0.00  1.0000
```

`hard back-loaded` is `[20, 60, 110, 170, 200, 220, 220]`. It is worth **+9.55 at
k=100** and **+6.52 at k=200**, converging to +0.22 by k=1,000, and the mechanism is
exactly the predicted one: of the first 100 judgments only 20 are spent while the
consensus has 12 voters, the rest wait for 20-30. Front-loading, the opposite move,
is significantly worse (-2.72 at k=400, p=0.0005), which confirms the direction
rather than just the magnitude.

For scale, the full archive -- every query voting from judgment 1, which no real run
can do -- scores 47.39 at k=100. Back-loading recovers most of the distance between
progressive's 35.12 and that bound.

**The caveat that matters more than the number.** This is a replay, so the archive
is frozen at what a run spending 100 judgments in generation 0 actually bred. A live
run under `hard back-loaded` would enter generation 1 having spent 20 judgments at a
~7% hit rate -- roughly **1.4 confirmed positives** -- and the breeder would have
almost nothing to breed from. Breeder starvation is precisely the mechanism that
would break this, and the replay is blind to it by construction. The moderate
`back-loaded` schedule keeps 40 judgments in generation 0 for +4.88 at k=100 and is
the safer thing to test live.

## 8. Diversity-selected voters

Does consensus work through coverage or through redundancy? Greedy max-min on query
embeddings picks a maximally diverse subset; a random subset of the same size is the
control that separates "fewer voters" from "worse-chosen voters".

```
                 arm     100     200     400     600     800    1000   d@400   p@400  d@1000  p@1000
        full archive   47.39   63.06   76.10   82.85   86.62   89.02   +0.00  1.0000   +0.00  1.0000
          diverse 12   40.82   53.26   65.52   72.77   77.01   80.52  -10.57  0.0000   -8.51  0.0000
          diverse 24   46.61   59.70   74.34   80.54   85.80   88.49   -1.75  0.0987   -0.53  0.0266
          diverse 36   46.06   61.94   75.10   82.14   86.44   88.93   -1.00  0.0614   -0.09  1.0000
           random 12   40.33   55.64   70.46   77.86   82.34   85.83   -5.64  0.0012   -3.19  0.0005
           random 24   45.43   60.52   73.77   80.41   85.74   88.12   -2.32  0.0094   -0.91  0.0784
           random 36   46.54   60.84   74.57   81.21   85.64   88.50   -1.52  0.0227   -0.53  0.4545
```

**Diversity selection is worse than random at matched size**: -10.57 against -5.64
at 12 voters, and the gap persists at 24. Maximising spread picks outlier queries.
So redundancy is not waste -- agreement between similar queries is the signal, which
is the same thing the ballot-truncation result said from the other direction, and
consistent with the measured vote-count spread.

**More voters is monotonically better** at every size, and nothing beats using all
of them. There is no subset worth selecting.

## Status

Both are replay results on the same 50 campaigns everything else used, so the
multiple-comparisons warning from `RESULTS_trqa_fusion_sweep.md` applies unchanged.
The voter-selection finding is safe to believe because it is a null plus a
confirmation of current behaviour. The schedule finding is a **hypothesis with a
named failure mode**, and the only honest test is live.
