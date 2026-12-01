"""Evolutionary search for "find all": a population of queries, bred each generation.

One generation:
  1. search   every query runs, we judge its top unjudged filings
  2. amplify  confirmed finds seed more search, capped separately
  3. score    fitness = NEW relevant filings per judgment spent
  4. select   keep the best query per branch (the elites)
  5. breed    the LLM writes replacements from the elites and the newest finds

Keeping an elite is not wasteful: top_unjudged skips anything already judged, so a
re-run elite moves deeper into its own ranking and its fitness decays as it exhausts
its neighbourhood. The population prunes dead directions without an explicit rule.

This module takes the engine as an argument and never imports search itself, so the
tests run with no index and no torch. numpy is used only for one dot product.
"""
import itertools
import json
import math
import os
import random
import re
from collections import Counter

import numpy

from judge import BudgetExhausted, Judge
from ledger import Ledger, first_rank_per_filing, FOUND, REJECTED

STOPWORDS = set("""
a all also an and any are as at be been being both business businesses but by can companies
company could did do does dont each few for from had has have he her here his how i if in
include included includes including is it its just may might more most must no not now of on
only operation operations or other our own result results s same she should so some such t
than that the their then there these they this those to too us very was we were what when
where which who whom why will with would year years you your
""".split())

# A hyphen or apostrophe must be followed by more letters, so "covid-" tokenizes as
# "covid". Trailing punctuation inside a phrase makes exact-match queries miss.
RRF_K = 60   # as in baseline.py, which evolve cannot import (it loads the index)

TOKEN = re.compile(r"[a-z]+(?:['\-][a-z]+)*")


def lift(found_count, n_found, bg_df, bg_docs):
    """How much more common this wording is among the filings we found than in the
    collection at large. 1.0 means no better than chance.

    Counting recurrence alone picks boilerplate, because "financial condition"
    recurs in every filing we found and in every filing we did not. Weighting a
    count by rarity does not fix it either: a phrase in 26 of 31 found filings
    still outscores a rare one. A ratio of rates does, and needs no magic cap.
    """
    return (found_count / n_found) / ((bg_df + 1) / bg_docs)


def phrases_in(words, sizes=(2, 3, 4)):
    """The distinct 2 to 4 word phrases in one document, ignoring ones that start
    or end on a stopword. A set, so a phrase counts once per document."""
    out = set()
    for size in sizes:
        for i in range(len(words) - size + 1):
            gram = words[i:i + size]
            if gram[0] in STOPWORDS or gram[-1] in STOPWORDS:
                continue
            out.add(" ".join(gram))
    return out


# --------------------------------------------------------------------------- queries


class Query:
    __slots__ = ("query_id", "branch", "text", "born", "origin", "parents", "rationale")

    def __init__(self, query_id, branch, text, born, origin, parents=(), rationale=""):
        self.query_id = query_id
        self.branch = branch
        self.text = text
        self.born = born
        self.origin = origin
        self.parents = list(parents)
        self.rationale = rationale

    def as_dict(self):
        return {"query_id": self.query_id, "branch": self.branch, "query": self.text,
                "born": self.born, "origin": self.origin, "parents": self.parents,
                "rationale": self.rationale}


def best_chunk_per_filing(hits):
    """{filing_id: the chunk id that gave it its best rank}. Seeds vector amplify."""
    out = {}
    for chunk_id, filing_id, _rank in sorted(hits, key=lambda h: h[2]):
        out.setdefault(filing_id, chunk_id)
    return out


# ------------------------------------------------------------------------- the run


class EvolutionRun:
    def __init__(self, engine, labels, filing_ids, cfg, breeder, log_dir, budget,
                 question_text, seed=0, verbose=True, metadata=None):
        self.engine = engine
        # {filing_id: set of metadata terms}, e.g. MeSH descriptors with the question's
        # own key descriptors already removed. None turns metadata amplify off.
        self.metadata = metadata
        if metadata:
            self._meta_docs = {}
            for filing_id, terms in metadata.items():
                for term in terms:
                    self._meta_docs.setdefault(term, []).append(filing_id)
        self.cfg = cfg
        self.breeder = breeder
        self.question = question_text
        self.verbose = verbose
        self.rng = random.Random(seed)
        self.filing_ids = list(filing_ids)

        self.judge = Judge(labels, budget)
        self.ledger = Ledger(self.filing_ids, log_dir=log_dir)
        self.log_dir = log_dir
        self.exhausted = False

        self.best_chunk = {}          # filing_id -> chunk id, for amplify seeding
        self._qvec = None             # the embedded question, computed once
        self._stub = None             # lazy StubBreeder, tops up a short generation
        self._bg_df = None            # background frequencies, computed once
        self._bg_phrase_df = None
        self._bg_docs = 0
        self.generations = []
        # dedup_queries: every (branch, query) ever run or offered, so none runs twice.
        self.dedup = bool(cfg.get("dedup_queries"))
        self._tried = {}
        self._archive = {}            # fuse_population=archive: query_id -> (Query, hits)
        self.children_rejected = Counter()
        # history_in_prompt: every query run, with its yield summed over generations.
        self.history = bool(cfg.get("history_in_prompt"))
        self._history = {}
        # coverage_map: the breeder keeps a list of the question's sub-topics and tags
        # each query with one; the prompt shows what each sub-topic's queries found.
        self.coverage = bool(cfg.get("coverage_map"))
        self._facets = {}             # lower-cased name -> name, in the breeder's order
        self._facet_of = {}           # query_id -> lower-cased facet
        self._facet_stats = {}        # lower-cased facet -> [queries, new_found, spent]
        # rethink_on_stall: when fresh queries' yield falls below stall_ratio of what
        # fresh queries found earlier in the run, the next prompt asks for a diagnosis
        # and new angles. stall_window generations, then a cooldown of the same length.
        self.rethink = bool(cfg.get("rethink_on_stall"))
        self._fresh_yield = []        # (generation, new_found, spent) of first runs
        self._last_rethink = None
        self.rethinks = 0
        self._notes_log = (open(os.path.join(log_dir, "breeder_notes.jsonl"), "x")
                           if self.coverage or self.rethink else None)
        self._first_batches = []      # (generation, new_found, spent) of each new query's first run
        self._query_log = open(os.path.join(log_dir, "queries.jsonl"), "x")
        self._generation_log = open(os.path.join(log_dir, "generations.jsonl"), "x")

    # -- small helpers ------------------------------------------------------

    def _say(self, message):
        if self.verbose:
            print(message, flush=True)

    def _observe(self, hits, query_id, generation, record=True):
        """record=False for amplify's vector searches: they start from a filing we
        already know is relevant, so their ranks say nothing about what a written
        query reached. Letting them set best_rank would make unreached filings look
        nearly reached, which is what near_miss() pools are built from."""
        if record:
            self.ledger.observe(hits, query_id, generation)
        for filing_id, chunk_id in best_chunk_per_filing(hits).items():
            self.best_chunk.setdefault(filing_id, chunk_id)

    def _judge_all(self, candidates, query_id, generation, via, result):
        """Judge each candidate, updating result in place. Raises BudgetExhausted."""
        for filing_id in candidates:
            relevant = self.judge.judge(filing_id)
            self.ledger.record_judgment(filing_id, relevant, query_id, generation, via)
            result["judgments_spent"] += 1
            if relevant:
                result["new_found"] += 1
                result["found_ids"].append(filing_id)

    def _question_vector(self):
        if self._qvec is None:
            self._qvec = numpy.asarray(
                self.engine.embedder.encode_queries([self.question])[0], dtype="float32")
        return self._qvec

    def _filing_text(self, filing_id):
        """The one chunk of this filing closest in meaning to the question.

        Not the chunk the query matched. That is circular: it hands back the words we
        already searched with, which is why mining it produced "risks and uncertainties
        described". Measured on generation 0, the chunk holding the labeller's evidence
        quote was the top-ranked chunk for 1 filing out of 31.

        shortcut: one chunk, so evidence spread across chunks is missed. Revisit when a
        real LLM judge reports which snippet it approved.
        """
        chunk_ids = self.engine.chunks_of(filing_id)
        if not chunk_ids:
            return ""
        sims = numpy.asarray(self.engine.get_vectors(chunk_ids)) @ self._question_vector()
        return self.engine.get_text(chunk_ids[int(numpy.argmax(sims))])

    # -- step 1: search -----------------------------------------------------

    def run_population(self, population, generation, results):
        """Each query searches and judges its top unjudged filings.

        Fills `results` in place, so a BudgetExhausted part-way through still leaves
        the caller with everything spent up to that point.
        """
        mode = self.cfg.get("fuse_population")
        # fuse_until: fuse only while fewer judgments than this are spent; on PubMed
        # fusion wins the opening and loses the end (RESULTS_endterm_stage1.md).
        if self.judge.used >= self.cfg.get("fuse_until", math.inf):
            mode = None
        if mode in ("all", "archive") or (mode == "gen0" and generation == 0):
            return self._run_fused(population, generation, results)
        depth = self.cfg["judge_depth"]
        # allocate_judgments: every query first judges a small batch, then the rest of
        # the generation's allowance goes where it is working (_allocate).
        allocate = self.cfg.get("allocate_judgments")
        batch = max(1, depth // 5) if allocate else depth
        live = []
        # Rotate the order so no query is systematically penalised for going last:
        # whoever is processed first spends the judgment on a shared filing.
        shift = generation % max(len(population), 1)
        order = population[shift:] + population[:shift]
        for query in order:
            # bred_depth: how deep a bred query is judged; gen0 keeps judge_depth.
            q_depth = self.cfg.get("bred_depth", depth) if query.origin == "bred" else depth
            hits, result = self._search(query, generation, results, q_depth)
            if not hits:
                continue
            candidates = self.ledger.top_unjudged(hits, batch if allocate else q_depth)
            self._judge_all(candidates, query.query_id, generation, "search", result)
            live.append((query, hits, result))
        if allocate:
            self._allocate(live, depth * len(population), batch, generation)
        return results

    def _search(self, query, generation, results, depth):
        """Run one query and record what it reached. Returns (hits, its result row)."""
        result = {"query_id": query.query_id, "branch": query.branch,
                  "query": query.text, "generation": generation,
                  "origin": query.origin, "parents": query.parents,
                  "judgments_spent": 0, "new_found": 0, "found_ids": [],
                  "hits": 0, "filings_reached": 0, "examined": 0, "rediscovered": 0}
        results[query.query_id] = result
        hits = self.engine.search(query.branch, query.text, self.cfg["search_k"])
        result["hits"] = len(hits)
        result["filings_reached"] = len(first_rank_per_filing(hits))
        if hits:
            self._observe(hits, query.query_id, generation)
            top_all = list(first_rank_per_filing(hits))[:depth]
            result["examined"] = len(top_all)
            result["rediscovered"] = sum(
                1 for f in top_all if self.ledger.state(f) == FOUND)
        return hits, result

    def _run_fused(self, population, generation, results):
        """fuse_population ("gen0", "all" or "archive"): judge the population's consensus.

        Ported from scripts/trqa/trqa_loop.py, TRQA's one significant win (+0.074 at
        k=100, p=0.0034). The default lets each query judge its own top judge_depth,
        so a filing four queries rank highly gets no more priority than one a single
        query likes. Here every query's filing ranking is fused with RRF and the top
        unjudged filings of the fused list are judged, in the same total allowance
        (judge_depth x population; bred_depth and allocate_judgments do not apply).
        Each judgment is credited to the query that ranked that filing best, so
        novelty fitness and per-branch elites work unchanged.
        """
        depth = self.cfg["judge_depth"]
        score, owner, best, all_hits = Counter(), {}, {}, {}
        for query in population:
            hits, _result = self._search(query, generation, results, depth)
            all_hits[query.query_id] = hits
            if self.cfg.get("fuse_population") == "archive":
                self._archive[query.query_id] = (query, hits)
        # archive: every query ever run keeps its vote, from its cached hits (no re-search).
        # It can be credited a find, but only the live population breeds or survives.
        for query_id, (query, hits) in self._archive.items():
            if query_id not in all_hits:
                results[query_id] = {**dict.fromkeys(("judgments_spent", "new_found", "examined",
                                                      "rediscovered"), 0),
                                     "query_id": query_id, "branch": query.branch,
                                     "query": query.text, "generation": generation,
                                     "origin": query.origin, "parents": query.parents,
                                     "found_ids": [], "hits": len(hits), "archived": True,
                                     "filings_reached": len(first_rank_per_filing(hits))}
                all_hits[query_id] = hits
        for query_id, hits in all_hits.items():
            # Position among filings, as baseline.py's RRF; differs from chunk rank when a
            # filing has several chunks (SEC), identical when it has one (PubMed).
            for rank, filing_id in enumerate(first_rank_per_filing(hits), start=1):
                score[filing_id] += 1.0 / (RRF_K + rank)
                if rank < best.get(filing_id, math.inf):
                    best[filing_id], owner[filing_id] = rank, query_id
        fused = [f for f in sorted(score, key=lambda f: (-score[f], f))
                 if self.ledger.state(f) not in (FOUND, REJECTED)]
        for filing_id in fused[:depth * len(population)]:
            self._judge_all([filing_id], owner[filing_id], generation, "search",
                            results[owner[filing_id]])
        # A query can be credited nothing while still voting with unjudged results;
        # select_elites must not cull it as exhausted (84 of 144 slots, stub check).
        for query_id, hits in all_hits.items():
            results[query_id]["unjudged_left"] = bool(self.ledger.top_unjudged(hits, 1))
        return results

    def _allocate(self, live, allowance, batch, generation):
        """Thompson sampling over this generation's queries, `batch` judgments at a
        time. A query's draw comes from Beta(1 + new finds, 1 + misses) this
        generation, so one that keeps finding keeps getting judged, while a slow one
        still gets an occasional look. Stops at the same per-generation allowance the
        fixed-depth loop spends."""
        allowance -= sum(r["judgments_spent"] for _q, _h, r in live)
        while allowance > 0 and live:
            pick = max(live, key=lambda item: self.rng.betavariate(
                1 + item[2]["new_found"],
                1 + item[2]["judgments_spent"] - item[2]["new_found"]))
            query, hits, result = pick
            candidates = self.ledger.top_unjudged(hits, min(batch, allowance))
            if not candidates:
                live.remove(pick)
                continue
            self._judge_all(candidates, query.query_id, generation, "search", result)
            allowance -= len(candidates)

    @staticmethod
    def found_in(results):
        return [f for r in results.values() for f in r["found_ids"]]

    # -- step 2: amplify ----------------------------------------------------

    def _background_df(self, sample_size=300):
        """Document frequencies over a random sample, so 'distinctive' means something.

        Phrases need this as much as words do: wording like "financial condition"
        recurs in every filing we find and in every filing we do not.
        """
        if self._bg_df is not None:
            return self._bg_df, self._bg_phrase_df, self._bg_docs
        sample = self.rng.sample(self.filing_ids, min(sample_size, len(self.filing_ids)))
        df, phrase_df = Counter(), Counter()
        docs = 0
        for filing_id in sample:
            text = self._filing_text(filing_id)   # same rule as the foreground
            if not text:
                continue
            docs += 1
            words = TOKEN.findall(text.lower())
            df.update(set(words) - STOPWORDS)
            phrase_df.update(phrases_in(words))
        self._bg_df, self._bg_phrase_df, self._bg_docs = df, phrase_df, max(docs, 1)
        return self._bg_df, self._bg_phrase_df, self._bg_docs

    def word_queries(self, found_ids, max_terms=8):
        """Distinctive terms and repeated phrases from confirmed finds -> new queries."""
        texts = [self._filing_text(f) for f in found_ids]
        texts = [t.lower() for t in texts if t]
        if len(texts) < 2:
            return []
        fg = Counter()
        for text in texts:
            fg.update(set(TOKEN.findall(text)) - STOPWORDS)
        bg_df, bg_phrase_df, bg_docs = self._background_df()
        # With enough found filings, insist on three before believing a word matters,
        # so two coincidentally similar filings cannot set the next query.
        floor = 3 if len(texts) >= 10 else 2
        scored = {term: lift(count, len(texts), bg_df.get(term, 0), bg_docs)
                  for term, count in fg.items() if count >= floor}
        terms = [t for t, _ in sorted(scored.items(), key=lambda kv: (-kv[1], kv[0]))][:max_terms]

        # Phrases that recur across found filings AND are rare elsewhere are what the
        # exact branch is good at. Without the background term, boilerplate wins:
        # "financial condition" recurs in every filing in the corpus.
        phrase_docs = Counter()
        for text in texts:
            phrase_docs.update(phrases_in(TOKEN.findall(text)))
        phrase_scored = {p: lift(c, len(texts), bg_phrase_df.get(p, 0), bg_docs)
                         for p, c in phrase_docs.items() if c >= floor}
        phrases = [p for p, _ in sorted(phrase_scored.items(),
                                        key=lambda kv: (-kv[1], kv[0]))][:2]

        out = []
        if terms:
            out.append(("bm25", " ".join(terms)))
        for phrase in phrases:
            out.append(("exact", phrase))
        return out

    def metadata_hits(self, found_ids, max_terms=5):
        """Metadata terms over-represented among confirmed finds -> (terms, ranked hits).

        Same lift and floor as word_queries. A filing scores the summed log-lift of the
        chosen terms it carries, so one carrying several outranks one carrying one.
        """
        tagged = [self.metadata[f] for f in found_ids if self.metadata.get(f)]
        if len(tagged) < 2:
            return [], []
        fg = Counter(t for terms in tagged for t in terms)
        floor = 3 if len(tagged) >= 10 else 2
        scored = {t: lift(c, len(tagged), len(self._meta_docs[t]), len(self.metadata))
                  for t, c in fg.items() if c >= floor}
        terms = [t for t, s in sorted(scored.items(), key=lambda kv: (-kv[1], kv[0]))
                 if s > 1][:max_terms]
        score = Counter()
        for t in terms:
            for filing_id in self._meta_docs[t]:
                score[filing_id] += math.log(scored[t])
        ranked = sorted(score, key=lambda f: (-score[f], f))
        hits = []
        for filing_id in ranked:
            chunks = self.engine.chunks_of(filing_id)
            if chunks:
                hits.append((chunks[0], filing_id, len(hits) + 1))
        return [{"term": t, "lift": round(scored[t], 2)} for t in terms], hits

    @staticmethod
    def new_amplify_result(generation, n_finds):
        return {"query_id": f"amp-g{generation}", "branch": "amplify",
                "query": f"amplify from {n_finds} finds", "generation": generation,
                "origin": "amplify", "parents": [], "judgments_spent": 0,
                "new_found": 0, "found_ids": [], "hits": 0, "filings_reached": 0,
                "examined": 0, "rediscovered": 0,
                "by_vector_seeds": 0, "word_queries": [], "metadata_terms": []}

    def amplify(self, found_ids, generation, result):
        """Seed more search from confirmed finds. Capped, never joins the population.

        Fills `result` in place for the same reason run_population does.
        """
        cap = self.cfg["amplify_cap"]
        if not found_ids or cap <= 0:
            return result

        merged = {}
        by_source = {"vector": {}, "words": {}, "metadata": {}}

        def absorb(hits, source):
            for filing_id, rank in first_rank_per_filing(hits).items():
                for ranks in (merged, by_source[source]):
                    if rank < ranks.get(filing_id, math.inf):
                        ranks[filing_id] = rank

        # (a) more like this, by meaning: seed from each find's best chunk
        amp_k = max(self.cfg.get("amplify_k", 200), cap)
        for filing_id in found_ids:
            chunk_id = self.best_chunk.get(filing_id)
            if chunk_id is None:
                chunks = self.engine.chunks_of(filing_id)
                if not chunks:
                    continue
                chunk_id = chunks[0]
            vector = self.engine.get_vectors([chunk_id])[0]
            hits = self.engine.search_by_vector(vector, k=amp_k)
            result["by_vector_seeds"] += 1
            result["hits"] += len(hits)
            self._observe(hits, result["query_id"] + "-vec", generation, record=False)
            absorb(hits, "vector")

        # (b) more like this, by words: distinctive terms and repeated phrases
        for branch, text in self.word_queries(found_ids):
            hits = self.engine.search(branch, text, amp_k)
            result["word_queries"].append({"branch": branch, "query": text,
                                           "hits": len(hits)})
            if not hits:
                continue
            result["hits"] += len(hits)
            self._observe(hits, f"{result['query_id']}-{branch}", generation)
            absorb(hits, "words")

        # (c) more like this, by metadata: terms the finds share more than chance
        if self.metadata:
            terms, hits = self.metadata_hits(found_ids)
            hits = hits[:amp_k]
            result["metadata_terms"] = terms
            if hits:
                result["hits"] += len(hits)
                self._observe(hits, f"{result['query_id']}-meta", generation)
                absorb(hits, "metadata")

        result["filings_reached"] = len(merged)
        order = [f for f, _ in sorted(merged.items(), key=lambda kv: (kv[1], kv[0]))]
        # raw-fitness bookkeeping: amplify needs the same examined/rediscovered
        # counters as a search query, or it scores 0 under fitness_mode="raw" and
        # the ablation would silently disable amplify as well.
        top_all = order[:cap]
        result["examined"] = len(top_all)
        result["rediscovered"] = sum(1 for f in top_all if self.ledger.state(f) == FOUND)
        if self.metadata:
            candidates = self._take_turns(by_source, cap)
        else:
            candidates = self.ledger.top_unjudged(
                [(None, f, i + 1) for i, f in enumerate(order)], cap)
        self._judge_all(candidates, result["query_id"], generation, "amplify", result)
        return result

    def _take_turns(self, by_source, cap):
        """With metadata on, amplify's sources take turns for the cap.

        The shared-rank merge breaks rank ties by filing id, and vector amplify brings
        one rank-1 hit per seed while metadata brings one in total, so metadata would
        get a slot or two by id order rather than merit. Only used with metadata on, so
        SEC and TRQA runs keep the original merge exactly.
        """
        queues = [self.ledger.top_unjudged(
                      [(None, f, r) for f, r in sorted(ranks.items(), key=lambda kv: (kv[1], kv[0]))],
                      cap)
                  for ranks in by_source.values() if ranks]
        out = []
        for group in itertools.zip_longest(*queues):
            for filing_id in group:
                if filing_id is not None and filing_id not in out:
                    out.append(filing_id)
        return out[:cap]

    # -- steps 3 and 4: score and select ------------------------------------

    def fitness(self, result):
        """New relevant filings per judgment. Re-finding known filings is worth nothing.

        ABLATION `fitness_mode`:
          "novelty" (default) -- new_found / spent. Rewards opening new ground.
          "raw"               -- precision over the query's own top-`judge_depth`
                                 filings, counting ones an earlier query already
                                 confirmed. A query that re-finds the same filings
                                 every generation keeps scoring well, so the
                                 population converges instead of spreading. This is
                                 what a naive implementation does.
        """
        spent = result["judgments_spent"]
        if self.cfg.get("fitness_mode", "novelty") == "raw":
            examined = result.get("examined", 0)
            if not examined:
                return 0.0
            return (result["new_found"] + result.get("rediscovered", 0)) / examined
        return (result["new_found"] / spent) if spent else 0.0

    def select_elites(self, population, results):
        """Best query per branch. Deterministic: fitness, then new finds, then id."""
        keep_per_branch = self.cfg.get("elites_per_branch", 1)
        by_branch = {}
        for query in population:
            # ABLATION `elite_mode`: "global" pools every branch into one bucket, so
            # the strongest arm takes every slot and the others die out. Measures what
            # per-branch protection is worth. On TRQA 37.2% of everything the union
            # finds comes from exactly one arm, so this should hurt.
            key = "_all" if self.cfg.get("elite_mode", "per_branch") == "global" else query.branch
            by_branch.setdefault(key, []).append(query)
        elites = []
        for branch in sorted(by_branch):
            # A query that spent nothing has no unjudged results left. It is exhausted,
            # and since every exhausted query scores 0 it would win its branch on the
            # tiebreak and hold the slot forever. Drop it and let the breeder have the
            # slot instead: run() sizes the next batch from how many elites survive.
            live = [q for q in by_branch[branch]
                    if results[q.query_id]["judgments_spent"] > 0
                    or results[q.query_id].get("unjudged_left")]
            ranked = sorted(
                live,
                key=lambda q: (-self.fitness(results[q.query_id]),
                               -results[q.query_id]["new_found"], q.query_id))
            elites.extend(ranked[:keep_per_branch])
        if self.cfg.get("keep_productive"):
            elites += self._productive(population, results, elites)
        elite_ids = {q.query_id for q in elites}
        dropped = [q for q in population if q.query_id not in elite_ids]
        return elites, dropped

    def _productive(self, population, results, elites):
        """keep_productive: beyond the best per branch, keep every query still finding
        more per judgment than new queries did on their first run (pooled over the last
        3 generations that had any). Dropping a query throws away its next unjudged
        results: on the Sonnet run 11 of 74 dropped queries were at 50+ per 100 while
        new ones averaged 29.6."""
        if not population:
            return []
        generation = results[population[0].query_id]["generation"]
        for q in population:
            r = results[q.query_id]
            if q.born == generation and r["judgments_spent"]:
                self._first_batches.append((generation, r["new_found"], r["judgments_spent"]))
        if not self._first_batches:
            return []
        recent_gens = sorted({b[0] for b in self._first_batches})[-3:]
        recent = [b for b in self._first_batches if b[0] in recent_gens]
        bar = sum(b[1] for b in recent) / sum(b[2] for b in recent)
        kept = {q.query_id for q in elites}
        extra = [q for q in population if q.query_id not in kept
                 and results[q.query_id]["judgments_spent"]
                 and self.fitness(results[q.query_id]) > bar]
        return sorted(extra, key=lambda q: (-self.fitness(results[q.query_id]), q.query_id))

    # -- step 5: breed ------------------------------------------------------

    # Wide enough for a whole chunk: the relevant wording is rarely near the start.
    def _excerpts(self, filing_ids, limit, width=2000):
        out = []
        for filing_id in filing_ids[:limit]:
            text = " ".join(self._filing_text(filing_id).split())
            if text:
                out.append(text[:width])
        return out

    def build_context(self, elites, dropped, results, found_this_gen):
        def summarize(queries):
            return [{"branch": q.branch, "query": q.text,
                     "new_found": results[q.query_id]["new_found"],
                     "judgments_spent": results[q.query_id]["judgments_spent"]}
                    for q in queries]

        rejected = [f for f in self.ledger.rejected()]
        self.rng.shuffle(rejected)
        context = {
            "question": self.question,
            "elites": summarize(elites),
            "dropped": summarize(dropped),
            "found_excerpts": self._excerpts(found_this_gen or self.ledger.found(), 6),
            "rejected_excerpts": self._excerpts(rejected, 3),
        }
        if self.dedup:
            context["tried"] = list(self._tried.values())
        if self.history:
            context["history"] = list(self._history.values())
            context["branch_yield"] = {}
            for h in self._history.values():
                found, spent = context["branch_yield"].get(h["branch"], (0, 0))
                context["branch_yield"][h["branch"]] = (found + h["new_found"],
                                                        spent + h["judgments_spent"])
        if self.coverage:
            context["coverage"] = [
                {"facet": name, "queries": self._facet_stats.get(key, [0, 0, 0])[0],
                 "new_found": self._facet_stats.get(key, [0, 0, 0])[1],
                 "judgments_spent": self._facet_stats.get(key, [0, 0, 0])[2]}
                for key, name in self._facets.items()]
        return context

    # -- coverage_map and rethink_on_stall -----------------------------------

    def _tally_facets(self, population, results):
        """Add this generation's search results to the sub-topic of each query.
        A query counts once toward its sub-topic's query total, on its first run."""
        for q in population:
            key = self._facet_of.get(q.query_id)
            r = results.get(q.query_id)
            if key is None or r is None:
                continue
            r["facet"] = self._facets.get(key, key)
            stats = self._facet_stats.setdefault(key, [0, 0, 0])
            stats[0] += q.born == r["generation"]
            stats[1] += r["new_found"]
            stats[2] += r["judgments_spent"]

    def _record_fresh(self, population, results, generation):
        for q in population:
            r = results.get(q.query_id)
            if q.origin == "bred" and q.born == generation and r and r["judgments_spent"]:
                self._fresh_yield.append((generation, r["new_found"], r["judgments_spent"]))

    def stall(self, generation):
        """None, or the numbers the stall note shows. Fresh queries are bred queries on
        their first run: their yield is what a newly written query is worth now, which
        is the closest thing we have to the paper's novelty signal."""
        window = self.cfg.get("stall_window", 2)
        ratio = self.cfg.get("stall_ratio", 0.5)
        if self._last_rethink is not None and generation - self._last_rethink < window + 1:
            return None
        gens = sorted({g for g, _, _ in self._fresh_yield})
        if len(gens) < 2 * window:
            return None
        recent = [b for b in self._fresh_yield if b[0] in gens[-window:]]
        earlier = [b for b in self._fresh_yield if b[0] not in gens[-window:]]
        r = 100 * sum(b[1] for b in recent) / sum(b[2] for b in recent)
        e = 100 * sum(b[1] for b in earlier) / sum(b[2] for b in earlier)
        if r >= ratio * e:
            return None
        return {"window": window, "recent": r, "earlier": e}

    def _take_notes(self, generation, context, children, first_id):
        """After breeding: adopt the breeder's updated map, tag the children, log both."""
        notes = getattr(self.breeder, "last_notes", None) or {}
        if self.coverage:
            for name in notes.get("facets") or []:
                name = " ".join(str(name).split())[:120]
                if name:
                    self._facets.setdefault(name.lower(), name)
            for i, child in enumerate(children):
                name = " ".join((child.get("facet") or "").split())[:120]
                if name:
                    self._facets.setdefault(name.lower(), name)
                    self._facet_of[f"g{generation + 1}q{first_id + i}"] = name.lower()
        row = {"generation": generation, "stall": context.get("stall"),
               "diagnosis": notes.get("diagnosis"),
               "children": [{"query": c["query"], "branch": c["branch"],
                             "facet": c.get("facet")} for c in children]}
        if self.coverage:
            row["facets"] = list(self._facets.values())
        self._notes_log.write(json.dumps(row) + "\n")
        self._notes_log.flush()

    def _fresh_children(self, context, n):
        """dedup_queries: ask for twice as many children as there are slots, and give a
        slot only to one never run before whose search still shows an unjudged filing.
        Judged filings never become unjudged, so a child rejected here stays useless."""
        picked = []
        for breeder in (self.breeder, self._filler()):
            want = n - len(picked)
            if want <= 0:
                break
            context["tried"] = list(self._tried.values())
            for child in breeder.breed(context, 2 * want):
                key = (child["branch"], child["query"].lower().strip())
                if key in self._tried:
                    self.children_rejected["repeat"] += 1
                    continue
                self._tried[key] = (child["branch"], child["query"])
                hits = self.engine.search(child["branch"], child["query"], self.cfg["search_k"])
                if not self.ledger.top_unjudged(hits, 1):
                    self.children_rejected["nothing_new"] += 1
                    continue
                picked.append(child)
                if len(picked) == n:
                    break
        return picked

    # -- the driver ---------------------------------------------------------

    def run(self, gen0_queries, max_generations=None):
        population = [Query(q["query_id"], q["branch"], q["query"], 0, "gen0")
                      for q in gen0_queries]
        size = self.cfg.get("population_size") or len(population)  # after gen0
        max_generations = max_generations or self.cfg.get("max_generations", 20)
        counter = 0

        for generation in range(max_generations):
            started = self.judge.used
            if self.dedup:
                for q in population:
                    self._tried.setdefault((q.branch, q.text.lower().strip()), (q.branch, q.text))
            results = {}
            amp = self.new_amplify_result(generation, 0)
            try:
                self.run_population(population, generation, results)
                amp["query"] = f"amplify from {len(self.found_in(results))} finds"
                self.amplify(self.found_in(results), generation, amp)
            except BudgetExhausted:
                self.exhausted = True
            found_now = self.found_in(results) + amp["found_ids"]
            if self.coverage:
                self._tally_facets(population, results)
            if self.rethink:
                self._record_fresh(population, results, generation)

            for result in results.values():
                if self.history:
                    h = self._history.setdefault(
                        (result["branch"], result["query"].lower().strip()),
                        {"branch": result["branch"], "query": result["query"],
                         "new_found": 0, "judgments_spent": 0})
                    h["new_found"] += result["new_found"]
                    h["judgments_spent"] += result["judgments_spent"]
                result["fitness"] = self.fitness(result)
                self._query_log.write(json.dumps(result) + "\n")
            amp["fitness"] = self.fitness(amp)
            self._query_log.write(json.dumps(amp) + "\n")
            self._query_log.flush()

            spent = self.judge.used - started
            found_total = len(self.ledger.found())
            summary = {
                "generation": generation,
                "population": [q.as_dict() for q in population],
                "judgments_this_generation": spent,
                "judgments_cumulative": self.judge.used,
                "found_cumulative": found_total,
                "new_found_this_generation": sum(r["new_found"] for r in results.values())
                + amp["new_found"],
                "amplify": {k: amp[k] for k in
                            ("judgments_spent", "new_found", "by_vector_seeds",
                             "word_queries")},
                "exhausted": self.exhausted,
            }
            self._say(f"  gen {generation}: {spent} judgments, "
                      f"+{summary['new_found_this_generation']} new, "
                      f"{found_total} found total")

            if self.exhausted:
                summary["elites"] = []
                self._generation_log.write(json.dumps(summary) + "\n")
                self._generation_log.flush()
                self.generations.append(summary)
                break

            elites, dropped = self.select_elites(population, results)
            summary["elites"] = [q.query_id for q in elites]
            summary["dropped"] = [q.query_id for q in dropped]
            self._generation_log.write(json.dumps(summary) + "\n")
            self._generation_log.flush()
            self.generations.append(summary)

            n_new = size - len(elites)
            context = self.build_context(elites, dropped, results, found_now)
            if self.rethink and n_new:
                context["stall"] = self.stall(generation)
                if context["stall"]:
                    self._last_rethink = generation
                    self.rethinks += 1
                    s = context["stall"]
                    self._say(f"  stall: fresh queries {s['recent']:.1f}/100 vs "
                              f"{s['earlier']:.1f}/100 earlier -> rethink prompt")
            if self.dedup:
                children = self._fresh_children(context, n_new)
            else:
                children = self.breeder.breed(context, n_new) if n_new else []
                if len(children) < n_new:  # keep the population size stable
                    children += self._filler().breed(context, n_new - len(children))
            if self._notes_log and n_new:
                self._take_notes(generation, context, children[:n_new], counter + 1)
            new_queries = []
            for child in children[:n_new]:
                counter += 1
                new_queries.append(Query(
                    f"g{generation + 1}q{counter}", child["branch"], child["query"],
                    generation + 1, "bred", [q.query_id for q in elites],
                    child.get("rationale", "")))
            population = elites + new_queries

        return self

    def _filler(self):
        """Tops the population back up when a breeder returns fewer queries than asked."""
        if self._stub is None:
            from breeder import StubBreeder
            self._stub = StubBreeder(seed=self.cfg.get("seed", 0))
        return self._stub

    def finish(self):
        self.ledger.close()
        self._query_log.close()
        self._generation_log.close()
        if self._notes_log:
            self._notes_log.close()

