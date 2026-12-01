# Lane C — TRQA campaign, judge, scale

Working tracker for Abhi's lane. `endterm_plan.md` section 7 is the standing spec;
this file is the live state: what we decided, why, what is still open, and in what
order it gets done. Update it as things land.

**No TRQA content in this file, ever.** TRQA's authors ask that no examples appear
online, a canary is embedded in the data, and this repo is public. Query text,
document ids and qrels stay on local disk. `collections/trqa/.gitignore` denies
everything by default; do not weaken it.

Last updated 2026-11-30. **Start at section 0** — it is the current state and the
index to every results document. Section 7 is the 2026-11-29 snapshot, kept for its
diagnosis of the 20 Sonnet campaigns; its headline ("evolution ties RRF") was
superseded the next day by the main campaign and is marked as such below.

---

## 0. Where this stands, and the index (2026-11-30)

### Headline, 50 held-out queries, budget 1,000 entities, oracle judge

```
 budget     BM25    dense      RRF  evolution   vs RRF   wins  loss  ties   sign p
    100    30.34    21.38    31.21      35.12    +3.92     27    13    10   0.0385
    200    44.42    31.38    44.13      52.39    +8.27     34     8     8   0.0001
    400    59.31    45.30    59.26      68.83    +9.57     33    10     7   0.0006
    600    68.75    55.18    69.07      76.88    +7.80     28     8    14   0.0012
    800    74.72    63.19    76.49      81.70    +5.21     24    12    14   0.0652
   1000    79.39    69.03    80.72      86.33    +5.61     19     9    22   0.0872
```

Both sides are scored on **entities examined** with identical passage-to-entity
aggregation. Two earlier errors that flattered us (passage-vs-entity budgeting,
unaggregated baselines) are fixed; see `eval/RESULTS_trqa_main_campaign.md`.

### The control that protects the headline

`RESULTS_trqa_static74.md`: 74 queries written BLIND (no judge feedback, same model,
same prompts, same count) fuse to **42.24 / 74.86 / 90.38** against archive fusion's
**56.32 / 82.43 / 91.99** at k=100/400/1000 on 10 campaigns — **+14.07 at k=100 on a
9-0 split, p=0.0039**. The evolutionary search writes genuinely better queries, not
merely more of them. Blind-74 does beat the *live loop* at k=100 (42.24 vs 37.90),
which is the allocation defect archive fusion fixes, found a third time.

### The largest single improvement: archive fusion

The loop writes a median of **74 queries and lets 12 vote**. Fusing every query
ever written — zero labels, zero model, **not one extra API call**, since the
queries were already paid for — gives, over the same 50 campaigns:

```
 budget   gen0  archive  archive_w  evolution   archive-evolution   sign p
    100  35.12    47.39      54.71      35.12             +12.27   0.0000
    400  63.81    76.10      79.96      68.83              +7.26   0.0000
   1000  82.35    89.02      90.84      86.33              +2.70   0.0005
```

`archive_w` weights each query by its realized precision, shrunk toward the corpus
rate. The implementable online form (`progressive`: at generation *g*, fuse the
archive so far) is +2.77 at k=400 (p=0.0052) in replay and ran live as
`progressive_n10` — direction held, 0 fallbacks, $0.8813. Mechanism: **voting is
decoupled from survival**; `select_elites` still picks breeding parents.

### Archive fusion is a property of ALLOCATION, not of our breeder

`RESULTS_trqa_rewriter_archive.md` (live, $1.3685): the same free lever applied to Lane
A's single-thread rewriter — a generator we did not build — gives **+3.66 at k=600 on a
6-0 split (p=0.031)**, the same magnitude and the same mid-curve shape it has on our own
loop (+1.99 at k=600 there, same 10 campaigns). Meanwhile the two architectures **tie**
under equal allocation (92.06 vs 92.37 at k=1,000, no consistent sign). The generator is
not where the recall comes from; the allocation is.

Do not confuse the two comparisons. Against the **plain rewriter** the lever wins;
against **evolution + archive** it is a null. Both are in that document.

### Adopted configuration (every element measured, none assumed)

| setting | evidence |
| --- | --- |
| Sonnet breeder, Sonnet-written gen0 | 12-1 at k=300 over 20 queries vs Haiku |
| `entity_aggregation: rrf` | +4.6 points; an entity has ~6.89 passages |
| corrected `exact` branch guidance | the shared guide called the branch complete; it is cut at k |
| `fuse_population: all` (consensus allocation) | +0.074 at k=100, p=0.0034, replicated 3x |
| `fuse_population: archive` (new) | +2.70 to +12.27 over the full loop, free |
| population 12, `generation_allowance [100, 150x6]` | 14-0 at k=200 pooled, p=0.0001 |

Measured and **off**: question seeding, elite tiebreak, `elites_per_branch=0`, free
branch choice, query history (twice), minimum-agreement threshold, random
immigrants, random sampling of the retrieved pool, an online feature reranker.

### Index — every TRQA results document

Newest first. All are aggregates only; all state their cost.

| document | settles |
| --- | --- |
| `RESULTS_trqa_rewriter_archive.md` | **The lever transfers.** Archive fusion on Lane A's rewriter: **+3.66 @600 (6-0, p=0.031)** over the plain rewriter, matching its size on our own loop — while the two architectures tie (92.06 vs 92.37 @1000). Settles the writing-time caveat `RESULTS_trqa_rewriter.md` left open: the rewriter's queries still fuse better when fed archive outcomes (0-6 @600, p=0.0312), but both arms score 5-7 points higher fused than live, which is why the gap never converts. $1.3685. |
| `RESULTS_trqa_static74.md` | **The control archive fusion owed.** 74 queries written BLIND vs the loop's own, matched count, same scoring: evolved queries win **+14.07 @100 (9-0, p=0.0039)** and +13.48 @200. "More queries, not better ones" is dead. But blind-74 beats the *live loop* at k=100 (42.24 vs 37.90) — the queries are good, the early allocation wasted them. $0.6974. |
| `RESULTS_trqa_adaptive_live.md` | `k=3 +backload` live: **a null** (-0.21 @100 against a predicted +6.15). No starvation either — min 2 positives to gen 1, bred-query precision rose 24.8% -> 43.3%. The replay was wrong about the risk and the reward; it models no amplify step. $0.9355. |
| `RESULTS_trqa_rewriter.md` | **The adaptive baseline, finally run here.** Live it is a **tie** at every budget — population + novelty selection buys nothing. With allocation held constant by fusing both query sets identically, **the rewriter's queries beat ours by 6.13 at k=400 (2-14, p=0.0042)**. Our allocation was compensating for worse queries. $2.61. |
| `RESULTS_trqa_adaptive_recall.md` | What the freed budget buys. Hard back-loading's +9.54 was **half a late-generation effect**, not a gen-0 one; separating them gives `k=3 +backload` **+6.15 @100, +2.13 @400 at the current schedule's exact risk profile**. Worth +0.22 at k=1000, i.e. nothing at the headline budget. Free. |
| `RESULTS_trqa_adaptive_gen0.md` | Is the adaptive rule a tuned constant in disguise? No cliff in k, the tuning set picks the same k as the evaluation set, and it transfers across an **860x density difference** (SEC) without adjustment — k=3 costs 10 judgments there and 30 here. Free. |
| `RESULTS_trqa_starvation.md` | Can generation 0 be made cheap? The regression says starvation is not measurable, but exact truncation of the logged judgment order says a 20-judgment generation 0 leaves **11 of 50 campaigns with zero positives** to breed from. Kills the fixed back-loaded schedule; proposes an adaptive one. Free. |
| `RESULTS_trqa_sweep2.md` | Budget schedule: back-loading is +9.55 at k=100, front-loading significantly worse. Diversity-selected voters are **worse than random** — redundancy is signal, not waste. Free. |
| `RESULTS_trqa_fusion_sweep.md` | 20 fusion variants. k0=60 near-optimal; ballot truncation badly harmful (-8.54); branch-balancing hurts; dedup null; `votes^1.0` the one open candidate. Free. |
| `RESULTS_trqa_progressive_live.md` | Archive fusion under real breeding, 10 campaigns, $0.8813. Archive grew 12 -> 61.7, 0 fallbacks, positive at 5 of 6 budgets (n=10, underpowered by design). |
| `RESULTS_trqa_random_sampling.md` | Reserving budget for random draws: every mix loses, monotone in both knobs. The breeder-feedback pathway is closed too. Free. |
| `RESULTS_trqa_archive_fusion.md` | **The main result above.** Also documents the vote double-counting bug that nearly produced a wrong headline. Free. |
| `RESULTS_trqa_feature_ceiling.md` | Oracle in-sample linear fit over 14 label-free features = 91.78 vs evolution 86.33: headroom is real and lives in the ranking, but cannot be learned per query (~20 positives at 0.53% prevalence). Online reranker closed. Free. |
| `RESULTS_trqa_static_gen0.md` | The missing control. Breeding pays over a static ensemble of the same 12 queries, and what it contributes is **re-ranking, not exploration**: 97.8% of each answer set is reachable at gen 0; 99.1% of breeding's recoveries were already reachable. Free. |
| `RESULTS_trqa_main_campaign.md` | The headline, 50 queries, $4.9204. Fairness of the comparison, and the caveats. |
| `RESULTS_trqa_fitness_ablation.md` | `novelty` fitness is the problem, but not in the predicted way: `new_found` collapses 6.89% -> 0.59% while true precision is flat — the collapse is judgment *order*. $2.1813. |
| `RESULTS_trqa_improvement_arms.md` | Five arms, one worked (consensus allocation). Tests Arnav's PubMed "batch size, not selection" finding here; it does not transfer. $8.38. |
| `RESULTS_trqa_n20_retest.md` | The step-3 bundle re-tested at n=20. $2.86. |
| `RESULTS_trqa_immigrants.md` | Stratified random immigrants: viable on PubMed, dead here. Answer-set density predicts the reversal. Free. |
| `RESULTS_trqa_branch_options.md` | What other branches are worth a slot. Free. |
| `RESULTS_trqa_baseline_check.md` | Evolution against a correctly-costed BM25 baseline, and the unit problem (passages vs entities). Free. |
| `RESULTS_trqa_gen0_seeding.md` | Seeding the question verbatim into gen 0. $0.2969. |
| `RESULTS_trqa_gen0_author.md` | Does the breeder's own gen 0 help? |
| `RESULTS_trqa_breeder_bakeoff.md` | Haiku vs Sonnet, decision rule fixed before the numbers existed. $0.7054. |

### Two properties that make most of this free

1. **Budget-prefix.** The loop reads `remaining` only as a stop condition, so recall
   at every k <= budget is recoverable from one run's `judgments.jsonl` (`seq` +
   `relevant`). No control run has to be paid for — `report_campaign.py:campaign_curve`
   is the reader.
2. **Static index.** A query's ranking never changes, so a campaign's rankings can be
   cached once and replayed against any fusion rule. `replay_fusion_sweep.py` writes
   that cache; `replay_sweep2.py` reuses it and runs in seconds.

### Still open

- **static-74** (~$0.90 at n=10): separates "more queries" from "evolutionary
  search". The one control archive fusion creates and does not yet have.
- **3-branch RRF baseline** (free): `baseline_rrf_by_entity.py` fuses only
  bm25+dense and ignores the available `exact` branch.
- **Confirm on the 40 untouched held-out ids**: `votes^1.0` and the back-loaded
  schedule are hypotheses from sweeps over already-mined campaigns, not results.
  20 variants over the same 50 campaigns means a Bonferroni threshold of 0.0025.
- **Score-based fusion** (idea 6): needs `search_scored()` in `engine.py` to surface
  BM25 scores and faiss distances; the rankings cache holds ranks only.
- **Extend `progressive` to the remaining 40 ids** (~$3.50) to reach detectable n.
- The believed-vs-actual **LLM-judge-in-loop** run (~$4.50), still outstanding.
- **Tell Lanes A and B about archive fusion.** It is a property of consensus fusion,
  not of TRQA, and costs nothing to try. Sid's PubMed crossover (+2.0 at 250, -1.6
  at 4,000) means it may reverse there.

### Where the code lives

All TRQA work is confined to `scripts/trqa/` plus markdown in `eval/`. The shared
files (`evolve.py`, `breeder.py`, `search.py`, `ledger.py`, `embedders.py`) have
**zero diff** since `220b456`, so Lane A's and Lane B's runs are unaffected. The one
production change is `fuse_population="archive"` in `scripts/trqa/trqa_loop.py`.

Replay scripts, all free and all reading only cached rankings or finished logs:
`replay_gen0_static.py`, `replay_archive.py`, `replay_sampling.py`,
`replay_diversity.py`, `replay_fusion_sweep.py`, `replay_sweep2.py`,
`feature_ceiling.py`. Each has a docstring giving its exact invocation.

---

## 1. Decisions taken

**In-loop judge is the oracle for all science; LLM judge for one honest run.**
TRQA's silver qrels judge the campaign for free. That is not only a budget choice:
an LLM judge in the loop puts its own error into *both* arms of every ablation and
blurs the thing being measured. The LLM-judge run happens once, on the winning
configuration, to report believed-vs-actual recall. Scaling it to every run is also
simply impossible — 1,000 judgments x 900 queries is ~900,000 calls, about $40.

**Evaluate on a 100-query subset, not all 900.** With Sonnet as breeder a 900-query
run is ~$71, over twice the remaining budget. 100 queries detects a 5-point
difference between methods (per-query recall sd is 25.2, so SE = 2.5).

**Recompute BM25 / dense / RRF on the chosen 100.** The baselines use no LLM, so
this is free. A random 100 drifts from the full-set baseline by -2.3 to +1.9 points
depending on seed (measured, 3 seeds at each of n=50/100/200), so comparing a
subset run against the published 72.05 / 73.04 would hand us several points of
noise in whichever direction flattered us. Report the full-900 baselines alongside,
for reference.

**Breeder model: Sonnet**, decided by a paired sign test over 20 queries, not a
mean. See section 2.

**Ablations are sized to the effect they predict**, not to the smallest effect we
might ever want to see:

| sweep | predicted effect | n |
|---|---|---:|
| Haiku vs Sonnet breeder | small (+3.5 pts on SEC) | 10, then 10 more |
| `--fitness-mode raw` | large — population collapse | 20 |
| `--elite-mode global` | large — an arm dies; 37.2% of the union is single-arm | 20 |
| metadata amplify on/off | unknown; direction is what matters | 20 |
| ~~k-means stratified immigrants~~ | **dropped 2026-11-29 — not viable, see §3.2** | — |

If a "large" ablation comes back as a 3-point difference, that is the signal to
spend more on *that one*, which is better than paying for precision up front.

**Metadata amplify is expected to stay off for TRQA, but gets measured first.**
The metadata available is product category, and 900/900 queries have all their
answers inside exactly one category — so a category-aware amplifier is close to
reading the answer key. We measure on/off anyway: a large jump is not a result to
claim, it is a *quantified leakage demonstration* for the limitations section.

**gen0 is generated from the question text, not hand-written.** On SEC and PubMed,
generation-0 queries are hand-written per question before anyone sees a label. With
100 campaigns that is not possible, so the breeder writes gen0 from the question
text alone. This still satisfies the leakage rule — the question is what a real
agent receives — but it is **a different protocol from the other two collections
and must be stated plainly in the report**, not left for a reviewer to find.

---

## 2. Breeder model test — decision rule, fixed before the numbers exist

Both arms on the **same queries, same gen0, same seed**. Count queries where Sonnet
beats Haiku. Sign test:

| Sonnet wins | p | verdict |
|---|---|---|
| 10/10 | 0.002 | Sonnet |
| 9/10 | 0.011 | Sonnet |
| 8/10 | 0.055 | run 10 more |
| <=7/10 | >=0.17 | run 10 more |

At 20: 17+/20 is p<0.002, 15/20 is p=0.021, 14/20 is p=0.058.

Why not a difference of means: at n=10 the SE of the mean difference is ~8 points
and the effect we are looking for is 3.5, so a mean comparison at this size returns
a number that looks like an answer and is not.

Recorded here **before running** so a 7/10 does not get rationalised afterwards.

**gen0 is written by Haiku and shared by both arms.** The alternative — each model
writes its own openers — measures the model end to end but confounds opener quality
with breeding quality, and at n=10 that extra variance costs more than the realism
buys. Holding gen0 fixed makes the test answer one question: *given the same
starting population, which model breeds better?* The report must say so; "Sonnet
writes better opening queries" is **not** a claim this test can support.

Run: `bakeoff_haiku_n10` / `bakeoff_sonnet_n10`, seed 0 sample, budget 1,000,
oracle judge, gen0 cache `collections/trqa/gen0/` (gitignored — it contains TRQA
question-derived text).

**Result (2026-11-28): the pre-registered test did not fire.** 3 Sonnet, 2 Haiku,
**5 ties** at budget 1,000 — 3/5 non-tied, p = 1.0. Five queries saturated at
recall 1.000 in both arms, which is the ceiling predicted in section 4b. Full
numbers in `eval/RESULTS_trqa_breeder_bakeoff.md`. Spend $0.7054.

A post-hoc budget sweep shows Sonnet ahead in the mean at every k past divergence
and 6/6 on non-tied pairs at k=300 and k=500 (p=0.0312) — but that sweep was not
pre-registered, the two k values are nested prefixes of the same runs, and five k
values were examined. **Treated as a hypothesis, not a result.**

**Batch 2 (seed 1, zero overlap, 9 of 10 categories, k=300 pre-registered) is
done.** It gave 6 of 7 non-tied wins, p = 0.125 — **it did not clear its own
>=8/10 bar**, three ties having shrunk the sample again. The direction reproduced:
Sonnet won every non-tied pair at k=1,000 and lost one pair in the batch.

**Pooled over all 20 queries at k=300: Sonnet 12, Haiku 1, 7 ties — sign p =
0.0034, Wilcoxon p = 0.0134.** Ahead in the mean at every k past divergence in
both batches; 5-0 at k=200 and 12-1 at k=500, so the conclusion does not hinge on
k=300. Strict reading (batch 2 alone) is p = 0.125, and that caveat goes in the
report.

**DECIDED: Sonnet is the breeder.** Whole bake-off cost $1.3546. A 100-query main
campaign projects to $6.64 on Sonnet vs $0.42 on Haiku.

---

## 3. Open questions, in order

1. **Which 100 queries.** Random with a fixed seed is the defensible default and
   needs no justification in the report. Stratifying on anything derived from the
   labels (per-query baseline recall, entity count) selects the evaluation set using
   the key and invites the obvious objection. Stratifying on category is label-free
   but there are 63 categories, so a 100-query stratified sample is ~1.6 per cell.
   **Leaning: simple random, seed 0, documented.** Settle before any campaign runs.
2. ~~**Random immigrants: viable on TRQA?**~~ **SETTLED 2026-11-29: no.**
   k-means partitions built at k=40/256/1024/4096 (`scripts/trqa/build_kmeans.py`).
   Relevant entities concentrate strongly — half of an answer set sits in one cell
   covering 3% of the collection — but **a campaign cannot exploit it**: replaying
   real campaign logs, an immigrant targeting cells ranked on what was actually
   found yields **~0.2 finds per 100**, against bm25 1.96 / embedding 1.61 /
   exact 1.18 / amplify 2.08. The misses do not live near the finds.
   A split-half estimate said 1.015 and was **7x too optimistic** — it assumed the
   found set is a random half of the answer. Full numbers in
   `eval/RESULTS_trqa_immigrants.md`.
   **Generalisable finding worth reporting:** this contradicts Lane B's PubMed
   result (2-5 of 40 cells hold half the misses) because PubMed is 130-550x denser
   in relevant documents. Stratified immigrants scale with answer-set density and
   fall apart below ~0.01%.
3. **Whether to spend ~$4 replicating the breeder-model result** beyond the sign
   test. Current answer: no, cite the SEC ablation.
4. ~~**BLOCKER:** budget and baseline k are different units.~~ **SETTLED
   2026-11-29.** `endterm_plan.md:307` scores baselines over k retrieved
   **passages**; a campaign budget buys **entities**. Re-scored in the campaign's
   own currency by `scripts/trqa/baseline_by_entity.py` and
   `scripts/trqa/baseline_rrf_by_entity.py`:

   | entities | BM25 | dense | RRF |
   |---:|---:|---:|---:|
   | 100 | 28.87 | — | — |
   | 1000 | **76.18** | — | — |

   over all 900 for BM25; over the 20 bake-off queries BM25 82.27 / dense 77.66 /
   **RRF 86.48**. **The headline uses entities examined, and the baseline is RRF.**
   The published 72.05 is 4.13 points too generous to us and must not be the
   comparison.
5. **Does the method beat RRF at all on TRQA?** Currently **no** — see section 7.
   This is the question the main campaign exists to answer, and it is open.

---

## 4. Order of work

1. ~~Build the TRQA adapter~~ **done 2026-11-28** — see section 5.
2. ~~Breeder model test~~ **done 2026-11-28 — Sonnet, 12-1 at k=300 over 20 queries.**
3. ~~Re-cost the baselines in entities~~ **done 2026-11-29**, open question 4.
4. **Fix the opening** — the one lever with measured headroom (section 7):
   seed gen0 with the question text, and consider widening the population.
   Nothing else is worth running until the campaign opens at the baseline.
5. Settle open questions 1 and 2; pick and freeze the 100-query set.
6. Regenerate BM25 / dense / RRF baselines on that set (free).
7. Main campaign vs those baselines.
8. Ablations per the table in section 1.
9. Judge bake-off (PubMed, 500 stratified abstracts, 4 models, positive-class
   scoring) and the believed-vs-actual run.

---

## 4b. Budget on TRQA — the ceiling, and why the curve is free

Measured over all 900 queries: **answer sets are 4–50 entities, median 20, mean
22.3**; 24% of queries have <=10 relevant entities. Budget 1,000 is therefore ~50x
the median answer set, and in the bake-off several queries reach recall 1.000. Two
consequences:

1. **A single budget-1,000 number is a ceiling measurement** for a good fraction of
   the set, and two breeders compared there mostly tie, where a sign test is blind.
2. **The fix costs nothing.** The loop reads `remaining` only as a stop condition,
   so the first k judgments of a budget-1,000 run are bit-identical to a budget-k
   run, and `judgments.jsonl` records `seq` and `relevant` for all 1,000. **Recall
   at every k <= 1,000 is recoverable from one run's log.** So every campaign we pay
   for yields the whole recall-vs-budget curve, and the breeder comparison is run at
   k = 100/200/300/500/1,000 from the same logs.

This also makes the curve, not a point, the natural headline — which is the honest
answer to open question 4 as well.

---

## 5. The adapter — built, tested, measured

TRQA does **not** go through `chunk.py` + `build_index.py`. The corpus is 3.28M
passages / 2.2 GB, we already have a Lucene index (2.7 GB) and a FAISS HNSW index
(5.6 GB) over it, and the machine has 11 GB of RAM — rebuilding would cost hours and
would not fit. Instead `scripts/trqa/engine.py` presents the same surface the shared
code uses (`search`, `search_by_vector`, `get_vectors`, `get_text`, `chunks_of`,
`embedder`) over the indexes we already have. **No change to `evolve.py`.**

| file | what |
|---|---|
| `scripts/trqa/build_collection.py` | metadata cache + entity-level answer key, 4 s |
| `scripts/trqa/engine.py` | the engine |
| `scripts/trqa/run_campaign.py` | driver: one campaign per TRQA query |
| `scripts/trqa/test_engine.py` | 30 integration assertions, all passing |
| `collections/trqa/config.json` | paths and the breeder `corpus` block |

Vocabulary: **`filing_id` = TRQA entity (product)**, **`chunk_id` = passage**.
476,790 entities, 3,282,927 passages. Entity passages are contiguous in the corpus
(verified: 476,790 runs for 476,790 entities), so an entity is a row range, not a
list — that plus lazy text reads keeps the cache under 130 MB.

**Exact-phrase is solved.** pyserini's ordinary `search()` ignores quotes — `"cool
mist"` and `mist cool` return identical results — so the branch builds a Lucene
`PhraseQuery` against the Java API directly. One property changes and must be stated
in the report: **SEC's exact branch is complete (every match, no cutoff); this one is
ranked and cut at k.**

### Measured

| | |
|---|---|
| engine start (reads the 5.6 GB index) | 33–51 s |
| bm25 / exact / embedding, warm, k=2000 | 184 / 108 / **21** ms |
| first campaign in a process | ~23 s |
| every campaign after | **~1 s** + breeder latency |
| resident set | **7.8 GB of 11 GB** |

Two operational consequences, both already enforced in `run_campaign.py`:

- **Build the engine once and loop campaigns inside one process.** Dense search is
  494 ms cold and 21 ms warm; the cost is first-touch page faults on the HNSW graph,
  not the JVM. Per process that is a one-off; per campaign it would dominate.
- **Campaigns run sequentially, one process per machine.** At 7.8 GB resident a
  second process swaps. Parallelism here is bounded by RAM, not CPU — which is why
  the earlier "parallelise the campaigns" idea does not apply on this box.

`pyserini==2.4.0` is now installed in the repo `.venv` (it was only in the TRQA venv,
which has no faiss; the engine needs both). The full test suite still passes.

**Smoke test, 3 queries, stub breeder, budget 200:** ran end to end, mean entity
recall 0.256. That number means nothing — the stub breeder writes junk queries — but
the plumbing is proven: search, judge, ledger, amplify, elites, logging.

---

## 6. Budget

~$30 remaining of the $50 cap. Judging in-loop is $0 except where stated.

| item | cost |
|---|---:|
| breeder model test, 20 queries, both arms | ~$2 |
| main campaign, 100 queries, Sonnet | ~$8 |
| 4 ablations at 20 queries | ~$7 |
| judge bake-off, 500 abstracts x 4 models | ~$3 |
| believed-vs-actual, LLM judge, 100 queries | ~$4.50 |
| **Lane C total** | **~$25** |

That is most of what is left, so Arnav's and Sid's paid runs come out of the same
pool.

**Actuals to 2026-11-29: $1.6459 spent**, against ~$2 budgeted for the breeder
test alone — the bake-off came in at $1.3546 for four arms and the gen0 probe at
$0.2913. Sonnet is 15.9x Haiku per campaign, so the main campaign at 100 queries
is ~$6.64, not ~$8. **~$28.35 remains.**

---

## 7. Where the method stood on TRQA (2026-11-29) — superseded, kept for the diagnosis

> **Superseded by section 0.** The "evolution does not win at any budget" headline
> below predates entity aggregation, consensus allocation and the main campaign;
> evolution now beats RRF at every budget. The per-generation diagnosis in this
> section is still accurate and is why those changes were made.

**Against RRF, correctly costed, evolution does not win at any budget.** Paired
over the 20 bake-off queries (`eval/RESULTS_trqa_baseline_check.md`):

```
budget      RRF      evo      diff   evo wins   RRF wins   ties   sign p
   100   0.3586   0.2101   -0.1485          3         16      1   0.0044
   200   0.5029   0.4028   -0.1001          5         12      3   0.1435
   300   0.5941   0.5958   +0.0017          8         10      2   0.8145
   500   0.7571   0.7462   -0.0108          8          7      5   1.0000
  1000   0.8648   0.8660   +0.0011          3          6     11   0.5078
```

At k=1,000 the mean favours us by 0.0011 while the paired count favours RRF 6-3.
There is no advantage to report.

### Diagnosis, from the logs of 20 Sonnet campaigns (20,000 judgments)

1. **The opening is the wound.** k=100 happens before any breeding, so it measures
   gen0 alone. Haiku gen0 scored 0.043 there; Sonnet's own gen0 scored 0.174;
   RRF opens at 0.251. Letting Sonnet write gen0 is a 4x improvement and still
   short of the baseline's single move.
2. **Yield collapses after two generations.** Finds per 100 judged by generation:
   3.88, 3.44, 1.65, 1.18, 0.46, 0.45, 0.22, then **0.00 from generation 7 on**.
   Generations 0-1 produce 67% of all finds from 31% of the budget.
3. **Every campaign converges.** 20 of 20 hit an exhausted generation, and
   **31.6% of all judgments are spent after the last generation that found
   anything.** Worst case: last find in generation 1, then 775 dead judgments.
4. **Branch economics**, finds per 100: bm25 1.96, embedding 1.61, **exact 1.18**
   for 22% of the budget. Amplify 2.08, slightly above the search average.
5. **We win where retrieval is hard and lose where it is easy.** Of the 6 losses
   to RRF, 4 are queries where RRF already scores >=0.88 — the question alone
   nearly solves them and our paraphrases are each worse than the question.

### What follows

- **More generations is ruled out** — yield is zero by generation 7 and every
  campaign already exhausts.
- **More queries per branch is the indicated lever**: the failure is diversity,
  not depth, and late generations are measurably worthless.
- **Random immigrants are dead** (open question 2, settled 2026-11-29): ~0.2 finds
  per 100 against the weakest branch's 1.18. The 31.6% post-convergence waste is
  real and still needs an answer; this is not it.
- **Seeding gen0 with the question text** is untested and is the largest
  predicted lever — it starts the campaign *at* the baseline instead of 15 points
  below it, reads no label, and costs nothing. It also distinguishes "bad start"
  from "the loop adds nothing", which is currently unresolved.

### Latent bug, not the cause

`BRANCH_PLAN` in `run_campaign.py` is used only for its *length*; the breeder
picks its own branches. 4 of 20 gen0 populations came out `exact:3` rather than
2/2/2. Worth fixing, but those 4 include both the worst loser and the biggest
winner, so it explains nothing.
