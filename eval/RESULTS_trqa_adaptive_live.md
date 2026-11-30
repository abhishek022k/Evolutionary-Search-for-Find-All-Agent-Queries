# `k=3 +backload` live: the replay was wrong about the risk and the reward

`run_id=adaptive_n10`. **$0.9355 over 65 calls, 0 breeder fallbacks.** 10 of the
frozen main50 ids, cached generation 0 shared with `main_campaign`, archive fusion,
every other setting the adopted config. Paired against `progressive_n10` and
`main_campaign`, both already paid for. **No TRQA content here.**

## What was predicted

`RESULTS_trqa_adaptive_recall.md` measured `k=3 +backload` — end generation 0 at 3
positives, back-load the remainder — at **+6.15 recall at k=100** and +2.13 at k=400
in replay, at the current schedule's exact risk profile. `RESULTS_trqa_starvation.md`
had rejected the *fixed* back-loaded schedule because at 20 judgments 22% of
campaigns hand generation 1 zero positives and the breeder writes blind.

Both documents said the same thing about themselves: the replay holds the archive
frozen at what a full generation 0 actually bred, so it cannot see what an early
stop does to breeding. This run was the test of that.

## Result

```
 budget   evolution   archive, old sched   adaptive k=3+backload
    100       37.90                37.90                   37.69
    200       60.51                63.86                   63.14
    400       74.50                77.10                   77.88
    600       83.63                85.62                   86.64
    800       88.49                88.51                   88.76
   1000       91.12                92.37                   91.73

adaptive - archive(old schedule)
 budget     diff  wins  loss  ties   sign p
    100    -0.21     2     4     4   0.6875
    400    +0.78     3     3     4   1.0000
   1000    -0.64     2     3     5   1.0000
```

**A null.** The predicted +6.15 at k=100 came out **-0.21**, on 2 wins against 4
losses — not a smaller effect, no effect.

## The mechanism, measured on both sides

The rule did exactly what it promised. Generation 0 ran 30-125 judgments depending
on the campaign (median **54** against the fixed 125), and:

```
                        positives handed to generation 1        bred-query realized precision
progressive_n10 (old)   17 15 11 8 18 9 9 5 2 5   min 2     g1 24.83%  g2 25.46%  g3 25.22%
adaptive_n10            9 5 8 4 4 3 4 3 2 3       min 2     g1 43.34%  g2 40.14%  g3 36.85%
```

**No starvation.** The minimum positives handed to generation 1 is 2 in both runs —
the adaptive rule cannot go below k unless the cap binds, which is the whole design.
Bred-query precision went **up**, not down. Some of that rise is positional (the
adaptive arm's generation 1 judges earlier in the fused order, where density is
naturally higher), but nothing resembles a degraded breeder. The archive even came
out slightly larger, 71.6 against 66.6.

**And no benefit either.** Freeing ~70 judgments from generation 0 bought nothing
measurable.

## Why the replay over-promised

Best available read: **the replay models no amplify step.** Live, every generation
spends up to 25 judgments there (`amplify_cap`), so a large part of the freed budget
went to amplify rather than into deeper consensus over a bigger archive. The replay
compared two schedules against one frozen archive, where freed budget had exactly
one place to go.

So the replay was wrong about the risk *and* wrong about the reward, and the two
cancelled. That is worth recording as a property of this replay family, not as a
one-off: `RESULTS_trqa_sweep2.md`, `RESULTS_trqa_adaptive_recall.md` and this run
form a chain where a large replayed schedule effect did not survive a live test.

## What this does establish

The adaptive rule is **safe**, which the fixed back-loaded schedule is not. It never
starved a campaign; the fixed schedule would have handed 22% of them nothing. If a
cheap generation 0 is ever wanted — on a denser collection, where
`RESULTS_trqa_adaptive_gen0.md` shows k=3 costs 10 judgments rather than 30 — this
is the mechanism that gets it without the failure mode.

It is not adopted for TRQA. At n=10 with an MDE of ~14 points this cannot rule out a
+6 effect; it reports that the point estimate shows none.

## A bug the stub smoke caught first

With the budget spent, `_allowance` returned 0, which spends nothing and so never
raises `BudgetExhausted` — the campaign ran out its `max_generations` of 40,
breeding every time. **33 extra paid calls per campaign**, about $5 across this run.
It surfaced only because the smoke ran with `--stub`, where 40 generations cost
nothing and look obviously wrong. Fixed in `cec4786`'s successor: never return less
than 1.
