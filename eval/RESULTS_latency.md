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

Logged real-LLM wall clock minus a no-LLM floor measured on **that arm's own query
subset**. Breeder is Sonnet; call counts are exact, from each run's `breeding_cost`.

| live arm | subset | total/q | floor/q | LLM/q | LLM share | calls/q | **s per call** |
|---|---|---:|---:|---:|---:|---:|---:|
| `main_campaign` | main50 | 45.7 s | 13.97 s | 31.73 s | 69.4% | 7.02 | **4.52** |
| `adaptive_n10` (IQ-Agent) | n10 | 59.1 s | 29.40 s | 29.70 s | 50.3% | 6.50 | **4.57** |
| `n20_ctrl` | n20 | 27.2 s | 19.28 s | 7.92 s | 29.1% | 7.45 | 1.06 |

Two independent pairs — a different arm, a different subset, a different architecture —
agree on **≈4.5 s per Sonnet breeder call**. `n20_ctrl` disagrees at 1.06 s/call and is
not explained; it is reported, not averaged in. See Caveats.

**So roughly half to two-thirds of TRQA wall clock is the LLM**, and the rest is the
structural cost of §1.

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
  sooner on PubMed; at ~1 s/judgment that dwarfs ~29 breeder calls at 4.5 s.
* **Parallel judge** — evolution loses. Judging is embarrassingly parallel and collapses
  to near-nothing; **breeding does not**, because generation *g*+1 needs *g*'s results.
  PubMed runs have a median of **29 generations and 27.5 breeder calls** — a serial chain
  no concurrency can shorten, ~2 min of pure round-trips at 4.5 s each.
* **Oracle judge (measured here)** — the worst case for us, since judging is free. Treat
  §1–§2 as an upper bound on overhead.

**The currency is serial rounds, not LLM calls.** This connects to the reach law: gen-0
reach is 97.8% on TRQA and 98% on SEC but 57–87% on PubMed, and it is PubMed that needs
29 generations. *Reach predicts the regime, and the regime sets the latency.*

## Caveats

1. **Oracle judge.** All measured wall clock is search + breeding. §5 covers the rest.
2. **`n20_ctrl` disagrees** on s/call (1.06 vs ≈4.5). Its floor was measured in a single
   rep right after a cache-evicting job, which would inflate the floor and compress the
   LLM estimate. Unresolved; not averaged in.
3. **SEC is cache-dominated.** Its index is ~970 MB on an 11 GB machine, and reps swung
   34–103 s depending on page-cache state — noise larger than the ~10 s between arms.
   SEC uses the warm-cache minimum over 9 reps. PubMed varied <6%; TRQA drifted ~15%.
4. **Subsets are not interchangeable.** The no-LLM floor is 13.97 s/q on main50 but
   23.84 s/q on prog10 — the same engine and config, different queries. Floors are only
   ever subtracted from a live arm on the *same* subset. An earlier cross-subset estimate
   was wrong and was discarded.
5. **Stub queries differ from bred queries.** The stub writes crude term pairs, so the
   floor measures loop structure, not the exact search cost of LLM-written queries.
   (The TRQA stub runs do read the cached real gen-0 queries: `load_or_make_gen0` returns
   the cache before the stub branch, so only breeding is faked.)
6. **One machine, one session.** Ryzen-class 16-thread laptop, 11 GB RAM, WSL2. The 502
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
rep), `logged_trqa_summary.csv` + `logged_pubmed_sec*.csv` (durations mined from existing
logs), `measured_contended.csv` (an earlier pass taken while an unrelated 4-process
training job held the machine — kept because the ratios survived it, which is evidence
the pairing works). TRQA rows are **arm-level aggregates only** — campaign directory names are TRQA
query ids and must never be committed.
