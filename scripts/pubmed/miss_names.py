"""Do the abstracts every run misses name a specific member of the class? Free.

For one question, takes the relevant abstracts that no listed run found, and checks
each against the question's own key descriptors by MeSH name and entry terms. If the
misses mostly name a specific drug (say), exact queries for instances of the concept
could reach them, and this measures how much they could reach and how cleanly.

The key is used only to score, which is what a ceiling check is for.

Run from the project root:
  .venv/bin/python scripts/pubmed/miss_names.py antibacterials
"""
import collections
import glob
import json
import re
import sys

ROOT = "collections/pubmed"
# Class-level words: a search for the general concept already uses these.
GENERAL = re.compile(r"\b(antibiotics?|antibacterials?|anti-bacterials?|antimicrobials?|"
                     r"bactericidal|bacteriostatic)\b")


def mesh_terms(path=f"{ROOT}/mesh/d2025.bin"):
    """{descriptor name: [name and entry terms]} from the MeSH ASCII descriptor file."""
    terms, name = {}, None
    for line in open(path, encoding="utf-8", errors="replace"):
        line = line.rstrip("\n")
        if line == "*NEWRECORD":
            name = None
        elif line.startswith("MH = "):
            name = line[5:]
            terms[name] = [name]
        elif name and (line.startswith("ENTRY = ") or line.startswith("PRINT ENTRY = ")):
            terms[name].append(line.split(" = ", 1)[1].split("|")[0])
    return terms


def names_in(text, patterns):
    """Descriptors whose name or an entry term occurs in text as whole words."""
    low = text.lower()
    return {d for d, rx in patterns.items() if rx.search(low)}


def main(question):
    runs = sorted(d for d in glob.glob(f"eval/runs/*{question}*")
                  if "/stub" not in d and "/seed" not in d and "/cmp_" not in d)
    ids, text = [], {}
    for line in open(f"{ROOT}/data/filings.jsonl"):
        row = json.loads(line)
        ids.append(row["filing_id"])
        text[row["filing_id"]] = row["abstract"]
    relevant = set()
    for line in open(f"{ROOT}/data/labels_mesh.jsonl"):
        row = json.loads(line)
        if row["labels"][question]["answer"]:
            relevant.add(row["filing_id"])
    tags = {}
    for line in open(f"{ROOT}/data/mesh.jsonl"):
        row = json.loads(line)
        tags[row["filing_id"]] = set(row["terms"])
    key = set(json.load(open(f"{ROOT}/data/mesh_hidden.json"))[question])

    found_any = set()
    exact_queries = collections.Counter()
    for run in runs:
        for line in open(f"{run}/judgments.jsonl"):
            row = json.loads(line)
            if row["relevant"]:
                found_any.add(row["filing_id"])
        for line in open(f"{run}/queries.jsonl"):
            row = json.loads(line)
            if row["branch"] == "exact":
                exact_queries[row["query"].lower().strip()] += 1
    misses = relevant - found_any
    print(f"{question}: {len(relevant)} relevant, {len(found_any & relevant)} found by at "
          f"least one of {len(runs)} runs, {len(misses)} missed by all")

    terms = mesh_terms()
    patterns = {}
    for d in key:
        alts = sorted({t.lower() for t in terms.get(d, [d]) if len(t) >= 4}, key=len, reverse=True)
        if alts:
            patterns[d] = re.compile(r"\b(" + "|".join(map(re.escape, alts)) + r")\b")

    named = {f: names_in(text[f], {d: patterns[d] for d in tags[f] & key if d in patterns})
             for f in misses}
    specific = {f for f in misses if named[f]}
    general = {f for f in misses - specific if GENERAL.search(text[f].lower())}
    print(f"  names one of its own key descriptors in the text: {len(specific)} "
          f"({100 * len(specific) / len(misses):.0f}%)")
    print(f"  only class-level words (antibiotic, antimicrobial...): {len(general)} "
          f"({100 * len(general) / len(misses):.0f}%)")
    rest = len(misses) - len(specific) - len(general)
    print(f"  neither: {rest} ({100 * rest / len(misses):.0f}%)")

    # Which descriptors, and how cleanly an exact query on each would reach them.
    cover = collections.Counter(d for f in specific for d in named[f])
    print(f"\n  {len(cover)} descriptors named among the misses; greedy cover:")
    left, picked = set(specific), []
    while left:
        best = max(cover, key=lambda d: (sum(1 for f in left if d in named[f]), d))
        gain = {f for f in left if best in named[f]}
        if not gain:
            break
        picked.append((best, len(gain)))
        left -= gain
    total, steps = len(specific), {}
    running = 0
    for i, (d, n) in enumerate(picked, 1):
        running += n
        for share in (50, 80, 95):
            if share not in steps and running >= share * total / 100:
                steps[share] = i
    print("   " + ", ".join(f"{s}% of named misses with {n} descriptors"
                            for s, n in sorted(steps.items())))

    print(f"\n  top descriptors: misses named / abstracts matching (relevant there) / "
          f"exact queries the runs already wrote on its name")
    whole = {d: [f for f in ids if patterns[d].search(text[f].lower())]
             for d, _n in picked[:20]}
    for d, n in picked[:20]:
        pool = whole[d]
        rel = sum(f in relevant for f in pool)
        tried = sum(c for q, c in exact_queries.items()
                    if any(q == t.lower() for t in terms.get(d, [d])))
        print(f"   {d[:38]:38s} {n:4d} / {len(pool):5d} ({100 * rel / max(len(pool), 1):3.0f}% relevant)"
              f"  tried {tried}")
    pooled = set().union(*(whole[d] for d, _n in picked[:20]))
    unjudged_rel = sum(f in misses for f in pooled)
    print(f"\n  exact queries on the top 20 names: {len(pooled):,} abstracts, "
          f"{sum(f in relevant for f in pooled)} relevant, {unjudged_rel} of them missed by all runs")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "antibacterials"))
