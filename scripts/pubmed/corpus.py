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
 # Added 2026-11-29 (Lane B), queries written from the scope note before any label was
 # read; picked from descriptors with 400-2,500 relevant abstracts, by count only.
 "antivirals": {
   "desc": "Antiviral Agents",
   "children": ["Anti-Retroviral Agents", "Reverse Transcriptase Inhibitors",
                "Viral Fusion Protein Inhibitors", "Viral Protease Inhibitors"],
   "bm25": ["antiviral drug therapy for viral infection",
            "inhibition of viral replication by antiviral compounds"],
   "embed": ["agents used to prevent or treat virus diseases",
             "the compound inhibited viral replication in infected cells",
             "antiviral treatment of patients with chronic viral infection"],
   "exact": ["antiviral"]},
 "hypoglycemics": {
   "desc": "Hypoglycemic Agents",
   "children": ["Amylin Receptor Agonists", "Dipeptidyl-Peptidase IV Inhibitors",
                "Glucagon-Like Peptide-1 Receptor Agonists", "Glycoside Hydrolase Inhibitors",
                "Insulin Secretagogues", "PPAR-gamma Agonists",
                "Sodium-Glucose Transporter 2 Inhibitors"],
   "bm25": ["glucose lowering drugs in diabetes treatment",
            "oral antidiabetic agents reduce blood glucose"],
   "embed": ["substances which lower blood glucose levels",
             "patients with type 2 diabetes treated with glucose-lowering medication",
             "the compound reduced fasting blood glucose in diabetic rats"],
   "exact": ["antidiabetic"]},
 "kinase_inhibitors": {
   "desc": "Protein Kinase Inhibitors",
   "children": ["Janus Kinase Inhibitors", "MTOR Inhibitors", "Tyrosine Kinase Inhibitors"],
   "bm25": ["protein kinase inhibitor treatment",
            "small molecule inhibitors of kinase activity"],
   "embed": ["agents that inhibit protein kinases",
             "treatment with a tyrosine kinase inhibitor in patients",
             "the inhibitor blocked kinase phosphorylation signaling"],
   "exact": ["kinase inhibitor"]},
 "adherence": {
   "desc": "Treatment Adherence and Compliance",
   "children": ["Patient Acceptance of Health Care", "Patient Satisfaction",
                "Treatment Interruption", "Treatment Refusal"],
   "bm25": ["patient adherence to prescribed medication",
            "compliance with treatment and follow-up appointments"],
   "embed": ["extent to which patients follow prescribed treatment",
             "we assessed medication adherence among patients",
             "reasons patients discontinue or refuse treatment"],
   "exact": ["adherence"]},
 "health_kap": {
   "desc": "Health Knowledge, Attitudes, Practice",
   "children": [],
   "bm25": ["knowledge attitudes and practices survey",
            "awareness and beliefs about disease prevention questionnaire"],
   "embed": ["what people know and believe about health and disease",
             "a cross-sectional survey of knowledge and attitudes among health workers",
             "public awareness of disease prevention and treatment"],
   "exact": ["knowledge and attitudes"]},
 "oxidative_stress": {
   "desc": "Oxidative Stress",
   "children": ["Nitrosative Stress", "Protein Carbamylation", "Protein Carbonylation"],
   "bm25": ["oxidative stress lipid peroxidation antioxidant enzymes",
            "reactive oxygen species damage DNA protein oxidation"],
   "embed": ["imbalance between prooxidants and antioxidants causing damage",
             "markers of lipid peroxidation and protein oxidation were increased",
             "the treatment reduced oxidative damage and restored antioxidant capacity"],
   "exact": ["oxidative stress"]},
 "postop_complications": {
   "desc": "Postoperative Complications",
   "children": ["Anastomotic Leak", "Surgical Wound Infection", "Postoperative Pain",
                "Postoperative Hemorrhage", "Postoperative Nausea and Vomiting", "..."],
   "bm25": ["complications after surgery",
            "postoperative morbidity infection and leakage"],
   "embed": ["adverse outcomes that affect patients after a surgical procedure",
             "the rate of postoperative complications was compared between groups",
             "wound infection and anastomotic leak following the operation"],
   "exact": ["postoperative complications"]},
 "supplements": {
   "desc": "Dietary Supplements",
   "children": ["Prebiotics", "Probiotics", "Yeast, Dried"],
   "bm25": ["dietary supplement intake",
            "oral supplementation with vitamins minerals or probiotics"],
   "embed": ["products taken by mouth to increase intake of nutrients",
             "participants received daily supplementation or placebo",
             "use of vitamin and mineral supplements in adults"],
   "exact": ["supplementation"]},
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
