# TRQA — breeder model bake-off, Haiku vs Sonnet

Run 2026-11-28. Decision rule and gen0 protocol were recorded in `LANE_C.md`
**before** these numbers existed.

**No TRQA content here.** Queries are referred to as Q1–Q10 in sample order; the
real ids, question text and answer keys stay on local disk. This repo is public.

## Setup

- 10 TRQA ecommerce queries, simple random sample, `--sample-seed 0`.
- Budget 1,000 judgments per campaign, oracle judge (TRQA qrels), one seed.
- **gen0 written once by Haiku and shared by both arms** (`--gen0-dir`), so the
  test isolates breeding from opener quality. It cannot support any claim about
  which model writes better opening queries.
- Arms differ in `--breeder-model` and nothing else.

## The pairing is exact

Both arms are bit-identical for the first 125–175 judgments — the whole of
generation 0 — and diverge only once the breeder first acts:

```
Q         gen0 judgments   first divergent judgment
Q1                   150                        201
Q2                   157                        183
Q3                   152                        178
Q4                   130                        157
Q5                   150                        201
Q6                   164                        215
Q7                   128                        154
Q8                   125                        151
Q9                   175                        226
Q10                  150                        189
```

This is worth stating because it makes the k=100 row below uninformative **by
construction**, not by accident.

## Recall at every budget, from one run each

The loop reads `remaining` only as a stop condition, so the first k judgments of a
budget-1,000 run are exactly a budget-k run, and `judgments.jsonl` records `seq`
and `relevant` for all 1,000. Recall at every k <= 1,000 is therefore recoverable
from the logs at zero extra cost.

```
Q      rel   H@100 S@100   H@200 S@200   H@300 S@300   H@500 S@500  H@1000 S@1000
Q1      35   0.000 0.000   0.000 0.000   0.057 0.114   0.200 0.257   0.257  0.657
Q2       6   0.833 0.833   0.833 0.833   1.000 1.000   1.000 1.000   1.000  1.000
Q3      21   0.143 0.143   0.429 0.429   0.571 0.619   0.905 0.952   1.000  1.000
Q4      36   0.500 0.500   0.611 0.639   0.722 0.722   0.833 0.833   0.917  0.972
Q5      15   0.333 0.333   0.467 0.467   0.733 0.867   0.933 1.000   1.000  1.000
Q6      17   0.059 0.059   0.176 0.176   0.235 0.294   0.588 0.706   0.882  0.824
Q7       6   0.000 0.000   0.000 0.000   0.333 0.333   0.333 0.333   0.333  0.500
Q8      22   0.455 0.455   0.545 0.818   0.955 0.955   1.000 1.000   1.000  1.000
Q9      19   0.000 0.000   0.211 0.211   0.368 0.737   0.842 0.895   1.000  1.000
Q10     22   0.273 0.273   0.500 0.500   0.591 0.682   0.773 0.864   0.955  0.909

budget   mean H   mean S     diff   Sonnet wins   ties       p   verdict
   100   0.2596   0.2596   +0.0000         0/0      10  1.0000   no call (pre-divergence)
   200   0.3772   0.4073   +0.0301         2/2       8  0.5000   no call
   300   0.5567   0.6323   +0.0756         6/6       4  0.0312   Sonnet
   500   0.7408   0.7840   +0.0433         6/6       4  0.0312   Sonnet
  1000   0.8344   0.8862   +0.0518         3/5       5  1.0000   no call (ceiling)
```

## Verdict: the pre-registered test did not fire. Run the second 10.

The rule recorded in advance was a sign test at budget 1,000, needing 9/10. The
result is **3 Sonnet, 2 Haiku, 5 ties — 3/5 non-tied, p = 1.0**. Under the rule as
written that is "run 10 more", and that is what the rule gets.

**Why budget 1,000 could not answer it.** TRQA answer sets are 4–50 entities
(median 20, mean 22.3), so 1,000 judgments is ~50x the median answer set. Five of
ten queries reached recall 1.000 in *both* arms. A sign test cannot see through a
ceiling.

**What the sweep suggests, with its caveats stated.** Sonnet leads in the mean at
every k past divergence and is never behind; at k=300 and k=500 it wins 6/6 of the
non-tied pairs. But:

- The sweep was **not pre-registered** — it was added after saturation showed up
  mid-run. Choosing the k where an effect appears is a researcher degree of freedom.
- k=300 and k=500 are **nested prefixes of the same two runs**, not independent
  tests. "p = 0.03 twice" is one observation reported twice.
- Five k values were examined. A Bonferroni threshold would be 0.01, which
  p = 0.0312 does not clear.

So this is a **hypothesis**, not a result: *Sonnet breeds better than Haiku, and the
difference is visible around k=300 where neither arm has saturated.*

**The clean next step** is to run the second 10 queries and evaluate them at
**k = 300, pre-registered now, before those campaigns exist**. The first 10 then
generate the hypothesis and the second 10 test it, which is a legitimate design
rather than a salvaged one.

## Cost

| arm | calls | spend | wall |
|---|---:|---:|---:|
| Haiku | 75 | $0.0418 | 421 s |
| Sonnet | 70 | $0.6636 | 390 s |
| **total** | **145** | **$0.7054** | **13.5 min** |

Sonnet costs **15.9x** Haiku here. Sonnet reused the cached gen0, so it made 70
calls to Haiku's 75. Extrapolated to a 100-query main campaign at budget 1,000:
**Haiku ~$0.42, Sonnet ~$6.64.**

Reproduce: `scripts/trqa/run_campaign.py --queries 10 --sample-seed 0 --budget 1000
--gen0-dir <dir> --breeder-model <model>`.

---

## Batch 2 — fresh independent sample, k=300 pre-registered

Seed 1, zero overlap with batch 1, 9 of 10 categories. Same protocol.

```
Q       rel   H@100   S@100   H@200   S@200   H@300   S@300   H@500   S@500  H@1000  S@1000
Q11      39   0.282   0.282   0.436   0.436   0.487   0.641   0.744   0.846   0.974   1.000
Q12      43   0.116   0.116   0.233   0.233   0.326   0.326   0.442   0.488   0.721   0.791
Q13       8   0.000   0.000   0.125   0.250   0.125   0.250   0.125   0.250   0.250   0.250
Q14      12   0.000   0.000   0.000   0.083   0.000   0.167   0.333   0.333   0.417   0.667
Q15      10   0.000   0.000   0.200   0.200   0.500   0.300   0.900   1.000   1.000   1.000
Q16       6   0.000   0.000   0.167   0.167   0.167   0.833   0.667   0.833   1.000   1.000
Q17      28   0.107   0.107   0.643   0.643   0.750   0.893   1.000   1.000   1.000   1.000
Q18       9   0.333   0.333   0.778   0.889   0.889   1.000   1.000   1.000   1.000   1.000
Q19       6   0.667   0.667   0.833   0.833   0.833   0.833   1.000   0.833   1.000   1.000
Q20      20   0.100   0.100   0.250   0.250   0.350   0.350   0.400   0.500   0.650   0.750
```

### Batch 2 against its own pre-registered bar

```
budget    mean H   mean S     diff   Sonnet wins   ties       p
   100    0.1605   0.1605  +0.0000          0/0      10   1.0000
   200    0.3664   0.3984  +0.0319          3/3       7   0.2500
   300    0.4427   0.5593  +0.1166          6/7       3   0.1250   <- the pre-registered test
   500    0.6610   0.7085  +0.0474          6/7       3   0.1250
  1000    0.8012   0.8457  +0.0445          4/4       6   0.1250
```

**The pre-registered bar was >=8 of 10 non-tied wins. Batch 2 gave 6 of 7
(p = 0.125). It did not clear the bar.** Three ties shrank the effective sample
below what the threshold assumed — the same ceiling problem as batch 1, smaller.

Two facts that belong next to that: Sonnet won **every** non-tied pair at k=1,000
(4/4) and lost exactly one pair in the whole batch (Q15 at k=300, and Q19 at
k=500). The direction reproduced; the sample size did not.

---

## Pooled, 20 queries

Sign test and exact Wilcoxon signed-rank (which uses the size of each difference,
not only its direction, and so is less damaged by the ties).

```
budget  mean diff   S wins  H wins  ties    sign p  Wilcoxon p
   100    +0.0000        0       0    20    1.0000      1.0000   <- pre-divergence
   200    +0.0310        5       0    15    0.0625      0.0625
   300    +0.0961       12       1     7    0.0034      0.0134
   500    +0.0453       12       1     7    0.0034      0.0181
  1000    +0.0482        7       2    11    0.1797      0.0547   <- ceiling
```

**Sonnet wins 12 of 13 non-tied pairs at k=300 across 20 queries, p = 0.0034.**
It is ahead in the mean at every k past divergence, in both batches, and loses at
most 2 pairs at any k.

### What this does and does not establish

- The result is **not knife-edge on k**: k=200 is 5-0, k=300 and k=500 are both
  12-1. The choice of 300 is not carrying the conclusion.
- k=300 was chosen **post-hoc on batch 1**. Batch 2 pre-registered it and
  reproduced the direction but not the threshold, so the pooled test still
  inherits batch 1's selection. A strict reading uses batch 2 alone: p = 0.125.
- It says nothing about **opening queries** — gen0 was Haiku's in both arms.
- At the saturated budget of 1,000 the gap is +0.048 and not significant by sign
  test (p = 0.18; Wilcoxon p = 0.055). The advantage is real in the discriminating
  middle of the curve, not at the ceiling.

## Decision

**Adopt Sonnet as the breeder**, on 12-1 at k=300 over 20 queries with a
consistent direction everywhere, and record the strict-reading caveat above in the
report rather than burying it.

Cost is not the binding constraint: the whole bake-off cost **$1.3546**, and a
100-query main campaign at budget 1,000 projects to **$6.64 on Sonnet against
$0.42 on Haiku** — about 23% of what remains, for the single choice that affects
every downstream number.

| | calls | spend |
|---|---:|---:|
| batch 1 Haiku / Sonnet | 75 / 70 | $0.0418 / $0.6636 |
| batch 2 Haiku / Sonnet | 73 / 66 | $0.0396 / $0.6097 |
| **total** | **284** | **$1.3546** |
