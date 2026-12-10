# Archive fusion is architecture-independent: the same free lever lifts the rewriter

`scripts/trqa/trqa_rewriter.py --set fuse_population='"archive"'` (`run_id=rewriter_arch_n10`),
10 campaigns on the frozen `prog10` ids, all inside `abl25` and inside `main50`.
**$1.3685 over 60 calls, 0 fallbacks.** **No TRQA content here.**

## Why

`RESULTS_trqa_rewriter.md` left one caveat load-bearing: the replay there held
allocation constant at *scoring* time, not at *writing* time — the rewriter wrote its
queries while being fed round-robin outcomes, we wrote ours while being fed consensus
outcomes. That doc said the honest test "has not been paid for." This is it.

It also answers a question the lever itself raises. Archive fusion was invented inside
our evolutionary loop, where it is the largest single improvement we found
(`RESULTS_trqa_archive_fusion.md`). If it is really about **allocation** and not about
our generator, it should transfer to a generator we did not build. If it only works on
our own loop, it is a property of our breeder and much less interesting.

Protocol fixed before any number existed: identical to `rewriter_n25` — budget 1,000
judgments, `max_calls` 7, 10 queries per call, `round_depth` 150, Sonnet, TRQA branch
guide. **The only difference is `fuse_population`.** The paired baseline is
`rewriter_n25` restricted to these same 10 campaigns, which is free: the loop reads
`remaining` only as a stop condition, so recall at every k <= budget is recoverable
from one run's `judgments.jsonl` (the budget-prefix property, section 0 of `LANE_C.md`).

## 1. The lever, applied to the rewriter

Mean entity recall %, 10 paired campaigns:

```
                   arm              100     200     400     600     800    1000
        rewriter_plain            37.90   62.33   76.70   83.17   87.35   90.72
         rewriter_arch            37.90   62.57   79.21   86.83   90.18   92.06
```

Paired difference, `rewriter_arch - rewriter_plain`:

| budget | 100 | 200 | 400 | 600 | 800 | 1000 |
|---|---:|---:|---:|---:|---:|---:|
| mean | +0.00 | +0.25 | +2.51 | **+3.66** | +2.83 | +1.34 |
| wins-losses | 0-0 | 5-3 | 6-2 | **6-0** | 4-0 | 3-1 |
| sign p | 1.000 | 0.727 | 0.289 | **0.031** | 0.125 | 0.625 |

**Archive fusion helps the rewriter**, +3.66 at k=600 on a clean 6-0 split (p = 0.031,
the best a 6-decision sign test can return).

The arms are identical through k=100 because round 0 *is* generation 0 — the same
queries, the same consensus, judgment for judgment. The archive cannot differ from the
live population until generation 1 exists. Everything below k=200 in this table is
structural, not evidence.

## 2. The same lever on evolution, the same 10 campaigns

| budget | 100 | 200 | 400 | 600 | 800 | 1000 |
|---|---:|---:|---:|---:|---:|---:|
| `evo_arch - evo_plain` | +0.00 | +3.35 | +2.60 | +1.99 | +0.02 | +1.25 |
| wins-losses | 0-0 | 6-4 | 5-1 | 6-1 | 3-3 | 4-2 |

Same sign at every budget, same magnitude, same mid-curve shape. The lever does not
care which process wrote the queries.

## 3. The architectures still tie

`rewriter_arch - evo_arch`, same campaigns:

| budget | 100 | 200 | 400 | 600 | 800 | 1000 |
|---|---:|---:|---:|---:|---:|---:|
| mean | +0.00 | -1.28 | +2.11 | +1.21 | +1.66 | -0.32 |
| sign p | 1.000 | 0.453 | 1.000 | 1.000 | 0.375 | 1.000 |

92.06 against 92.37 at k=1,000. No consistent sign, nothing near significance. This is
the result that must not be confused with section 1: **the lever works on both
architectures; the architectures do not beat each other.**

## 4. The query-quality gap did not survive being fed back

Re-running `replay_rewriter_fusion.py` on this arm (free; both query sets fused
identically, RRF k0=60) asks whether the rewriter still writes better queries once it
is fed archive-fusion outcomes rather than round-robin ones:

```
 budget  rewriter_f  campaign_f  evolution     diff  wins  loss  ties   sign p
    100       60.48       56.32      37.90    -4.16     2     5     3   0.4531
    200       78.26       71.83      60.51    -6.43     1     7     2   0.0703
    400       86.86       82.43      74.50    -4.43     1     6     3   0.1250
    600       90.49       87.40      83.63    -3.09     0     6     4   0.0312
    800       91.22       89.57      88.49    -1.66     2     3     5   1.0000
   1000       92.29       91.99      91.12    -0.30     2     3     5   1.0000
```

`diff` is ours minus the rewriter's, so negatives are losses for us. The gap survives
on a second id set and under a second feedback regime (0-6 at k=600, p = 0.0312),
which rules out both "replay artefact" and "round-robin feedback handicapped it."

But note what else this table says. **Both arms score 5-7 points higher fused than
either scores live** (rewriter 86.86 fused vs 79.21 live at k=400; ours 82.43 vs 77.10).
In a replay every query votes from judgment 1; no live run can do that, because at
judgment 1 only generation 0 exists. That is the whole explanation of the live tie in
section 3: **the rewriter writes better queries but cannot cash them in**, because by
the time they exist most of the budget is spent. It is also the clearest statement of
what archive fusion is *for* — cashing in queries written late — and of how much is
still on the table.

## What this changes

1. **Archive fusion is a property of allocation, not of our breeder.** It transfers to
   an architecture we did not design, at the same magnitude. This is the strongest form
   of the lane's main claim and it is now measured live, not replayed.
2. **The architecture axis is dead on TRQA in both directions.** Population + novelty
   selection buys nothing over a single rewriter (`RESULTS_trqa_rewriter.md`), and the
   rewriter buys nothing over the population once both get the same allocation (here).
3. **The headline configuration does not change.** `rewriter_arch` is our most expensive
   arm at **$0.1368 per campaign**, against `progressive_n10` (evolution + archive) at
   $0.0881 and `main_campaign` at $0.0984, because the rewriter's prompt carries its
   full query history and grows every round. For equal recall it costs 55% more.

## A falsifiable prediction for Lane B

Lane B's best PubMed system is the rewriter with a **fused opening**
(`--fuse-population all --fuse-until 500`), not the archive. If archive fusion is
applied to the PubMed rewriter, the regime law in `RESULTS_endterm_stage1.md` predicts
it **gains early and goes negative late**, as archive does to PubMed evolution
(+2.0 at 250, -1.5 at 4,000) — because the lever is architecture-independent (section 2)
and PubMed's generation 0 reaches only 57-87% of its answers. Recorded before the run.

### Outcome: contradicted on Sonnet (added 2026-12-09)

Sid ran it (`753dd40`, `RESULTS_endterm_stage1.md` "Archive fusion meets the rewriter",
4 questions, seed 2020, Sonnet, $3.90). Archive fusion on the PubMed rewriter:

| rewriter + archive minus plain rewriter | 250 | 500 | 1,000 | 2,000 | 4,000 |
|---|---:|---:|---:|---:|---:|
| | +3.9 | +3.8 | +5.3 | +6.1 | +1.3 (3/4) |

**It gains early and it fades — but it never goes negative.** Half the prediction held
(the gain is front-loaded and decays), the falsifiable half did not (no sign flip). It
became the best Sonnet PubMed arm in the project at 89.6% vs the plain rewriter's 88.3%.

Three things this changes:

1. **The regime law needs the clause "at a fixed breeder model."** The same archive
   replay on PubMed evolution is **−1.5 at 4,000 with Haiku and +0.9 with Sonnet**
   (stage1, item 2). Reach predicts the regime for a given breeder; swap the breeder and
   the late-budget sign can flip. Every statement of the law in this lane was written
   from Haiku runs and silently assumed it.
2. **The arms this prediction was written for were never run.** It was stated against
   PubMed *Haiku*, where the −1.5 lives; the Haiku rewriter + archive arms were cut by
   the spend guard. So the prediction was tested on the model it was not written for,
   and remains untested on the one it was.
3. **A confound in the test.** Those four runs also re-listed retired queries in the
   prompt history (prompts 2.4× longer, 2× the cost), fixed after the batch. Arm 3 is
   therefore archive fusion **plus** a longer history. History alone was a null twice,
   but not in this combination.

Net: do not cite the prediction as confirmed, and do not cite the reach law at late
budgets without naming the breeder model.

## Caveats

- **n = 10**, and TRQA saturates: 2-5 campaigns tie at each budget, so effective n is
  5-8 and the sign test's floor is 0.031. k=600 is the only row that clears it. The
  consistent sign across both levers (sections 1 and 2) is doing more work than any
  single p-value.
- The gain sits mid-curve (k=400-800) and fades to +1.34 by k=1,000. That is the same
  shape as the lever on evolution here, and as Lane B's SEC result (+10.1 at 100 to
  +1.6 at 1,000). Consistent, but it means archive fusion buys *earlier* recall more
  than *final* recall.
- One collection, one breeder model, one prompt family, one `max_calls` setting.
- `prog10` is a subset of `abl25`; the plain-rewriter baseline is the same paid run
  (`rewriter_n25`) read at these 10 ids, not a separate campaign.
