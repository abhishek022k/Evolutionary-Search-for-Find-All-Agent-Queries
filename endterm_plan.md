# Endterm Plan — PokéSearch

**Presentation Dec 1** (we show whatever is done) · **final report Dec 10** (the real
deliverable). Work is organised in **stages, not dates** — get as far as we get.

Three lanes, one per person. **Each lane brief below is self-contained** — read the
shared sections (1–4), then only your own lane. Lanes do not block each other.

| lane | owner | question it answers |
|---|---|---|
| **A** | **Arnav** | Is it actually better? |
| **B** | **Sid** | Why does it work? |
| **C** | **Abhi** | Does it scale, and survive a real judge? |

---

## 1. The claim, and what is missing

**Claim:** for "find all X" questions, a population of queries under novelty-based
selection finds more relevant documents per judgment than static retrieval.

At midterm we showed this on SEC filings, n=1 question, against **static** baselines
only. Four holes, in order of how much they hurt:

1. **No adaptive baseline.** "Of course iterating beats not iterating." ← biggest hole
2. **n=1 question** → now fixable: 4 PubMed questions + TRQA's 900
3. **Oracle judge** → the "upper bound" caveat
4. **No ablations** → we cannot say which component does the work

The report needs five artifacts. Every task in this plan fills one:

| | artifact | owner |
|---|---|---|
| **T1** | evolution vs static **and adaptive** baselines, 3 collections | A |
| **T2** | ablations: which component does the work | A |
| **T3** | judge robustness: oracle vs real LLM judge | C |
| **F1** | recall-vs-budget curves | A |
| **§analysis** | index gap, complementarity, stratification, elusion bound | **already measured** — writing only |

---

## 2. What is already settled (do not re-derive)

**The index gap is zero.** Three independent measurements: PubMed 72k (gap 0.00 at all
four questions, efSearch=2500), TRQA 3.28M (0.07–0.29 points, 0.1–0.5% relative), and a
corrected re-run of PubMed. Approximate search is **not** why retrieval misses things.
Those documents are not near the query vector at all — the **semantic gap**. No index
improvement fixes that; only different queries do. This is our strongest negative
result and it pre-empts the obvious reviewer objection.

**Branches are genuinely complementary.** On TRQA, **37.2% of everything BM25 and dense
find between them comes from exactly one arm** (BM25 only 24.3%, dense only 12.9%). A
single-arm search forfeits a quarter to a third of what is reachable. Per-branch elites
are not a stylistic choice.

**Fusion is question-dependent.** RRF helps on TRQA (+0.99 over BM25) and *hurts* on
PubMed `antibacterials` (hybrid 38% < BM25 40%). The lesson is not "fusion good/bad" —
it is that a **fixed** fusion weight is wrong.

**Uniform random sampling cannot beat the density** — 1.0 find per 100 judged on PubMed,
0.005 per 100 on TRQA. Random immigrants only work **stratified**, and only on PubMed
(see Lane B). The professor's critique is quantitatively confirmed.

**Sampling cannot certify completeness.** Bounding "fewer than 50 missed in 90,000" at
95% needs ~5,400 clean samples by the rule of three — more than the whole search budget.
This is the elusion illusion in numbers and it feeds the stopping rule.

**An oracle-judged run takes 72 seconds.** An LLM-judged run costs ~$0.13. Money is not
the constraint anywhere in this project.

---

## 3. Collections and protocol

| collection | size | questions | labels | judgment budget |
|---|---:|---:|---|---:|
| **SEC** 10-Ks | 3,000 | 1 (+multi-hop) | ours, Haiku | as midterm *(keep comparable)* |
| **PubMed** abstracts | 72,297 | 4 | **gold** MeSH | **4,000** |
| **TRQA** ecommerce | 3.28M passages | 900 | KB-derived | **1,000** |

**Why these budgets.** Budget is **per collection**, not global. PubMed has 451–1,841
relevant per question, so 4,000 gives room to run past saturation — which is the only
way the stopping rule becomes measurable. TRQA has ~22 relevant entities per query;
1,000 judgments makes our number **directly comparable** to their published R@1000.

**Budget is a bit-exact prefix.** `budget` is only a stop condition — `.remaining` is
never read. A 4,000-run's first 2,000 judgments are identical to a 2,000-run's with the
same seed (verified both by code inspection and empirically). So **every smaller budget
comes free** as a point on the recall curve, which `eval/plot_recall.py` reads straight
from `judgments.jsonl`.

> ⚠️ **Raise `max_generations` to 40 — one value for all three collections.**
>
> It is a **safety cap, not a target.** There are exactly two stop conditions in
> `evolve.run()`: the budget is exhausted (the normal ending), or the loop hits the cap.
> **There is no saturation stop** — the search keeps breeding through flat generations
> until the budget is gone. That is deliberate: you cannot derive a stopping rule if the
> system already stops for you, and the flat tail is the evidence (Lane C, Stage 3).
>
> A generation costs ~175 judgments (`population 6 × judge_depth 25 + amplify_cap 25`),
> so PubMed at 4,000 needs ~23 generations and TRQA/SEC at 1,000 need ~6. **40 is set by
> the largest budget and is inert for the other two.** The old cap of 20 would have cut
> PubMed off mid-run, and the truncated curve would look exactly like a natural plateau.
>
> **Run to budget, never stop early, derive the stopping rule post-hoc.** This also keeps
> every arm comparable at equal budget.

**Population stays at 6** (2 bm25 / 2 embedding / 2 exact). Population size is derived
from the length of `data/processed/gen0_queries.json`; 3 elites survive, 3 children are
bred. Population and generations **compete for the same budget** — doubling the
population halves the generations. More generations means more feedback cycles, and
feedback is the method. Whether that is right is an ablation (Lane A).

### The baseline to beat

| | TRQA R@1000 |
|---|---:|
| BM25 alone | 72.05 |
| dense (bge-small) | 63.63 |
| **RRF fusion, same budget** | **73.04** ← the honest baseline |
| union, 2× budget (ceiling) | 81.99 |

**Do not claim a win over BM25's 72.05** — that is a target no competent engineer would
have built. **Do not reproduce SPLADE++** (72.75): our RRF already matches it, and Test 1
reproduced their BM25 to two decimals, which licenses citing their numbers.

**What evolution is attacking**, decomposed:

| band | points | nature |
|---|---:|---|
| static fusion baseline | 73.04 | what a good engineer builds |
| reachable, lost to budget | **+8.95** | an arm *does* return it — win with query **diversity** |
| returned by neither arm | **+18.01** | no phrasing of the question surfaces it — win only with **different queries** |

---

## 4. Stages

| stage | what it is |
|---|---|
| **0 — Trust** | ✅ **DONE for all three lanes** (see each brief) |
| **1 — Headline** | the three tables. This is what we present Dec 1 |
| **2 — Mechanism** | ablations, components, judge robustness |
| **3 — Consolidation** | full campaigns, results assembly, stopping rule |
| **4 — Stretch** | DeepSearchQA web demo, BrowseComp-Plus, TREC Total Recall |

---

## 5. Lane A — Arnav · *Is it actually better?*

**Deliverable: T1, T2, F1.** You own `baseline.py`, ablation configs, `eval/` reporting.
This is the lane with the consequential design decisions.

### Stage 0 ✅ done

The ablation switches exist and are verified. Two were missing and have been added:

```bash
--fitness-mode {novelty,raw}       # novelty = new finds/judgment (default)
--elite-mode {per_branch,global}   # global pools all branches into one bucket
--elites-per-branch N
```

Already existed: `--breeder-model`, `--amplify-cap 0` (disables amplify), `--judge-depth`,
`--budget`, `--seed`, `--max-generations`, `--stub` (deterministic breeder, no API calls).

Verified behaviour: `--elite-mode global` shifts slots to the strongest arm (bm25 14 vs
12) and starves the embedding arm (8 vs 11). `--fitness-mode raw` diverges on 14 of 32
queries and reproduces the intended pathology — a query that finds **nothing new** scores
0.600 because it keeps re-surfacing already-confirmed documents, so it holds its elite
slot forever and the population converges.

> ⚠️ **The pilot index has 9 relevant documents and every mode reaches recall 1.000**, so
> smoke tests cannot show outcome differences — only that fitness values and elite picks
> diverge. **Validate every ablation on the full index before reporting it.**

### Stage 1 — adaptive baselines ← the single most important task in the project

Right now we beat *static* queries. Build two adaptive baselines at **identical judgment
budget**:

1. **Iterative LLM rewriter** — rewrites its query each round from what it found. No
   population, no novelty fitness. **This is the sharp one**: it has everything we have
   except population + novelty selection, so it isolates our actual contribution.
2. **ReAct-style agent** — search and judge as tools, free to choose its own moves.

**Decisions only you can make, and they decide whether T1 is defensible:** what counts as
"same budget" across architectures (judgments only, or does agent reasoning count?); how
many tool calls; what goes in the prompt. A weak ReAct agent makes the whole comparison
worthless and is the cheapest way for a reviewer to dismiss the paper. **Build it to
win.** If it beats us, that is a finding — the paper becomes "when population search
helps and when a single rewriting agent suffices," which is a better paper than a thin
win. Decide this before you see the numbers.

### Stage 2 — ablations

| ablation | how | expectation |
|---|---|---|
| novelty fitness off | `--fitness-mode raw` | population converges, recall drops |
| per-branch elites off | `--elite-mode global` | strongest arm takes all slots; should hurt (37.2%) |
| amplify off | `--amplify-cap 0` | — |
| breeder model | `--breeder-model` Haiku/Sonnet/Opus | — |
| **population vs generations** | P=6 (~23 gens) vs P=12 (~12 gens) at budget 4,000, same seed | settles §3 |

### Stage 3 — assemble T1, T2, F1 and write the results section.

---

## 6. Lane B — Sid · *Why does it work?*

**Deliverable: the mechanism rows.** You own the PubMed pipeline, `search.py` branches,
and sampling. The designs are already specified — this lane is volume and care.

**Everything lives in `/home/abhis/NextGen/pubmed_work/`** (218 MB, durable — not the
scratchpad, which has been wiped once). Scripts there have absolute paths already set.

### Stage 0 ✅ done — and it found a real bug

**PubMed's "explode" is two mechanisms, and we were only using one.**

| | mechanism | antibacterials |
|---|---|---:|
| 1 | tree subtree (`mesh/mtrees2025.bin`) | +10 descriptors |
| 2 | **PharmacologicalAction** (`mesh/d2025.bin`, `PA =` lines) | **+238 descriptors** |

Antibiotics hang off D02 (chemical structure), so **vancomycin, ciprofloxacin and
amoxicillin are not under Anti-Bacterial Agents in the tree** — they reach it only
through the `PA` relation. Those papers were sitting in the collection labelled
*irrelevant*: a search that correctly found them would have been **scored as an error**.
That is the pooled-qrels failure we rejected TREC-COVID for, inside our own key.

Use `mesh/mesh_key.py` → `mesh_key(descriptor)` returns `(tree_set, pa_set)`. Union them.

**Corrected screen (72,297 abstracts, efSearch 2500 ≥ depth 2000):**

| question | relevant | density | exact | BM25 | flat | HNSW | hybrid | **headroom** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `water_pollutants` | 597 | 0.83% | 1% | 53% | 72% | 72% | 71% | **28%** |
| `susceptibility_testing` | 592 | 0.82% | 9% | 56% | 61% | 61% | 65% | **35%** |
| **`antibacterials`** | **1,841** | 2.55% | 12% | 40% | 28% | 28% | 38% | **60%** |
| `combination_chemo` | 451 | 0.62% | 2% | 50% | 70% | 70% | 70% | **30%** |

**`antibacterials` is now our best question, not our worst.** The 616 recovered papers
are about *specific* antibiotics and mostly never say "antibacterial" or "antimicrobial"
— which is why the exact-phrase arm fell from 18% to 12%. They are genuine semantic-gap
documents and the old key was hiding them. **Your one judgment call: does it stay in?**
Recommendation — yes, it has the most headroom we have.

### Stage 1

- **Metadata amplify.** Spec is fixed: an **amplify move, not a free branch**. It reads
  the *other* MeSH descriptors off documents the judge has confirmed and scores them by
  lift, with the question's own key descriptors hidden from it.
  ~~Measured power: top-1 co-descriptor yields 68.3 finds per 100 judged; top-40 covers
  87% of the key at 16.9 per 100.~~ **Withdrawn 2026-11-28** -- same problem as the
  journal table: no script in the repo or in git history produces those numbers. Use the
  measured on/off result in `eval/RESULTS_endterm_stage1.md` instead (+0.7 to +5.4 recall
  points, amplify yield up 2.2-3.8 finds per 100 judged, stub breeder).
  *Caveat for the report:* co-descriptors were assigned by the same indexer in the same
  sitting as the label, so this flatters itself relative to deployment.
- **The embedding-miss concentration test.** ← settles the professor's actual critique.
  Our existing result tested where **BM25's** misses sit; his claim was about the
  **embedding** failing. Never run, and it may come out the other way.

### Stage 2 — stratified immigrants

Ablate all three partitions at equal budget with lineage tracking.

> **The old BM25-miss table here was withdrawn on 2026-11-28.** It claimed 2,979
> journals; the frozen collection has **4,262** under every journal field
> (`Title`, `ISOAbbreviation`, `MedlineTA`, `NlmUniqueID`, `ISSN`), and no
> frequency threshold or per-question subset reproduces 2,979 either. The script
> behind it does not exist in the repo or in git history, so the number cannot be
> sourced and is not citable. It came from some other collection.

**Use Sid's measured numbers instead** (`scripts/pubmed/screen.py`, concentration
table). Covering half the *embedding* misses costs **1-16% of the collection by
journal** and **4-12% by k-means cluster**, against **27-45% for random cells** --
so the embedding's misses are as concentrated as BM25's were claimed to be, which
is the result the professor's critique actually turns on. Blind sampling in the
richest `antibacterials` cluster yields **9.5 per 100**.

Principle unchanged: **stratify on a dimension the search engine is blind to.**
Journal is not in the abstract text. For descriptors use the 16 coarse top-level
trees, never specific terms.

### Stage 3 — all 4 PubMed questions at budget 4,000; SEC multi-hop (**budget-gated**, ~$7.50 — do not spend until T1 and T2 exist).

---

## 7. Lane C — Abhi · *Does it scale, and survive a real judge?*

**Deliverable: T3 + the TRQA rows of T1.** You own the TRQA adapter, `judge.py`, infra.

### Stage 0 ✅ done — TRQA verified end-to-end

Everything is in `/home/abhis/NextGen/trqa_work/` (12 GB).

| test | proves | result |
|---|---|---|
| 1 reproduce their BM25 | doc IDs, protocol, arithmetic | **exact to 2 decimals, all 4 cutoffs** |
| 2 our own dense index | our stack runs at 45× PubMed scale | **63.74** vs their 65.91 / 67.88 |
| 3 headroom + union | the real baseline | **RRF 73.04**, union 81.99 |
| 4 timing | campaign is minutes | 18 q/s BM25, ~3 s retrieval per run |
| 5 flat vs HNSW | the index gap | **~0** |

Protocol settled: **R@k = k retrieved passages, scored as entity recall.** Strip the
`-NNNN` chunk suffix to get entities. HNSW index saved at `hnsw_m32.faiss` (5.6 GB,
efSearch ≥ k or results are meaningless).

### Stage 1

- **TRQA campaign** at budget 1,000 against RRF 73.04. Pick the query subset at run time;
  **recompute BM25/dense/RRF baselines on whichever subset you choose** so the comparison
  is exact.
- **Judge bake-off.** Candidates: Haiku 5.5 (presumptive workhorse — 3.5% midterm
  disagreement vs Gemini's 7.4%), Sonnet 5.5, Gemini, GPT. 500 documents × 4 models is
  **under $3**, or $1.50 through the Batch API.
  - **Score the positive class, never accuracy.** At 0.6–2.5% density a judge answering
    "no" to everything scores 98%+. **Our midterm 42% positive-class agreement is the
    number that must move.**
  - **Stratify:** ~250 known-positive + 250 known-negative. 500 uniform draws contain ~8
    positives — useless for recall.
  - Calibrate on **PubMed** (gold for every document) and carry the winner to TRQA
    (silver, so disagreement there is ambiguous). Domain transfer from biomedical
    indexing to product relevance is an assumption — spot-check it.

### Stage 2

- **Concurrent LLM judge client.** Network-bound, not CPU-bound; a pool of 32–64
  saturates. The real limit is the provider's **tokens-per-minute** ceiling. Serial at
  ~1.5 s/call is ~50 min per run; concurrent is ~3 min — that difference decides whether
  ablations across questions and seeds are runnable. **Build it concurrent from line one.**
- **Believed-vs-actual.** Report two recall numbers from one run: what the agent believed
  it found (judge-scored) and what it actually found (key-scored). **The gap is the price
  of not having an oracle** — likely the most interesting single number in the report.

### Stage 3 — scale TRQA; lead the **stopping rule** analysis (uses everyone's runs; pairs with the elusion bound in §2).

> ⚠️ **TRQA's regime is not SEC's.** ~22 relevant entities per query means ~4.5% precision
> even with perfect play, and **every query's answers sit inside one product category**
> (900/900). Novelty fitness and the ledger transfer unchanged, but the "each generation
> opens a new category" narrative will not survive. Expect a quieter result; report it straight.

---

## 8. Rules for everyone

**Leakage — non-negotiable.** Generation 0 queries are written before looking at any
label. Nothing inside the search loop reads the answer key or the labeller's quotes.
Judge calibration (Lane C) is *evaluation*, not search, so stratifying by the key there
is fine — but the judge still sees question + document only, and is never told which
stratum a document came from.

**Keep the gen0 branch mix uniform at 2/2/2** across all questions. Choosing the mix per
question from screen results would be label-derived information entering generation 0.

**TRQA may not be quoted in public.** The authors request no plaintext examples online,
and a canary string is embedded in the data. This constrains slides and any public repo.

**Compare arms only at equal budget**, including the adaptive baselines.

---

## 9. Budget — ~$30 remaining of $50

| | |
|---|---:|
| A: ReAct + breeder across ablations | ~$5 |
| B: PubMed runs (oracle-judged, free) + breeder | ~$3 |
| C: judge bake-off $3 + LLM-judge ablations ~$2 | ~$5 |
| TRQA judging | **$0** — qrels lookup |
| SEC multi-hop labelling — **gated, Stage 3 only** | ~$7.50 |

The budget problem was never the judge, it was labelling. PubMed via MeSH is $0, TRQA via
qrels is $0.

---

## 10. Citations we must include

- **TRQA** (2603.18516, SIGIR '26) — closest prior art; a benchmark for exactly our problem.
- **DeepSearchQA** (2601.20975) — independently identifies *when to stop searching* as
  central to find-all, which is what our original proposal was about.
- **TREC Legal Track** — **79% and 91% of appealed relevance judgments were reversed after
  adjudication** (2008, 2009). Next to our own 42% labeller agreement, this reframes silver
  labels as a known property of the field, not a weakness peculiar to us.
- **BRIGHT, ObliQA, BEIR/TREC-COVID, NeuCLIR** — evaluated and rejected (too sparse,
  synthetic, pooled to depth 5–15, or cross-language). Cite as evidence that find-all
  *retrieval* collections were scarce before TRQA.
