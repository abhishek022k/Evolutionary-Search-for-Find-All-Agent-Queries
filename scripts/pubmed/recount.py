"""Recount relevant records under the CORRECT exploded sets, and test whether
MeSH tree explosion alone is enough for a pharmacologic-action descriptor."""
import os, gzip, sys, collections
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from explode import load, explode

DATA = os.environ.get("PUBMED_DIR", "collections/pubmed") + "/data"
FILES = [f"{DATA}/pubmed26n{n}.xml.gz" for n in ("0899", "0900", "0901", "0902")]
QS = {"water_pollutants": "Water Pollutants, Chemical",
      "susceptibility_testing": "Microbial Sensitivity Tests",
      "antibacterials": "Anti-Bacterial Agents",
      "combination_chemo": "Antineoplastic Combined Chemotherapy Protocols"}
# Known antibacterials that are NOT under D27.505.954.122.085 in the tree --
# they hang off D02 (chemical structure) and reach Anti-Bacterial Agents only
# through MeSH's separate PharmacologicalAction relation.
PA_PROBE = ["Penicillins", "Amoxicillin", "Ciprofloxacin", "Vancomycin",
            "Tetracyclines", "Azithromycin", "Gentamicins", "Erythromycin",
            "Ampicillin", "Levofloxacin", "Doxycycline", "Clindamycin"]

by_name, by_tree = load()
exp = {k: explode(v, by_name, by_tree) for k, v in QS.items()}

n = 0
bare = collections.Counter(); expd = collections.Counter()
pa_hit = collections.Counter(); pa_only = 0
for f in FILES:
    with gzip.open(f, "rb") as fh:
        for _, el in ET.iterparse(fh, events=("end",)):
            if el.tag != "MedlineCitation":
                continue
            if el.get("Status") == "MEDLINE" and el.findtext(".//AbstractText") is not None:
                n += 1
                ds = {d.findtext("DescriptorName") for d in el.findall(".//MeshHeading")}
                ds.discard(None)
                for k, desc in QS.items():
                    if desc in ds: bare[k] += 1
                    if ds & exp[k]:  expd[k] += 1
                probe = ds & set(PA_PROBE)
                if probe:
                    for p in probe: pa_hit[p] += 1
                    if not (ds & exp["antibacterials"]): pa_only += 1
            el.clear()
print(f"collection: {n:,} MEDLINE abstracts\n")
print(f"{'question':<24}{'bare':>8}{'exploded':>10}{'delta':>8}{'density':>9}{'vs 2000 budget':>16}")
print("-" * 76)
for k in QS:
    d = expd[k] - bare[k]
    print(f"{k:<24}{bare[k]:>8,}{expd[k]:>10,}{d:>+8,}{expd[k]/n*100:>8.2f}%"
          f"{('RUNNABLE' if expd[k] < 2000 else 'TOO BIG'):>16}")
print("\n--- Is tree explosion enough for a pharmacologic-action descriptor?")
print(f"records carrying a common antibiotic descriptor NOT in the tree subtree,")
print(f"and not otherwise matched: {pa_only:,}")
for p, c in pa_hit.most_common(8):
    print(f"   {p:<22}{c:>6,}  in tree subtree: {p in exp['antibacterials']}")
