# TRQA — Total Recall QA (ecommerce subset)

**No TRQA data lives in this repo, and none ever should.** The authors ask that no
examples appear online in plaintext, a canary string is embedded in the data, and
**this repository is public**. `.gitignore` here denies everything by default --
do not weaken it.

Get the data yourself and point `TRQA_DIR` at it:

- Corpus + BM25 Lucene index: Hugging Face (the HF question/qrels copies are
  **encrypted**; the plaintext copies are in the GitHub repo under `dataset/TRQA/`,
  and their IDs line up with the corpus).
- `export TRQA_DIR=/path/to/your/trqa_work`

Scripts: `scripts/trqa/`. Run order is `repro_bm25.py` (verifies your copy matches
the published numbers), then `build_dense.py`, `test5_hnsw.py`, `union_stage*.py`.

Facts worth knowing before you run anything:

- IDs are `category-product-chunk`; strip the last `-NNNN` to get the entity.
- **R@k means k retrieved passages, scored as entity recall.** Guessing the dedup
  variant gives a quietly wrong baseline.
- `efSearch` must be >= `k` or HNSW cannot honestly return k neighbours.
- Pyserini needs a **JDK**, not just a JRE. A portable Adoptium JDK in a scratch
  directory works; no sudo needed.
- RAM is the constraint, not disk. The 768-dim partial-wiki index is ~18 GB and out
  of reach on 11 GB; ecommerce at 384 dims in float16 is ~2.5 GB.
