# TRQA — the `fitness_mode` ablation: the predicted pathology did not fire,
# and a different one did

Run 2026-11-29. 25 of the 50 held-out main queries, Sonnet, budget 1,000, oracle
judge. $2.1813, 0 breeder fallbacks. **No TRQA content here.**

Treatment is `--fitness-mode raw` against the adopted configuration. The control is
the main campaign itself: same queries, same config, same commit (`evolve.py`,
`breeder.py` and `trqa_loop.py` byte-identical), and **the same cached generation 0**,
so fitness is the only variable. Generation 0 spends the first 100 judgments, which
is why both arms are identical at k=100 — that row is a setup check, not a result.

## 1. Recall: no detectable difference

```
budget   control    raw     diff   wins  loss  ties   sign p     RRF   raw-RRF
   100     40.13   40.13   +0.00      0     0    25   1.0000   36.28    +3.85
   200     56.48   57.12   +0.64      9     6    10   0.6072   49.80    +7.32
   400     72.11   71.73   -0.38      9     8     8   1.0000   64.15    +7.58
   600     77.73   79.55   +1.82      8     7    10   1.0000   69.89    +9.66
   800     81.32   85.58   +4.26     11     3    11   0.0574   75.70    +9.88
  1000     84.86   88.21   +3.34      9     5    11   0.4240   77.87   +10.34
```

**At n=25 with a shared generation 0 the paired test resolves about 9 recall points
at 80% power.** Every observed difference is below that, so this is *underpowered*,
not null, and the +4.26 at 800 (p=0.0574, one of six budgets) is not a finding.
Nothing here says raw fitness is better. It says the predicted collapse is absent.

The prediction being tested came from the SEC pilot, which warned it had not been
validated: *"these smoke tests show only that fitness values and elite picks diverge,
not that outcomes differ. Validate on the full index before reporting any ablation."*
Validated here, on a real index, the outcome does not differ.

## 2. The population-collapse diagnostics ran the wrong way

```
                              control      raw
generations run                  7.04     7.00
generations finding nothing     46.3%    44.6%
gen-0 query holds an elite      48.1%    37.3%
  ...in a dry generation        35.9%    19.5%
elite set changed               73.0%    89.3%
budget after last find          31.4%    31.0%
```

Raw fitness was supposed to freeze the population. It **turned it over more** (89.3%
vs 73.0%) and left generation-0 queries holding elite slots **less** often (19.5% vs
35.9% in generations that found nothing). These are proportions over ~175 generation
observations, not 25 query means, which is why they resolve where recall does not.

## 3. Why — novelty fitness is uninformative at this budget

Fitness values, over live queries (those that spent judgments; exhausted queries are
culled before selection):

```
arm                   fitness == 0   all-zero branch   any exact tie
novelty (control)            82.8%             64.7%           64.7%
                       (1451/1753)         (291/450)       (291/450)
raw (treatment)              31.2%             12.6%           14.3%
                        (541/1734)          (57/454)        (65/454)
```

Under novelty fitness **82.8% of live queries score exactly 0**, and in **64.7% of
branch selections every candidate scores 0**. The two right-hand columns are the same
291 groups: every exact tie in the control is an all-zero tie. When that happens
`select_elites()` falls through to `q.query_id` ascending, and `g0-...` sorts before
`g1...`, so **the oldest query wins by alphabetical accident**.

Raw fitness scores a query that finds nothing new by what it re-surfaces, so it is
rarely 0 and rarely ties. It does not select *better* — it selects *at all*. The
pathology it was supposed to demonstrate is real in principle; it is simply smaller
than the one novelty fitness creates once the budget is large enough to saturate.

This is the same freeze documented earlier at 86% over the bake-off campaigns. The
adopted configuration had already reduced it to 35.9% without targeting it. What is
new is the cause: not immortal queries, but **a selection signal that is absent five
times out of six.**

## 4. What this means for the method

Four independent results now point the same way:

| | result |
|---|---|
| arm A, `elites_per_branch=0` | null |
| `elite_tiebreak_recent` (n=5) | turnover every generation, recall unchanged |
| Lane A, `--elite-mode global` on PubMed | null (84.2 vs 84.1) |
| this ablation, `fitness_mode=raw` | turnover +16 points, recall indistinguishable |

Every intervention on elite selection moves turnover and none of them moves recall.
**The gains in this method did not come from the evolutionary selection machinery.**
They came from entity aggregation and from consensus allocation — both of which
decide *where the judgment budget is spent*, not which queries survive.

That is worth stating plainly rather than leaving implicit. It also predicts that
`elite_tiebreak_recent`, still implemented and off, will not pay: it targets exactly
the 64.7% of selections measured above, and the two arms that already disturb that
tiebreak both failed to move recall.

## Caveats

25 queries, one seed, one collection, and a budget that saturates: TRQA answer sets
are 4-50 entities and 1,000 judgments is ~45x the median, which is why 8-11 of 25
pairs tie at every budget. The recall comparison cannot resolve less than ~9 points
and should not be quoted as evidence of equivalence beyond that. The diagnostics are
the load-bearing part of this file.

These 25 queries run easier than the full 50 (control 40.13 vs 35.12 at k=100), so
the `raw` column must be read against the paired control, never against the committed
50-query headline.

The other 25 held-out queries are untouched and `--resume` would extend this arm for
about $2.2, bringing the detectable difference to roughly 6 points.

## Standing

Adopted configuration **unchanged**. `fitness_mode` stays `novelty`.

Lane C spend to date **$25.02**.
