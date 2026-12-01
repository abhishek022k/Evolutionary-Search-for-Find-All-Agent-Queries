# Endterm Stage 1 — results

Raw outputs behind Stage 1 numbers in `endterm_plan.md`, recorded so nobody re-runs
them to find out what they said.

> **What the PubMed results support (read this before quoting a number).** Intervals
> from `eval/paired_ci.py`, last section.
>
> 1. **Iterating beats static fusion.** Evolution +11.2 recall points over RRF at 4,000
>    [+7.0, +15.2], ahead on all 12 question-seed pairs; Sonnet +13.7 [+10.4, +16.9].
>    **Over all 10 questions** (Haiku, 3 seeds): +10.9 [+7.4, +14.6], 30/30 pairs ahead,
>    sign-flip p = 0.002, the smallest 10 questions allow (last section).
> 2. **A single rewriter beats evolution at equal LLM calls.** The 3-per-call rewriter
>    is +2.1 [+0.3, +3.9] on the original 4 and **+2.1 [+0.8, +3.5] over all 10
>    questions** (23/30 pairs, 9 of 10 questions, sign-flip p = 0.004). The edge is
>    at the end only: level through 2,000 judgments (+0.2 to +0.7, every interval
>    covers zero). Removing survivors ties evolution; judging fresh queries deeper loses.
> 3. **History in the breeder prompt does not close the gap.** On the original 4 it
>    seemed to tie the rewriter (−0.2 [−1.6, +1.5]); over all 10 it is behind it,
>    −1.4 [−2.9, −0.1] (p = 0.045), and adds only +0.7 [−0.6, +1.9] to the default loop
>    (p = 0.27). On Sonnet it does nothing.
> 4. **Fuse, then switch, fixes the opening at no cost.** Fused allocation until 500
>    judgments, then the default loop: +1.5 [+0.7, +2.4] over the default at 250
>    (p = 0.002, 10 q), level after (+0.6 [−0.5, +1.6] at 4,000). It no longer trails
>    RRF at 250. It does not close the rewriter's 4,000 edge (−1.4 [−2.7, −0.1]).
> 5. **Best PubMed system: the rewriter with a fused opening** (fused allocation until
>    500 judgments). +1.4 over the plain rewriter at 250 (p 0.01), level after; +1.7
>    [+0.7, +2.9] over default evolution at 4,000 (p 0.002, 10 q); +12.6 over RRF.
> 6. **SEC, the third collection, says reach sets the regime, not density.** Gen0
>    reaches 98% of SEC's answers (PubMed 57-87%, TRQA 97.8%); 95% of evolution's extra
>    finds are re-ranked (PubMed 21%); fusion pays at every budget (archive +1.6 at 1,000,
>    no end-of-run loss); the rewriter has no edge (+0.6). Best SEC result: Sonnet with
>    archive fusion, 87.3% (midterm Sonnet 85.9%). One question: seed-level intervals.
>
> So the +13.7 headline measures *iterating vs. not*, the plan's "of course iterating
> beats not iterating". It is not evidence for evolution over an adaptive baseline;
> lead the report with 1-3, the paper the plan calls "when population search helps and
> when a single rewriting agent suffices". With 4 questions no comparison can reach
> p < 0.05 at the question level (sign-flip floor 0.125); comparisons over all 10 can
> (floor 0.002). Report intervals either way.

---

## Lane B — where the embedding's misses sit

Run 2026-11-27. Plan: `endterm_plan.md` section 6.

**Question.** Our earlier claim was about where **BM25's** misses sit. The professor's
critique is about the **embedding** failing. If the embedding's misses were spread evenly
over the collection, no stratified sampler could find them faster than uniform sampling,
and stratified immigrants (Stage 2) would only help the BM25 arm.

**Answer: they are concentrated, about as much as BM25's.** Half of each arm's misses sit
in a small slice of the collection under both partitions that the arm cannot target,
and nowhere near that under the random null.

### Setup

- 72,297 MEDLINE abstracts, exploded MeSH key (tree ∪ PharmacologicalAction).
- Each arm is the screen's fused gen0 ranking (2 BM25 / 3 embedding queries, RRF), judged
  to budget 2,000. **Misses** = relevant documents outside that top 2,000. The embedding
  arm is the flat index (`flat` below); HNSW is identical here (index gap 0.00).
- Three partitions of the collection:
  - **journal**: `MedlineJournalInfo/NlmUniqueID`, 4,262 journals. Neither arm can see it.
  - **k-means**: 40 cells over the bge-small embeddings, faiss, seed 0. The embedding's own space.
  - **random**: 40 cells, uniform, seed 0. The null.
- **cells / share**: take cells in order of most misses first, and stop once they hold half
  of the arm's misses. *Share* is the fraction of the whole collection in those cells,
  which is the cost of sampling them.
- **top/100**: misses per 100 documents in the single richest cell, i.e. what blind
  sampling there would yield. **uniform** is the same over the whole collection.

### Table

```
question                 arm  misses  uniform     journal (4,262)            kmeans (40)            random (40)
                                                cells  share  top/100   cells  share  top/100   cells  share  top/100
water_pollutants        BM25     282      0.4       9   1.1%     14.8       1   2.7%      9.1      15  37.5%      0.8
water_pollutants        flat     165      0.2       8   1.2%     32.0       2   4.2%      3.9      13  32.6%      0.6
susceptibility_testing  BM25     259      0.4      26   7.4%     36.4       2   5.4%      4.8      14  35.1%      0.7
susceptibility_testing  flat     232      0.3      23   4.7%     28.8       2   5.4%      4.3      13  32.6%      0.7
antibacterials          BM25   1,102      1.5     120  16.4%     51.5       5  11.8%      9.5      18  45.1%      2.1
antibacterials          flat   1,320      1.8     129  16.3%     24.4       5  11.9%     11.9      18  45.2%      2.3
combination_chemo       BM25     225      0.3      29   4.4%      3.3       2   5.9%      5.6      14  35.2%      0.7
combination_chemo       flat     135      0.2      32   4.5%      3.3       3   7.9%      1.2      11  27.5%      0.4
```

### What to take from it

1. **Embedding misses are concentrated.** Covering half of them costs **1–16% of the
   collection by journal** and **4–12% by k-means cell**, against **27–45% for random
   cells**. Per question, the embedding row is within a few points of the BM25 row.
2. **They cluster in the embedding's own space, just not near the query.** Two to five
   of 40 k-means cells hold half the embedding's misses. Those documents are close to
   each other and far from every gen0 query vector. This is the semantic gap seen from
   the other side.
3. **The richest k-means cell beats uniform by ~6–20×** (1.2–11.9 vs 0.2–1.8 per 100 for
   the embedding arm). On `antibacterials`, BM25's richest cell gives 9.5 per 100, the
   only number from the withdrawn Stage 0 table that survived (it claimed 9.4).
4. **`antibacterials` is the broad case.** Its misses spread over ~120 journals, so a
   journal stratifier pays 16% of the collection there, against 1–7% elsewhere.

### Caveats

- **Journal top/100 is noisy.** The richest journal can be small, so its yield rests on
  few documents. Use the *share* column for journal, and top/100 mainly for k-means.
- **Ordering by miss count is an oracle view.** It uses the key to rank cells, so the
  *share* column is the best case for a stratifier, not what a blind sampler achieves.
  Stage 2 measures the blind version at equal budget.
- **One seed** for k-means and the random null.

Reproduce: `PUBMED_DIR=collections/pubmed python scripts/pubmed/screen.py`. The first
run encodes the collection (~22–27 min on an M3) and caches it in
`collections/pubmed/index/`; later runs reuse it.

---

## Lane B — metadata amplify, on vs off

Run 2026-11-28. Free: stub breeder (deterministic, no API) and the oracle MeSH judge.
Holding the breeder fixed isolates the component: the only difference within a pair is
`--metadata-amplify`. Budget 4,000, gen0 `collections/pubmed/gen0_<question>.json`, one seed.

```
question                 arm  judged  found  recall   amplify finds/judged   per 100
water_pollutants         off   4,000    518   0.868        146 / 700            20.9
water_pollutants          on   4,000    525   0.879        152 / 650            23.4
susceptibility_testing   off   4,000    461   0.779        114 / 625            18.2
susceptibility_testing    on   4,000    493   0.833        143 / 650            22.0
antibacterials           off   2,965  1,183   0.643        168 / 600            28.0
antibacterials            on   2,959  1,199   0.651        191 / 600            31.8
combination_chemo        off   3,886    395   0.876         72 / 700            10.3
combination_chemo         on   3,830    399   0.885         81 / 650            12.5
```

1. **On beats off on all four questions**, by +0.7 to +5.4 recall points, and amplify's
   own yield rises by 2.2–3.8 finds per 100 judged.
2. **The effect is small because the slot is small.** Amplify is ~16% of the budget
   (25 per generation), and metadata gets about a third of that by taking turns with
   vector and word amplify. The component's ceiling is bounded by that cap, not by
   the metadata signal.
3. **Nowhere near the plan's "68.3 per 100 for the top co-descriptor".** That number
   was not reproducible from the repo, and here the question's own key descriptors are
   hidden. Expect any honest metadata number to be far below it.

**Caveats.** Stub breeder, so this measures the component, not the method; real-breeder
runs are paid and not yet approved. One seed. `antibacterials` and `combination_chemo`
stalled before the budget: the stub breeder's population collapses (see "Stub-breeder
stall" below), so those pairs compare at ~equal but not full spend; the on arm spent slightly *less* and still found more. Per-source yield inside
amplify is not logged, so metadata's own finds per 100 are not separable yet.

Reproduce: `python run_evolution.py --config collections/pubmed/config.json --question
<q> --gen0 collections/pubmed/gen0_<q>.json --stub [--metadata-amplify]`.

### Follow-up: 3 seeds, and how close the visible tags are to the key (2026-11-29, free)

**Hiding the question's own key does not hide the answer.** Precision of the visible
MeSH tags (at least 30 abstracts) with each question's own key removed:

| question | base rate | most predictive visible tags |
|---|---:|---|
| water_pollutants | 0.83% | Estuaries 51% (35), Geologic Sediments 50% (147), Water Purification 47% (191) |
| susceptibility_testing | 0.82% | Fluconazole 63% (30), beta-Lactamases 57% (115), Cephalosporins 52% (42) |
| antibacterials | 2.55% | Tuberculosis, Multidrug-Resistant 89% (44), Drug Resistance, Bacterial 77% (211), **Microbial Sensitivity Tests 70% (574)** |
| combination_chemo | 0.62% | Vincristine 67% (30), Carboplatin 60% (40), Oxaliplatin 57% (37) |

These tags are 50-100x the base rate. Some are another question's key: "Microbial
Sensitivity Tests" *is* `susceptibility_testing`'s key, and Cephalosporins sits in
`antibacterials`'.

**Test.** Seeds 1-3 × 4 questions × 3 arms, stub breeder, budget 4,000, run ids
`lb_meta_{off,own,all4}_<q>_s<seed>`: off; on with the own key hidden (the default);
on with all four questions' keys hidden (253 descriptors). 36 runs, $0.
`eval/paired_ci.py`, recall points:

| A minus B | budget | mean | 95% CI | A ahead | water / suscept. / antibact. / combo |
|---|---:|---:|---|---:|---|
| own − off | 1,000 | +0.1 | [−0.8, +1.2] | 7/12 | −0.9 / +1.7 / −0.2 / −0.1 |
| own − off | 2,000 | +0.6 | [−0.5, +1.6] | 10/12 | −0.8 / +1.9 / +0.9 / +0.6 |
| own − off | 4,000 | +1.7 | [+0.4, +3.3] | 11/12 | +0.6 / +4.2 / +0.7 / +1.2 |
| all4 − off | 4,000 | +1.2 | [+0.3, +2.4] | 10/12 | +0.6 / +2.9 / +0.3 / +1.0 |
| all4 − own | 4,000 | −0.4 | [−1.2, −0.0] | 1/12 | +0.0 / −1.2 / −0.4 / −0.1 |

1. **Metadata amplify is worth about 1-2 points at 4,000 and nothing before 2,000.**
   The one-seed "+0.7 to +5.4" above was the top of that range.
2. **About a quarter of the gain came from other questions' keys.** Hiding them costs
   0.4 points, nearly all on `susceptibility_testing` (−1.2), where the hidden tags are
   antibacterial drug names. On `water_pollutants` and `combination_chemo` the extra
   hiding changes nothing, because no other key is near them.
3. **What is left still leans on near-key tags** (the table): MeSH tags are assigned
   by the same indexer who assigned the key, so treat +1.2 as an upper bound on what
   metadata from an independent source would give. Report it that way.

Reproduce: write `{q: <union of all values in mesh_hidden.json>}` to a file, point a
copy of the config's `metadata_hidden_path` at it, and run the `own` command with that
`--config`.

---

## PubMed head-to-head — evolution vs RRF at equal budget

Run 2026-11-29, free. Same question as the TRQA check in
`eval/RESULTS_trqa_baseline_check.md`. No unit problem here: one abstract is one
document is one judgment, so every arm spends the same currency.

- **RRF gen0**: `baseline.py`, RRF over the same six gen0 queries evolution starts from,
  judged down the fused list. The plan's honest baseline.
- **RRF question**: the config's question text on the bm25 and embedding branches, fused.
  The TRQA diagnosis arm. Its list runs out at ~3,200-3,500.
- **evo stub (+meta)**: the stub-breeder runs above (no LLM). A run that stopped early
  (stub stall) carries its final recall forward, which is conservative for evolution.

Recall % at each budget, mean over the four questions:

```
arm                100    250    500   1000   2000   3000   4000
RRF gen0           9.6   20.1   31.4   45.8   60.7   68.3   72.9
RRF question       6.0   12.6   20.5   33.0   48.7   57.5   61.0
evo stub           7.7   18.8   30.7   49.5   68.2   75.4   79.1
evo stub+meta      7.7   18.7   31.0   49.6   68.7   77.1   81.2
```

Evo stub minus RRF gen0, points:

```
question                   100    250    500   1000   2000   3000   4000
water_pollutants          -1.5   -0.7   -0.3   -0.3   +4.5   +6.4   +8.7
susceptibility_testing    -2.9   -2.2   -3.4   -1.0   +1.7   +1.2   +3.0
antibacterials            -1.0   -2.0   -0.8   +5.1  +11.7  +12.8   +7.1
combination_chemo         -2.4   -0.2   +1.8  +10.9  +12.0   +8.0   +6.0
```

1. **Same shape as TRQA, different ending.** Evolution is slightly behind at small
   budgets (-0.2 to -3.4 points up to 500), crosses over around 1,000, and is ahead on
   all four questions from 2,000 on (+1.7 to +12.8). On TRQA it only drew level.
2. **The TRQA gen0 diagnosis does not transfer.** On PubMed the hand-written gen0 beats
   the raw question text by ~12 points at 4,000 (3 of 4 questions). So "seed gen0 with
   the question" is not a free win here; test it per collection.
3. **This is not yet the method's win.** The stub breeder only rotates query words, so
   the gain comes from the loop: elites re-run deeper into their own rankings, and amplify
   is relevance feedback from confirmed finds. An *adaptive* baseline (Lane A, Stage 1)
   has relevance feedback too, so this result answers "does iterating beat static
   fusion" (yes, on PubMed) and not "does evolution beat iterating".

**Caveats.** n=4 questions, one seed, no significance test. Stub breeder only; the
real-breeder arm is paid and not yet approved. `antibacterials` and `combination_chemo`
stub runs stalled before the budget (2,965 and 3,886 judgments; see below).

Reproduce: `baseline.py --config collections/pubmed/config.json --question <q> --gen0
collections/pubmed/gen0_<q>.json`; the question-text arm uses a two-row gen0 with the
config's question on bm25 and embedding.

### Where the lead comes from — amplify off (`--amplify-cap 0`)

Same stub runs with amplify switched off, so only the population loop remains (elites
re-run deeper into their rankings, stub children). Free.

```
mean recall %       100    250    500   1000   2000   3000   4000
RRF gen0            9.6   20.1   31.4   45.8   60.7   68.3   72.9
evo no-amplify      7.7   18.0   30.6   48.5   64.6   72.3   74.7
evo stub            7.7   18.8   30.7   49.5   68.2   75.4   79.1
```

Lead over RRF gen0 at budget 2,000 (every run reached 2,000, so this is the clean point):

```
question                 with amplify   without amplify
water_pollutants              +4.5            -1.2
susceptibility_testing        +1.7            -4.6
antibacterials               +11.7           +12.0
combination_chemo            +12.0            +9.5
mean                          +7.5            +3.9
```

1. **About half the mean lead at 2,000 is amplify** (+7.5 → +3.9), i.e. relevance
   feedback from confirmed finds.
2. **It splits by question.** On `water_pollutants` and `susceptibility_testing` the
   whole lead is amplify: without it the loop is at or below RRF. On `antibacterials`
   and `combination_chemo` the population loop alone holds almost all of it.
3. **Consequence for Lane A.** An adaptive baseline with relevance feedback could match
   evolution on the first two questions; it would have to match the population loop's
   gain on the other two as well.

**Caveat.** At 4,000, three of four no-amplify runs had stalled first (2,538-3,577
judgments), so their 4,000 figures are understated. Use the 2,000 column.

### Stub-breeder stall — not the generation cap

Rerunning the stalled runs with `--max-generations 80` spent *exactly* the same
judgments: generations 41-80 spent nothing. The cause is the stub breeder, not the cap.
It only rotates the words of the elites, so once an elite is one or two words every
child is a copy: by the first dead generation, `antibacterials` (stalls at generation 23)
is six copies of "antibiotics" across branches, and `combination_chemo` (generation 28)
six rotations of "combination chemotherapy". Each copy has already exhausted its top
`search_k` results, so nothing is judged, nothing is found, and amplify has no seeds.

Consequences: (1) stub numbers measure nothing past the stall, so compare stub arms
only below the smallest stall point; (2) the loop itself has no guard against every
query running dry, it idles to the cap. A real breeder should not collapse this way,
but that is unverified until a paid run.

---

## First paid run — Sonnet breeder, `antibacterials`, budget 4,000

Run 2026-11-29. `--breeder-model claude-sonnet-5-5`, everything else as the stub runs.
**Cost $0.395** (26 breeder calls, 147k input / 10k output tokens), 0 fallbacks.

```
recall %         100    250    500   1000   2000   2500   3000   4000   spent
RRF gen0         4.4   10.5   19.2   30.6   44.1   48.1   51.5   57.1   4,000
evo stub         3.4    8.5   18.4   35.7   55.8   60.8   64.3   64.3   2,965 (stalled)
evo Sonnet       3.4    9.4   18.7   34.3   53.3   58.9   62.4   67.6   4,000
```

1. **No stall.** Sonnet keeps writing new queries (drug names, "beta-lactamase inhibitor",
   resistance and stewardship angles) and spends the full budget over 27 generations.
   New finds per generation decay from ~120 to single digits by generation 22.
2. **Beats RRF at every budget from 1,000**: +10.5 points at 4,000.
3. **But it does not beat the stub breeder before the stub stalls.** From 1,000 to
   3,000 Sonnet is 1.4-2.5 points *behind* word rotation; it wins at 4,000 only because
   the stub stopped at 2,965. On this question, one seed, the breeder's measurable
   contribution is keeping the search alive, not better queries. n=1: do not generalise.
4. Yield by branch (finds per 100 judged): exact 62.2, embedding 29.9, bm25 28.1,
   amplify 27.1.

## Step 1 of the loop rewrite — `dedup_queries` (free, stub)

Run 2026-11-29. Switch: `--dedup-queries` / config `dedup_queries` (default **off**;
off reproduces `stub4k_meta_off_water_pollutants` judgment-for-judgment, checked).

**Why.** Logs of the existing runs showed slots wasted on repeats. Sonnet: 13 of 90 bred
queries repeated one already run, and 19 of 157 query slots judged nothing. Stub: 182 of
189 bred queries were repeats — the real cause of the stub stall.

**What it does.** The loop remembers every (branch, query) it has run or been offered.
It asks the breeder for twice as many children as there are open slots, and seats only
those never run before whose search still shows an unjudged abstract. The breeder
prompt lists every query already run. With the history present, the stub borrows a word
(bm25, embedding) or a two-word phrase (exact) from the relevant excerpts when rotation
would repeat.

**Result, stub, budget 4,000, mean recall % over the 4 questions:**

| arm | 500 | 1,000 | 2,000 | 2,500 | 3,000 | 4,000 |
|---|---:|---:|---:|---:|---:|---:|
| RRF gen0 | 31.4 | 45.8 | 60.7 | 65.1 | 68.3 | 72.9 |
| stub, old | 30.7 | 49.5 | 68.2 | 72.0 | 75.4 | 79.1 |
| stub + dedup | 30.0 | 46.8 | 67.4 | 71.7 | 74.4 | 79.6 |

Per question at 4,000: water 86.8 → 87.4, susceptibility 77.9 → 83.1, antibacterials
64.3 → 63.9, combination 87.6 → 83.8.

1. **The stall is gone.** All four runs spend the full 4,000; query slots that judged
   nothing fall from 334 of 837 to 20 of 597 (the 20 are elites that ran dry).
2. **Recall is neutral** (−2.7 to +0.5 points on the mean). The stub's forced-new
   queries yield only 11.6 per 100, about what its old copies did (12.0), so the stub
   has nothing better to put in the freed slots. The stub cannot say whether a real
   breeder gains; for Sonnet the gain would be the ~12% of slots that sat empty.
3. **What it buys us:** free stub comparisons are now valid to 4,000, and the next step
   (spending judgments where they work) is compared against `stub + dedup`.

## Step 2 of the loop rewrite — spend judgments where they work (free, stub)

Run 2026-11-29. Two switches, both default **off** (off still reproduces the old run
judgment-for-judgment):

- `keep_productive` / `--keep-productive`: besides the best query per branch, keep
  every query whose last-generation yield beats what new queries got on their first
  run (pooled over the last 3 generations). Motivation: on the Sonnet run 11 of 74
  dropped queries were still at 50+ per 100 while new ones averaged 29.6.
- `allocate_judgments` / `--allocate-judgments`: within a generation each query first
  judges `judge_depth // 5` (5), then the rest of the same allowance (population ×
  `judge_depth`) goes 5 at a time by Thompson sampling, Beta(1 + finds, 1 + misses).

**4 seeds (2020, 1, 2, 3) × 4 questions, budget 4,000, mean recall %** (seed min-max
in brackets for the full loop):

| arm | 500 | 1,000 | 2,000 | 2,500 | 3,000 | 4,000 |
|---|---:|---:|---:|---:|---:|---:|
| RRF gen0 | 31.4 | 45.8 | 60.7 | 65.1 | 68.3 | 72.9 |
| old loop | 30.6 | 49.3 | 68.2 | 72.2 | 76.0 | 79.5 |
| + dedup + keep | 31.1 | 46.7 | 66.5 | 71.4 | 75.7 | 80.7 |
| + allocate only | 33.8 | 51.3 | 68.0 | 72.5 | 75.0 | 77.8 |
| **+ dedup + keep + allocate** | **33.7** | **51.5** | **68.3** | **72.5** | **75.9** | **80.2** |
| (range) | 33.3-33.9 | 51.3-51.6 | 67.4-69.2 | 70.7-74.8 | 73.6-78.3 | 78.4-82.3 |

Full loop minus old, per question, mean over seeds (seeds won of 4):

| question | 500 | 1,000 | 2,000 | 3,000 | 4,000 |
|---|---:|---:|---:|---:|---:|
| water_pollutants | +1.5 (4) | +1.1 (4) | +1.4 (3) | +1.3 (2) | +2.0 (3) |
| susceptibility_testing | +7.2 (4) | +8.7 (4) | +4.5 (4) | +4.7 (4) | +3.6 (3) |
| antibacterials | +0.8 (4) | +1.4 (4) | −0.9 (2) | −0.6 (2) | +3.3 (4) |
| combination_chemo | +2.6 (4) | −2.8 (0) | −4.8 (0) | −5.5 (0) | −6.3 (0) |

1. **Allocation is the part that helps early**: +3.1 at 500 and +2.2 at 1,000 on the
   mean, every seed. From 2,000 on the full loop is level with the old one (−0.1 to
   +0.7) and no run stalls (old: 8 of 16 stalled).
2. **3 of 4 questions gain; `combination_chemo` loses on every seed.** Gens 0-12 there:
   the old loop's copies kept deepening `[embedding] combination chemotherapy` (325
   judgments at 21 per 100); the new loop's forced-new stub queries — e.g.
   `chemotherapy dfcp combination` (11 per 100), exact bigrams lifted from excerpts
   (9 finds in 215) — draw the probes and keep slots. That is the stub's mutation
   operator, not something a real breeder writes.
3. **The stub has stopped being informative.** Every remaining difference traces to the
   quality of the queries the stub is forced to write. Whether the new loop beats the
   old one with a real breeder needs paid runs.

## Paid check of the loop rewrite — Sonnet, old loop vs new loop

Run 2026-11-29, approved by Sid. New loop = `--dedup-queries --keep-productive
--allocate-judgments`. Seed 2020, budget 4,000, one run per cell. Cost: old
`combination_chemo` $0.453, new `combination_chemo` $0.494, new `antibacterials`
$0.434 (old `antibacterials` is the earlier $0.395 run). Lane B paid total so far: **$1.78**.

Recall %:

| | 250 | 500 | 1,000 | 2,000 | 3,000 | 4,000 |
|---|---:|---:|---:|---:|---:|---:|
| `combination_chemo` RRF gen0 | 20.0 | 32.2 | 47.0 | 66.7 | 76.1 | 81.6 |
| Sonnet, old loop | 20.8 | 38.1 | 61.6 | 79.8 | 87.6 | **92.0** |
| Sonnet, new loop | 23.5 | 36.4 | 58.8 | 78.0 | 87.8 | 89.8 |
| `antibacterials` RRF gen0 | 10.5 | 19.2 | 30.6 | 44.1 | 51.5 | 57.1 |
| Sonnet, old loop | 9.4 | 18.7 | 34.3 | 53.3 | 62.4 | 67.6 |
| Sonnet, new loop | 10.7 | 17.6 | 34.5 | 54.3 | 62.8 | **68.7** |

1. **With a real breeder the rewrite does not move recall.** New minus old stays within
   ±3.2 points at every budget on both questions (+1.1 and −2.2 at 4,000), smaller than
   the 1-4 point seed spread the stub showed.
2. **It does remove the waste it targeted:** repeats 13 → 0 and 13 → 0; query slots
   that judged nothing 19 of 157 → 1 of 138 and 30 of 171 → 7 of 139; 4-5 fewer breeder
   calls. Cost is about the same because the tried-query list lengthens the prompt.
3. **So slot efficiency is not what limits the search.** Finds per generation decay the
   same way in both loops; the limit is which relevant abstracts any query reaches.
4. **Evolution with Sonnet beats RRF by about 10 points at 4,000 on both questions**
   (`combination_chemo` 92.0 vs 81.6, `antibacterials` 67.6 vs 57.1), and on
   `combination_chemo` the Sonnet breeder beats the stub (92.0 vs 87.6).
5. Default stays the **old loop**: the switches remain for the ablation table.

## PubMed headline — Sonnet evolution vs RRF on all 4 questions

Run 2026-11-29, approved by Sid. Old (default) loop, Sonnet breeder, seed 2020, budget
4,000, one run per question. New runs: `water_pollutants` $0.360, `susceptibility_testing`
$0.400. Lane B paid total: **$2.54**.

Recall %:

| question | arm | 250 | 500 | 1,000 | 2,000 | 3,000 | 4,000 |
|---|---|---:|---:|---:|---:|---:|---:|
| water_pollutants | RRF gen0 | 23.5 | 35.0 | 53.8 | 67.7 | 74.4 | 78.1 |
| | stub | 22.8 | 34.7 | 53.4 | 72.2 | 80.7 | 86.8 |
| | Sonnet | 24.5 | 40.4 | 68.0 | 87.9 | 94.1 | **95.8** |
| susceptibility_testing | RRF gen0 | 26.5 | 39.2 | 51.9 | 64.4 | 71.5 | 74.8 |
| | stub | 24.3 | 35.8 | 50.8 | 66.0 | 72.6 | 77.9 |
| | Sonnet | 23.0 | 38.0 | 61.5 | 79.7 | 88.2 | **90.9** |
| antibacterials | RRF gen0 | 10.5 | 19.2 | 30.6 | 44.1 | 51.5 | 57.1 |
| | stub | 8.5 | 18.4 | 35.7 | 55.8 | 64.3 | 64.3 |
| | Sonnet | 9.4 | 18.7 | 34.3 | 53.3 | 62.4 | **67.6** |
| combination_chemo | RRF gen0 | 20.0 | 32.2 | 47.0 | 66.7 | 76.1 | 81.6 |
| | stub | 19.7 | 33.9 | 57.9 | 78.7 | 84.0 | 87.6 |
| | Sonnet | 20.8 | 38.1 | 61.6 | 79.8 | 87.6 | **92.0** |
| **mean** | RRF question text | 12.6 | 20.5 | 33.0 | 48.7 | 57.5 | 61.0 |
| | RRF gen0 | 20.1 | 31.4 | 45.8 | 60.7 | 68.3 | 72.9 |
| | stub | 18.8 | 30.7 | 49.5 | 68.2 | 75.4 | 79.1 |
| | **Sonnet** | 19.4 | 33.8 | **56.4** | **75.2** | **83.1** | **86.6** |

1. **Sonnet evolution beats RRF on all 4 questions at every budget from 1,000.** Mean
   lead: +10.5 at 1,000, +14.5 at 2,000, +13.7 at 4,000. At 250 the two are level
   (−0.7): with only one generation run, evolution has had nothing to evolve.
2. **The breeder matters on PubMed:** Sonnet beats the stub by about 7 points from
   1,000 on (+7.4 at 4,000). The exception is `antibacterials`, where the stub is
   1.4-2.5 points ahead from 1,000 to 3,000.
3. Caveat: one seed per question. The stub's seed spread was 1-4 points, well below
   these gaps.
4. **Superseded as a method claim (2026-11-29).** This is evolution vs. *static* RRF.
   Against the adaptive rewriter at equal calls (Lane A, Haiku, 3 seeds) evolution is
   2.1 points *behind* [+0.3, +3.9]; see the box at the top and the CI section.

## Stage 2 Phase A — would stratified immigrants pay on PubMed? No (free replay)

Run 2026-11-29. `scripts/pubmed/immigrant_replay.py` (output
`eval/immigrant_replay_pubmed.json`), the honest replay from
`scripts/trqa/immigrant_replay.py` applied to our four Sonnet campaigns (old loop).
Cells are ranked only on what the campaign had found by judgment 2,000; yield is
relevant abstracts the campaign **never** found, over abstracts it never judged.
Partitions: journal (4,262), k-means 40 / 256 / 1,024 over the abstract embeddings.
Rankers: finds in cell, find rate (finds / cell size), precision among judged.
`oracle` ranks cells by the misses themselves and bounds any chooser.

**Net gain** = misses in the targeted pool minus what the branches would have found
with the same judgments at their last-1,000 yield:

| question | never found | branches, last 1,000 (per 100) | best real, per question | oracle ceiling |
|---|---:|---:|---:|---:|
| water_pollutants | 25 | 1.0 | +1.62 recall pts | +2.43 |
| susceptibility_testing | 54 | 1.6 | +1.09 | +3.17 |
| antibacterials | 597 | 9.6 | +0.76 | +2.36 |
| combination_chemo | 36 | 2.0 | +0.00 | +1.81 |

The "best real" column picks the best of 36 settings per question after the fact.
Fixed in advance, the best single setting (k-means 1,024, top-10 cells by finds) gives
**+0.53 recall points** on the mean (+1.07, +0.27, +0.76, −0.00).

1. **Per judgment, immigrants do beat the late branches here**, unlike TRQA: e.g.
   `antibacterials` k-means 1,024 top-10 by finds yields 26.5 per 100 against 9.6.
   That fits Abhishek's density account (PubMed is 130-550× denser).
2. **But there is almost nothing left for them to reach.** Sonnet already finds 91-96%
   on three questions (25-54 misses). On `antibacterials`, where 597 remain, the cells a
   campaign can identify hold 1-5% of the misses; even the oracle's top-10 fine cells
   hold 18%. The gen0 concentration result (half the embedding's misses in 4-12% of the
   collection) does not survive a full campaign: what a campaign still misses is spread out.
3. **Verdict: no immigrants.** The ceiling is +1.8 to +3.2 recall points with perfect
   cell choice; a fixed real setting gets about +0.5. Phases B and C are not worth
   building or paying for. One campaign per question, so the per-question numbers are
   noisy; the ceiling is the robust part.

## Is it breadth? Evolution with no survivors (Haiku, paid)

Run 2026-11-29, follow-up to Arnav's Lane A finding (`eval/RESULTS_endterm_laneA_pubmed.md`
on `person-a-rewriter-baselines`): a rewriter writing 3 fresh queries per call ties or
beats evolution at equal LLM calls, and evolution spends 45% of its search judgments
deepening survivors. Test: the same default loop with `--elites-per-branch 0`, so every
generation is 6 fresh queries and nothing is deepened. Haiku 5.5, seeds 1-3, budget
4,000, all 4 questions, run ids `pubmed_evo0_haiku_<q>_s<seed>`. 12 runs, **$0.376**,
30.8 calls per run (evolution 29). Comparison arms are Arnav's committed curves
(`eval/results/t1_pubmed_curves.json`, same model, seeds, gen0, judge).

Recall %, mean of 3 seeds (papers found at 4,000, min-max over seeds):

| question | arm | 500 | 1,000 | 2,000 | 3,000 | 4,000 | found |
|---|---|---:|---:|---:|---:|---:|---|
| water_pollutants | evolution | 37.6 | 57.5 | 80.1 | 90.9 | 94.8 | 561-575 |
| | rewriter 3/call | 38.6 | 57.7 | 83.8 | 92.7 | 96.0 | 569-576 |
| | no survivors | 36.7 | 58.8 | 80.4 | 88.2 | 93.2 | 549-561 |
| susceptibility_testing | evolution | 37.7 | 55.2 | 72.7 | 79.8 | 84.9 | 500-507 |
| | rewriter 3/call | 40.5 | 58.7 | 77.4 | 85.8 | 89.5 | 528-531 |
| | no survivors | 37.5 | 56.5 | 71.6 | 81.7 | 87.0 | 512-520 |
| antibacterials | evolution | 17.5 | 32.3 | 52.4 | 64.2 | 69.7 | 1277-1287 |
| | rewriter 3/call | 18.3 | 29.0 | 52.0 | 61.7 | 70.2 | 1244-1321 |
| | no survivors | 16.1 | 28.7 | 47.1 | 59.8 | 67.8 | 1225-1284 |
| combination_chemo | evolution | 36.3 | 53.4 | 73.0 | 81.9 | 86.9 | 381-401 |
| | rewriter 3/call | 34.6 | 53.2 | 75.5 | 84.0 | 89.1 | 398-406 |
| | no survivors | 33.0 | 57.3 | 74.0 | 83.1 | 88.6 | 394-409 |
| **mean** | RRF gen0 | 31.4 | 45.8 | 60.7 | 68.3 | 72.9 | |
| | evolution | 32.3 | 49.6 | 69.6 | 79.2 | 84.1 | |
| | rewriter 3/call | 33.0 | 49.7 | 72.2 | 81.0 | **86.2** | |
| | no survivors | 30.8 | 50.3 | 68.3 | 78.2 | **84.2** | |

1. **Removing survivors does nothing on the mean** (84.2 vs 84.1 at 4,000; −1.3 to +0.7
   at every budget). Spending every judgment on fresh queries is not what the 3-per-call
   rewriter has over evolution.
2. **Per question it cuts both ways:** survivors hurt on `susceptibility_testing`
   (512-520 vs 500-507, seed ranges do not overlap) and help on `water_pollutants`
   (549-561 vs 561-575) and `antibacterials`; `combination_chemo` is within spread.
3. **What still separates the rewriter** (+2.0 over no-survivors at 4,000, clear only on
   `susceptibility_testing` and `water_pollutants`): it judges 50 per fresh query against
   25, and its prompt shows every query it has run with its yield, where evolution shows
   only the last generation. Our `dedup_queries` added the tried list (without yields)
   and did not move Sonnet recall on two questions, so depth per fresh query is the
   stronger candidate. Untested.

## Is it depth per fresh query? No — deeper is worse (Haiku, paid)

Run 2026-11-29. Arm: `--elites-per-branch 0 --population-size 3 --bred-depth 50` —
3 fresh queries a generation, each judged 50 deep, gen0 unchanged. That matches Arnav's
3-per-call rewriter on everything but the prompt. Haiku 5.5, seeds 1-3, budget 4,000,
run ids `pubmed_d50_haiku_<q>_s<seed>`. 12 runs, **$0.279**, 30.8 calls per run.

Mean recall % over the 4 questions (3 seeds):

| arm | 500 | 1,000 | 2,000 | 3,000 | 4,000 |
|---|---:|---:|---:|---:|---:|
| evolution (Arnav) | 32.3 | 49.6 | 69.6 | 79.2 | 84.1 |
| rewriter 3/call (Arnav) | 33.0 | 49.7 | 72.2 | 81.0 | **86.2** |
| no survivors, 6 × 25 | 30.8 | 50.3 | 68.3 | 78.2 | 84.2 |
| no survivors, 3 × 50 | 31.0 | 48.9 | 67.2 | 76.2 | **81.5** |

At 4,000 per question (found, min-max over seeds): water 551-560 (evolution 561-575),
susceptibility 499-508 (500-507), **antibacterials 1,119-1,176 (1,277-1,287)**,
combination 384-390 (381-401).

1. **Depth is not the rewriter's advantage.** Judging fresh queries 50 deep instead of 25
   costs 2.7 points on the mean and 7 on `antibacterials`, where the seed ranges are far
   apart.
2. **The branch mix barely moves:** bred judgments go bm25 39-40%, embedding 37-39%,
   amplify 18-19%, **exact 3-4%**, in both no-survivor arms. Exact is the best-yielding
   branch (32-39 finds per 100 against 13-15 for bm25 and embedding) and gets the least.
3. **What is left is the prompt.** The rewriter shows every query it has run *with its
   yield* and lets the writer pick the branch; Arnav reports its 1-per-call version puts
   37-52% of `antibacterials` judgments on exact. Evolution's breeder sees only the last
   generation and is told to spread across branches. Best remaining hypothesis: the
   breeder under-uses exact because it cannot see that exact pays. Untested.

## Is it the prompt? Yes — history in the prompt closes the gap (Haiku, paid)

Run 2026-11-29. Arm: the default loop plus `--history-in-prompt` — the breeder sees
every query run so far with its new finds and judgments summed over generations, and
new finds per 100 judged by branch. Selection, depth, population and the "spread them
across branches" instruction are unchanged. Haiku 5.5, seeds 1-3, budget 4,000, run ids
`pubmed_hist_haiku_<q>_s<seed>`. 12 runs, **$0.388**, 28.6 calls per run (evolution 29).

Recall % (mean of 3 seeds; found at 4,000, min-max over seeds):

| question | arm | 500 | 1,000 | 2,000 | 3,000 | 4,000 | found |
|---|---|---:|---:|---:|---:|---:|---|
| water_pollutants | evolution | 37.6 | 57.5 | 80.1 | 90.9 | 94.8 | 561-575 |
| | rewriter 3/call | 38.6 | 57.7 | 83.8 | 92.7 | 96.0 | 569-576 |
| | evolution + history | 36.6 | 58.3 | 80.8 | 91.9 | 94.4 | 552-577 |
| susceptibility_testing | evolution | 37.7 | 55.2 | 72.7 | 79.8 | 84.9 | 500-507 |
| | rewriter 3/call | 40.5 | 58.7 | 77.4 | 85.8 | 89.5 | 528-531 |
| | evolution + history | 38.1 | 58.2 | 76.8 | 83.6 | 89.7 | 528-533 |
| antibacterials | evolution | 17.5 | 32.3 | 52.4 | 64.2 | 69.7 | 1277-1287 |
| | rewriter 3/call | 18.3 | 29.0 | 52.0 | 61.7 | 70.2 | 1244-1321 |
| | evolution + history | 17.7 | 31.2 | 54.0 | 64.9 | 71.0 | 1267-1354 |
| combination_chemo | evolution | 36.3 | 53.4 | 73.0 | 81.9 | 86.9 | 381-401 |
| | rewriter 3/call | 34.6 | 53.2 | 75.5 | 84.0 | 89.1 | 398-406 |
| | evolution + history | 35.6 | 55.1 | 73.6 | 83.1 | 89.0 | 397-404 |
| **mean** | evolution | 32.3 | 49.6 | 69.6 | 79.2 | 84.1 | |
| | rewriter 3/call | 33.0 | 49.7 | 72.2 | 81.0 | **86.2** | |
| | **evolution + history** | 32.0 | **50.7** | 71.3 | 80.9 | **86.0** | |

1. **The prompt was the rewriter's edge.** One prompt change takes evolution from 84.1 to
   86.0 at 4,000 (+1.9), level with the rewriter (86.2), at the same number of calls.
   On `susceptibility_testing` it moves from 500-507 to 528-533 found, the same as the
   rewriter (528-531); on the other three it is at or above evolution and within the
   seed spread of the rewriter.
2. **Combined with the earlier tests:** removing survivors (84.2) and judging fresh
   queries deeper (81.5) do not help; showing the writer what has paid does. On PubMed,
   what the query writer can see matters more than how queries are selected or how deep
   they are judged.
3. **Mechanism, partly:** the exact branch's share of judgments doubles, 4% → 8%, against
   the no-survivor arm (the default arm's per-query logs are not in the repo), while the
   share of queries written as exact stays ~35%. The breeder writes exact phrases that
   match more abstracts once it can see which ones paid; their yield falls from 32 to 27
   per 100 as they are judged more. Branch-mix comparison is against a different arm, so
   treat it as indicative.
4. Caveat: 3 seeds, Haiku only. The Sonnet check is the obvious next run.

## Sonnet check of history in the prompt — no gain

Run 2026-11-29, approved by Sid. Default loop plus `--history-in-prompt`, Sonnet 5.5,
seed 2020, budget 4,000, run ids `paid_sonnet_hist_<q>`, compared with the Sonnet
default-loop runs above (same seed, only the prompt differs). 4 runs, **$2.252**
($0.50-0.63 each; the history lengthens the prompt). Lane B paid total: **$5.84**.

Recall %:

| question | arm | 500 | 1,000 | 2,000 | 3,000 | 4,000 | found |
|---|---|---:|---:|---:|---:|---:|---:|
| water_pollutants | Sonnet | 40.4 | 68.0 | 87.9 | 94.1 | 95.8 | 572 |
| | Sonnet + history | 41.4 | 67.3 | 88.1 | 93.0 | 95.8 | 572 |
| susceptibility_testing | Sonnet | 38.0 | 61.5 | 79.7 | 88.2 | 90.9 | 538 |
| | Sonnet + history | 40.5 | 63.2 | 82.9 | 88.2 | 90.4 | 535 |
| antibacterials | Sonnet | 18.7 | 34.3 | 53.3 | 62.4 | 67.6 | 1,244 |
| | Sonnet + history | 19.1 | 33.8 | 50.5 | 62.5 | 68.9 | 1,268 |
| combination_chemo | Sonnet | 38.1 | 61.6 | 79.8 | 87.6 | 92.0 | 415 |
| | Sonnet + history | 39.0 | 57.9 | 77.6 | 88.0 | 92.2 | 416 |
| **mean** | RRF gen0 | 31.4 | 45.8 | 60.7 | 68.3 | 72.9 | |
| | Sonnet | 33.8 | 56.4 | 75.2 | 83.1 | 86.6 | |
| | Sonnet + history | 35.0 | 55.6 | 74.8 | 82.9 | 86.8 | |

1. **No effect with Sonnet:** −0.8 to +1.2 points at every budget, +0.3 at 4,000.
2. **The same behaviour change, without the payoff:** exact's share of bred judgments
   rises 2% → 7% (Haiku: 4% → 8%), and its yield falls from 50.7 to 27.3 per 100.
3. **Reading, with the Haiku result:** history lifts Haiku from 84.1 to 86.0, about where
   Sonnet already is without it (86.6). The stronger model gets from last generation's
   elites and excerpts what the weaker one needs spelled out. So the claim is narrower
   than "the prompt is what matters": **a weak breeder needs to see what has paid; a
   strong one does not.** Haiku + history costs about $0.03 a run against Sonnet's
   $0.40-0.50 for the same recall.
4. Caveat: one Sonnet seed per question against three for Haiku.

## What do the `antibacterials` misses have in common? (free)

Run 2026-11-29. `scripts/pubmed/miss_names.py antibacterials`, over the 12 local runs
on this question (3 Sonnet, 9 Haiku). Each miss is checked against its own key
descriptors by MeSH name and entry terms (`mesh/d2025.bin`). Question asked: would
exact queries on specific instances (drug names) written by the breeder reach them?

1. **A single run's misses are mostly reachable.** A run misses 574-597; **61%** of those
   are found by at least one of the other runs. The 12 runs together find 1,609 of
   1,841 (87%) against 67-71% for one run — but on 12× the judgments, so this is
   variance between runs, not a method.
2. **What no run finds (232) is mostly not about antibacterial use.** 41% name one of
   their own key descriptors, and the top ones are drugs whose MeSH pharmacological
   action includes antibacterial but which these papers use for something else:
   sirolimus (47 of the 232), mycophenolic acid (10), acetic acid (10), thalidomide (4).
   58% name no key descriptor at all and are relevant only through the indexer's tag.
3. **Real antibiotic names are a small slice.** In one run's misses the named drugs are
   led by the class tag itself (88), then sirolimus 59, acetic acid 21, mycophenolic acid
   17; actual antibiotics (minocycline 15, ampicillin 5, chloramphenicol 5, amoxicillin 5,
   vancomycin, rifampin) are tens. An LLM asked to list antibacterial drugs would write
   those, not sirolimus.
4. **Verdict: instance expansion is not worth building.** The ceiling it could reach is a
   few points on one question, and most of that other runs already reach.
5. **Answer-key caveat for the report:** 226 of the 1,841 relevant (12.3%) are relevant
   *only* through one of 16 drugs whose antibacterial action is incidental to their
   usual use (sirolimus, thalidomide, acetic acid, mycophenolic acid, amphotericin B,
   ...; the list is my judgment). The PharmacologicalAction explode that fixed the key in
   Stage 0 also pulls these in, so `antibacterials` recall is capped below 100% by key
   noise, not only by search.

**Follow-up: can run-to-run variety be bought at equal budget? No.** Islands replayed
from the existing Haiku logs (a run's first n judgments are exactly an n-budget run).
Mean recall at a total of 4,000 judgments:

| arm | one run × 4,000 | two runs × 2,000, union | three runs × 1,333, union |
|---|---:|---:|---:|
| evolution + history | 86.0 | 79.7 | 74.5 |
| no survivors | 84.2 | 75.3 | 70.3 |

Splitting the budget loses 6-9 points on every question: the late judgments of one long
run are worth more than the early judgments of a second. (Separate runs re-judge some of
the same abstracts, which a shared-ledger island model would not; that cannot close a
gap this size.)

---

## Confidence intervals for the PubMed comparisons (free)

Run 2026-11-29 with `eval/paired_ci.py`, from the committed logs. Every comparison
above was decided from seed min-max ranges; this puts a 95% interval on each. Pairs
are matched by question and seed. The CI resamples questions, then seeds within each
question. `p` is an exact sign-flip test over the 4 per-question means: **with 4
questions the smallest two-sided p possible is 0.125**, so no PubMed comparison can be
called significant at the question level, however large it is. Lane A arms (`evo`,
`rw1`, `rw3`) have per-seed recall only at 4,000 (`summary.json`), so their rows are
4,000 only. `sonnet` is one seed per question, so its interval holds question
variance only, not seed variance.

| A minus B | budget | mean (points) | 95% CI | p (sign-flip, 4 q) | A ahead | per question: water / suscept. / antibact. / combo |
|---|---:|---:|---|---:|---:|---|
| evo − rrf | 4,000 | +11.2 | [+7.0, +15.2] | 0.125 | 12/12 | +16.8 / +10.0 / +12.5 / +5.3 |
| sonnet − rrf | 1,000 | +10.5 | [+6.3, +14.4] | 0.125 | 4/4 | +14.2 / +9.6 / +3.7 / +14.6 |
| sonnet − rrf | 2,000 | +14.5 | [+10.8, +18.5] | 0.125 | 4/4 | +20.3 / +15.4 / +9.2 / +13.1 |
| sonnet − rrf | 4,000 | +13.7 | [+10.4, +16.9] | 0.125 | 4/4 | +17.8 / +16.0 / +10.4 / +10.4 |
| rw3 − evo | 4,000 | +2.1 | [+0.3, +3.9] | 0.125 | 9/12 | +1.2 / +4.6 / +0.5 / +2.1 |
| rw1 − evo | 4,000 | -2.2 | [-5.5, +0.7] | 0.500 | 4/12 | -7.0 / +0.8 / -2.5 / +0.0 |
| hist − evo | 4,000 | +2.0 | [-0.1, +4.0] | 0.250 | 8/12 | -0.4 / +4.8 / +1.3 / +2.1 |
| hist − rw3 | 4,000 | -0.2 | [-1.6, +1.5] | 0.875 | 5/12 | -1.6 / +0.2 / +0.8 / -0.1 |
| no_survivors − evo | 4,000 | +0.1 | [-2.0, +2.3] | 0.875 | 6/12 | -1.6 / +2.1 / -1.9 / +1.7 |
| d50 − evo | 4,000 | -2.6 | [-5.7, -0.2] | 0.125 | 2/12 | -1.9 / -0.1 / -7.3 / -1.0 |
| sonnet_hist − sonnet | 1,000 | -0.8 | [-2.9, +1.1] | 0.625 | 1/4 | -0.7 / +1.7 / -0.5 / -3.8 |
| sonnet_hist − sonnet | 2,000 | -0.4 | [-2.5, +1.9] | 1.000 | 2/4 | +0.2 / +3.2 / -2.8 / -2.2 |
| sonnet_hist − sonnet | 4,000 | +0.3 | [-0.3, +1.0] | 0.750 | 2/4 | +0.0 / -0.5 / +1.3 / +0.2 |

1. **Iterating beats static fusion, by a margin no seed or question flips.** Evolution
   over RRF: +11.2 [+7.0, +15.2], ahead on all 12 pairs; Sonnet: +13.7 [+10.4, +16.9].
2. **The rewriter's lead over evolution is real but small:** 3 per call, +2.1
   [+0.3, +3.9]. The 1-per-call rewriter is not ahead (−2.2 [−5.5, +0.7]).
3. **History in the prompt closes that gap, and nothing else does:** history vs
   rewriter −0.2 [−1.6, +1.5]; history vs evolution +2.0 [−0.1, +4.0], which touches
   zero. No survivors ties (+0.1 [−2.0, +2.3]); 50-deep is worse (−2.6 [−5.7, −0.2]).
4. **History does nothing for Sonnet** at any budget (+0.3 [−0.3, +1.0] at 4,000).

Reproduce: `find eval/runs -name '*.jsonl.xz' -exec xz -dk {} +`, then
`.venv/bin/python eval/paired_ci.py` (or `paired_ci.py <armA> <armB>`).

---

## Fused judgment allocation on PubMed — stub cannot judge it (free)

Run 2026-11-29. TRQA's one significant win (`fuse_population`, +0.074 at k=100,
p=0.0034) ported to the shared loop as `--fuse-population {gen0,all}`, off by default
(the default loop still reproduces `lb_meta_off_water_pollutants_s1` byte for byte).
Each generation, fuse every query's ranking with RRF and judge the consensus in the
same allowance; each judgment is credited to the query that ranked it best. Stub
breeder, seeds 1-3, 4 questions, budget 4,000, run ids `lb_fuse_{all,gen0}_<q>_s<seed>`,
control `lb_meta_off_*`. 24 runs, $0. `eval/paired_ci.py`, recall points:

| A minus B | 250 | 500 | 1,000 | 2,000 | 4,000 |
|---|---:|---:|---:|---:|---:|
| fuse all − off | +1.1 [+0.8, +1.4] | +0.9 [−0.1, +2.0] | −2.2 [−5.7, +0.0] | −6.5 [−12.3, −0.8] | −8.1 [−18.5, +2.2] |
| fuse gen0 − off | +0.6 [+0.3, +0.8] | +0.4 [−0.2, +0.8] | −1.6 [−3.4, +0.1] | −1.2 [−2.4, −0.4] | +1.1 [−0.4, +2.6] |

At 4,000, fuse all per question: water −14.5, susceptibility −22.1, antibacterials +3.3,
combination +1.0.

1. **The early gain is real and small.** Fusing generation 0 is ahead on all 12 pairs
   at 250 (+0.6; +1.1 fusing every generation), the low-budget gap TRQA closed. It is
   gone by 1,000.
2. **Fusing every generation collapses on two questions, and the stub is why it cannot
   be judged here.** The stub breeds by rotating a parent's words, and BM25 ignores word
   order, so a stub child often returns its parent's exact ranking. Fusion rewards
   agreement, so these copies vote their own ranking to the top: in
   `susceptibility_testing` s1 only 28 of 150 query slots were distinct queries (control
   42 of 158), and amplify judged 350 against 650. A real breeder does not write copies.
3. **A real weakness the stub exposed: credit starvation.** A query is credited only for
   filings it ranked best, so 84 of 144 bred slots were credited 0 judgments (control
   22 of 152). `select_elites` drops any query that spent 0 as exhausted, though these
   still had unjudged results. Under fusion "exhausted" should mean "nothing unjudged
   left", not "credited nothing". TRQA's port has the same rule.
4. **The `antibacterials` +3.3 at 4,000 is the stub stall, not fusion.** The control
   runs stall at ~2,960 judgments and carry recall forward; the fused runs reach
   4,000. At 2,000, where both are running, it is +1.1.

**Next, if anything:** fix the credit rule (free), then a Haiku check of `gen0` and `all`
against `pubmed_evo_haiku` (12-24 runs, $0.30-0.60, needs approval). Expect a small
early gain at most: PubMed's dense answer sets reward fresh queries over consensus,
which is why Arnav's breadth result did not transfer to TRQA either.

### Haiku check, with the credit fix — fusion buys the opening and pays for it later

Run 2026-11-29, approved by Sid. First the credit fix: under fusion a query credited no
judgments but with unjudged results left keeps its branch slot (`unjudged_left`; the
default loop is unaffected). Then Haiku 5.5, seeds 1-3, 4 questions, budget 4,000:
`--fuse-population all` against a fresh default-loop control with full curves (Lane A's
`pubmed_evo_haiku` runs have per-seed recall only at 4,000). Run ids
`lb_haiku_{fuse_all,ctl}_<q>_s<seed>`. 24 runs, **$0.510**, 0 breeder fallbacks.
The control replicates Lane A's evolution: −0.2 [−1.6, +1.3] at 4,000.

| A minus B | 250 | 500 | 1,000 | 2,000 | 4,000 |
|---|---:|---:|---:|---:|---:|
| fused − control | **+2.0** [+1.0, +3.1] | +0.2 [−1.1, +1.6] | −0.5 [−2.7, +1.6] | −1.0 [−3.7, +1.1] | **−1.6** [−3.5, −0.0] |
| control − RRF | −1.2 [−2.0, −0.4] | +0.5 | +4.4 | +9.0 | +11.0 [+7.8, +13.9] |
| fused − RRF | +0.8 [+0.0, +1.6] | +0.8 | +3.8 | +8.0 | +9.4 [+6.5, +12.9] |

1. **Fusion closes the opening gap, as on TRQA.** At 250 the default loop is 1.2 points
   *behind* static RRF (2 of 12 pairs ahead); fused, it is 0.8 ahead. +2.0 over the
   control, 11 of 12 pairs.
2. **It costs 1.6 points by 4,000**, worst on `antibacterials` (−3.9), the question with
   the most to find. Judging the consensus spends judgments where queries agree, and on
   PubMed's dense answer sets the next find is more often where they disagree. It is the
   same density argument that made Arnav's breadth result fail to transfer to TRQA, run
   the other way.
3. **Do not adopt it on PubMed.** If the low-budget regime matters for the report, the
   untested option is fusing only the opening (say the first 250-500 judgments) and then
   letting each query judge its own ranking, which is TRQA's front-loaded schedule (J1)
   in spirit. Note that `--fuse-population gen0` covers only the first ~150 judgments
   and gained +0.6 at 250 on the stub (its generation 0 does not depend on the breeder).

Reproduce: `run_evolution.py --config collections/pubmed/config.json --question <q>
--gen0 collections/pubmed/gen0_<q>.json --seed <s> [--fuse-population all]`, then
`eval/paired_ci.py haiku_fuse haiku_ctl`.

## Branch mix by measured yield — checked from logs, not built (free)

Checked 2026-11-29. The proposal was to let each branch's measured finds per judgment set
how many bred slots it gets, because `exact` reports about twice the yield of the other
branches (28.1 vs 62.2 per 100 on the first Sonnet run, and the `branch_yield` line in the
history prompt). The committed logs say the gap is not a slot shortage. Bred queries
only, generations split into thirds of each run, `eval/branch_yield.py`:

| runs | branch | bred queries | judgments | early: per 100 / judged per query / judged 0 | mid | late |
|---|---|---:|---:|---|---|---|
| `lb_haiku_ctl` (12) | bm25 | 38% | 50% | 28.6 / 25.0 / 0% | 13.0 / 24.4 / 2% | 4.3 / 23.4 / 2% |
| | embedding | 34% | 45% | 24.4 / 25.0 / 0% | 7.1 / 25.0 / 0% | 5.3 / 25.0 / 0% |
| | exact | 28% | 5% | 50.2 / 5.7 / 57% | 6.2 / 2.6 / 74% | 5.8 / 2.0 / 85% |
| `pubmed_hist_haiku` (12) | bm25 | 36% | 46% | 29.8 / 25.0 / 0% | 11.8 / 23.9 / 2% | 5.2 / 24.7 / 0% |
| | embedding | 33% | 44% | 26.2 / 25.0 / 0% | 9.5 / 25.0 / 0% | 4.5 / 24.8 / 0% |
| | exact | 31% | 9% | 40.9 / 7.5 / 42% | 18.2 / 4.6 / 56% | 8.6 / 4.4 / 58% |
| `paid_sonnet_hist` (4) | bm25 | 38% | 48% | 33.3 / 25.0 / 0% | 8.4 / 25.0 / 0% | 4.2 / 24.6 / 0% |
| | embedding | 35% | 44% | 28.6 / 25.0 / 0% | 9.7 / 25.0 / 0% | 4.4 / 24.7 / 0% |
| | exact | 27% | 8% | 51.6 / 5.7 / 46% | 19.4 / 6.9 / 51% | 7.2 / 5.7 / 57% |

1. **`exact` already gets its share of slots** (27-31%). It gets 5-9% of the
   judgments because a literal phrase matches few unjudged abstracts: 2-8 per query,
   and 42-85% of `exact` queries judge nothing at all.
2. **Its yield lead is mostly an opening effect.** Early it is 1.5-1.8× bm25. From the
   middle third it is behind bm25 in the Haiku control (6.2 vs 13.0) and ahead in the
   history runs (18.2-19.4 vs 8.4-11.8), but on 2-7 judgments per query. The run-wide
   average is carried by the opening.
3. **So a yield-driven mix would move slots into `exact`, and most of them would sit
   empty.** Refilling empty slots is what `--dedup-queries` does, and with Sonnet it cut
   empty slots from 19 to 1 and 30 to 7 without moving recall (loop-rewrite check above).
   A query-level Thompson bandit (`--allocate-judgments`) was flat too. Not built.
4. What the table does show: from the middle third on, every branch yields about 4-10
   per 100. The limit is which relevant abstracts any query reaches, not how the slots
   are split.

## Six more PubMed questions — labels, screen, free baselines

Built 2026-11-29 (Lane B). Why: with 4 questions the exact sign-flip test cannot go below
p = 0.125, so no PubMed comparison can be significant at the question level. With 10 the
floor is 2/1024.

**How they were picked, in this order.**
1. Every MeSH descriptor's exploded key (tree + PharmacologicalAction) counted against
   the corpus, counts only. The scan reproduces the four existing counts exactly.
   1,089 descriptors fall in 400-2,500 relevant.
2. Eight chosen by hand for spread: drug classes (two through PA), patient behaviour,
   health knowledge, pathophysiology, a clinical outcome, diet.
3. Screen queries (2 bm25 / 3 embedding / 1 exact) written from each scope note and
   **committed before the screen ran** (`21df379`). The second exact phrase in each
   gen0 file was drafted at the same time.
4. `scripts/pubmed/screen.py` (free, 45 s with the cached vectors), budget 2,000. Kept
   at headroom >= 25%; the existing four are 28-60%.

```
question                    label    rel   dens  exact   BM25   flat   HNSW   gap  HYBRID  headroom
antivirals               exploded  1,052 1.46%   23%   40%   45%   45%  +0%    49%      51%
hypoglycemics            exploded    819 1.13%    9%   55%   64%   64%  +0%    68%      32%
kinase_inhibitors        exploded    595 0.82%   29%   49%   57%   57%  +0%    61%      39%
adherence                exploded  1,090 1.51%   19%   28%   41%   41%  +0%    41%      59%
health_kap               exploded    540 0.75%    3%   59%   50%   50%  +0%    61%      39%
postop_complications     exploded  2,037 2.82%    9%   38%   39%   39%  +0%    44%      56%
oxidative_stress         exploded    876 1.21%   67%   71%   50%   50%  -0%    77%      23%   dropped
supplements              exploded    528 0.73%   44%   76%   53%   53%  +0%    77%      23%   dropped
```

`oxidative_stress` is nearly solved by its own name (the exact phrase alone finds 67%).

**Nothing existing moved.** `filings.jsonl` hash unchanged (the index stays valid), and the
four existing label columns, their hidden keys and `mesh.jsonl` are identical. The
labels file's sha256 changes because it has six more columns, so runs from now on
record a new `labels_sha256`.

**Key audit — what carries each new answer set** (abstracts per key descriptor, counts
only). Labels are the exploded key as MeSH defines it, unwidened and unnarrowed, the
same policy as Stage 0. Where the key reaches past a plain reading of the question, the
question text in `config.json` says so, as the existing ones do for narrower descriptors:

| question | biggest contributors | note |
|---|---|---|
| hypoglycemics | Insulin 449, Hypoglycemic Agents 359, Metformin 93 | insulin's PA is hypoglycemic, so insulin-as-hormone papers count: about half the set |
| antivirals | Antiviral Agents 344, Anti-HIV 194, Interferon-gamma 149 | interferon-gamma's PA is antiviral; many of those 149 are cytokine immunology |
| adherence | Patient Satisfaction 361, Acceptance of Health Care 245, Compliance 186, Medication Adherence 137 | the bare descriptor has 7; literal adherence is about 320 of 1,090. A many-facet question, and its 59% headroom partly reflects screen queries written for adherence alone |
| kinase_inhibitors | Protein Kinase Inhibitors 339, imatinib 53, everolimus 41, p21 39 | endogenous CDK inhibitor proteins (p21/p27/p18) about 68 |
| postop_complications | Postoperative Complications 1,248, Postoperative Pain 184, Reperfusion Injury 140 | reperfusion injury is often an animal model, not post-surgery |
| health_kap | the descriptor alone (no children) | clean |

If a reviewer objects to one of these, `hypoglycemics` (Insulin) and `adherence` are the
ones to defend or drop, and the comparisons can be reported both ways.

**Free baselines, budget 4,000, recall %:**

| question | RRF gen0 | stub, seed 1 |
|---|---:|---:|
| antivirals | 52.1 | 63.1 (stalled at 2,638 judgments) |
| hypoglycemics | 75.1 | 80.7 |
| kinase_inhibitors | 70.9 | 72.4 |
| adherence | 51.4 | 51.5 |
| health_kap | 75.2 | 70.7 |
| postop_complications | 55.9 | 63.3 |

RRF ends at 51-75% against 57-82% on the original four: the same difficulty, with a
little more room. `eval/paired_ci.py stub_new rrf`: +3.5 [−0.7, +7.4] at 4,000, 5 of 6
ahead. `paired_ci.py` now compares each pair over the questions both arms were run on,
so the existing four-question tables are unchanged.

Reproduce: `build_collection.py`, then `baseline.py --question <q> --gen0
collections/pubmed/gen0_<q>.json --budget 4000 --run-id cmp_rrf_gen0_<q>` and
`run_evolution.py --stub ... --seed 1 --run-id lb_stub_new_<q>_s1`.

## Paid runs on the 6 added questions — Haiku control and history arm

Run 2026-11-30, approved by Sid. Haiku 5.5, seeds 1-3, budget 4,000, the 6 added
questions: the default loop (`lb_haiku_ctl_<q>_s<seed>`, same settings as the control on
the original 4) and `--history-in-prompt` (`pubmed_hist_haiku_<q>_s<seed>`, same settings
as Lane A's history runs). 36 runs, **$1.081** ($0.469 control, $0.612 history), 0 breeder
fallbacks. `paired_ci.py` pools these with the original 4 automatically.

**Evolution vs. static RRF, all 10 questions** (`paired_ci.py haiku_ctl rrf`):

| budget | control − RRF | 95% CI | p (10 q) | pairs ahead |
|---:|---:|---|---:|---:|
| 250 | −0.9 | [−1.9, +0.0] | 0.102 | 8/30 |
| 500 | +1.2 | [−0.5, +3.1] | 0.227 | 17/30 |
| 1,000 | +4.6 | [+1.8, +7.4] | 0.020 | 25/30 |
| 2,000 | +8.3 | [+5.3, +11.5] | 0.002 | 28/30 |
| 4,000 | **+10.9** | [+7.4, +14.6] | **0.002** | **30/30** |

Per question at 4,000: antivirals +22.8, hypoglycemics +17.0, water +14.9, antibacterials
+12.2, susceptibility +10.4, kinase inhibitors +9.7, adherence +7.8, combination +6.5,
postop +4.0, health_kap +3.4.

**History in the prompt, all 10 questions** (`paired_ci.py hist haiku_ctl`):

| budget | history − control | 95% CI | p (10 q) | pairs ahead |
|---:|---:|---|---:|---:|
| 250 | +0.2 | [−0.2, +0.5] | 0.230 | 12/30 |
| 1,000 | +0.7 | [−0.5, +1.9] | 0.207 | 17/30 |
| 2,000 | +1.5 | [−0.2, +3.3] | 0.117 | 18/30 |
| 4,000 | +0.7 | [−0.6, +1.9] | 0.266 | 20/30 |

Per question at 4,000: original 4 +1.5 / +4.5 / +1.7 / +0.9, added 6 +0.2 / −0.6 / +0.5 /
+0.0 / −2.2 / +0.1.

1. **The headline is now significant at the question level.** Evolution beats static RRF
   on all 10 questions by 4,000 (every one of 30 pairs), and from 2,000 on p is at its
   floor. It is behind at 250, as on the original 4, before any breeding has paid off.
2. **The lead tracks the room.** Largest where the key reaches documents that never use
   the question's words (antivirals, via PA: +22.8). Smallest on health_kap and
   postop_complications, where RRF already sits highest or the answer set is broad.
3. **History's gain did not replicate.** +2.2 on the original 4 was the basis for "what
   the query writer can see is what matters"; on 6 fresh questions it is −0.3. Over 10 it
   is +0.7 and the interval covers zero. Do not claim it.
4. Open: the method comparison (evolution vs. the rewriter at equal calls) is still on
   the original 4 only. Running Lane A's rewriter arms on the 6 added questions is what
   would make that claim testable at p < 0.05.

## Paid runs on the 6 added questions — the rewriter (rw3)

Run 2026-11-30, approved by Sid. Lane A's `rewriter.py`, copied unchanged from
`origin/person-a-rewriter-baselines` (5f63f7a), with Lane A's rw3 settings: Haiku 5.5,
`--round-depth 150 --queries-per-call 3`, writer calls capped at the matching evolution
run's count (here `lb_haiku_ctl_<q>_s<seed>`, which replicates Lane A's evolution:
−0.2 [−1.6, +1.3]). Run ids `pubmed_rw150x3c_haiku_<q>_s<seed>`. 18 runs, **$0.595**,
0 fallbacks. Before spending, a stub rewriter run on this branch and on Lane A's gave
identical judgments (1,500 of 1,500), so the `evolve.py` changes here do not touch it.

| A minus B, 4,000 | mean | 95% CI | p (10 q) | pairs ahead |
|---|---:|---|---:|---:|
| rw3 − evolution | **+2.1** | [+0.8, +3.5] | **0.004** | 23/30 |
| rw3 − RRF | +13.0 | [+9.5, +16.4] | 0.002 | 30/30 |
| history − rw3 | −1.4 | [−2.9, −0.1] | 0.045 | 7/30 |

rw3 − evolution per question: original 4 +3.1 / +4.3 / +0.9 / +1.0; added 6 antivirals
+0.9, hypoglycemics −0.5, kinase inhibitors +2.2, adherence +6.1, health_kap +2.0, postop
+1.1. (The "evolution" here is the control; on the original 4 rw3 was capped at Lane A's
evolution call counts, which the control matches to within a call or two.)

1. **The method question now has an answer at p < 0.05.** At equal LLM calls one
   rewriter writing 3 queries per call beats the population with novelty selection by
   about 2 recall points at 4,000. Same size on the 6 fresh questions (+2.0) as on the
   original 4 (+2.3). 9 of 10 questions favour it.
2. **Showing the breeder its history does not recover the gap** (−1.4, p = 0.045).
   Whatever the rewriter has that evolution lacks, it is not just the history.
3. **Both iterate past static fusion by a wide margin** (+13.0 and +10.9). For the
   report: *iterating is what wins; a population is not needed for it, and at equal
   calls a single rewriter is slightly better.*
4. The 10-question comparisons are at 4,000 only, because Lane A's rw3 runs on the
   original 4 kept summary.json alone.

## Does breeding explore or re-rank on PubMed? (free)

Run 2026-11-30. The PubMed counterpart of TRQA's static-gen0 control
(`eval/RESULTS_trqa_static_gen0.md`), which found breeding only re-ranks there: 109 of
110 extra finds were already in the gen0 pool. On PubMed static RRF *is* the gen0
ensemble judged top-down, so the question is where evolution's extra finds come from.
`eval/explore_vs_rerank.py` re-runs only the 6 gen0 searches per question (top
`search_k` = 2,000 each) and splits every relevant abstract a run found within 4,000
judgments that RRF did not into **reachable** (in some gen0 query's top 2,000) or
**new territory** (in none).

| arm | runs | extra finds over RRF per run | reachable from gen0 | new territory | of new: found by amplify |
|---|---:|---:|---:|---:|---:|
| evolution (`haiku_ctl`) | 30 | 172 | 21% | **79%** | 23% |
| rewriter (`rw3`, the 6 added questions) | 18 | 183 | 20% | **80%** | 12% |

Gen0's pool holds 57-87% of each answer set (TRQA: 97.8%). New territory is 58-86% of
the extras on every question; lowest where the pool is fullest (`combination_chemo` 87%
in pool, 58% new; `health_kap` 81%, 68%).

1. **On PubMed, breeding explores.** Four in five extra finds are abstracts no gen0
   query reached, and bred search queries, not amplify, found three quarters of them.
   The opposite of TRQA, and the same density split as everything else between the two
   collections: TRQA's gen0 already reaches almost every answer, so the only work left
   is ranking; PubMed's reaches 57-87%, so new queries pay.
2. **The rewriter explores the same way** (80%), with less help from amplify. Its
   edge over evolution is not that it explores and evolution re-ranks.
3. Selection is also live on PubMed: 8-9% of branch selections are all-zero ties
   (`lb_haiku_ctl`, `pubmed_hist_haiku`), against 64.7% on TRQA
   (`eval/RESULTS_trqa_fitness_ablation.md`). So evolution loses to the rewriter here
   with its selection working, not stuck on ties.

## Archive fusion on PubMed — offline replay (free)

Run 2026-11-30. The PubMed counterpart of TRQA's archive fusion
(`eval/RESULTS_trqa_archive_fusion.md`: the shippable arm +2.5 to +4.3 from k=400).
`eval/replay_archive_pubmed.py` re-searches every distinct gen0 and bred query of the
30 `lb_haiku_ctl` runs (10 questions × 3 seeds) and judges four fused orders against
the labels; paired against each run's real curve. Arms as on TRQA: `gen0` (must
reproduce static RRF; it does, the mirror of +10.9), `archive` (fuse every query the
run wrote), `archive_w` (weighted by end-of-run realized precision; optimistic),
`progressive` (at generation g, fuse the queries born so far and judge as many as the
run spent on search that generation; the only one a live run could do). Pure search:
the ~17% of judgments the run spent on amplify go to search instead.

| arm − evolution | 250 | 500 | 1,000 | 2,000 | 4,000 |
|---|---:|---:|---:|---:|---:|
| **progressive** | **+2.1** [+1.4, +2.9] | +2.0 [+0.5, +3.3] | +1.6 [+0.2, +3.1] | +0.4 [−1.5, +2.3] | **−1.5** [−3.1, +0.2] |
| archive (hindsight) | +3.3 | +4.4 | +3.9 | +1.7 | −1.5 |
| archive_w (hindsight weights) | +5.5 | +7.4 | +7.0 | +4.3 | +0.5 [−1.0, +2.1] |

Pairs ahead for `progressive`: 28/30 at 250, 10/30 at 4,000. p (10 q): 0.004 at 250,
0.033 at 500, 0.11 at 4,000.

1. **The replay predicts the live result.** `progressive` is +2.1 at 250 and −1.5 at
   4,000; live fusion of the current population on Haiku was +2.0 and −1.6 (section
   above). Keeping every query's vote does not change the shape on PubMed.
2. **Opposite to TRQA at the budget that matters.** There the archive's gain held or
   grew with budget; here it shrinks and reverses. Same density split as the
   explore/re-rank result: a consensus judges where queries agree, and on PubMed the
   late finds are where only one new query reached (79% of extra finds were outside
   gen0's reach).
3. **Even hindsight does not help at 4,000.** `archive_w`, which knows each query's
   end-of-run precision, is +0.5 [−1.0, +2.1]. Its +7 at 500-1,000 is not available to
   a real run: the queries it fuses had not been written yet.
4. For the report: consensus allocation is a low-budget tool on PubMed (+2 points
   through 500-1,000) and a TRQA-wide one. If the low-budget regime is reported, use
   fusion until ~1,000 judgments and each query's own ranking after; untested live.

## The rewriter's curve on all 10 questions (rw3 re-run with logs)

Run 2026-11-30, approved by Sid. Lane A's rw3 runs on the original 4 kept only
summary.json, so the 10-question comparison existed at 4,000 alone. Re-ran them with
full logs: same `rewriter.py`, same settings, calls capped at the matching
`lb_haiku_ctl` run as for the 6 added questions. Run ids `lb_rw3_<q>_s<seed>`; arm
`rw3_logged` in `paired_ci.py` (these on the original 4, `pubmed_rw150x3c_*` on the
6 added). 12 runs, **$0.359**, 0 fallbacks.

**Replicates Lane A:** `rw3_logged − rw3` at 4,000 is −0.1 [−0.7, +0.4] on the
original 4 (−1.1 / −1.0 / −0.1 / +0.7).

| budget | rewriter − evolution | 95% CI | p (10 q) | pairs ahead | rewriter − RRF |
|---:|---:|---|---:|---:|---:|
| 250 | +0.2 | [−0.4, +0.8] | 0.445 | 15/30 | −0.7 |
| 500 | +0.2 | [−0.7, +1.0] | 0.422 | 16/30 | +1.4 |
| 1,000 | +0.7 | [−0.3, +1.7] | 0.043 | 16/30 | +5.3 |
| 2,000 | +0.7 | [−0.4, +1.8] | 0.156 | 17/30 | +9.0 |
| 4,000 | **+2.0** | [+0.7, +3.3] | **0.004** | 22/30 | +12.8 |

1. **The rewriter and evolution are level until the last quarter of the budget.**
   Through 2,000 judgments the difference is under a point and every interval covers
   zero (the 1,000 sign-flip p of 0.043 sits beside an interval that does not exclude
   zero; read it as a lean, not a result). The 2-point edge opens between 2,000 and
   4,000, as both runs slow down.
2. **So the report's method claim is a budget claim:** at equal calls, a population
   with novelty selection buys nothing over one rewriter at any budget, and costs about
   2 points at 4,000. Neither is behind RRF after 500.
3. Both arms fall behind static RRF at 250 (−0.7, −0.9), where only generation 0 has
   run; the archive replay above shows fused allocation is the fix for that regime.

## Fuse, then switch — live (Haiku, 10 questions)

Run 2026-11-30, approved by Sid. New switch `fuse_until` / `--fuse-until N`: with
`--fuse-population all`, judge the population's RRF consensus only while fewer than N
judgments are spent, then the default loop. N = 500, chosen from the live fused runs
(fusion's gain was +2.0 at 250, gone by 500, negative by 1,000), not from the replay,
which suggested ~1,000. Default unchanged (`fuse_until` unset = never switch); new test
in `scripts/test_evolve.py`. Run ids `lb_fuse500_<q>_s<seed>`, 10 questions × 3 seeds,
paired with `lb_haiku_ctl`. 30 runs, **$0.743**, 0 fallbacks.

| A minus B | 250 | 500 | 1,000 | 2,000 | 4,000 |
|---|---:|---:|---:|---:|---:|
| fuse500 − default loop | **+1.5** [+0.7, +2.4] | +0.5 [−0.9, +1.9] | −0.0 | +0.3 | +0.6 [−0.5, +1.6] |
| fuse500 − RRF | +0.6 [−0.2, +1.5] | +1.7 | +4.6 | +8.6 | +11.4 [+7.8, +15.1] |
| fuse500 − fusion all the way (original 4) | +0.3 | +2.0 | +1.1 | +1.0 | +2.1 [−0.0, +4.3] |
| fuse500 − rewriter (`rw3_logged`) | +1.4 [+0.7, +2.1] | +0.3 | −0.7 | −0.4 | −1.4 [−2.7, −0.1] |

p (10 q) for fuse500 − default: 0.002 at 250 (26/30 pairs ahead), 0.055 at 4,000.

1. **It keeps the opening and drops the cost.** +1.5 at 250 over the default loop, on
   26 of 30 pairs; from 500 on it is level with the default, where fusing all the way
   was −1.6 by 4,000. Against fusing all the way it recovers +2.1 at 4,000.
2. **Evolution no longer trails static RRF at 250** (+0.6, against the default's −0.9).
3. **It does not touch the rewriter's end-game edge.** It beats the rewriter at 250
   (+1.4, p 0.002) and loses to it at 4,000 (−1.4). The rewriter could take the same
   opening; untested.
4. Recommendation: on PubMed, if a low-budget number is reported, use fuse-then-switch
   at 500. It is opt-in; the default stays the plain loop so every earlier comparison
   holds.

## SEC as the third point: generation-0 reach, not density, sets the regime

Run 2026-11-30, approved by Sid. SEC 10-Ks, one question (`stay_home_boom`), 129 relevant
of 3,000 filings (4.3%: the densest of the three collections), budget 1,000, the midterm's
shared gen0. Same algorithms as PubMed: the default loop, rw3 (calls capped at the matching
evolution run's, 7), and fused allocation. Haiku 5.5, seeds 1-10, 50 runs, **$0.29**
($0.141 A, $0.103 B, $0.047 for 9 runs under the chunk-rank bug, kept as
`lb_secchunkrank_*`). One question, so **seeds are the units** (`eval/sec_ci.py`): these are
seed-level intervals, not question-level ones.

**E1.** The SEC loop runs at current HEAD (stub evolution and stub rewriter, full budget);
the breeder sees the question's full definition; RRF reproduces the midterm's 101/129.

**The discriminating fact: gen0 already reaches 98% of SEC's answers** (126 of 129 in the
six gen0 queries' top 2,000 chunks; 1,914 of 3,000 filings), like TRQA (97.8%) and unlike
PubMed (57-87%). Density and reach came apart: SEC is the densest collection and the one
best covered by gen0. If density set the regime SEC would behave like PubMed; if reach
does, like TRQA.

**E3, explore or re-rank** (`eval/explore_vs_rerank.py sec`): **95%** of evolution's extra
finds over RRF were already in gen0's reach (rewriter: 95%). PubMed: 21%. TRQA: 99%.
**SEC re-ranks, like TRQA.**

**A, evolution vs RRF vs rewriter at equal calls** (recall points):

| A minus B | 100 | 200 | 300 | 500 | 750 | 1,000 |
|---|---:|---:|---:|---:|---:|---:|
| evolution − RRF | −10.1 | −4.4 | −1.1 | +4.2 | +8.2 | **+3.9** [+1.9, +5.8] |
| rewriter − RRF | −10.1 | −2.6 | +1.8 | +6.7 | +9.1 | +4.5 [+2.6, +6.2] |
| rewriter − evolution | 0.0 | +1.8 | +2.9 (p 0.04) | +2.5 | +0.9 | **+0.6** [−2.7, +4.0] |

**B, fused allocation live** (filing-position RRF, see the fix below):

| A minus B | 100 | 200 | 300 | 500 | 750 | 1,000 |
|---|---:|---:|---:|---:|---:|---:|
| **archive − evolution** | +10.1 | +10.4 | +7.6 | +6.5 | +3.1 (p 0.03) | **+1.6** [−0.6, +3.5] |
| fuse all − evolution | +10.1 | +9.0 | +5.7 | +4.1 | +1.3 | +0.4 [−1.8, +2.5] |
| archive − fuse all | 0.0 | +1.4 | +1.9 | +2.4 | +1.8 | +1.2 [−0.2, +2.6] |
| archive − rewriter | +10.1 | +8.6 | +4.7 | +4.0 | +2.2 | +0.9 [−1.2, +3.3] |

**E4, archive replay** (`eval/replay_archive_pubmed.py sec`, over A's 10 evolution runs):
the deployable `progressive` arm is +10.2 at 300, +8.8 at 500, **+2.6 [+0.9, +4.3] at
1,000** (p 0.023, 7/10); live archive gave +1.6, inside that interval.

1. **Reach predicts the regime; density does not.** On every measure SEC sides with TRQA:
   extras are re-ranked (95%), fusion is positive at every budget and never costs the end
   (archive +1.6 at 1,000, fuse-all +0.4, against PubMed's −1.5 and −1.6), and the archive
   beats the live population's vote (+1.2 to +2.4), TRQA's finding. A collection whose
   gen0 already reaches its answers rewards consensus allocation; one whose gen0 does not
   rewards new queries and punishes consensus late.
2. **Iterating beats static fusion on SEC too** (+3.9 evolution, +4.5 rewriter at 1,000),
   with SEC's small headroom (RRF already finds 78%).
3. **The rewriter's edge does not appear on SEC** (+0.6 [−2.7, +4.0] at 1,000; ahead
   mid-run, +2.9 at 300). On PubMed it was +2.0, mostly from the replay phase; SEC's
   rewriter has only 7 calls and little room to replay into.
4. **Early on, evolution trails RRF badly on SEC** (−10 at 100): generation 0 lets each
   query judge its own top 25 while RRF judges the consensus. Fused allocation removes it
   entirely (+10 over evolution at 100 under both fused arms).

**A bug this found, fixed.** The shared fused allocation (`evolve.py`, `_run_fused`) and the
replay scored a filing by its best chunk's rank; `baseline.py`'s RRF scores it by its
position among filings. On PubMed (one chunk per abstract) they are identical; on SEC they
are not, and chunk rank lost ~3 points (gen0 replay 75.2 vs RRF 78.3 at 1,000; the replay's
own sanity check caught it). Fusion now uses position everywhere. PubMed fused runs are
judgment-for-judgment identical before and after (stub, checked against HEAD); a new test
in `scripts/test_evolve.py` covers the multi-chunk case. The 9 B runs made before the fix
are kept as `lb_secchunkrank_*` and not used.

**Also added:** `--fuse-population archive` in the shared loop (TRQA's archive, ported:
every query ever written keeps its vote from cached hits; it can be credited a find, only
the live population breeds), with two tests.

## Exploit tail for evolution — replay (free, and exact)

Run 2026-11-30. Lane A found much of the rewriter's 4,000 edge comes from its replay phase:
once its writer calls are used up it re-runs its best past query deeper (64% of its last
500 judgments, 9 finds per 100 against 6 for new queries). `eval/replay_exploit_tail.py`
gives evolution the same tail: from judgment T, no more breeding; each round the 3 queries
with the best latest yield that still have unjudged results judge their next 50 each. The
tail makes no LLM call, so given the run's state at T this is what a live run would do;
the only difference is no amplify in the tail. 30 `lb_haiku_ctl` runs, paired.

| at 4,000 | mean | 95% CI | p (10 q) | pairs ahead |
|---|---:|---|---:|---:|
| tail from 2,000 − evolution | −0.9 | [−2.0, +0.2] | 0.098 | 13/30 |
| tail from 3,000 − evolution | +0.2 | [−0.4, +0.8] | 0.557 | 19/30 |
| tail from 3,500 − evolution | +0.4 | [−0.1, +1.0] | 0.104 | 21/30 |
| tail from 3,500 − rewriter | −1.5 | [−3.1, −0.2] | 0.031 | 10/30 |

**The replay rule does not transfer.** Applied to evolution's own queries it gains at most
+0.4 and leaves the rewriter 1.5 ahead. The rewriter's late edge is in *which* queries it
has to replay, not in the rule. No live run was paid for (planned at ~$0.75).

## SEC with Sonnet: today's best evolution and the rewriter against the midterm

Run 2026-11-30, approved by Sid. Sonnet 5.5, the midterm's seeds 4001-4005 (paired
seed-for-seed with `v4_sonnet_s400x`, the midterm's default-loop Sonnet runs on Nov 4 code).
Today's best SEC evolution (`--fuse-population archive`, `lb_sec_archive_sonnet_s400x`) and
rw3 capped at that run's calls (`lb_sec_rw3_sonnet_s400x`). 10 runs, **$0.841**; 5 calls
each, $0.084 per run (midterm Sonnet: 6-7 calls, $0.117). 5 seeds: the sign-flip floor is
0.0625, so read intervals, not p.

Recall % of 129, mean (seed range):

| Sonnet, seeds 4001-4005 | 100 | 200 | 300 | 500 | 750 | 1,000 |
|---|---:|---:|---:|---:|---:|---:|
| RRF (gen0 fused) | 27.1 | 37.2 | 45.0 | 56.6 | 66.7 | 78.3 |
| midterm evolution | 17.1 | 34.6 (31-36) | 46.4 (45-49) | 64.3 (61-68) | 77.8 (72-82) | 85.9 (80-89) |
| **archive evolution (today)** | **27.1** | **43.1** (42-43) | **52.6** (50-54) | **67.0** (64-71) | **78.3** (77-81) | **87.3** (84-89) |
| rewriter, rw3 (today) | 17.1 | 35.3 (33-37) | 47.6 (41-54) | 64.8 (58-71) | 77.7 (75-81) | 85.6 (80-89) |

| A minus B (points) | 100 | 300 | 500 | 1,000 |
|---|---:|---:|---:|---:|
| archive − midterm | +10.1 (5/5) | +6.2 [+3.7, +8.4] (5/5) | +2.6 [+0.8, +5.3] | +1.4 [−2.0, +5.6] |
| rewriter − midterm | 0.0 | +1.2 [−2.6, +5.1] | +0.5 | −0.3 [−2.6, +1.4] |
| archive − rewriter | +10.1 (5/5) | +5.0 [+0.2, +9.8] | +2.2 [−0.2, +4.7] | +1.7 [−0.6, +5.6] |
| archive − RRF | 0.0 | +7.6 | +10.4 | +9.0 [+7.3, +10.7] (5/5) |

1. **87.3% is the best SEC result in the project,** above the midterm's Sonnet (85.9) and
   Opus (82.6) with fewer calls (5 against 6-7) at 72% of the cost per run.
2. **The gain is in the opening.** Archive fusion is ahead of the midterm on every seed
   through 300 judgments (+10.1 at 100, +6.2 at 300); by 1,000 the difference (+1.4) is
   inside seed noise. Same shape as Haiku (+1.6 at 1,000).
3. **The rewriter with Sonnet ties the midterm's evolution** (−0.3 at 1,000) and trails
   archive evolution early. On SEC, with Sonnet as with Haiku, there is no rewriter edge.
4. Not a controlled comparison against the midterm: the code changed since Nov 4 as well as
   the allocation. The controlled one is archive against the rewriter, same model, seeds and
   calls.

## The rewriter with a fused opening — the best PubMed system

Run 2026-11-30, approved by Sid. rw3 exactly as before (Haiku, 3 queries per call, 150
judged per call, calls capped at the matching `lb_haiku_ctl` run), plus the fused opening
that worked for evolution: `rewriter.py --fuse-population all --fuse-until 500` (new opt-in
flags; each round's queries share one RRF consensus until 500 judgments are spent).
`lb_rw3fuse500_<q>_s<seed>`, 10 questions × 3 seeds, **$0.937**, 0 fallbacks.

| rewriter + fused opening minus | 250 | 500 | 1,000 | 2,000 | 4,000 |
|---|---:|---:|---:|---:|---:|
| plain rewriter (`rw3_logged`) | **+1.4** [+0.5, +2.3] | +0.8 | −0.2 | +0.6 | −0.2 [−0.9, +0.5] |
| default evolution | **+1.6** [+0.5, +2.7] | +1.0 | +0.5 | +1.3 | **+1.7** [+0.7, +2.9] |
| evolution, fuse then switch | +0.1 | +0.5 | +0.5 | +1.0 | +1.2 [+0.0, +2.3] |
| static RRF | +0.7 | +2.2 | +5.1 | +9.6 | **+12.6** [+8.9, +16.4] |

p (10 q): 0.010 at 250 against the plain rewriter; 0.002 at 4,000 against default evolution
(24/30 pairs); 0.043 at 4,000 against fuse-then-switch evolution.

1. **The two parts add up.** The fused opening gives the rewriter the same early gain it
   gave evolution (+1.4 at 250, p 0.01) and costs nothing later (−0.2 at 4,000). The
   result keeps the rewriter's end-game lead: +1.7 over default evolution at 4,000.
2. **It is the best arm on PubMed at every budget,** level with or ahead of every other
   arm, and never behind static RRF (+0.7 at 250, where every unfused arm trails).
3. For the report: the recommended PubMed system is a single rewriter with a fused
   opening; the population adds nothing at any budget.

## Archive fusion meets the rewriter (Sonnet; PubMed 4 questions, SEC 5 seeds)

Run 2026-11-30 night. Three findings, read together.

**1. The rewriter writes better queries (free replay, `eval/replay_query_quality.py`).**
Fuse every query each arm wrote with the same RRF and judge top-down, so allocation is
held constant and only the queries differ (the test `RESULTS_trqa_rewriter.md` ran on
TRQA, where the rewriter's queries won by 6.1 at k=400):

| rewriter's queries − evolution's | 250 | 1,000 | 2,000 | 4,000 |
|---|---:|---:|---:|---:|
| Haiku, 10 q × 3 seeds | +1.4 (p 0.014) | +3.8 (p 0.004) | +5.1 (p 0.002) | **+4.0 (p 0.002), 27/30** |
| Sonnet, 4 q, seed 2020 | +1.0 | +3.5 | +3.9 | +3.1, 4/4 |

**2. Archive fusion helps evolution with Sonnet; the replay predicted it.** The free
replay over the Sonnet evolution runs (`replay_archive_pubmed.py pubmed_sonnet`,
progressive) gave +3.0 / +5.0 / +2.2 / +2.4 / +0.6 at 250-4,000. Live
(`pubmed_archive_sonnet_*`, 4 runs, $1.30): +2.9 / +3.2 / +1.9 / +2.5 / **+0.9**.
With Haiku the same replay was −1.5 at 4,000.

**3. The rewriter with archive fusion is the best Sonnet PubMed arm.**
`rewriter.py --fuse-population archive` (new), otherwise Lane A's Sonnet runs exactly
(seed 2020, calls capped 26/27/28/26). 4 runs, $3.90.

| recall at 4,000 (%) | evolution | archive evolution | rewriter | **rewriter + archive** |
|---|---:|---:|---:|---:|
| antibacterials | 67.6 | 70.9 | 73.5 | **75.2** |
| susceptibility_testing | 90.9 | 90.0 | **92.6** | 91.7 |
| combination_chemo | 92.0 | 92.7 | 91.8 | **95.3** |
| water_pollutants | 95.8 | **96.1** | 95.3 | 96.0 |
| **mean** | 86.6 | 87.4 | 88.3 | **89.6** |

| rewriter + archive minus | 250 | 500 | 1,000 | 2,000 | 4,000 |
|---|---:|---:|---:|---:|---:|
| rewriter | +3.9 | +3.8 | +5.3 | +6.1 | +1.3 (3/4) |
| archive evolution | — | — | +1.9 | +1.1 | +2.1 (3/4) |
| evolution | +3.3 | +4.5 | +3.8 | +3.6 | +3.0 (4/4) |

Ahead of the plain rewriter in 4/4 questions at every budget through 2,000; at 4,000 the
gap narrows to +1.3. One seed, 4 questions: p floor 0.125, so this is direction.

**Caveat — the prompt differed.** These four runs re-listed a retired query in the
prompt history each round it was credited a find (525-585 extra rows): prompts 2.4x
longer (19-21k vs 8-9k tokens per call) and 2x the cost ($0.91-1.05 vs $0.40-0.58 per
run). Fixed after the batch (archived voters never enter the history; test in
`scripts/test_rewriter.py`). So arm 3 = archive fusion + a longer history. History alone
was a null twice (Haiku 10 q; Sonnet 4 q), but that was not tested in this combination.

**SEC, Sonnet, 5 seeds (`lb_sec_rw3archive_sonnet_*`, $0.45, same caveat):** 86.7% at
1,000, against archive evolution 87.3, the rewriter 85.6 and midterm Sonnet 85.9.
+10.1 over the plain rewriter at 100 (5/5), +1.1 at 1,000 (n.s.); level with archive
evolution. On SEC, where generation 0 already reaches 98% of the answers, the better
queries have little left to add.

**Not run:** the Haiku rewriter + archive arms (SEC 10 seeds; PubMed 10 q × 3 seeds). The
spend guard skipped them after the Sonnet runs cost 2x the estimate. With the history
fix they cost what plain rewriter runs cost (~$0.03 PubMed, ~$0.007 SEC).
