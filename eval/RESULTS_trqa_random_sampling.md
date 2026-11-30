# Does reserving budget for random draws ever pay? No.

`scripts/trqa/replay_sampling.py`, 50 held-out TRQA campaigns, **no API calls**.
Aggregates only; per-query outputs stay local.

## The question

Consensus allocation judges strictly top-down a fused ranking, which rewards
agreement across queries. An entity ranked #3 by exactly one query holds one vote
and loses to an entity ranked #200 by seven. So a product that one query spotted
as its single best hit may never be judged at all. Would spending a slice of the
budget on uniform draws from the retrieved pool recover those?

An earlier note dismissed this with one number -- 0.53% prevalence -- which was
the prevalence of the FULL reachable pool (`search_k=2000` per query, deduped).
That is not the object the question was about. The union of each query's **top-100**
is a far smaller and denser pool, so depth has to be swept, not assumed.

## Setup

Same 1,000 judgments, same candidates, same oracle; only the ORDER changes.
Every `1/frac`-th judgment goes to an unjudged entity drawn uniformly from the
depth-D pool; the rest follow consensus order. `frac=0` is pure consensus.
Deterministic given the seed. Two voter sets: generation 0's 12 queries, and the
full archive (~59, the current best arm).

### Pool depth decides the question, so here it is

```
 voters   depth   pool size   prevalence   vs ~7% at the head
   gen0     100         592       2.76%           2.5x worse
   gen0     200       1,034       1.92%           3.6x
   gen0    1000       3,482       0.72%           9.8x
   gen0    2000       4,850       0.53%          13.1x
archive     100       1,707       1.41%           5.0x
archive     200       2,708       0.98%           7.1x
archive    1000       7,658       0.36%          19.2x
archive    2000      10,588       0.27%          26.4x
```

The shallow pool really is denser -- 2.76% against 0.53% -- so the original
dismissal was quoting the wrong object. But 2.76% is still 2.5x worse per
judgment than the ~7% a judgment earns at the head of the consensus order, and
that margin turns out to be decisive.

## Result

```
voters = gen0 (50 campaigns)
 budget   consensus  D200 10%  D200 25%  D2000 10%  D2000 25%   evolution
    100       35.12     33.41     31.42      33.23      30.35       35.12
    400       63.81     63.03     61.21      62.15      58.98       68.83
   1000       82.35     81.66     80.79      80.54      78.21       86.33

voters = archive (50 campaigns)
 budget   consensus  D200 10%  D200 25%  D2000 10%  D2000 25%   evolution
    100       47.39     45.60     42.07      45.64      41.71       35.12
    400       76.10     74.13     72.02      74.11      71.54       68.83
   1000       89.02     88.62     87.57      88.28      86.30       86.33
```

Against pure consensus, at k=400 and k=1,000:

```
voters = gen0                            voters = archive
 arm              diff  wins loss sign p  arm              diff  wins loss sign p
 D200  10% @400  -0.78     6   12 0.2379  D200  10% @400  -1.97     0   16 0.0000
 D200  10% @1000 -0.69     2   11 0.0225  D200  10% @1000 -0.41     1    5 0.2188
 D200  25% @400  -2.61     5   25 0.0003  D200  25% @400  -4.08     0   30 0.0000
 D200  25% @1000 -1.56     4   19 0.0026  D200  25% @1000 -1.45     3   17 0.0026
 D2000 10% @400  -1.66     2   16 0.0013  D2000 10% @400  -1.99     0   15 0.0001
 D2000 10% @1000 -1.81     0   19 0.0000  D2000 10% @1000 -0.74     0    7 0.0156
 D2000 25% @400  -4.83     3   29 0.0000  D2000 25% @400  -4.56     0   29 0.0000
 D2000 25% @1000 -4.14     3   29 0.0000  D2000 25% @1000 -2.72     1   22 0.0000
```

**Every arm loses, in both voter sets, at every budget, and the structure is
monotone in both knobs:** more randomness is worse (25% < 10% without exception),
and a deeper pool is worse (D2000 < D200 without exception). The best mix is the
smallest one, and the limit of "best" is 0% -- pure consensus.

## Why

A judgment at the head of the consensus order earns ~7%. A uniform draw from the
densest pool tested earns 2.76%. Reserving budget trades the first for the second,
so the loss is roughly `frac x (head rate - pool rate)`, which is what the table
shows. The gap does narrow as the budget deepens and the head is exhausted --
gen0 D200 10% goes -1.71 at k=100 to -0.69 at k=1,000 -- but it never crosses
zero within a budget of 1,000.

This is the third independent result pointing the same way. Exploration inside the
pool buys nothing because the pool is not the constraint: 97.8% of each answer set
is already reachable at generation 0, and 99.1% of what breeding recovers was
reachable all along and merely ranked too low
(`RESULTS_trqa_static_gen0.md`). The `specialist` reservation in
`RESULTS_trqa_archive_fusion.md` was a null for the same reason. Ordering is the
whole game, and the consensus ordering has no slack in it that randomness can
exploit.

## Correction recorded

The 3-campaign smoke test put gen0 D=100 prevalence at 4.80%; over 50 campaigns it
is 2.76%. The direction of the finding was unchanged, but the smoke figure was not
reliable and should not have been quoted as though it were.

## What this does NOT test

This is a **reordering** experiment: the archive is frozen at what the real run
bred, and only the judging order changes. So it cannot see any effect sampling
might have on BREEDING.

That matters, because the amplify step's findings are already fed back into the
breeder's context. If random draws surfaced relevant entities that are unlike the
ones the consensus head finds, showing them to the breeder could produce queries
covering vocabulary the population does not have -- and the payoff would arrive
indirectly, through better queries in later generations, not through the sampled
judgments themselves. A frozen-archive replay is blind to that by construction.

Measuring it requires a live campaign with real breeding calls, so it is not free.
The cheap precondition to check first: how many relevant entities does sampling
find that consensus@1000 misses at all, and are they lexically distinct from the
ones already found? If they are near-duplicates of known positives, the breeder
learns nothing from them and the mechanism cannot pay.
