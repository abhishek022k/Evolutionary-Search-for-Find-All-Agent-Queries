# Lane C ledger — what the TRQA campaigns cost, how long they took, and what ran

**No TRQA content in this file, ever.** Arm names, counts, dollars, tokens and seconds
only. Regenerate with `python3 scripts/trqa/aggregate_campaigns.py`; the script refuses
to write if any field is query-id-shaped.

This file exists because `eval/runs/` is gitignored and **TRQA run directories can never
be committed** — their per-query subdirectory names are TRQA query ids. The PubMed and
SEC runs were force-added (484 tracked `summary.json`), so Lanes A and B are reproducible
from the repo. Lane C was not recorded anywhere in git at all. Everything below lived on
one laptop until this commit.

Data: `eval/latency/trqa_campaigns.csv`, one row per campaign, 44 rows.

---

## 1. The ledger

| | campaigns | query-runs | LLM calls | spend |
|---|---:|---:|---:|---:|
| evolutionary loop (`run_campaign.py`) | 35 | 550 | 2,311 | $25.84 |
| rewriter / IQ-Agent (`trqa_rewriter.py`) | 9 | 78 | 217 | $4.08 |
| **Lane C total** | **44** | **628** | **2,528** | **$29.92** |

13 of the 44 are stub or replay campaigns that cost nothing (147 query-runs). 5.1 hours
of campaign wall clock is logged across the 35 arms that record a total; the 9 rewriter
arms do not write one, so true Lane C compute is higher.

Biggest single arms: `main_campaign` ($4.92, 351 calls, 50 queries), `rewriter_n25`
($2.61, 151 calls), `abl_fitness_raw25` ($2.18, 150 calls), `n10_combo_BJH` ($2.02,
138 calls — the only budget-2,000 arm, which is why it is this expensive for 10 queries).

### Project spend, reconciled

Summing `breeding_cost` **and** `writer_cost` over every `summary.json` on disk:

| | runs | LLM calls | spend |
|---|---:|---:|---:|
| PubMed + SEC, committed | 484 | 13,825 | $29.31 |
| PubMed + SEC, local only | 61 | 109 | $0.86 |
| TRQA, local only (this file) | 44 | 2,528 | $29.92 |
| **total** | **589** | **16,462** | **$60.09** |

**This supersedes the $56.01 figure I quoted earlier in the latency work**, which read
only `breeding_cost` and so counted every rewriter campaign as free. The deck's
disclosed *"about $59 over three lanes, above the $50 we planned"* is **correct** — the
run ledger puts it at $60.09, within rounding of what was presented. Nothing needs
restating in the deck.

Treat $60.09 as a **lower bound on billing**: it covers only runs whose `summary.json`
survived on the three machines, and it excludes crashed runs and anything deleted.

## 2. The schema trap

Two cost fields exist and anyone re-deriving these numbers has to read both:

| writer | field | used by |
|---|---|---|
| `run_campaign.py:283`, `run_evolution.py:228`, `rewriter.py:431` | `breeding_cost` | evolution, SEC/PubMed rewriter |
| `scripts/trqa/trqa_rewriter.py:209` | `writer_cost` | TRQA rewriter / IQ-Agent arms |

Reading only `breeding_cost` makes `rewriter_n25` (151 real Sonnet calls, $2.61) look
like a stub run with zero calls. I made exactly that mistake during the latency work and
briefly withdrew a correct number because of it. The aggregation script now reads both.

## 3. Duration

Per-query seconds come from each campaign's `result.json`, so they exclude the ~45.5 s
one-time HNSW index load. Full quantiles are in the CSV.

| arm | n | budget | mean s/q | median s/q | p25–p75 |
|---|---:|---:|---:|---:|---|
| `main_campaign` (the adopted config) | 50 | 1,000 | 47.0 | 45.7 | 43.5–47.8 |
| `n20_ctrl` | 20 | 1,000 | 30.5 | 27.2 | 25.6–35.2 |
| `adaptive_n10` | 10 | 1,000 | 60.2 | 59.1 | 50.2–66.8 |
| `progressive_n10` (archive fusion) | 10 | 1,000 | 66.0 | 59.3 | 52.8–82.2 |
| `rewriter_arch_n10` | 10 | 1,000 | 50.0 | 45.0 | 42.7–54.1 |
| `n10_combo_BJH` | 10 | 2,000 | 101.8 | 100.2 | 88.8–107.2 |
| `n20_F_fuse_all` | 20 | 400 | 11.8 | 9.2 | 8.5–11.1 |

Two things fall straight out. **Budget dominates**: `n10_combo_BJH` at 2,000 judgments
takes 100 s/q against ~45 s/q at 1,000, the same roughly-linear scaling measured on
PubMed in `RESULTS_latency.md` §2. And **the 400-budget arms run in a fifth the time**,
which is why the fusion arms look so fast — they are cheap in budget, not just in search.

**The distribution is right-skewed**: `lat_evolution_stub_main50` has median 6.6 s/q but
mean 12.6 s/q. Quote means against means and medians against medians; see the correction
in `RESULTS_latency.md` §3.

## 4. Breeder model: 317× the price for ~5 recall points

| breeder | arms | calls | spend | $/call |
|---|---:|---:|---:|---:|
| Haiku 5.5 | 3 | 148 | $0.0814 | $0.00055 |
| Sonnet 5.5 | 26 | 2,163 | $25.75 | $0.0119 |

Haiku ran 6% of Lane C's calls for 0.3% of its spend. The paired bakeoffs
(`RESULTS_trqa_breeder_bakeoff.md`) put Sonnet ahead by 5.2 points
(`bakeoff_sonnet_n10` 0.886 vs `bakeoff_haiku_n10` 0.834) and 4.5 points
(`bakeoff2` 0.846 vs 0.801) on 10 campaigns each — real, but bought at 317× the
per-call price. **A Haiku replication of the whole of Lane C would have cost under
$0.10.** That is the lever to pull first if anyone re-runs this under a budget.

## 5. What is still not in git

The per-judgment logs. `judgments.jsonl` and `observations.jsonl` under each campaign
are what `eval/paired_ci.py` reads to recompute recall at any budget below the one that
ran — the budget-prefix property Lane C leans on throughout. For PubMed those logs are
committed (xz). **For TRQA they cannot be**, because the directory they live in is named
after a TRQA query. Any TRQA number recomputed at a new budget has to be recomputed on a
machine that holds the collection.
