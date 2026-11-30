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
import collections, functools, gzip, os
import xml.etree.ElementTree as ET

M = os.environ.get("PUBMED_DIR", "collections/pubmed") + "/mesh"
# The pubmed26 baseline is indexed with MeSH 2026, so the key must use the 2026
# vocabulary: with 2025, 1,135 abstracts carried 103 descriptors the key could not
# see. NLM publishes 2026 as XML only (scripts/pubmed/fetch_mesh.sh).
DESC = f"{M}/desc2026.gz"

@functools.lru_cache(maxsize=1)
def records():
    """[(name, tree numbers, pharmacologic actions, entry terms)] for every descriptor."""
    out = []
    with gzip.open(DESC) as fh:
        for _, el in ET.iterparse(fh):
            if el.tag != "DescriptorRecord": continue
            out.append((el.findtext("DescriptorName/String"),
                        [t.text for t in el.iterfind("TreeNumberList/TreeNumber")],
                        [p.text for p in el.iterfind("PharmacologicalActionList/PharmacologicalAction/"
                                                     "DescriptorReferredTo/DescriptorName/String")],
                        [t.text for t in el.iterfind("ConceptList/Concept/TermList/Term/String")]))
            el.clear()
    return out

def load_trees():
    by_name, by_tree = collections.defaultdict(set), {}
    for name, trees, _pa, _terms in records():
        for tree in trees:
            by_name[name].add(tree); by_tree[tree] = name
    return by_name, by_tree

def load_pa():
    """{pharmacologic action descriptor -> set of substance descriptors}"""
    pa = collections.defaultdict(set)
    for name, _trees, actions, _terms in records():
        for action in actions:
            pa[action].add(name)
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
