# Is the adaptive generation-0 rule just another tuned constant?

`scripts/trqa/replay_adaptive_gen0.py`, **no API calls**. Aggregates only.
**No TRQA content here.**

## The objection

`RESULTS_trqa_starvation.md` proposed ending generation 0 at **k=3 positives**
instead of a fixed allowance. But k=3 was read off 50 TRQA campaigns whose answer
sets are 4–50 entities at 0.005% density. On a collection with far more or far
fewer relevant documents, k=3 might be the wrong number — in which case nothing has
been fixed, and one collection-specific constant has been swapped for another.

Three checks, all free.

## The rule has two conditions, and neither reads the answer set

```
positives >= k        fills the excerpt slots. EXCERPT_CAP is 6 (evolve.py:544),
                      so this is a property of the PROMPT: an LLM needs a few
                      examples of relevant text whether the answer set is 4
                      documents or 4,000.
judgments >= c*pop    gives select_elites something to rank. Where positives are
                      cheap, k is reached before any query has been tried enough
                      for "N new in M judgments" to separate them.
```

Two conditions because the breeder's two starvation channels **do not scale
together**. The constant being *replaced* — a flat generation-0 allowance — is the
one that encodes a density assumption.

## 1. Sensitivity: is there a cliff at k=3?

TRQA `main_campaign`, 50 campaigns, population 12, generation-0 hit rate 6.86%.
The allowance is 125, not 100: 100 search judgments plus the amplify step's 25.

```
  k  c  median stop    mean   p90  % capped  % freed  0-positive
  1  0            6    15.0    43       2.0     87.6         2.0
  2  0           17    28.9    77       4.0     76.5         2.0
  3  0           30    44.1   113      10.0     64.3         2.0
  3  2           30    49.1   113      10.0     60.4         2.0
  4  0           44    53.6   125      18.0     56.7         2.0
  5  0           54    63.2   125      22.0     49.0         2.0
  6  0           70    74.9   125      38.0     39.7         2.0
```

**No cliff.** The stop point is smooth and monotone in k (6, 17, 30, 44, 54, 70),
and so is the only thing that actually trades off: `% capped`, the campaigns that
never reach k and keep the full allowance (2, 4, 10, 18, 22, 38%). There is no peak
to overfit to — k picks a point on a monotone curve between *budget freed* and
*campaigns that get no saving*. k=2 and k=3 are both defensible; k=6 is not.

## 2. Tuning split: main50 is the evaluation set

Choosing a constant on `main_campaign` would un-hold-out the headline, since those
50 were drawn from the 880 queries never used for tuning. The 20 bake-off queries
are the legitimate tuning set (population 6, hit rate 4.95%):

```
  k  c  median stop    mean   p90  % capped  % freed
  2  0           33    50.5   131      10.0     64.7
  3  0           48    66.3   151      25.0     54.4
  4  0           70    80.8   151      30.0     44.6
```

Same shape, same absence of a cliff, so k chosen there is the k chosen here. The
evaluation set behaves **better** than the tuning set at every k (30 vs 48 median
stop, 10% vs 25% capped), which is the safe direction for a constant to move.

## 3. Transfer: an 860x density difference

The SEC campaigns are the same loop on 129 relevant filings in 3,000 — **4.30%
density against TRQA's 0.005%**, and a measured generation-0 hit rate of 23.31%
against 6.86%.

```
  k  c  median stop    mean   p90  % capped  % freed  0-positive
  1  0            3     3.0     3       0.0     97.7         0.0
  3  0           10    10.0    10       0.0     92.5         0.0
  3  2           12    12.0    12       0.0     91.0         0.0
  3  3           18    18.0    18       0.0     86.5         0.0
  6  0           16    16.0    16       0.0     88.0         0.0
```

**k=3 costs 10 judgments on SEC and 30 on TRQA.** That 3x difference is the rule
working, not failing: the same instruction — *breed once you have three examples* —
absorbs the density gap by itself, and nothing about k had to change. A fixed
allowance is what fails to transfer, and in the expensive direction: on SEC it
spends 125 judgments to buy what 10 buys.

**The second condition does exactly what it was added for.** On SEC, k=3 alone
stops at 10 judgments over a population of 6 — fewer than two tries per query, so
`select_elites` would be ranking near-ties. `c=2` raises it to 12 and `c=3` to 18.
On TRQA the same condition barely moves anything (30 → 36) because k binds first.
Dormant where it should be dormant, active where positives are cheap.

Zero SEC campaigns hit the cap or reach the stop with nothing to breed from.

## What this does and does not establish

**Does:** the rule is not a tuned constant. Its behaviour is smooth in k, the same
k is selected on the tuning set as on the evaluation set, and it transfers across an
860x density difference without adjustment.

**Does not:** that freeing 60% of generation 0 improves recall. The stopping point
is exact arithmetic on logged judgment order; the recall consequence is not, because
the breeding that would follow an early stop appears in no log. That is the same
blindness that limited `RESULTS_trqa_sweep2.md`, and the live run is still the only
honest test of it.
