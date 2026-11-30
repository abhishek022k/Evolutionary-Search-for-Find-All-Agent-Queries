# Endterm Lane A — PubMed: evolution vs adaptive baselines (T1) and global elites (T2)

Run 2026-11-29 by Arnav. Code at `f82e9ae` (the default loop; Sid has since checked
that the default still reproduces old runs judgment-for-judgment, and the rewriter
tests pass on `a9d661b`). PubMed, budget 4,000, **Haiku 5.5** as breeder/writer for
every arm, seeds 1-3, same `gen0_<question>.json` for every arm, same judge, same
amplify. **Lane A paid total: $10.76** (139 runs; $7.21 for T1/T2 on 4 questions, $0.16
for the RAAC-inspired arm, $1.39 for the two T2 ablations on 10 questions, $2.00 for the
Sonnet rewriter check) — over the ~$5 the plan allotted.

> **Update 2026-11-30.** Sid ran evolution, history and this file's 3-per-call rewriter
> on 6 more PubMed questions (`RESULTS_endterm_stage1.md`, top box and last sections).
> Over all 10, the rewriter beats evolution at equal LLM calls, **+2.1 [+0.8, +3.5],
> p = 0.004**, and history in the prompt does not close the gap. Items 3 and 4 below are
> updated to match. Per-judgment logs for every Lane A run are now committed
> (xz), so `eval/paired_ci.py` can use them at any budget.

![recall vs judgments, T1 arms](results/t1_pubmed_f1.png)
![recall vs judgments, all arms at ~29 LLM calls](results/t1_pubmed_equal_calls.png)

## Arms

| arm | what it is | LLM calls / run | input tokens / run | output tokens / run | $ / run |
|---|---|---:|---:|---:|---:|
| RRF gen0 | static: the 6 gen0 queries fused, judged top-down | 0 | 0 | 0 | 0 |
| **evolution** | `run_evolution.py`, default loop | 29 | 159k | 16.6k | 0.024 |
| evolution, global elites | `--elite-mode global --elites-per-branch 3` | 27 | 148k | 13.4k | 0.021 |
| evolution + history (Sid) | `--history-in-prompt` | 29 | 229k | 18.8k | 0.032 |
| rewriter 25 | `rewriter.py --round-depth 25` | ~300 | 3,372k | 141.5k | 0.408 |
| rewriter 150 | `rewriter.py --round-depth 150` | ~97 | 730k | 37.7k | 0.092 |
| rewriter, 1 query/call, capped | `--round-depth 150 --max-calls <evo's calls>` | 29 | 190k | 10.6k | 0.024 |
| rewriter, 3 queries/call, capped | same + `--queries-per-call 3` (50 judged each) | 29 | 226k | 16.2k | 0.031 |

Means over the original 4 questions x 3 seeds. **Calls are matched, tokens are not:** the
3-per-call rewriter reads 1.4x evolution's input tokens (its prompt lists every query
run so far) and costs 1.27x. Sid's history arm adds the same list to evolution and reads
the same tokens as the rewriter (over 10 questions: 235k vs 236k), so the token-matched
comparison is rewriter vs evolution + history (item 4).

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
3. **A rewriter writing 3 queries per call beats evolution.** Same calls, same number of
   queries written: it **ties or beats evolution on all 4 questions** (+2.1 mean). Only
   `susceptibility_testing` is clear on its own (528-531 vs 500-507). Sid's 6 added
   questions settle it: **over 10 questions +2.1 [+0.8, +3.5], 23 of 30 pairs, 9 of 10
   questions, p = 0.004**, the same size on the new 6 (+2.0) as on these 4. On PubMed
   with Haiku, population + novelty selection is not what makes iterating work.
4. **Why is not settled — and it is not survivor depth.** Evolution spends 45% of its
   search judgments continuing survivors; the 3-per-call rewriter never repeats a query
   (91% fresh). But inside evolution, kept and fresh queries find about the same per
   judgment in every generation band (e.g. `antibacterials` gens 1-9: 0.54 vs 0.50; gens
   20+: 0.10 vs 0.12), so deepening is not what costs it. Per judgment, the two arms'
   search yields are within ~0.03 at every stage; the rewriter is slightly ahead between
   1,000 and 2,000 judgments. Amplify takes 17-18% of evolution's judgments against
   10-12% for the rewriter, at similar yield. *(Corrected 2026-11-29: an earlier version
   of this item claimed fresh queries beat deeper pages; the kept-vs-fresh yields above
   contradict that.)* Sid tested three explanations (`RESULTS_endterm_stage1.md`, Haiku):
   no survivors ties evolution (84.2), fresh queries judged 50 deep is worse (81.5), and
   showing the breeder every query run with its yield (`--history-in-prompt`) seemed to
   close the gap on these 4 (86.0 vs 86.2). **It did not replicate on 10 questions:**
   history adds +0.7 [−0.6, +1.9] to evolution, and the rewriter still beats evolution +
   history by **+1.4 [+0.1, +2.9], p = 0.045**, at equal calls *and* equal tokens. With
   Sonnet, history does nothing (86.6 → 86.8). The cause of the rewriter's edge is open.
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
.venv/bin/python scripts/test_coverage.py                       # coverage / rethink checks
.venv/bin/python -u eval/run_t1_pubmed.py --arms evo rw150 rw25 --max-dollars 6
.venv/bin/python -u eval/run_t1_pubmed.py --arms rw150c rw150x3c evoG --max-dollars 7.5
.venv/bin/python eval/analyze_t1_pubmed.py     # branch mix, yields, curves json
.venv/bin/python eval/plot_t1_pubmed.py        # the two charts
.venv/bin/python -u eval/run_t1_pubmed.py --arms covr --questions antibacterials --max-dollars 8.5
.venv/bin/python eval/analyze_covr_pubmed.py antibacterials
```

The driver skips run directories that exist and stops starting runs once the summed
spend passes `--max-dollars`. Each run's `run_meta.json` and `summary.json` are in
`eval/runs/pubmed_*_haiku_*` (the per-judgment logs are gitignored, ~237 MB).

## RAAC-inspired arm: sub-topic map + rethink on stall — worse (Haiku, paid)

Run 2026-11-30. Idea from *When Deep Research Agents Stagnate* (RAAC, arXiv 2608.15191):
an agent's search stalls as new documents dry up, and a controller watching novelty and
**criteria coverage** decides when to intervene with a fundamentally different query.
Our fitness is already exact novelty and Sid's dedup is their query-diversity signal
(null), so two pieces were new. Both are off by default in `run_evolution.py`:

- `--coverage-map`: the breeder keeps a list of the question's sub-topics (built from the
  question and the excerpts it already sees, never from MeSH), tags every query with one,
  and the prompt shows what each sub-topic's queries found. It is told to aim at
  sub-topics with no queries yet or whose queries are still finding.
- `--rethink-on-stall`: when fresh queries' yield over the last 2 generations falls below
  half of what fresh queries found earlier in the run, the next prompt asks for a
  diagnosis of why the search stalled and for at least half the queries on new angles.
  Cooldown 3 generations.

Arm: Sid's `--history-in-prompt` + both switches, `antibacterials` only (the question
with the most left to find), seeds 1-3, run ids `pubmed_covr_haiku_antibacterials_s<seed>`.
3 runs, **$0.159**, 27-28 calls, 0 fallbacks. Each run's maps and diagnoses are in its
`breeder_notes.jsonl`. `eval/analyze_covr_pubmed.py` prints everything below.

| arm | 1,000 | 2,000 | 3,000 | 4,000 | found at 4,000 by seed |
|---|---:|---:|---:|---:|---|
| evolution | 32.3 | 52.4 | 64.2 | 69.7 | 1277, 1287, 1285 |
| evolution + history (Sid) | 31.2 | 54.0 | 64.9 | 71.0 | 1267, 1354, 1302 |
| history + map + rethink | 30.0 | 49.7 | 58.8 | **65.5** | 1216, 1191, 1208 |

1. **−78 papers against evolution and −103 against evolution + history.** No seed of
   the new arm reaches the lowest seed of either baseline.
2. **The map fragments the search.** It grows from 12-14 sub-topics to 62-69, nearly every
   one with 1-4 queries. Relevant papers are not spread evenly over sub-topics. A few
   broad clusters hold most of them, and "no queries yet" sub-topics such as
   organometallic complexes or short-course antibiotic therapy are small. bm25 is where
   it shows: yield 0.34 vs 0.52 between 1,000 and 2,000 judgments, and 0.16 vs 0.29
   between 2,000 and 3,000. The map does move judgments to exact (11% vs 6-9%, at 0.55),
   but not enough to make up for it.
3. **The rethink step does not pivot.** It fired 4-5 times a run. Fresh queries written
   at a stall found 9.6-13.3 new per 100, the same as the 2 generations before
   (12.4-13.9). The diagnoses read well ("recent queries have saturated the mainstream
   vocabulary ...") but the queries that follow them do not find more. The 2 generations
   after are higher (16.5-20.8), but the trigger fires on a dip, so some recovery is
   expected anyway. It touched ~6% of judgments, too few to cause the loss in item 1.
4. **Why it fails here when it works for RAAC:** coverage suits questions where every
   criterion must get some evidence. Find-all recall is the opposite. A judgment is
   worth most where relevant papers are dense, and an even spread over sub-topics sends
   judgments where they are sparse. Not worth tuning or running on the other questions.

## F1 over all 10 questions (free)

`eval/plot_pubmed10.py` draws recall vs judgments from the committed logs, using the
same run sets as `eval/paired_ci.py`'s headline: RRF = `cmp_rrf_gen0_<q>`, evolution =
Sid's control `lb_haiku_ctl_<q>_s<seed>`, rewriter = `pubmed_rw150x3c_haiku_<q>_s<seed>`.
Its end points reproduce the published numbers (+10.9 over RRF, +2.1 rewriter over
evolution).

![mean recall over 10 questions](results/f1_pubmed10_mean.png)
![per question](results/f1_pubmed10_panels.png)

**Rewriter minus evolution every 500 judgments** (Haiku, 10 questions x 3 seeds; Sonnet,
4 questions x 1 seed; mean recall in brackets, evolution / rewriter):

| judgments | Haiku diff | 95% CI | p | Haiku recall | Sonnet diff | Sonnet recall |
|---:|---:|---|---:|---|---:|---|
| 500 | +0.3 | [−0.6, +1.3] | 0.36 | 30.1 / 30.4 | +0.7 | 33.8 / 34.5 |
| 1,000 | +0.3 | [−0.9, +1.5] | 0.54 | 46.3 / 46.5 | −1.6 | 56.4 / 54.8 |
| 1,500 | +0.7 | [−0.3, +1.8] | 0.08 | 56.5 / 57.2 | −1.6 | 67.9 / 66.3 |
| 2,000 | **+1.6** | [+0.6, +2.7] | **0.010** | 63.3 / 64.9 | −2.5 | 75.2 / 72.7 |
| 2,500 | +1.3 | [−0.1, +2.6] | 0.07 | 68.5 / 69.8 | −1.4 | 79.9 / 78.4 |
| 3,000 | +1.1 | [−0.2, +2.4] | 0.07 | 72.7 / 73.8 | −0.7 | 83.1 / 82.4 |
| 3,500 | +1.1 | [−0.1, +2.3] | 0.08 | 75.7 / 76.8 | −0.3 | 85.4 / 85.1 |
| 4,000 | **+2.1** | [+0.8, +3.5] | **0.004** | 78.1 / 80.2 | +1.7 | 86.6 / 88.3 |

**Caveat: much of the last 500 is our replay rule, not written queries.** The capped
rewriter runs out of writer calls near the end (Haiku: replay starts at a median of
3,573 judgments, in 29 of 30 runs; Sonnet: 2 of 4 runs) and then re-runs its past query
with the best latest yield, with no LLM call. In judgments 3,500-4,000 the Haiku
rewriter spends 64% of its judgments on replays, which find 9 per 100 against 6 for
freshly written queries; overall it finds 7.8 per 100 there against evolution's 5.4
(Sonnet: 8.1 against 2.5, replays at 23 per 100). So the jump from +1.1 at 3,500 to +2.1
at 4,000 (Haiku), and the Sonnet flip from −0.3 to +1.7, coincide with replaying the
best old query, an elite-like rule. Before replay starts, the rewriter is +1.1 to +1.6
ahead with Haiku (significant only at 2,000) and behind with Sonnet. Report the
4,000-judgment lead with this caveat.

## T2 over 10 questions: novelty fitness off and population 12 — both null (Haiku, paid)

Run 2026-11-30. The two T2 ablations the plan lists that had not been run on PubMed.
Default loop plus one switch, Haiku 5.5, seeds 1-3, budget 4,000, all 10 questions,
run ids `pubmed_raw_haiku_<q>_s<seed>` (`--fitness-mode raw`: a query is scored by
precision over its own top 25, counting papers already found, instead of new finds per
judgment) and `pubmed_p12_haiku_<q>_s<seed>` (`--population-size 12`: 3 survivors + 9
new per generation, about half the generations). 60 runs, **$1.39**, 0 fallbacks. The
added 6 questions need the 10-question key; it was built to a separate file
(`labels_mesh10.jsonl`, byte-identical to the one Sid's runs record) and passed with
`--labels`.

| A minus B (recall points) | 500 | 1,000 | 2,000 | 4,000 | 95% CI at 4,000 | p (10 q) | pairs ahead |
|---|---:|---:|---:|---:|---|---:|---:|
| novelty off − evolution | +0.0 | +0.2 | +0.0 | **−0.1** | [−0.9, +0.8] | 0.82 | 14/30 |
| population 12 − evolution | −1.2 | −0.4 | +0.4 | **−0.2** | [−1.5, +1.0] | 0.70 | 14/30 |
| population 12 − rewriter | | | | −2.3 | [−3.7, −1.0] | 0.016 | 7/30 |

| arm | LLM calls / run | generations | input tokens | output tokens | $ / run | recall at 4,000 |
|---|---:|---:|---:|---:|---:|---:|
| evolution (Sid's control) | 28.8 | 29.8 | 168k | 16.7k | 0.025 | 78.1 |
| novelty fitness off | 28.3 | 29.3 | 164k | 16.5k | 0.025 | 78.0 |
| population 12 | 16.6 | 17.6 | 104k | 22.4k | 0.022 | 77.9 |

1. **Novelty fitness does nothing measurable on PubMed.** Within 0.2 points at every
   budget. The plan predicted the population would converge and recall drop; it does
   not. Abhishek's TRQA ablation is also a null (`ab392e0`), where he traces it to
   all-zero ties (64.7% of selections). On PubMed ties are only 8-9% (Sid), so here
   fitness decides most selections, yet changing how it is computed still does not
   move recall.
2. **Population 12 ties evolution with 42% fewer LLM calls** (16.6 vs 28.8). It is
   behind at 500 (−1.2 [−2.0, −0.4], p = 0.014): it breeds about every 230 judgments
   instead of every 135, so it adapts more slowly at first. By 2,000 it has caught up.
3. **With the earlier nulls this closes T2 on PubMed.** Every knob of the selection
   machinery has now been turned without moving recall at 4,000: fitness (this run),
   per-branch vs global elites (item 7 above), survivors vs none (Sid, +0.1), and
   population 6 vs 12 (this run). What moves recall is iterating at all (+10.9 over
   RRF) and what the writer is asked to produce per call (rewriter +2.1).

![T2 ablations, mean recall over 10 questions](results/t2_pubmed10_mean.png)

Reproduce:

```bash
find eval/runs -name '*.jsonl.xz' -exec xz -dk {} +
.venv/bin/python -u eval/run_t1_pubmed.py --arms raw p12 --questions all \
    --labels <a labels file with all 10 questions> --workers 4 --max-dollars <cap>
PUBMED_LABELS=<same file> .venv/bin/python eval/paired_ci.py raw haiku_ctl
PUBMED_LABELS=<same file> .venv/bin/python eval/paired_ci.py p12 haiku_ctl
.venv/bin/python eval/plot_pubmed10.py                                    # F1, 10 questions
.venv/bin/python eval/plot_pubmed10.py --extra raw p12 --out-prefix eval/results/t2_pubmed10
```

## Sonnet check: rewriter vs evolution with the stronger model (paid)

Run 2026-11-30. The 3-per-call rewriter with Sonnet 5.5, next to Sid's Sonnet evolution
runs: same seed (2020), gen0, settings and budget, writer calls capped at each evolution
run's count (26 / 27 / 26 / 28). Run ids `pubmed_rw150x3c_sonnet_<q>_s2020`. 4 runs,
**$2.00**, 0 fallbacks.

| question | Sonnet rewriter | Sonnet evolution | difference | rewriter calls / $ | evolution calls / $ |
|---|---:|---:|---:|---|---|
| water_pollutants | 569 (95.3) | 572 (95.8) | −3 | 23 / 0.40 | 26 / 0.36 |
| susceptibility_testing | 548 (92.6) | 538 (90.9) | +10 | 28 / 0.53 | 27 / 0.40 |
| antibacterials | 1,353 (73.5) | 1,244 (67.6) | **+109** | 26 / 0.49 | 26 / 0.40 |
| combination_chemo | 414 (91.8) | 415 (92.0) | −1 | 27 / 0.58 | 28 / 0.45 |

Paired (`paired_ci.py sonnet_rw3 sonnet`), rewriter minus evolution, recall points:

| budget | 500 | 1,000 | 2,000 | 4,000 |
|---|---:|---:|---:|---:|
| mean | +0.7 | −1.6 | −2.5 [−4.2, −0.8] | **+1.7 [−0.4, +4.4]** |

1. **Same direction as Haiku at 4,000, not conclusive.** +1.7 against Haiku's +2.1, but
   it comes from one question (`antibacterials`, +109 papers); the other three are
   within ±10 papers. One seed per question and 4 questions (p floor 0.125).
2. **The middle of the run differs.** With Sonnet, evolution is ahead at 1,000-2,000
   (−2.5 at 2,000) and the rewriter overtakes late; with Haiku the rewriter leads from
   2,000 on.
3. **Sonnet helps the rewriter more than evolution at 4,000:** Sonnet rewriter − Haiku
   rewriter +2.1 [+0.2, +3.5], against Sonnet − Haiku evolution +2.5 [−0.7, +5.7].
   Both cost ~16x more per run for ~2 points.
4. **Tokens:** the Sonnet rewriter reads 1.45x Sonnet evolution's input tokens (213k vs
   148k on average) and costs 1.25x, as with Haiku.

## Open — suggested next

- **Every arm stagnates the same way:** search yield falls from ~0.33 per judgment
  (first 1,000) to 0.02-0.05 (last 1,000) on three questions, where 91-96% is already
  found. On `antibacterials` Sid finds that the 232 papers no run reaches are mostly
  key noise (sirolimus and other incidental antibacterials). A single run's other misses
  are found by other runs, but splitting the budget across runs loses 6-9 points.
- **Does it hold on TRQA?** Abhishek's TRQA arms (no survivors, population 12) test
  evolution variants, not the rewriter; on TRQA breeding re-ranks rather than explores
  (`a4b5415`), where on PubMed 79% of evolution's extra finds are new territory (Sid,
  `93ff719`). The rewriter has not been run there.
- SEC column of T1 (one question); ReAct baseline not built.
