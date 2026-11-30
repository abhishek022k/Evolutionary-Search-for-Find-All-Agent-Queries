# PubMed + MeSH

72,297 MEDLINE abstracts with text, from baseline files `pubmed26n0899`-`0902`
(~2016-2018). The MeSH descriptor is the ground truth: **gold labels, complete over
indexed records, and free.**

    scripts/pubmed/fetch_mesh.sh          # NLM MeSH 2026 descriptors (XML)
    export PUBMED_DIR=/path/to/pubmed_work
    .venv/bin/python scripts/pubmed/screen.py

**The answer key is two mechanisms, not one.** `scripts/pubmed/mesh_key.py` returns
`(tree_set, pa_set)` -- union them:

1. **tree** -- every descriptor under the target's tree number
2. **PharmacologicalAction** -- every substance whose `PA` is the target

Skipping (2) cost us 238 descriptors and 616 records on `antibacterials`, and those
papers sat labelled *irrelevant*, so finding them scored as an error. See
`eval/RESULTS_endterm_stage0.md`.

**Filter to `Status="MEDLINE"`.** `In-Process` and `Publisher` records will be indexed
later, so today's negative becomes tomorrow's positive and the key rots. That is why
the 2016-2018 band was chosen over more recent files.

**The abstract is the document** (192 words mean) -- no chunking, so no chunk-selection
confound.

Questions are reverse-engineered from the key, so we can only ask what MeSH encodes.
Write generation-0 queries from the descriptor's published **scope note** alone, before
looking at any label.

## Running evolution and baselines on PubMed

Each abstract is one "filing" with one section (`abstract`), so the SEC pipeline runs
unchanged with `--config collections/pubmed/config.json`:

    PUBMED_DIR=collections/pubmed python scripts/pubmed/build_collection.py   # filings + MeSH labels, ~1 min
    python scripts/build_index.py --config collections/pubmed/config.json     # ~15-25 min, once
    python run_evolution.py --config collections/pubmed/config.json \
        --question antibacterials --gen0 collections/pubmed/gen0_antibacterials.json
    python baseline.py --config collections/pubmed/config.json \
        --question antibacterials --gen0 collections/pubmed/gen0_antibacterials.json

`gen0_<question>.json` is 2 bm25 / 2 embedding / 2 exact, per the plan: the screen's two
bm25 queries, its first two embedding queries (the third dropped by rule, not by result),
its exact phrase, and a second exact phrase written from the scope note alone. The
breeder's question definitions and corpus wording live in `config.json`.

**Metadata amplify** (`--metadata-amplify`, off by default): amplify also reads the MeSH
descriptors of confirmed finds, picks the five with the highest lift, and ranks
abstracts carrying them. The question's own key descriptors (`mesh_hidden.json`) are
removed first, so it cannot find the answer by copying the key. It shares amplify's
25-judgment cap, so on/off compare at equal budget. Caveat for the report: hiding the
key does not hide the answer. Visible tags such as "Drug Resistance, Bacterial" (77%
relevant to `antibacterials`) are 50-100x the base rate, and one question's key is
another's co-descriptor. Measured worth: +1.7 points at 4,000, +1.2 with all four keys
hidden (`eval/RESULTS_endterm_stage1.md`).
