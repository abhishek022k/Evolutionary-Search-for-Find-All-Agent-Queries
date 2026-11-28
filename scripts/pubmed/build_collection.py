"""Write the PubMed collection in the layout the SEC pipeline reads.

    collections/pubmed/data/filings.jsonl     {"filing_id": PMID, "abstract", "journal"}
    collections/pubmed/data/labels_mesh.jsonl {"filing_id", "labels": {question: {"answer"}}}
    collections/pubmed/data/mesh.jsonl        {"filing_id", "terms"}  (metadata amplify)
    collections/pubmed/data/mesh_hidden.json  {question: key descriptors to hide}

Each abstract is one "filing" with one section, so build_index.py, search.py,
run_evolution.py and baseline.py run on PubMed unchanged. The labels are the exploded
MeSH key (tree + PharmacologicalAction), gold and free. Then:

    python scripts/build_index.py --config collections/pubmed/config.json
"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from corpus import DATA, QUESTIONS, load  # noqa: E402
from mesh_key import load_trees, load_pa, mesh_key  # noqa: E402

pmids, texts, descs, journals = load()
assert len(set(pmids)) == len(pmids), "duplicate PMIDs would merge two documents"

by_name, by_tree = load_trees()
pa = load_pa()
keys = {}
for q, cfg in QUESTIONS.items():
    tree, pa_set = mesh_key(cfg["desc"], by_name, by_tree, pa)
    keys[q] = tree | pa_set

with open(f"{DATA}/filings.jsonl", "w") as f:
    for pmid, text, journal in zip(pmids, texts, journals):
        f.write(json.dumps({"filing_id": pmid, "abstract": text, "journal": journal}) + "\n")

with open(f"{DATA}/labels_mesh.jsonl", "w") as f:
    for pmid, ds in zip(pmids, descs):
        f.write(json.dumps({"filing_id": pmid, "labels": {
            q: {"answer": bool(ds & k)} for q, k in keys.items()}}) + "\n")

# Metadata amplify reads descriptors, so each question's own key descriptors must be
# hidden from it: otherwise it finds the answer by copying the key. Kept out of
# filings.jsonl, whose hash the index manifest checks.
with open(f"{DATA}/mesh.jsonl", "w") as f:
    for pmid, ds in zip(pmids, descs):
        f.write(json.dumps({"filing_id": pmid, "terms": sorted(ds)}) + "\n")
with open(f"{DATA}/mesh_hidden.json", "w") as f:
    json.dump({q: sorted(k) for q, k in keys.items()}, f, indent=1)

print(f"{len(pmids):,} abstracts -> {DATA}/filings.jsonl, mesh.jsonl")
for q, k in keys.items():
    print(f"  {q:<24} {sum(bool(ds & k) for ds in descs):>6,} relevant")
