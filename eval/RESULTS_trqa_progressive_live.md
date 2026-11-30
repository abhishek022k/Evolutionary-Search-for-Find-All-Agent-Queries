# Archive fusion, live: `fuse_population="archive"` on 10 campaigns

`run_id=progressive_n10`. **$0.8813 over 60 breeding calls, 0 breeder fallbacks.**
10 of the frozen main50 ids, cached generation 0 shared with `main_campaign`, every
other setting the adopted config. Paired against `main_campaign`'s existing
judgments on the same ids, so no control run was paid for.

## Why this run exists

`RESULTS_trqa_archive_fusion.md` measured archive fusion by REPLAY, with the
archive frozen at what the real run bred. That leaves one thing unmeasured: a run
that allocated judgments this way would breed different queries, and the replay
cannot see it. This is the online form -- `fuse_population="archive"`, implemented
in the TRQA subclass -- under real breeding.

## Integrity checks

```
                 voters fused per generation (mean over 10 campaigns)
  main_campaign   12  12.0  12.0  12.0  12.0  12.0  12.0
progressive_n10   12  18.6  27.5  36.2  44.9  53.5  61.7
```

The archive accumulates as designed and reaches 61.7 voters by generation 6
against the live population's flat 12. Breeder fallbacks 0, so no campaign was
topped up by the stub filler. All 10 ran the full 7 generations and spent the
full 1,000 judgments.

## Result

```
 budget  evolution  progressive    diff  wins loss ties  sign p     RRF
    100      37.90        37.90   +0.00     0    0   10  1.0000   38.68
    200      60.51        63.86   +3.35     6    4    0  0.7539   57.92
    400      74.50        77.10   +2.60     5    1    4  0.2188   72.29
    600      83.63        85.62   +1.99     6    1    3  0.1250   77.71
    800      88.49        88.51   +0.02     3    3    4  1.0000   84.29
   1000      91.12        92.37   +1.25     4    2    4  0.6875   87.87
```

The k=100 tie on all 10 is by construction: generation 0 is the shared cached
population and nothing has been dropped yet, so both arms are the same algorithm.

Against the offline prediction, same contrast (progressive minus evolution):

```
 budget   live n10   replay n10   replay n50
    100      +0.00        +0.00        +0.00
    200      +3.35        +1.22        +0.43
    400      +2.60        +5.59        +2.77
    600      +1.99        +3.24        +4.31
    800      +0.02        +1.74        +3.36
   1000      +1.25        +0.86        +2.47
```

## What this does and does not establish

**Establishes:** the mechanism survives real breeding. The direction is positive at
five of six budgets and negative at none, and the magnitudes sit inside the range
the replay predicted on the same ten ids. The implementation does what it claims --
archive grows, elites still breed, no fallbacks.

**Does not establish:** significance. At n=10 the MDE is roughly 14 recall points
and nothing here approaches it; every sign test is null and was expected to be.
This was registered before the run as a mechanism check, not a test.

**A selection artifact worth stating.** These are the first 10 of the frozen 50 and
they are easier than the set as a whole: evolution reaches **91.12** at k=1,000 on
these 10 against **86.33** on all 50. With less headroom the gain has less room to
show, which is the most likely reason the live gaps run below the replay's n=50
figures at k>=600.

The defensible claim therefore remains the 50-campaign replay (+2.47 to +4.31 from
k=400, p <= 0.005). This run's contribution is that the online implementation
behaves as modelled and the sign holds when breeding is free to react.

## Next

A live arm on the remaining 40 ids would cost roughly $3.50 and bring n to 50,
where the replay's effect size is detectable. That is the run that would convert
this from a mechanism check into a result.
