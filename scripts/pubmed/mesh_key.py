"""The complete MeSH answer key for a descriptor.

PubMed's "explode" is TWO mechanisms, and using only the first silently
under-counts a pharmacologic-action descriptor:

  1. TREE       every descriptor whose tree number sits under the target's
  2. PA         every substance whose PharmacologicalAction is the target
                (or one of its tree descendants)

Antibiotics hang off D02 (chemical structure), so vancomycin, ciprofloxacin and
amoxicillin are NOT under Anti-Bacterial Agents in the tree -- they reach it only
through PA. Without mechanism 2 those papers sit in the collection labelled
irrelevant, and a search that correctly finds them is scored as making an error.
That is the pooled-qrels failure we rejected TREC-COVID for, reproduced inside
our own key.
"""
import collections, os

M = os.environ.get("PUBMED_DIR", "collections/pubmed") + "/mesh"
TREES, DESC = f"{M}/mtrees2025.bin", f"{M}/d2025.bin"

def load_trees():
    by_name, by_tree = collections.defaultdict(set), {}
    for line in open(TREES, encoding="utf-8"):
        if ";" not in line: continue
        name, tree = line.rstrip("\n").rsplit(";", 1)
        name, tree = name.strip(), tree.strip()
        by_name[name].add(tree); by_tree[tree] = name
    return by_name, by_tree

def load_pa():
    """{pharmacologic action descriptor -> set of substance descriptors}"""
    pa = collections.defaultdict(set); mh = None
    for line in open(DESC, encoding="utf-8", errors="replace"):
        if line.startswith("*NEWRECORD"): mh = None
        elif line.startswith("MH = "):    mh = line[5:].strip()
        elif line.startswith("PA = ") and mh:
            pa[line[5:].strip()].add(mh)
    return pa

def mesh_key(desc, by_name, by_tree, pa):
    roots = by_name.get(desc)
    if not roots:
        raise KeyError(f"{desc!r} is not a MeSH descriptor")
    tree = {desc}
    for t, name in by_tree.items():
        if any(t == r or t.startswith(r + ".") for r in roots):
            tree.add(name)
    pa_set = set()
    for d in tree:
        pa_set |= pa.get(d, set())
    return tree, pa_set

if __name__ == "__main__":
    by_name, by_tree = load_trees(); pa = load_pa()
    print(f"{len(by_name):,} descriptors; {len(pa):,} descriptors used as pharmacologic actions\n")
    for d in ["Water Pollutants, Chemical", "Microbial Sensitivity Tests",
              "Anti-Bacterial Agents", "Antineoplastic Combined Chemotherapy Protocols"]:
        tree, pa_set = mesh_key(d, by_name, by_tree, pa)
        print(f"{d}\n   tree subtree {len(tree):>5,}   + PA substances {len(pa_set - tree):>5,}"
              f"   = key of {len(tree | pa_set):,}")
        ex = sorted(pa_set - tree)
        if ex: print(f"   PA adds e.g. {', '.join(ex[:6])}")
        print()
