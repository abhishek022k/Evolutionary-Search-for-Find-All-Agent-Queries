"""Correct exploded MeSH sets from the NLM flat tree file.

Replaces the hand-typed `children` lists in screen.py, which were wrong twice
over: some entries were *entry terms* rather than descriptors (so they never
matched the XML at all), and they only went one level deep.

Exploded set = the descriptor plus every descriptor whose tree number has one of
the target's tree numbers as a prefix. A descriptor can sit at several places in
the hierarchy, so we union over all of its tree numbers.
"""
import os, sys, collections

TREES = os.environ.get("PUBMED_DIR", "collections/pubmed") + "/mesh/mtrees2025.bin"

def load():
    by_name, by_tree = collections.defaultdict(set), {}
    for line in open(TREES, encoding="utf-8"):
        line = line.rstrip("\n")
        if ";" not in line:
            continue
        name, tree = line.rsplit(";", 1)
        name, tree = name.strip(), tree.strip()
        by_name[name].add(tree); by_tree[tree] = name
    return by_name, by_tree

def explode(desc, by_name, by_tree):
    roots = by_name.get(desc)
    if not roots:
        raise KeyError(f"{desc!r} is not a MeSH descriptor in the tree file")
    out = {desc}
    for t in sorted(by_tree):
        if any(t == r or t.startswith(r + ".") for r in roots):
            out.add(by_tree[t])
    return out

if __name__ == "__main__":
    by_name, by_tree = load()
    print(f"tree file: {len(by_name):,} descriptors, {len(by_tree):,} tree numbers\n")
    for desc in ["Water Pollutants, Chemical", "Microbial Sensitivity Tests",
                 "Anti-Bacterial Agents", "Antineoplastic Combined Chemotherapy Protocols"]:
        s = explode(desc, by_name, by_tree)
        depth = max(len(t.split(".")) for r in by_name[desc] for t in by_tree
                    if t == r or t.startswith(r + ".")) - min(len(r.split(".")) for r in by_name[desc])
        print(f"{desc}")
        print(f"   roots {sorted(by_name[desc])}")
        print(f"   exploded to {len(s):,} descriptors, subtree depth {depth}")
        extra = sorted(s - {desc})
        print(f"   e.g. {', '.join(extra[:8])}{' ...' if len(extra) > 8 else ''}\n")
