# Endterm Stage 1 — results

Raw outputs behind Stage 1 numbers in `endterm_plan.md`, recorded so nobody re-runs
them to find out what they said.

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
