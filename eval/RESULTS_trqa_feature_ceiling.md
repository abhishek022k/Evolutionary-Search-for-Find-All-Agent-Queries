# Is the remaining headroom reachable? The feature-ceiling probe

`scripts/trqa/feature_ceiling.py`, 50 held-out TRQA queries, **no API calls**.
Aggregates only; the per-query outputs stay local.

## Why

`RESULTS_trqa_static_gen0.md` established that 97.8% of each answer set is already
REACHABLE by the generation-0 population, and that 99.1% of what breeding recovers
was reachable all along and merely ranked too low. The method is an iterative
re-ranker, not an explorer, and ~11.5 points of recall sit unjudged in a pool the
loop can already see. This probe asks whether the features we can compute about a
reachable entity are rich enough to go get them -- before anyone builds an online
reranker.

## Setup

The pool is generation 0's fused candidate set: median 4,850 entities, 97.8%
reachability, **0.53% prevalence** (about 20 relevant entities per query). Both
figures reproduce the static-gen0 run exactly, and the `static` arm below returns
82.35 at k=1,000, the same number that run reported -- so the reconstruction is sound.

Fourteen label-free features per entity: log summed consensus RRF; vote count;
per-branch votes (bm25 / embedding / exact); log best, mean and max rank; rank
spread; passages retrieved; passages the entity *has*; the retrieved-over-exists
ratio; and cosine of the question to the entity's mean and best passage. The
`online` arm adds three Rocchio features -- cosine to the judged-relevant centroid,
to the judged-irrelevant centroid, and their difference -- built **only from the
judged prefix**. That is true relevance feedback, not the oracle, and not RM3-style
pseudo-relevance feedback over unjudged top-k.

| arm | what it is |
| --- | --- |
| `static` | rank the pool by summed consensus RRF. What the loop does today. |
| `ceiling` | logistic regression fit **in-sample on the true labels**. An upper bound on a linear combination of these features, not a result. |
| `cv` | 5-fold out-of-fold predictions within the query. Same features, honest about which entities were seen. |
| `online` | judge the top `prime` in static order, fit on those, re-rank the rest. The algorithm we would actually ship. |

`ceiling` is always logistic regression. A 200-iteration boosted tree memorises
4,000 points and scores 100.00 at every budget: that measures capacity, not signal.

## Result

Recall at entities examined, 50 paired queries (`logreg`, `prime=400`):

| budget | static | ceiling | cv | online | evolution |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 35.12 | 46.47 | 36.06 | 35.12 | 35.12 |
| 200 | 49.19 | 61.70 | 50.37 | 49.19 | 52.39 |
| 400 | 63.81 | 78.62 | 66.42 | 63.81 | 68.83 |
| 600 | 72.98 | 85.40 | 74.75 | 74.64 | 76.88 |
| 800 | 77.59 | 89.42 | 80.11 | 78.51 | 81.70 |
| 1000 | 82.35 | 91.78 | 82.50 | 81.01 | 86.33 |

Paired sign tests against the arms that matter:

```
ceiling - static                         cv(logreg) - static
 budget    diff  wins loss ties  sign p   budget    diff  wins loss ties  sign p
    100  +11.35    34   10    6  0.0004      100   +0.94    20   22    8  0.8776
    200  +12.51    39    6    5  0.0000      200   +1.18    25   17    8  0.2800
    400  +14.80    40    2    8  0.0000      400   +2.61    22   11   17  0.0801
    600  +12.42    39    0   11  0.0000      600   +1.77    21   15   14  0.4050
    800  +11.82    37    0   13  0.0000      800   +2.52    21   12   17  0.1628
   1000   +9.42    31    0   19  0.0000     1000   +0.15    17   13   20  0.5847

ceiling - evolution
 budget    diff  wins loss ties  sign p
    100  +11.35    34   10    6  0.0004
    400   +9.79    32    5   13  0.0000
   1000   +5.45    26    5   19  0.0002
```

The `online` arm, recall at k=1,000, across all four configurations:

```
  gbm    prime=200 : 64.54          static     : 82.35
  gbm    prime=400 : 74.62          evolution  : 86.33
  logreg prime=200 : 76.31
  logreg prime=400 : 81.01
```

## What it means

**The headroom is real and it is in the ranking.** A linear combination of
features we already compute, fit on the labels, beats the full evolutionary method
at every budget -- +11.35 at k=100 falling to +5.45 at k=1,000, p <= 0.0007
throughout -- and beats static with **zero losses** at k=600, 800 and 1,000. It
reaches 85.40 at k=600, which is essentially evolution's final 86.33 at k=1,000:
the same recall for 40% less judging and no breeding calls at all. Whatever else is
true, the loop is not extracting what its own candidate pool already encodes.

**The features are not sufficient either.** The ceiling stops at 91.78 against
97.8% reachable. Roughly six points of the answer set are invisible to these
fourteen features even with the labels in hand.

**But it cannot be learned per query.** `cv` -- the honest version, trained on a
representative 80% sample of the same pool -- is a wash against static: +0.15 to
+2.61, never significant (best p=0.0801), and it *loses* to evolution by 2-4 points.
At ~20 positives against 0.53% prevalence there is not enough label to fit with.
The 12-point gap between `ceiling` (78.62) and `cv` (66.42) at k=400 is the
generalisation gap, and it is most of the opportunity.

**Two distinct failures, separable.** The first boosted-tree run read as "the
features don't generalise": `cv` came in at 71.44, eleven points *below* static.
Going linear moved the same arm to 82.50 on identical features. That was model
class, not signal. What survives the fix is covariate shift: `cv` (82.50) and
`online` (76.31) at `prime=200` differ only in **which** entities carry the
training labels. Training on the head of the ranking you intend to re-rank means
every training row has high feature values, and the model extrapolates into a
region it never saw. Trees extrapolate worst -- flat predictions off the edge of
the training range -- which is the whole 64.54 cliff.

**The online reranker, as specified, does not work.** Best configuration is 81.01,
still 1.3 below simply ranking by consensus RRF and 5.3 below evolution. It
improves monotonically with a better model class and more training data
(64.54 -> 74.62 -> 76.31 -> 81.01) but the trend needs several times 400 judgments
to break even, and the budget is 1,000.

## Registered prediction, and what it cost

Predicted before running: the probe would come back near 97.8% and license building
the online reranker. It came back at 91.78 in-sample and 82.50 cross-validated, and
the shippable arm lost on 22 of 50 queries. The probe did its job -- it cost $0 and
it stopped a build that the three-query smoke test had looked promising enough to
justify.

This is the fifth independent null on the learned-selection family, after
`elites_per_branch=0`, `elite_tiebreak_recent`, `--elite-mode global` on PubMed,
and `--fitness-mode raw`.

## What this does not rule out

Each of these is free or near-free and none has been run.

1. **Cross-query training.** Every arm here fits a model *per query* on ~20
   positives. Pooling 50 queries gives ~1,000 positives and a leave-one-query-out
   protocol. This is ordinary learning-to-rank and is the single most likely way to
   convert the ceiling into a result. It changes the setting: the method stops
   being zero-shot and needs a labelled dev collection, which RRF and BM25 do not.
   That has to be stated plainly in any comparison.
2. **Mixed allocation against the covariate shift.** Spend the same 400 priming
   judgments as 300 from the head plus 100 sampled deeper in the static order.
   Trades positives for coverage -- a uniform sample of 400 at 0.53% prevalence
   yields about two positives, so pure random sampling is not the answer, but the
   mixture is untested.
3. **The six points the features miss.** Entity text was never given to the model;
   only retrieval geometry and question cosine.
