"""The frozen PubMed collection: the four baseline files, the parse, the questions.

One parse shared by screen.py and build_collection.py, so a document's position is
the same everywhere. Changing the filter here changes every PubMed number.
"""
import gzip, os
import xml.etree.ElementTree as ET

DATA = os.environ.get("PUBMED_DIR", "collections/pubmed") + "/data"
FILES = [f"{DATA}/pubmed26n{n}.xml.gz" for n in ("0899", "0900", "0901", "0902")]

# Screen queries (2 bm25 / 3 embed / 1 exact), written from the MeSH scope note alone.
# These produced the Stage 0 screen table; the evolution gen0 files are separate (2/2/2).
QUESTIONS = {
 "water_pollutants": {
   "desc": "Water Pollutants, Chemical",
   "children": ["Landfill Leachate"],
   "bm25": ["chemical compounds polluting rivers lakes streams and seas",
            "contaminants detected in surface water and groundwater samples"],
   "embed": ["occurrence and environmental fate of chemical pollutants in water bodies",
             "we measured concentrations of pollutants in river water samples",
             "chemical contamination of drinking water supplies"],
   "exact": ["water pollution"]},
 "susceptibility_testing": {
   "desc": "Microbial Sensitivity Tests",
   "children": ["Minimum Inhibitory Concentration", "Virus Drug Sensitivity Tests",
                "Fungus Drug Sensitivity Tests", "Antibiogram",
                "Bacterial Sensitivity Tests",
                "Antimicrobial Susceptibility Breakpoint Determination"],
   "bm25": ["antimicrobial susceptibility testing of bacterial isolates",
            "minimum inhibitory concentration determination disk diffusion"],
   "embed": ["we tested the efficacy of antimicrobial agents against microorganisms",
             "broth microdilution assay measuring drug sensitivity of isolates",
             "measuring how susceptible bacteria fungi or viruses are to drugs"],
   "exact": ["susceptibility testing"]},
 "antibacterials": {
   "desc": "Anti-Bacterial Agents",
   "children": ["Anti-Mycobacterial Agents", "Bacteriocidal Agents",
                "Antitreponemal Agents", "Antitubercular Agents", "beta-Lactams",
                "beta-Lactamase Inhibitors", "Leprostatic Agents"],
   "bm25": ["antibacterial activity of compounds against bacterial strains",
            "antibiotic treatment of bacterial infection"],
   "embed": ["substances that inhibit the growth or reproduction of bacteria",
             "we evaluated the antimicrobial activity of the synthesized compounds",
             "inhibition of bacterial growth by a novel agent"],
   "exact": ["antibacterial"]},
 "combination_chemo": {
   "desc": "Antineoplastic Combined Chemotherapy Protocols",
   "children": [],
   "bm25": ["combination chemotherapy regimen for cancer treatment",
            "multi drug antineoplastic treatment protocol"],
   "embed": ["patients were treated with two or more chemotherapeutic drugs",
             "sequential administration of antineoplastic agents in therapy",
             "first line chemotherapy regimen in patients with advanced disease"],
   "exact": ["combination chemotherapy"]},
}


def load(verbose=True):
    """MEDLINE-status records with an abstract -> (pmids, texts, descriptor sets, journals)."""
    pmids, texts, descs, journals = [], [], [], []
    for path in FILES:
        with gzip.open(path, "rb") as fh:
            for _, el in ET.iterparse(fh, events=("end",)):
                if el.tag != "PubmedArticle":
                    continue
                mc = el.find("MedlineCitation")
                if mc.get("Status") != "MEDLINE":
                    el.clear(); continue
                ab = " ".join((t.text or "") for t in el.iter("AbstractText")).strip()
                if not ab:
                    el.clear(); continue
                pmids.append(mc.findtext("PMID"))
                texts.append((mc.findtext(".//ArticleTitle") or "") + " " + ab)
                ds = set()
                mh = mc.find("MeshHeadingList")
                if mh is not None:
                    for d in mh.findall("MeshHeading"):
                        dn = d.find("DescriptorName")
                        if dn is not None:
                            ds.add(dn.text)
                descs.append(ds)
                journals.append(mc.findtext("MedlineJournalInfo/NlmUniqueID"))
                el.clear()
        if verbose:
            print(f"  parsed {path.split('/')[-1]}: {len(texts):,} usable so far", flush=True)
    return pmids, texts, descs, journals
