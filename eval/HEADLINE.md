# Headline numbers — what to quote, and what not to

Written 2026-12-09 for whoever writes the final report. Every number below is traced to
the file that produced it. **If a number you want is not here, it is probably superseded
— check §4 before quoting anything from the deck or from an older results file.**

---

## 1. Recall — the three collections

All figures are recall at the full budget, paired per question/query, oracle judge.

### PubMed (72,297 MEDLINE abstracts, budget 4,000, Haiku breeder unless noted)

| system | vs | effect | source |
|---|---|---|---|
| evolution | RRF | **+11.2** [+7.0, +15.2], 12/12 pairs | `RESULTS_endterm_stage1.md` |
| evolution (Sonnet) | RRF | +13.7 [+10.4, +16.9] | " |
| evolution, 10 questions × 3 seeds | RRF | +10.9 [+7.4, +14.6], 30/30, p = 0.002 | " |
| rewriter (3/call, equal LLM calls) | evolution | **+2.1** [+0.8, +3.5], p = 0.004 | " |
| rewriter + fused opening | RRF | **+12.6** — *best PubMed system* | " |
| rewriter + archive (Sonnet, 4 q) | plain rewriter | 89.6% vs 88.3% — *best Sonnet arm* | " |

> **Read the top box of `RESULTS_endterm_stage1.md` before writing the PubMed section.**
> The +13.7 headline measures *iterating vs. not iterating*, which the plan itself called
> obvious. The paper is items 1–3: **when population search helps and when a single
> rewriting agent suffices.** Leading with +13.7 overstates the result.

### SEC (3,000 filings, budget 1,000)

| system | result | source |
|---|---|---|
| **Sonnet + archive fusion** | **87.3%** — best SEC result in the project | `RESULTS_endterm_stage1.md` |
| midterm Sonnet | 85.9% | " |
| rewriter | no edge (+0.6) | " |

SEC's gen-0 reaches 98% of its answers, so fusion pays at every budget and never costs
the end — the opposite of PubMed. This is the reach law's cleanest case.

### TRQA (3.28 M passages, 50 held-out queries, budget 1,000, Sonnet)

| system | recall @1,000 | note | source |
|---|---:|---:|---|
| BM25 | 79.39 | | `RESULTS_trqa_main_campaign.md` |
| RRF | 80.72 | the baseline to beat | " |
| **evolution** | **86.33** | +5.61 over RRF; peak gain **+9.57 at k=400** (p = 0.0006) | " |
| **progressive fusion** | **88.80** | **deployable — quote this one** | `RESULTS_trqa_archive_fusion.md` |
| archive fusion | 89.02 | *counterfactual replay, not deployable* | " |
| archive_w | 90.84 | *counterfactual replay, not deployable* | " |

Live confirmation on 10 campaigns: `progressive_n10` 92.37 vs evolution 91.12
(`RESULTS_trqa_progressive_live.md`). Direction confirmed under real breeding.

## 2. Latency — `RESULTS_latency.md`

| collection | RRF | evolution, LLM removed | ratio |
|---|---:|---:|---:|
| SEC | 39.30 s | 47.19 s | **1.25×** |
| PubMed | 14.19 s | 29.05 s | **2.05×** |
| TRQA | 8.16 s/q | 23.84 s/q | **3.17×** |

* The overhead is **structural, not the LLM**: RRF searches once, evolution re-searches
  every generation. It scales with corpus size and **with budget** (1.33× → 1.65× →
  2.05× at 1k/2k/4k on PubMed; RRF is flat in budget, evolution linear).
* **40–70% of TRQA wall clock is the breeder.** The rate is **4–7 s per 1,000 breeder
  output tokens** (two clean pairs). Per *call* it is ~5 s for a ~750-token generation.
* **The allocation that won on recall also wins on latency**: 2.96× on TRQA, 1.17× on
  PubMed.
* **The deployment argument turns on serial rounds, not LLM calls.** Judging is
  embarrassingly parallel; breeding is a serial chain. A parallel LLM judge inverts the
  evolution-vs-RRF comparison.

## 3. Cost — `RESULTS_trqa_ledger.md`

| | runs | LLM calls | spend |
|---|---:|---:|---:|
| PubMed + SEC | 545 | 13,934 | $30.17 |
| TRQA (Lane C) | 44 | 2,528 | $29.92 |
| **total** | **589** | **16,462** | **$60.09** |

The deck's disclosed *"about $59 over three lanes, above the $50 we planned"* is
**correct**. Lower bound on billing: it counts only runs whose `summary.json` survived.

**Haiku ran 6% of Lane C's calls for 0.3% of its spend** — $0.00055/call against Sonnet's
$0.0119, 317×. Sonnet bought 4.5–5.2 recall points in the paired bakeoffs. A Haiku
replication of all of Lane C would cost under $0.10.

## 4. Superseded — do not quote these

| stale number | where it appears | what is true | why |
|---|---|---|---|
| **$56.01** total spend | my own latency write-up, earlier in this session | **$60.09** | read only `breeding_cost`, so every rewriter campaign counted as free |
| **"≈4.5 s per breeder call", "two pairs agree to 0.05"** | `RESULTS_latency.md` §3, first version | ~5 s/call; **4–7 s per 1k output tokens** | mixed per-query medians for live arms with means for floors; TRQA per-query time is strongly right-skewed |
| **TRQA "89.0"** | endterm deck slide 12 | **88.80** (progressive) | 89.02 is `archive`, a replay counterfactual that no deployable run can produce. Slide 9's 88.8 is the right one; the deck disagrees with itself |
| **"~$50 saved"** | endterm deck slide 7 | unreconstructible | no run record supports it; drop the claim rather than restate it |
| any **PubMed** number from the midterm | `reports/midterm_report.md` | re-derive | the answer key changed. MeSH tree **∪ PharmacologicalAction** adds 238 descriptors to `antibacterials` (1,225 → 1,841 relevant). Under the old key, correct finds were **scored as errors** (`RESULTS_endterm_stage0.md`) |
| the **reach law** stated without a breeder model | several Lane C files | add "**at a fixed breeder model**" | the same archive replay is −1.5 at 4,000 on Haiku and +0.9 on Sonnet (`RESULTS_trqa_rewriter_archive.md`, Outcome) |
| `RESULTS_trqa_rewriter_archive.md`'s **falsifiable prediction** | that file, §"A falsifiable prediction" | **contradicted** | predicted a late-budget sign flip on the PubMed rewriter; Sid measured +1.3 at 4,000, never negative (`753dd40`) |
| `LANE_C.md` §7 | — | marked superseded in the file itself | — |

## 5. Known gaps

* **Only one figure in the repo** (`reports/figures/recall_vs_budget.png`, from the midterm). No TRQA plot
  script exists; Lane A's two PubMed plots are referenced but the generators are
  `eval/analyze_t1_pubmed.py` and friends.
* **No `LANE_A.md` / `LANE_B.md`.** Lane C documented its protocol; the other two lanes
  are recoverable only from results files and 142 commit messages (which are
  finding-shaped and genuinely useful — `git log --oneline` is worth reading).
* **TRQA per-judgment logs can never be committed** — the directories are named after
  TRQA query ids. Any TRQA number recomputed at a new budget needs a machine holding the
  collection. PubMed's equivalent logs *are* committed (xz).
* **`progressive_w`** — the shippable weighted algorithm — was never run. Free. Expected
  between 88.80 and 90.84.

## 6. The rule that governs the whole project

**Generation 0 is written before any label is read, and nothing inside the search loop
reads the answer key.** Every result above depends on it. TRQA adds a usage restriction:
no TRQA query text, passage ids or qrels may appear in this repo or any public artifact.
