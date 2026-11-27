import os, gzip, sys, collections
import xml.etree.ElementTree as ET
sys.path.insert(0, os.environ.get("PUBMED_DIR", "collections/pubmed") + "/mesh")
from mesh_key import load_trees, load_pa, mesh_key

DATA = os.environ.get("PUBMED_DIR", "collections/pubmed") + "/data"
FILES = [f"{DATA}/pubmed26n{n}.xml.gz" for n in ("0899", "0900", "0901", "0902")]
QS = {"water_pollutants": "Water Pollutants, Chemical",
      "susceptibility_testing": "Microbial Sensitivity Tests",
      "antibacterials": "Anti-Bacterial Agents",
      "combination_chemo": "Antineoplastic Combined Chemotherapy Protocols"}
by_name, by_tree = load_trees(); pa = load_pa()
KEY = {}
for k, d in QS.items():
    tree, pa_set = mesh_key(d, by_name, by_tree, pa)
    KEY[k] = (({d}), tree, tree | pa_set)

n = 0; c = {k: [0,0,0] for k in QS}
for f in FILES:
    with gzip.open(f, "rb") as fh:
        for _, el in ET.iterparse(fh, events=("end",)):
            if el.tag != "MedlineCitation": continue
            txt = el.findtext(".//AbstractText")
            if el.get("Status") == "MEDLINE" and txt and txt.strip():
                n += 1
                ds = {d.findtext("DescriptorName") for d in el.findall(".//MeshHeading")}
                ds.discard(None)
                for k in QS:
                    for i, s in enumerate(KEY[k]):
                        if ds & s: c[k][i] += 1
            el.clear()
print(f"collection: {n:,} MEDLINE abstracts with non-empty text\n")
print(f"{'question':<24}{'bare':>8}{'+tree':>8}{'+PA':>8}{'total lift':>12}{'density':>9}{'budget 2000':>13}")
print("-" * 82)
for k in QS:
    b, t, full = c[k]
    print(f"{k:<24}{b:>8,}{t:>8,}{full:>8,}{full-b:>+12,}{full/n*100:>8.2f}%"
          f"{('OK ' + f'{2000/full:.1f}x') if full < 2000 else 'TOO BIG':>13}")
