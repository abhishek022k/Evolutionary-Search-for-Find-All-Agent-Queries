# TRQA — seeding the question into generation 0

Run 2026-11-29, $0.2969, 5 queries. **No TRQA content here.**

## What changed

Four things at once, all aimed at the opening of a campaign: a dedicated
generation-0 prompt, the question issued verbatim on `bm25` and `embedding`, an
honest description of the `exact` branch, and per-branch yield plus remaining
budget shown to the breeder. Baseline for comparison is the aggregated run.

## Result: worse on net, and one query explains all of it

```
query        agg only   + seeding    delta      RRF agg
1053_TE         0.600      0.714    +0.114        0.800
1145_DCV        0.907      0.884    -0.023        0.930
1165_WMC        0.750      0.375    -0.375        0.375
235_CFE         0.750      0.750     0.000        0.833
962_Socks       0.850      0.900    +0.050        1.000
MEAN            0.771      0.725    -0.047        0.788
```

Four of five improved or held, worth +0.141 between them. `1165_WMC` lost 0.375
on its own and took the mean negative with it.

## Why: generation-0 queries are immortal

The generation traces for `1165_WMC` are the whole story.

```
WITHOUT seeding                        WITH seeding
gen 0  elites g0-1,g0-2,g0-3  cum 2    gen 0  elites g0-1, g0-seed-embedding  cum 1
gen 1  (same)                 cum 2    gen 1  + g1q4, seed stays              cum 1
gen 2  (same)                 cum 2    gen 2  (same three)                    cum 1
gen 3  TURNS OVER -> g3q9,g3q8 cum 5   gen 3  (same three)                    cum 1
gen 6  exhausted              cum 6    gen 6  exhausted                       cum 3
```

Without seeding the population turned over at generation 3 and that breakthrough
produced +3 finds. With seeding, `g0-seed-embedding` held its branch slot for all
six generations and the population never turned over.

`select_elites()` already guards a neighbouring case:

```python
# A query that spent nothing has no unjudged results left. It is exhausted,
# and since every exhausted query scores 0 it would win its branch on the
# tiebreak and hold the slot forever. Drop it...
live = [q for q in by_branch[branch] if results[q.query_id]["judgments_spent"] > 0]
ranked = sorted(live, key=lambda q: (-fitness, -new_found, q.query_id))
```

The zero-yield case slips past it. A query that still has unjudged results to
offer **spends** judgments, so it stays `live`, but if it finds nothing its
fitness is 0. When every query in a branch scores 0, the sort falls through to
`q.query_id` **ascending** -- and `g0-...` sorts before `g1...`, `g2...`. So **in a
zero-fitness tie the oldest query always wins, and generation-0 queries are
effectively immortal.**

Seeding did not create this. It made it visible, because the seeded query is a
strong general query that wins its branch in generation 0 and then blocks it.

### It is not specific to seeding, or to these 5 queries

Over the 20 bake-off campaigns:

> **Of 69 generations that found nothing at all, 86% still had a generation-0
> query holding an elite slot.**

This is a strong candidate for the 31.6% of budget spent after the last
generation that found anything, measured across all 20 campaigns.

## What to do

Not "stop seeding" -- seeding helped 4 of 5 queries. **Fix the tiebreak.** When
fitness ties at zero, prefer the *newer* query, so a slot can turn over instead of
being held by whatever happened to be written first. That is the same intent the
existing `live` filter already expresses, extended from "spent nothing" to "found
nothing".

It must be gated behind a config flag: `select_elites()` is shared with SEC and
PubMed, and changing it silently would move Lane A's and Lane B's numbers
mid-project. Worth telling them regardless -- 86% is not a TRQA quirk.

## Caveats

Five queries, selected as our worst, and four changes moved at once so this
cannot attribute the +0.141 across the other four to any one of them. The
diagnosis of the tiebreak, by contrast, is read directly off the generation logs
and the 86% figure spans all 20 bake-off campaigns.

---

## The elite tiebreak fix: works, changes nothing (2026-11-29)

Re-ran the same 5 with the same cached gen0, so the tiebreak was the only
variable. It does exactly what it was designed to do:

```
seeded:    gen 1-5 elites frozen at  g0-1, g0-seed-embedding, g1q4
elitefix:  gen 1 g1q3,g1q1,g1q4 -> gen 2 g1q3,g2q5,g2q7 -> gen 3 g1q3,g3q10,g3q9 -> ...
```

The population turns over every generation and the seeded query drops out after
generation 0. **Recall on `1165_WMC` is 0.375 either way.**

So the freeze was real, and 86% prevalent, and the fix removes it -- but the
freeze was not *causing* the low recall. The earlier inference, that the
no-seeding run turned over at generation 3 *and* gained +3 finds, was correlation.

## None of these differences are measurable at n=5

```
comparison                     mean      SE       t
seeding vs aggregation       -0.0468  0.0854   -0.55
elite fix vs seeding         -0.0052  0.0224   -0.23
both vs aggregation          -0.0520  0.0912   -0.57
```

Per-query recall sd on this set is 0.117, so the SE of a mean at n=5 is 0.052 and
a paired difference needs roughly 0.17 to clear t=2. **Every comparison in this
file is inside the noise, including the apparent finding that aggregation alone is
best.**

That makes the last three runs unresolvable by design, not by bad luck. Tuning on
5 queries costs $0.30 a run and cannot answer a question about a 0.05 effect; one
$1.33 run at n=20 halves the standard error and can. The 5-query set is still the
right tool for *diagnosis* -- the generation traces and the 86% figure are solid,
because they are mechanism, not means -- but not for deciding whether to keep a
change.

## Standing

The configuration adopted remains **aggregation on, seeding off, tiebreak off**,
not because it measurably wins but because it is the only change in this sequence
that was verified at n=20 and on a mechanism (passage evidence) rather than a mean.
Seeding and the tiebreak are implemented, gated off, and available to re-test at a
sample size that can resolve them.
