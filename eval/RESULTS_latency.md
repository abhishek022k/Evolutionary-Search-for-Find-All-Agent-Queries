# Latency — what the loop costs in wall clock, and where the time goes

The endterm feedback was that we reported recall and cost but not **duration**:
using an LLM to breed or rewrite is slow next to a BM25/RRF baseline. This measures
that, decomposes it, and says which part is the LLM and which part is not.

**Everything here cost $0.** `baseline.py` makes no LLM calls at all, and both loops
have a `--stub` mode ("deterministic breeder, no API calls") that exercises the full
search/judge/bookkeeping path with the breeder replaced. Subtracting the stub from a
logged real-LLM run of the same arm on the same queries isolates the LLM time.

**Read the ratios, not the seconds.** Absolute seconds are laptop- and cache-dependent
(see Caveats). Every ratio below pairs arms measured back to back on one machine.

---

## 1. The structural overhead is real, and it is not the LLM

Evolution with the breeder **entirely removed**, against the RRF baseline at the same
budget and the same answer key:

| collection | corpus | budget | RRF | evolution (no LLM) | **ratio** |
|---|---|---:|---:|---:|---:|
| SEC | 3,000 filings | 1,000 | 39.30 s | 47.19 s | **1.25×** |
| PubMed | 72,297 abstracts | 4,000 | 14.19 s | 29.05 s | **2.05×** |
| TRQA | 3.28 M passages | 1,000 | 8.16 s/q | 23.84 s/q | **3.17×** |

**The penalty scales with corpus size.** The mechanism is plain: RRF searches once and
walks down a single fused list, while evolution re-searches every generation — 8 on SEC,
29 on PubMed. The larger the index, the more each repeat search costs. LLM time stacks
on top of this.

This is the strong form of the critique: even at zero LLM latency, the loop is 1.25–3.2×
the baseline.

## 2. The overhead grows with the budget

PubMed, `antibacterials`, warm-cache minimum of 2 reps:

| budget | RRF | evolution (no LLM) | ratio |
|---:|---:|---:|---:|
| 1,000 | 14.40 s | 19.19 s | 1.33× |
| 2,000 | 14.29 s | 23.64 s | 1.65× |
| 4,000 | 14.19 s | 29.05 s | **2.05×** |

**RRF is nearly flat in the budget** (14.4 → 14.2 s: one search, then a longer walk down
the fused list). **Evolution is linear in it** (19.2 → 29.1 s: every extra generation is
another full search round over the whole population).

So the latency penalty is worst exactly where we recommend the method — at large budgets.
Any deployment argument has to carry this.

## 3. How much of the remaining time is the LLM

> **Corrected 2026-12-09.** The first version of this section mixed two bases: it took
> per-query **medians** for the live arms and campaign-total ÷ n (a **mean**, including
> inter-query overhead) for the floors. TRQA per-query time is strongly right-skewed —
> the main50 stub has median 6.6 s/q against mean 12.6 s/q — so the mix was not a
> rounding issue. Everything below is recomputed mean-against-mean from
> `eval/latency/trqa_campaigns.csv`. The old table's "two pairs agree on ≈4.5 s/call to
> within 0.05" was an artefact of that mix and **should not be quoted**; the agreement
> is real but looser, and the right unit turns out not to be the call.

Logged real-LLM wall clock minus a no-LLM floor measured on **that arm's own query
subset**, per-query means throughout. Breeder is Sonnet; call counts are exact, read
from `breeding_cost` **or** `writer_cost` (see `RESULTS_trqa_ledger.md` §2).

| live arm | subset | mean/q | floor/q | LLM/q | LLM share | calls/q | s per call | out tok/q | **s per 1k out** |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `main_campaign` | main50 | 47.0 s | 12.6 s | 34.4 s | 73% | 7.02 | 4.90 | 5,238 | **6.57** |
| `n20_ctrl` | n20 | 30.5 s | 19.0 s | 11.5 s | 38% | 7.45 | 1.54 | 2,591 | **4.44** |

**So roughly 40–70% of TRQA wall clock is the LLM**, and the rest is the structural cost
of §1.

**The latency currency is output tokens, not calls.** On a per-call basis these two arms
disagree 3.2× (4.90 vs 1.54 s) and the gap looks unexplained. It isn't: `n20_ctrl`'s
breeder writes **348 output tokens per call against main50's 746**, because its
generations are smaller. Normalised, the two agree to 1.5× (6.6 vs 4.4 s per 1,000
output tokens) — still not tight, but an ordinary spread rather than a contradiction.
This is the actionable form: **you cut breeder latency by making it write less, not by
calling it less often.**

Three further pairs exist but each has a confound in the floor, so they bound rather
than measure. All three land above the clean pairs, as a too-cheap floor must:

| live arm | subset | s per call | s per 1k out | why it is an upper bound |
|---|---|---:|---:|---|
| `adaptive_n10` | n10 | 5.40 | 7.40 | floor is the rewriter stub, not the evolution stub |
| `rewriter_arch_n10` | prog10 | 5.75 | 7.73 | floor does not run archive fusion, so it searches less |
| `progressive_n10` | prog10 | 7.82 | 10.59 | same |

(The earlier table labelled `adaptive_n10` "IQ-Agent". That is wrong — it is an
evolution arm. The IQ-Agent / rewriter arms are `rewriter_n25` and `rewriter_arch_n10`.)

## 4. The allocation that won on recall also wins on latency

Fused allocation judges one shared RRF list instead of each query judging its own depth,
so it performs far fewer searches.

| | round-robin | fused | speedup |
|---|---:|---:|---:|
| TRQA, logged (`n20_ctrl` vs `n20_F_fuse_all`) | 27.2 s/q | 9.2 s/q | **2.96×** |
| PubMed, measured (budget 4,000) | 30.95 s | 26.46 s | 1.17× |

The direction generalises; the magnitude does not. Fusion saves *searches*, so it pays in
proportion to what a search costs — large on TRQA's 3.28 M passages under HNSW at
`ef_search` 2500, small on PubMed's 72 K abstracts. Useful either way: our best-recall
configuration is not a latency sacrifice.

## 5. The asymmetry that matters for deployment

Our judge is an **oracle dict lookup (~0 ms)**, so every number above is search + breeding
only. With a real LLM judge the picture depends entirely on whether judging is parallel:

* **Serial judge** — evolution wins end to end. It reaches a given recall ~300 judgments
  sooner on PubMed; at ~1 s/judgment that dwarfs ~29 breeder calls at ~5 s (§3).
* **Parallel judge** — evolution loses. Judging is embarrassingly parallel and collapses
  to near-nothing; **breeding does not**, because generation *g*+1 needs *g*'s results.
  PubMed runs have a median of **29 generations and 27.5 breeder calls** — a serial chain
  no concurrency can shorten, ~2.5 min of pure round-trips at ~5 s each. That figure
  scales with how much the breeder writes, not with the number of calls (§3), so a
  terser breeder prompt shortens the chain directly.
* **Oracle judge (measured here)** — the worst case for us, since judging is free. Treat
  §1–§2 as an upper bound on overhead.

**The currency is serial rounds, not LLM calls.** This connects to the reach law: gen-0
reach is 97.8% on TRQA and 98% on SEC but 57–87% on PubMed, and it is PubMed that needs
29 generations. *Reach predicts the regime, and the regime sets the latency.*

## Caveats

1. **Oracle judge.** All measured wall clock is search + breeding. §5 covers the rest.
2. **`n20_ctrl`'s per-call figure is low and now mostly explained.** At 1.54 s/call
   against main50's 4.90 it looked like a contradiction; its breeder writes 348 output
   tokens per call against main50's 746, and normalising by output tokens closes the gap
   to 1.5× (§3). The residual 1.5× is not explained — part of it is probably that its
   floor was measured in a single rep right after a cache-evicting job, which inflates
   the floor and compresses the LLM estimate. Two clean pairs is a thin basis for a rate;
   treat 4–7 s per 1,000 output tokens as the supported range, not a constant.
3. **SEC is cache-dominated.** Its index is ~970 MB on an 11 GB machine, and reps swung
   34–103 s depending on page-cache state — noise larger than the ~10 s between arms.
   SEC uses the warm-cache minimum over 9 reps. PubMed varied <6%; TRQA drifted ~15%.
4. **Subsets are not interchangeable.** On per-query means the no-LLM floor is
   12.6 s/q on main50 but 19.1 s/q on prog10 — the same engine and config, different
   queries. (§1's 23.84 s/q is the same prog10 floor on the harness's campaign-wall-clock
   basis, which includes inter-query overhead; §1 compares like with like throughout.) Floors are only
   ever subtracted from a live arm on the *same* subset. An earlier cross-subset estimate
   was wrong and was discarded.
5. **Stub queries differ from bred queries.** The stub writes crude term pairs, so the
   floor measures loop structure, not the exact search cost of LLM-written queries.
   (The TRQA stub runs do read the cached real gen-0 queries: `load_or_make_gen0` returns
   the cache before the stub branch, so only breeding is faked.)
6. **Two clean pairs, not many.** §3's rate rests on `main_campaign` and `n20_ctrl`.
   The other three TRQA pairs on disk all have a floor that under-measures the live arm's
   search, so they bound the rate from above and are listed as such.
7. **One machine, one session.** Ryzen-class 16-thread laptop, 11 GB RAM, WSL2. The 502
   logged PubMed/SEC start-deltas come from Arnav's and Sid's machines and are **not**
   mixed into any table here — they were checked only for sanity and found too noisy to
   use (`pubmed|evolution` median 54 s, IQR 13–118 s).

## Reproduce

```
# the no-LLM floor and the baseline, all free
.venv/bin/python baseline.py --config collections/pubmed/config.json \
    --question antibacterials --gen0 collections/pubmed/gen0_antibacterials.json
.venv/bin/python run_evolution.py --stub --config collections/pubmed/config.json \
    --question antibacterials --gen0 collections/pubmed/gen0_antibacterials.json \
    --fuse-population all --fuse-until 500
# TRQA (needs TRQA_DIR + JAVA_HOME; one process at a time, ~7.8 GB resident)
.venv/bin/python scripts/trqa/run_campaign.py --stub \
    --subset collections/trqa/main50_ids.txt --gen0-dir collections/trqa/gen0_main50
```

Data: `eval/latency/measured.csv` (every timed run), `summary.csv` (ratios, paired within
rep), **`trqa_campaigns.csv`** (every TRQA campaign's cost, tokens and timing quantiles —
regenerate with `python3 scripts/trqa/aggregate_campaigns.py`; §3 is computed from it),
`logged_trqa_summary.csv` + `logged_pubmed_sec*.csv` (durations mined from existing
logs), `measured_contended.csv` (an earlier pass taken while an unrelated 4-process
training job held the machine — kept because the ratios survived it, which is evidence
the pairing works). TRQA rows are **arm-level aggregates only** — campaign directory names are TRQA
query ids and must never be committed.
