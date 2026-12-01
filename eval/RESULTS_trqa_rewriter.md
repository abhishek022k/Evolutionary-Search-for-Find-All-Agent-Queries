# The adaptive baseline on TRQA: a tie live, and a loss once allocation is held constant

`scripts/trqa/trqa_rewriter.py` (`run_id=rewriter_n25`) and
`scripts/trqa/replay_rewriter_fusion.py`. 25 campaigns on the frozen `abl25` ids, all
inside main50. **$2.6147 over 151 calls, 0 fallbacks.** **No TRQA content here.**

## Why

`endterm_plan.md:25` calls "no adaptive baseline" the biggest hole in the project, and
`:182` names the iterative rewriter the sharp one — *"it has everything we have except
population + novelty selection, so it isolates our actual contribution."* Lane A built
it and ran it on PubMed, where it **beats** evolution at equal calls (+2.1 over 10
questions, p=0.004). It had never been run on TRQA, so our lane's headline was
evolution against **static** baselines only — static-74 included, which is blind and
one-shot, not adaptive.

Protocol fixed before any number existed: equal budget = judgments; `max_calls` 7
(main_campaign averages 7.02); 10 queries per call, so it writes ~70 against our ~67;
`round_depth` 150; Sonnet, because handicapping the baseline's model is the
weak-baseline failure `:189` warns about. TRQA's branch guide is swapped in for the
shared SEC-shaped one, which calls `exact` complete when here it is cut at k.

## 1. Live, at equal budget: a null

```
 budget  rewriter  evolution     diff  wins  loss  ties  eff n   sign p
    100     40.13      40.13    +0.00     0     0    25      0   1.0000
    200     57.76      56.48    -1.28     5     9    11     14   0.4240
    400     70.70      72.11    +1.40     7     5    13     12   0.7744
    600     77.76      77.73    -0.03     9     6    10     15   0.6072
    800     81.28      81.32    +0.04     8     7    10     15   1.0000
   1000     85.41      84.86    -0.54     5     6    14     11   1.0000
```

**k=100 is +0.00 by construction, not by luck.** Round 0 *is* generation 0 — the same
125 judgments — so the first 100 carry no information about either arm.

From k=200 on it is a null with no consistent sign. **Population + novelty selection
buys nothing over a single rewriter at equal calls on TRQA.** Same direction as
PubMed, where the rewriter actually wins.

## 2. Allocation held constant: the rewriter's queries are BETTER

A tie can arise two ways. Fusing both arms' full query sets identically (archive
fusion, RRF k0=60, judged top-down) removes allocation from the comparison and leaves
only the queries:

```
 budget  rewriter_f  campaign_f  evolution     diff  wins  loss  ties   sign p
    100       59.94       54.96      40.13    -4.98     4    12     9   0.0768
    200       72.82       67.64      56.48    -5.19     3    15     7   0.0075
    400       83.84       77.72      72.11    -6.13     2    14     9   0.0042
    600       86.00       81.55      77.73    -4.45     1    13    11   0.0018
    800       87.05       84.35      81.32    -2.70     1     6    18   0.1250
   1000       88.72       86.42      84.86    -2.30     1     7    17   0.0703
```

`diff` is **ours minus the rewriter's**, so every negative row is a loss for us.

**The rewriter writes better queries than the evolutionary loop** — by 4.5 to 6.1
points through the middle of the curve, 14-1 and 13-1 at k=400 and k=600,
p=0.0042 and p=0.0018.

**Query count does not explain it.** The rewriter fused 71.7 queries against our 67.0,
7% more. `RESULTS_trqa_sweep2.md` measured what extra voters are worth: going from 36
to ~61 voters bought 1.52 points at k=400, so ~5 extra voters is worth a few tenths,
not 6 points. `RESULTS_trqa_static74.md` is the stronger version of the same argument:
blind-74 fused **more** queries than the archive (66.8 vs 61.1) and still lost by
14.07 at k=100.

## What this changes

Three results now have to be read together:

| comparison | result |
| --- | --- |
| blind one-shot queries vs ours, fused (`static74`) | **ours +14.07** at k=100, 9-0 |
| rewriter's queries vs ours, fused (here) | **ours -6.13** at k=400, 2-14 |
| rewriter vs us live, equal budget (here) | tie at every budget |

So the claim `RESULTS_trqa_static74.md` supports is narrower than it looked. Evolution
writes much better queries **than blind one-shot prompting**. It writes *worse* queries
than an adaptive single-thread rewriter that sees its full history. Feedback is what
makes queries good; the population and the novelty selection are not.

And the live tie is now explained: **our allocation is compensating for worse queries.**
The rewriter keeps round-robin, which `RESULTS_trqa_improvement_arms.md` measured at
~7.4 points worse than consensus at k=100. Give both arms the same fusion and we lose.

The uncomfortable corollary, visible in the table: `rewriter_f` reaches **88.72** at
k=1,000 against `campaign_f`'s 86.42 — the rewriter's queries score higher under our
own fusion than ours do.

**Do not read that as a deployable configuration.** It is a replay in which every query
votes from judgment 1, which no live run can do. Run live
(`RESULTS_trqa_rewriter_archive.md`) the rewriter under archive fusion **ties**
evolution under archive fusion, 92.06 against 92.37 at k=1,000. The query-quality gap is
real and does not convert into recall, because by the time the better queries exist most
of the budget is spent.

## Caveats

- **n=25**, and TRQA saturates: 9-18 campaigns tie at each budget. The k=400 and k=600
  rows are the load-bearing ones (effective n 16 and 14).
- **The replay holds allocation constant at SCORING time, not at WRITING time.** The
  rewriter wrote its queries while being fed round-robin outcomes and we wrote ours
  while being fed consensus outcomes. This bounds the query-quality question; it does
  not settle it. **Settled 2026-11-30 by `RESULTS_trqa_rewriter_archive.md`:** fed
  archive-fusion outcomes instead, on a second id set, the rewriter's queries still
  fuse better (0-6 at k=600, p = 0.0312). Not a replay artefact, and not a handicap
  from round-robin feedback.
- One collection, one breeder model, one prompt family.
- `abl25` is slightly harder than the full 50 at the top of the curve (RRF@1000 77.87
  against 80.72), which is why evolution reads 84.86 here against the 86.33 headline.
  Same run, same configuration, different subset.
