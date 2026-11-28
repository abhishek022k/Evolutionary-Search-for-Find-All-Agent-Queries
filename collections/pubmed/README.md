# PubMed + MeSH

72,297 MEDLINE abstracts with text, from baseline files `pubmed26n0899`-`0902`
(~2016-2018). The MeSH descriptor is the ground truth: **gold labels, complete over
indexed records, and free.**

    scripts/pubmed/fetch_mesh.sh          # NLM tree + descriptor files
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
