"""Triviality screen for candidate PubMed find-all questions.

Runs the arms our baselines use -- six Generation 0 queries per question, fused
with reciprocal rank fusion, judged down the fused list to budget. If a static
arm already finds most of the relevant documents the question is not worth
running, and we drop it the way we dropped Lung Neoplasms.

Five arms. Flat is the ceiling of what the embedding can do; HNSW is what a
deployment actually runs, so flat minus HNSW is the index gap.

Generation 0 queries were written from the MeSH scope note alone, before looking
at any label, per the leakage rule.
"""
import gzip, os, time
from collections import defaultdict
os.environ["HF_HUB_OFFLINE"] = "1"
import xml.etree.ElementTree as ET
import numpy as np, bm25s, Stemmer, faiss
from sentence_transformers import SentenceTransformer
import sys
sys.path.insert(0, os.environ.get("PUBMED_DIR", "collections/pubmed") + "/mesh")
from mesh_key import load_trees, load_pa, mesh_key

DATA = os.environ.get("PUBMED_DIR", "collections/pubmed") + "/data"
FILES = [f"{DATA}/pubmed26n{n}.xml.gz" for n in ("0899", "0900", "0901", "0902")]
BUDGET, DEPTH, RRF_K = 2000, 2000, 60
HNSW_M, HNSW_EFC, HNSW_EFS = 32, 200, 2500   # efS >= DEPTH, else HNSW is crippled by construction
QPREFIX = "Represent this sentence for searching relevant passages: "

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

t0 = time.time()
texts, descs = [], []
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
            texts.append((mc.findtext(".//ArticleTitle") or "") + " " + ab)
            ds = set()
            mh = mc.find("MeshHeadingList")
            if mh is not None:
                for d in mh.findall("MeshHeading"):
                    dn = d.find("DescriptorName")
                    if dn is not None:
                        ds.add(dn.text)
            descs.append(ds)
            el.clear()
    print(f"  parsed {path.split('/')[-1]}: {len(texts):,} usable so far", flush=True)

N = len(texts)
lower = [t.lower() for t in texts]
print(f"\nCOLLECTION: {N:,} MEDLINE abstracts   "
      f"budget {BUDGET:,} = {BUDGET/N:.1%} of it   [{time.time()-t0:.0f}s]\n", flush=True)

BY_NAME, BY_TREE = load_trees(); PA = load_pa()
print(f"MeSH: {len(BY_NAME):,} descriptors, {len(PA):,} pharmacologic actions", flush=True)

stem = Stemmer.Stemmer("english")
bm = bm25s.BM25()
bm.index(bm25s.tokenize(texts, stopwords="en", stemmer=stem, show_progress=False),
         show_progress=False)
print(f"bm25 indexed  [{time.time()-t0:.0f}s]", flush=True)

model = SentenceTransformer("BAAI/bge-small-en-v1.5")
V = np.asarray(model.encode(texts, batch_size=256, normalize_embeddings=True,
                            show_progress_bar=False), dtype="float32")
flat = faiss.IndexFlatIP(V.shape[1]); flat.add(V)
print(f"flat index built  [{time.time()-t0:.0f}s]", flush=True)

hnsw = faiss.IndexHNSWFlat(V.shape[1], HNSW_M, faiss.METRIC_INNER_PRODUCT)
hnsw.hnsw.efConstruction = HNSW_EFC
hnsw.add(V)
hnsw.hnsw.efSearch = HNSW_EFS
print(f"hnsw built (M={HNSW_M}, efC={HNSW_EFC}, efS={HNSW_EFS})  "
      f"[{time.time()-t0:.0f}s]", flush=True)


def rrf(rankings):
    s = defaultdict(float)
    for r in rankings:
        for i, d in enumerate(r):
            s[d] += 1.0 / (RRF_K + i + 1)
    return [d for d, _ in sorted(s.items(), key=lambda x: -x[1])]


def bm25_rank(q):
    ids, _ = bm.retrieve(bm25s.tokenize(q, stopwords="en", stemmer=stem,
                                        show_progress=False),
                         k=min(DEPTH, N), show_progress=False)
    return list(ids[0])


def embed_rank(q, idx):
    v = np.asarray(model.encode([QPREFIX + q], normalize_embeddings=True),
                   dtype="float32")
    return list(idx.search(v, min(DEPTH, N))[1][0])


print("\n" + "=" * 100)
print(f"{'question':<22} {'label':>10} {'rel':>6} {'dens':>6} {'exact':>6} "
      f"{'BM25':>6} {'flat':>6} {'HNSW':>6} {'gap':>5} {'HYBRID':>7} {'headroom':>9}")
print("=" * 100, flush=True)
for name, cfg in QUESTIONS.items():
    bm_r = [bm25_rank(q) for q in cfg["bm25"]]
    em_r = [embed_rank(q, flat) for q in cfg["embed"]]
    hn_r = [embed_rank(q, hnsw) for q in cfg["embed"]]
    ex = list(dict.fromkeys(
        [i for p in cfg["exact"] for i in range(N) if p in lower[i]]))
    fused = {"exact": ex, "BM25": rrf(bm_r), "flat": rrf(em_r), "HNSW": rrf(hn_r),
             "HYBRID": rrf(bm_r + em_r + [ex])}
    tree, pa_set = mesh_key(cfg["desc"], BY_NAME, BY_TREE, PA)
    for label, keys in (("bare", {cfg["desc"]}), ("exploded", tree | pa_set)):
        rel = {i for i, ds in enumerate(descs) if ds & keys}
        if not rel:
            continue
        rec = {k: len(rel & set(v[:BUDGET])) / len(rel) for k, v in fused.items()}
        print(f"{name:<22} {label:>10} {len(rel):>6,} {len(rel)/N:>5.2%} "
              f"{rec['exact']:>5.0%} {rec['BM25']:>5.0%} {rec['flat']:>5.0%} "
              f"{rec['HNSW']:>5.0%} {rec['flat']-rec['HNSW']:>+4.0%} "
              f"{rec['HYBRID']:>6.0%} {1-max(rec.values()):>8.0%}", flush=True)
print("=" * 100)
print("headroom = what the best static arm leaves unfound: the room evolution has to win in.")
print("gap      = flat minus HNSW: what approximate search loses against exact search.")
print(f"[total {time.time()-t0:.0f}s]")
