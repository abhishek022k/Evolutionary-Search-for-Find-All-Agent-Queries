# Endterm Stage 0 — results

Raw outputs behind the numbers in `endterm_plan.md`. Recorded so nobody re-runs
a 9-minute screen or a 67-minute index build to find out what it said.

Run 2026-11-26. Plan: `endterm_plan.md` sections 2 and 3.

---

## PubMed — corrected screen

72,297 MEDLINE abstracts (files `pubmed26n0899`-`0902`), budget 2,000, depth 2,000,
HNSW M=32 efC=200 **efSearch=2500** (efS must be >= depth; the earlier 512 was invalid).
Answer key = MeSH tree subtree **union** PharmacologicalAction (`scripts/pubmed/mesh_key.py`).

```
question                    label    rel   dens  exact   BM25   flat   HNSW   gap  HYBRID  headroom
water_pollutants             bare    597 0.83%    1%   53%   72%   72%  +0%    71%      28%
water_pollutants         exploded    597 0.83%    1%   53%   72%   72%  +0%    71%      28%
susceptibility_testing       bare    574 0.79%    8%   55%   60%   60%  +0%    65%      35%
susceptibility_testing   exploded    592 0.82%    9%   56%   61%   61%  +0%    65%      35%
antibacterials               bare  1,225 1.69%   18%   55%   35%   35%  +0%    51%      45%
antibacterials           exploded  1,841 2.55%   12%   40%   28%   28%  +0%    38%      60%
combination_chemo            bare    451 0.62%    2%   50%   70%   70%  +0%    70%      30%
combination_chemo        exploded    451 0.62%    2%   50%   70%   70%  +0%    70%      30%
```

**Two things to take from this.**

1. **The index gap is 0.00 at every question** once efSearch >= depth. The earlier
   +/-1% was an artefact of efSearch=512, not rounding.
2. **`antibacterials` is transformed by the correct key.** The MeSH tree alone adds 10
   descriptors; **PharmacologicalAction adds 238 more**, because antibiotics hang off
   D02 (chemical structure) and reach Anti-Bacterial Agents only through `PA`. Those
   616 extra papers are mostly about *specific* drugs and never say "antibacterial" --
   which is why the exact-phrase arm drops 18% -> 12%. Under the old key they sat in
   the collection labelled irrelevant, so a search that correctly found them was
   **scored as making an error**.

Reproduce: `scripts/pubmed/fetch_mesh.sh`, then `scripts/pubmed/screen.py`.

---

## TRQA — five feasibility tests, all passed

Corpus 3,282,927 passages, 900 test queries, ~22.3 relevant entities per query.

### Test 1 - reproduce their published BM25 (exact)

| cutoff | published | ours |
|---|---:|---:|
| R@3 | 2.33 | **2.33** |
| R@10 | 6.08 | **6.08** |
| R@100 | 27.31 | **27.31** |
| R@1000 | 72.05 | **72.05** |

Settles their protocol: **R@k = k retrieved passages, scored as entity recall.**
Also confirms doc-ID alignment and that our evaluation arithmetic matches theirs --
which is what licenses citing their other numbers instead of reproducing them.

### Test 2 - our own dense index at 3.28M

| cutoff | ours (bge-small, 384d) | E5 (768d) | BGE-base (768d) |
|---|---:|---:|---:|
| R@3 | 1.79 | 2.07 | 2.08 |
| R@10 | 4.52 | 5.23 | 5.23 |
| R@100 | 21.53 | 23.13 | 23.90 |
| R@1000 | **63.74** | 65.91 | 67.88 |

Deficit is **2.2-4.1 points, uniform at every cutoff** -- the signature of a weaker
encoder, not a bug. 384 dims is a deliberate trade: 2.5 GB of vectors instead of 5.0 GB,
which is what makes it fit beside the 2.7 GB BM25 index in 11 GB of RAM.

### Test 3 - the union measurement

| arm | passages | R@1000 | headroom |
|---|---:|---:|---:|
| BM25 alone | 1,000 | 72.05 | 27.95% |
| dense alone | 1,000 | 63.63 | 36.37% |
| **RRF fusion, same budget** | 1,000 | **73.04** | **26.96%** |
| union (oracle ceiling) | 2,000 | 81.99 | 18.01% |

Complementarity per query: BM25-only 4.34 entities (24.3% of the union), dense-only 2.30
(12.9%), both 11.20 (62.8%), **never found by either 4.43**. So **37.2% of everything the
union finds comes from exactly one arm.**

RRF matches published SPLADE++ (72.75), which is why **we cite SPLADE rather than
reproduce it**, and why **73.04 is the baseline to beat, not 72.05**.

### Test 4 - timing

BM25 18 q/s at k=1000. A 10-generation run is ~60 searches, about 3 seconds of retrieval.
Judging on TRQA is a qrels lookup, so $0.

### Test 5 - the index gap at 3.28M

HNSW M=32, efC=200, built in 10.8 min.

| arm | q/s | R@1000 | gap |
|---|---:|---:|---:|
| flat (exact) | 0.22 | 63.74 | - |
| HNSW efSearch=1000 | 36.6 | 63.45 | **-0.29** |
| HNSW efSearch=2000 | 111.6 | 63.63 | **-0.11** |
| HNSW efSearch=4000 | 182.1 | 63.67 | **-0.07** |

**Approximate search loses 0.1-0.5% of its recall, relative.** With PubMed's corrected
0.00, that is three independent measurements at two scales 45x apart. The ~27-36% that
retrieval misses is **not** the index failing -- those documents are not near the query
vector at all. Only different queries reach them.

*Two caveats, so nobody misreads the table.* efSearch=1000 clocking slower than 2000/4000
is a cold-cache artefact (first pass faults the 5.6 GB index in); warm throughput is
110-180 q/s. And flat's 0.22 q/s is a float16 NumPy bug -- `V @ qv` on an fp16 array falls
off the BLAS path to an unvectorised single-threaded loop. **Neither column is a latency
measurement.** Fix the dtype before quoting speed from `scripts/trqa/build_dense.py`.

---

## Ablation switches (`evolve.py`, `run_evolution.py`)

Two ablations had no switch and were hardcoded. Added and verified:

| flag | default | effect |
|---|---|---|
| `--fitness-mode {novelty,raw}` | novelty | `raw` = precision over the query's own top-`judge_depth`, counting already-confirmed finds |
| `--elite-mode {per_branch,global}` | per_branch | `global` pools all branches into one bucket |
| `--elites-per-branch N` | 1 | - |

Verified on the pilot: `--elite-mode global` shifts slots to the strongest arm (bm25 14 vs
12) and starves the embedding arm (8 vs 11). `--fitness-mode raw` diverges on 14 of 32
queries and reproduces the intended pathology -- a query finding **nothing new** scores
0.600 by re-surfacing already-confirmed documents, so it holds its elite slot forever.

> The pilot index has 9 relevant documents and every mode reaches recall 1.000, so these
> smoke tests show only that fitness values and elite picks diverge, **not** that outcomes
> differ. Validate on the full index before reporting any ablation.

Also verified: **budget is a bit-exact prefix.** `budget` is only a stop condition and
`.remaining` is never read, so a 4,000-run's first 2,000 judgments are identical to a
2,000-run's with the same seed. Every smaller budget comes free on the recall curve.

---

## Corrections — 2026-11-28

Found when Sid reproduced the PubMed screen independently. Both corrections are
recorded here rather than quietly overwritten, because the rule is that a number
we cannot reproduce from this repo does not go in the report.

**1. Collection size was 72,279; it is 72,297.** A digit transposition, copied
into four places. Recounted with the exact parse loop: 14,399 + 19,788 + 18,405
+ 19,705 = 72,297, zero duplicate PMIDs. The screen table is unaffected -- at
either denominator the density column rounds to the same figures.

**2. The journal-partition table was withdrawn.** It claimed **2,979** journals.
The frozen collection has **4,262**, and that holds under every journal field:

| field | distinct values |
|---|---:|
| `Journal/Title` | 4,261 |
| `Journal/ISOAbbreviation` | 4,262 |
| `MedlineJournalInfo/MedlineTA` | 4,262 |
| `MedlineJournalInfo/NlmUniqueID` | 4,262 |
| `Journal/ISSN` | 4,260 |

No frequency threshold reproduces 2,979 either (>=2 papers: 4,075; >=5: 3,393;
>=10: 2,287), nor does the per-question subset of journals holding at least one
relevant document (103 / 242 / 806 / 211). No script producing it exists in the
repo or in any branch of git history. The number came from some other
collection; it is not citable and has been removed from `endterm_plan.md`.
Sid's measured concentration numbers replace it.

**Why both slipped through.** `screen.py` put `$PUBMED_DIR/mesh` -- a *data*
directory -- on `sys.path`, and that directory held older copies of
`mesh_key.py`, `explode.py` and `final_counts.py`. The repo copies were shadowed
and had never executed; two of them were missing `import os` and would have
crashed on first run. `sys.path` now points at the script's own directory, so
shadowing is structurally impossible, and `scripts/test_module_names.py` fails
the build on a module-level name that was never imported. That check also found
a third instance, `scripts/trqa/union_stage1_bm25.py`.

---

## Key audit: MeSH 2025 vs 2026 (2026-11-29, free)

**The key was built from the wrong MeSH year, and it made no difference.** The
`pubmed26` baseline is indexed with MeSH 2026, but `mesh_key.py` read the 2025
files: 1,135 abstracts (1.6%) carried 103 descriptors absent from `d2025.bin`
("Postoperative Pain" 184, "Major Depressive Disorder" 161, "Gulf of America" 12,
"Bacillota" 22, ...). Any 2026 rename or new PharmacologicalAction link under a key
would have been labelled *not relevant*, the same failure as the PA bug above.

Rebuilt under `desc2026.gz` (NLM publishes 2026 as XML only, so `mesh_key.py` now
reads the XML): every descriptor in the collection is in the 2026 vocabulary, the
four keys are the same descriptor sets (1 / 3 / 248 / 1), and `labels_mesh.jsonl`,
`mesh.jsonl` and `mesh_hidden.json` are **byte-identical** to the 2025 build. No
earlier number moves. Reproduce: `PUBMED_DIR=<scratch>` with the four XML files in
`<scratch>/data`, run `fetch_mesh.sh` and `build_collection.py`, then `cmp` the
label files.

**A small hole the key keeps, by MeSH's own definition.** Some descriptors sit under
a PA substance in the tree without their own PA link, so the key leaves them out.
In `antibacterials`, 13 abstracts labelled *not relevant* carry one: Carbapenems 11,
Silver Sulfadiazine 2 (0.7% of the 1,841). Carbapenems are antibiotics, and 76% of
the 45 abstracts tagged Carbapenems are relevant through other tags. We do not widen
the key: descending from PA substances would also pull in Everolimus (30 abstracts,
not an antibacterial), and the key should match PubMed's own `[pa]` search. Report
it as a known false-negative rate of under 1%.
