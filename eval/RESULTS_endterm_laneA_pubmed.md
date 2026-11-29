# Endterm Lane A — PubMed: evolution vs adaptive baselines (T1) and global elites (T2)

Run 2026-11-29 by Arnav. Code at `f82e9ae` (the default loop; Sid has since checked
that the default still reproduces old runs judgment-for-judgment, and the rewriter
tests pass on `a9d661b`). PubMed, budget 4,000, **Haiku 5.5** as breeder/writer for
every arm, seeds 1-3, same `gen0_<question>.json` for every arm, same judge, same
amplify. **Lane A paid total: $7.21** (72 runs) — over the ~$5 the plan allotted.

![recall vs judgments, T1 arms](results/t1_pubmed_f1.png)
![recall vs judgments, all arms at ~29 LLM calls](results/t1_pubmed_equal_calls.png)

## Arms

| arm | what it is | LLM calls / run | $ / run |
|---|---|---:|---:|
| RRF gen0 | static: the 6 gen0 queries fused, judged top-down | 0 | 0 |
| **evolution** | `run_evolution.py`, default loop | 29 | 0.024 |
| evolution, global elites | `--elite-mode global --elites-per-branch 3` | 27 | 0.021 |
| rewriter 25 | `rewriter.py --round-depth 25` | ~300 | 0.408 |
| rewriter 150 | `rewriter.py --round-depth 150` | ~97 | 0.092 |
| rewriter, 1 query/call, capped | `--round-depth 150 --max-calls <evo's calls>` | 29 | 0.024 |
| rewriter, 3 queries/call, capped | same + `--queries-per-call 3` (50 judged each) | 29 | 0.031 |

**The rewriter** (`rewriter.py`, new) is the iterative-LLM adaptive baseline from the
plan. It subclasses `EvolutionRun`, so search, judge, amplify, excerpts and logs are
shared. Round 0 is evolution's generation 0, judgment for judgment (tested). Each later
round: one LLM call writes the next query (or k queries) and picks the branch; we judge
its top `round-depth / k` unjudged hits. It sees **every query it has run** with its yield,
the 6 most recently found excerpts and 3 rejected ones. Nothing is kept automatically:
repeating a query continues down its ranking, and the prompt says so. Amplify fires
after every 150 search judgments, as in evolution. With `--max-calls N`, once the N calls
are spent it replays the past query with the best latest yield (no LLM), like an elite.

## T1 — recall % at 4,000 (mean of 3 seeds; found in brackets)

| question | RRF gen0 | evolution | rewriter 150 (~97 calls) | rewriter 25 (~300 calls) | *Sid: Sonnet evo, seed 2020* |
|---|---:|---:|---:|---:|---:|
| water_pollutants | 78.1 (466) | 94.8 (566) | 94.0 (561) | 95.0 (567) | *95.8 (572)* |
| susceptibility_testing | 74.8 (443) | 84.9 (502) | 87.4 (518) | 91.4 (541) | *90.9 (538)* |
| antibacterials | 57.1 (1,052) | 69.7 (1,283) | 72.9 (1,342) | 76.4 (1,406) | *67.6 (1,245)* |
| combination_chemo | 81.6 (368) | 86.9 (392) | 86.7 (391) | 89.4 (403) | *92.0 (415)* |
| **mean** | 72.9 | **84.1** | 85.2 | **88.0** | *86.6* |

## Equal LLM calls (~29 per run) — the comparison that matters

| question | evolution | evo, global elites | rewriter 1/call | **rewriter 3/call** |
|---|---:|---:|---:|---:|
| water_pollutants | 94.8 [561-575] | 93.9 [550-569] | 87.8 [517-537] | **96.0** [569-576] |
| susceptibility_testing | 84.9 [500-507] | 84.5 [497-503] | 85.7 [503-511] | **89.5** [528-531] |
| antibacterials | 69.7 [1277-1287] | **70.8** [1292-1312] | 67.2 [1209-1262] | 70.2 [1244-1321] |
| combination_chemo | 86.9 [381-401] | 87.7 [393-400] | 86.9 [387-397] | **89.1** [398-406] |
| **mean** | 84.1 | 84.2 | 81.9 | **86.2** |

Brackets: papers found, min-max over the 3 seeds.

## What to take from it

1. **Every learning arm beats RRF on all 4 questions** (evolution +11.2 points on the
   mean at 4,000). Consistent with Sid's Sonnet headline (+13.7).
2. **Evolution beats a 1-query-per-call rewriter at equal calls** (+2.2 mean; clear on
   water and antibacterials, ties on the other two). The capped rewriter burns its 29
   calls by ~1,450 judgments and then spends **69%** of its search judgments replaying
   old queries.
3. **But that lead is batch size, not selection.** A rewriter that writes 3 queries per
   call — same calls, same queries written, about the same cost — **ties or beats
   evolution on all 4 questions** (+2.1 mean). Only `susceptibility_testing` is clear
   (528-531 vs 500-507, seed ranges do not overlap); the other three are within the seed
   spread. On PubMed with Haiku we cannot claim that population + novelty selection is
   what makes evolution work.
4. **Why is not settled — and it is not survivor depth.** Evolution spends 45% of its
   search judgments continuing survivors; the 3-per-call rewriter never repeats a query
   (91% fresh). But inside evolution, kept and fresh queries find about the same per
   judgment in every generation band (e.g. `antibacterials` gens 1-9: 0.54 vs 0.50; gens
   20+: 0.10 vs 0.12), so deepening is not what costs it. Per judgment, the two arms'
   search yields are within ~0.03 at every stage; the rewriter is slightly ahead between
   1,000 and 2,000 judgments. Amplify takes 17-18% of evolution's judgments against
   10-12% for the rewriter, at similar yield. The gap (+2.1 mean) is small and its cause
   is open. *(Corrected 2026-11-29: an earlier version of this item claimed fresh queries
   beat deeper pages; the kept-vs-fresh yields above contradict that.)*
5. **More LLM calls buy recall.** Rewriter 25 has the best mean (88.0) and is best on 3
   of 4 questions (on water it is 6 papers behind the 3-per-call rewriter), at ~10x
   evolution's calls and ~17x its cost. The fair axis is calls or dollars, not only
   judgments.
6. **Given free choice, the writer finds the exact branch.** On `antibacterials` exact
   yields 0.62 relevant per judgment for evolution but gets 8% of its judgments; the
   1-per-call rewriters put 37-52% there (mostly drug names and "antibacterial
   activity"-type phrases). Asked for 3 per call, the writer spreads one per branch on
   its own (31/30/32 distinct queries), without being told to.
7. **T2: per-branch elites → global elites has no consistent effect** (84.2 vs 84.1 mean):
   +20 papers on `antibacterials`, where exact dominates, and within ±6 elsewhere. The
   plan expected it to hurt; on PubMed it does not. We matched the survivor count (3
   global, not the literal 1) so the breeder still writes 3 per call.
8. **Haiku vs Sonnet evolution** (different seeds, so indicative only): Sonnet is ahead
   on susceptibility (+36 papers), combination (+23) and water (+6); Haiku is ahead on
   antibacterials (+38). Haiku costs ~$0.024 a run against ~$0.40.

## Caveats

- One breeder model (Haiku) for every arm here; Sid's Sonnet runs are one seed.
- 3 seeds per cell. Differences under ~20 papers are within seed spread.
- Depth differs by design: evolution judges 25 per query per generation; the rewriters
  judge 25, 50 or 150 per new query. Calls and dollars are matched, depth is not.
- The replay rule after the call cap is ours; a different rule could change arm 1/call.
- The evolution logs show it re-writes queries that already ran dry (e.g. `'minimum
  inhibitory concentration'` in gen 27, 0 judged). Sid's `dedup_queries` removes those
  and did not move recall with Sonnet, so this is not why the rewriter wins.

## Reproduce

```bash
.venv/bin/python scripts/test_rewriter.py                       # 36 offline checks
.venv/bin/python -u eval/run_t1_pubmed.py --arms evo rw150 rw25 --max-dollars 6
.venv/bin/python -u eval/run_t1_pubmed.py --arms rw150c rw150x3c evoG --max-dollars 7.5
.venv/bin/python eval/analyze_t1_pubmed.py     # branch mix, yields, curves json
.venv/bin/python eval/plot_t1_pubmed.py        # the two charts
```

The driver skips run directories that exist and stops starting runs once the summed
spend passes `--max-dollars`. Each run's `run_meta.json` and `summary.json` are in
`eval/runs/pubmed_*_haiku_*` (the per-judgment logs are gitignored, ~237 MB).

## Open — suggested next

- **Every arm stagnates the same way:** search yield falls from ~0.33 per judgment
  (first 1,000) to 0.02-0.05 (last 1,000) on three questions, where 91-96% is already
  found. Only `antibacterials` has room (~550 left, late yield 0.10-0.16), so test new
  loop ideas there first.
- **Does it hold with Sonnet?** 3-per-call rewriter vs evolution on 2 questions, 1 seed,
  next to Sid's runs: ~$1.5.
- SEC and TRQA columns of T1 still to do for Lane A; ReAct baseline not built.
