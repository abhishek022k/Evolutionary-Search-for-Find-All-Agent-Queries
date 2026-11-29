"""A stand-in for search.SearchEngine, backed by TRQA's prebuilt indexes.

Why this exists rather than running TRQA through chunk.py + build_index.py: the
corpus is 3.28M passages / 2.2 GB, we already have a Lucene index (2.7 GB) and a
FAISS HNSW index (5.6 GB) over it, and the machine has 11 GB of RAM. Rebuilding
would cost hours and would not fit. So this class presents the same surface the
engine is used through -- search, search_by_vector, get_vectors, get_text,
chunks_of, embedder -- over the indexes we have.

Vocabulary mapping, so the shared code needs no changes:

    filing_id  ->  TRQA entity (a product). What we are finding all of.
    chunk_id   ->  TRQA passage id. An entity has one or more.

Three things worth knowing before changing this file.

1. **The exact branch is a Lucene PhraseQuery, not a substring scan.** On SEC the
   exact branch scans every chunk, which is fine over a few thousand filings and
   impossible over 2.2 GB run ~14 times per campaign. pyserini's ordinary
   `search()` ignores quotes -- '"cool mist"' and 'mist cool' return identical
   results -- so a phrase query has to be built against the Lucene API directly.
   This changes one property: SEC's exact branch is COMPLETE (every match, no
   cutoff) while this one is ranked and cut at k. Say so in the report.

2. **Memory is the binding constraint, not CPU.** HNSW is 5.6 GB resident. Passage
   text is read lazily by byte offset instead of being held, entities are row
   ranges instead of lists, and passage ids live in a numpy byte array with a
   sorted index rather than a dict. That keeps us around 6 GB, leaving room for
   the JVM. Do not add a 3.28M-entry Python dict here, and do not run two
   campaigns in one machine concurrently.

3. **Query encoding must match how the corpus was embedded** -- BAAI/bge-small-en-v1.5
   with the "Represent this sentence..." prefix, which is what embedders.py does.
"""
import collections
import json
import os

import numpy as np

RRF_K = 60
BRANCHES = ("bm25", "embedding", "exact")


class TrqaEngine:
    def __init__(self, cfg, embedder=None):
        import faiss

        self.cfg = cfg
        d = cfg["trqa_dir"]
        cache = cfg.get("trqa_cache") or os.path.join(d, "cache")

        meta = np.load(os.path.join(cache, "meta.npz"))
        self._docids = meta["docids"]            # (N,) S28, row -> passage id
        self._ent_names = meta["ent_names"]      # (M,) S24, in corpus order
        self._ent_start = meta["ent_start"]      # (M,) first row of each entity
        self._offsets = meta["offsets"]          # (N,) byte offset of each corpus line
        self._order = np.argsort(self._docids)   # for passage id -> row
        self._ent_order = np.argsort(self._ent_names)

        self._corpus = open(os.path.join(d, cfg.get(
            "trqa_corpus", "corpus_ecommerce_rewritten.jsonl")), "rb")

        self._vectors = np.memmap(os.path.join(d, cfg.get("trqa_vecs", "vecs.f16")),
                                  dtype="float16", mode="r",
                                  shape=(len(self._docids), cfg["embedding_dim"]))

        self._index = faiss.read_index(os.path.join(d, cfg["trqa_hnsw"]))
        if self._index.ntotal != len(self._docids):
            raise ValueError(f"index has {self._index.ntotal:,} vectors but the cache "
                             f"has {len(self._docids):,} passage ids")

        self._searcher = None
        self._analyzer = None
        self._phrase_builder = None
        self._term = None
        self._embedder = embedder

    # -- lazily started, because each one costs seconds and a campaign may not
    #    touch every branch -------------------------------------------------

    @property
    def searcher(self):
        if self._searcher is None:
            from pyserini.search.lucene import LuceneSearcher, querybuilder
            from pyserini.analysis import Analyzer, get_lucene_analyzer
            self._searcher = LuceneSearcher(
                os.path.join(self.cfg["trqa_dir"], self.cfg["trqa_lucene"]))
            self._analyzer = Analyzer(get_lucene_analyzer())
            self._phrase_builder = querybuilder.autoclass(
                "org.apache.lucene.search.PhraseQuery$Builder")
            self._term = querybuilder.JTerm
        return self._searcher

    @property
    def embedder(self):
        if self._embedder is None:
            import sys
            sys.path.insert(0, os.path.dirname(os.path.dirname(
                os.path.dirname(os.path.abspath(__file__)))))
            from embedders import make_embedder
            self._embedder = make_embedder(self.cfg["embedding_model"])
        return self._embedder

    # -- id plumbing --------------------------------------------------------

    def _row_of(self, chunk_id):
        key = chunk_id.encode() if isinstance(chunk_id, str) else chunk_id
        pos = np.searchsorted(self._docids, key, sorter=self._order)
        if pos >= len(self._order):
            raise KeyError(chunk_id)
        row = int(self._order[pos])
        if self._docids[row] != key:
            raise KeyError(chunk_id)
        return row

    def _entity_of_row(self, row):
        j = int(np.searchsorted(self._ent_start, row, side="right")) - 1
        return self._ent_names[j].decode()

    def _hits(self, rows):
        """Rows -> ranked hits. Vectorised on purpose: a k=2000 search used to do
        2,000 separate searchsorted calls here and cost ~2 s instead of ~50 ms."""
        if len(rows) == 0:
            return []
        rows = np.asarray(rows, dtype="int64")
        j = np.searchsorted(self._ent_start, rows, side="right") - 1
        return self._aggregate([(d.decode(), e.decode(), rank) for rank, (d, e)
                                in enumerate(zip(self._docids[rows],
                                                 self._ent_names[j]), start=1)])

    # -- the SearchEngine surface -------------------------------------------

    def search(self, branch, query, k=None):
        k = self.cfg["search_k"] if k is None else k
        if branch == "bm25":
            return self._lucene(query, k, phrase=False)
        if branch == "exact":
            return self._lucene(query, k, phrase=True)
        if branch == "embedding":
            return self.search_by_vector(self.embedder.encode_queries([query])[0], k)
        raise ValueError(f"unknown branch {branch!r}; use one of {BRANCHES}")

    def _aggregate(self, hits):
        """Rank entities by evidence summed over their passages, not by their best one.

        A TRQA entity has 6.89 passages on average (median 7, max 10, none with
        one). Ordering entities by first occurrence gives an entity with a single
        strong passage the same rank as one whose seven passages all match, which
        on a find-all product task is most of the signal. Measured over the 20
        bake-off queries at a budget of 1,000 entities:

            bm25   82.27 -> 86.24      dense  77.66 -> 78.07      RRF 86.48 -> 87.76

        Lexical scores accumulate across an entity's passages; dense cosines are
        already saturated, which is why bm25 gains ten times what dense does.

        Two constraints this has to respect:

        * `ledger.first_rank_per_filing()` decides judging order from `rank` alone,
          so the new order has to be expressed in the rank, not merely in list
          order. Every passage of an entity carries that entity's rank, which also
          makes the `best_rank` recorded in judgments.jsonl an ENTITY rank rather
          than a passage rank. Runs before 2026-11-29 logged the latter.
        * Rank sums are NOT length-normalised. That is safe here only because the
          passage count per entity is tight (6.89 +/- a few). SEC averages 90
          chunks per filing with a 2-394 spread, where an unnormalised sum would
          rank long filings first regardless of relevance. Do not copy this to
          that collection without normalising.
        """
        if not hits or self.cfg.get("entity_aggregation", "first") != "rrf":
            return hits
        score = collections.defaultdict(float)
        group = collections.defaultdict(list)
        for chunk_id, ent, rank in hits:
            score[ent] += 1.0 / (RRF_K + rank)
            group[ent].append(chunk_id)
        out = []
        for position, ent in enumerate(sorted(score, key=lambda e: -score[e]), start=1):
            out.extend((chunk_id, ent, position) for chunk_id in group[ent])
        return out

    def _lucene(self, query, k, phrase):
        searcher = self.searcher
        if phrase:
            tokens = self._analyzer.analyze(query)
            if not tokens:
                return []
            builder = self._phrase_builder()
            for i, token in enumerate(tokens):
                builder.add(self._term("contents", token), i)
            hits = searcher.search(builder.build(), k=k)
        else:
            if not query.strip():
                return []
            hits = searcher.search(query, k=k)
        # rsplit is the definition of an entity -- build_collection.py groups by it and
        # repro_bm25.py reproduced the published 72.05 with it -- so derive the entity
        # from the id instead of paying a row lookup per hit. test_engine.py asserts
        # the two agree on every hit of every branch.
        return self._aggregate([(h.docid, h.docid.rsplit("-", 1)[0], rank)
                                for rank, h in enumerate(hits, start=1)])

    def search_by_vector(self, vector, k=None):
        import faiss
        k = self.cfg["search_k"] if k is None else k
        k = min(k, len(self._docids))
        q = np.asarray(vector, dtype="float32").reshape(1, -1)
        params = faiss.SearchParametersHNSW(efSearch=max(self.cfg["ef_search"], k))
        _, ids = self._index.search(q, k, params=params)
        return self._hits([int(i) for i in ids[0] if i >= 0])

    def get_vectors(self, chunk_ids):
        rows = [self._row_of(c) for c in chunk_ids]
        return np.asarray(self._vectors[rows], dtype="float32")

    def get_text(self, chunk_id):
        row = self._row_of(chunk_id)
        self._corpus.seek(int(self._offsets[row]))
        return json.loads(self._corpus.readline())["contents"]

    def chunks_of(self, filing_id):
        """An entity's passage ids. Entities are contiguous row ranges in the corpus."""
        key = filing_id.encode() if isinstance(filing_id, str) else filing_id
        pos = np.searchsorted(self._ent_names, key, sorter=self._ent_order)
        if pos >= len(self._ent_order):
            return []
        j = int(self._ent_order[pos])
        if self._ent_names[j] != key:
            return []
        start = int(self._ent_start[j])
        end = (int(self._ent_start[j + 1]) if j + 1 < len(self._ent_start)
               else len(self._docids))
        return [self._docids[r].decode() for r in range(start, end)]

    def chunk_count(self):
        return len(self._docids)

    def entity_ids(self):
        """Every entity, for the ledger."""
        return [e.decode() for e in self._ent_names]
