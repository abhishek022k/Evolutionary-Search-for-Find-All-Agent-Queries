"""Offline tests for the evolution loop. No index, no torch, no API key, no spend.

A FakeEngine stands in for SearchEngine, so these run before the real index exists.

Run from the project root:  .venv/bin/python scripts/test_evolve.py
"""
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from breeder import BRANCHES, SEC, StubBreeder, _clean, build_prompt, system_prompt  # noqa: E402
from evolve import EvolutionRun, Query, best_chunk_per_filing  # noqa: E402
from ledger import Ledger  # noqa: E402

N_FILINGS = 120
WORDS = ["home", "demand", "consumer", "outdoor", "bicycle", "pandemic", "retail",
         "supply", "revenue", "segment", "hobby", "lockdown"]


class FakeEmbedder:
    """One dimension, so a chunk's vector is just its position in the index."""

    dim = 1

    def encode_queries(self, texts):
        return [[1.0] for _ in texts]

    encode_chunks = encode_queries


class FakeEngine:
    """Deterministic stand-in. Relevant filings cluster in index space so that
    vector amplify has something real to find."""

    def __init__(self, n=N_FILINGS):
        self.embedder = FakeEmbedder()
        self.filing_ids = [f"F{i:04d}" for i in range(n)]
        self.cfg = {"search_k": 200, "index_type": "flat"}
        self._text, self._chunks, self._position = {}, {}, {}
        position = 0
        for i, filing_id in enumerate(self.filing_ids):
            chunk_ids = []
            for section in ("item_1a", "item_7"):
                chunk_id = f"{filing_id}#{section}#0000"
                # Word choice is a function of the index, so neighbours share wording.
                words = [WORDS[(i + j) % len(WORDS)] for j in range(5)]
                self._text[chunk_id] = " ".join(words * 12)
                self._position[chunk_id] = position
                chunk_ids.append(chunk_id)
                position += 1
            self._chunks[filing_id] = chunk_ids

    # -- the SearchEngine surface evolve.py uses --------------------------
    def search(self, branch, query, k=None):
        k = k or 200
        terms = set(query.lower().split())
        scored = []
        for chunk_id, text in self._text.items():
            body = set(text.split())
            if branch == "exact":
                hit = query.lower().strip() in text
                score = 1 if hit else 0
            else:
                score = len(terms & body)
            if score:
                scored.append((-score, self._position[chunk_id], chunk_id))
        scored.sort()
        return [(cid, cid.split("#")[0], rank)
                for rank, (_s, _p, cid) in enumerate(scored[:k], start=1)]

    def search_by_vector(self, vector, k=None):
        k = k or 200
        centre = int(vector[0])
        order = sorted(self._position.items(), key=lambda kv: abs(kv[1] - centre))
        return [(cid, cid.split("#")[0], rank)
                for rank, (cid, _p) in enumerate(order[:k], start=1)]

    def get_vectors(self, chunk_ids):
        return [[float(self._position[c])] for c in chunk_ids]

    def get_text(self, chunk_id):
        return self._text[chunk_id]

    def chunks_of(self, filing_id):
        return list(self._chunks.get(filing_id, []))


def make_setup(depth=10, amplify_cap=10, population=6):
    engine = FakeEngine()
    # Every third filing is relevant, so finds are plentiful enough to drive amplify.
    labels = {fid: (i % 3 == 0) for i, fid in enumerate(engine.filing_ids)}
    cfg = {"search_k": 200, "judge_depth": depth, "amplify_cap": amplify_cap,
           "amplify_k": 50, "elites_per_branch": 1, "seed": 7, "max_generations": 6}
    gen0 = [{"query_id": f"g0q{i}", "branch": BRANCHES[i % len(BRANCHES)],
             "query": WORDS[i % len(WORDS)] + " demand"} for i in range(population)]
    return engine, labels, cfg, gen0


def run_once(tmp, budget=120, **kw):
    engine, labels, cfg, gen0 = make_setup(**kw)
    run = EvolutionRun(engine, labels, engine.filing_ids, cfg, StubBreeder(seed=1),
                       tmp, budget, "test question", seed=7, verbose=False)
    try:
        run.run(gen0)
    finally:
        run.finish()
    return run, labels, gen0


def fresh_dir():
    path = tempfile.mkdtemp(prefix="evolve_test_")
    shutil.rmtree(path)
    return path


def check(name, condition, detail=""):
    print(f"  {'PASS' if condition else 'FAIL'}  {name}{(' - ' + detail) if detail else ''}")
    return bool(condition)


def main():
    ok = True
    print("evolution loop, offline")

    # 1. budget is never exceeded, and every judgment is logged exactly once
    tmp = fresh_dir()
    run, labels, gen0 = run_once(tmp, budget=120)
    rows = [json.loads(l) for l in open(os.path.join(tmp, "judgments.jsonl"))]
    ok &= check("budget respected", run.judge.used <= 120,
                f"used {run.judge.used}/120")
    ok &= check("one log row per judgment", len(rows) == run.judge.used,
                f"{len(rows)} rows vs {run.judge.used} judgments")
    ok &= check("no filing judged twice",
                len({r["filing_id"] for r in rows}) == len(rows))

    # 2. recall accounting matches the labels
    found = set(run.ledger.found())
    ok &= check("every found filing is really relevant",
                all(labels[f] for f in found), f"{len(found)} found")
    ok &= check("rejected filings are really irrelevant",
                not any(labels[f] for f in run.ledger.rejected()))

    # 3. elite selection: one per branch, deterministic
    gens = [json.loads(l) for l in open(os.path.join(tmp, "generations.jsonl"))]
    sized = [g for g in gens if g.get("elites")]
    branch_of = {q["query_id"]: q["branch"] for g in gens for q in g["population"]}
    one_per_branch = all(
        len(g["elites"]) == len({branch_of[e] for e in g["elites"]}) for g in sized)
    ok &= check("elites are one per branch", one_per_branch)
    ok &= check("population size stays constant",
                len({len(g["population"]) for g in gens}) == 1,
                str(sorted({len(g["population"]) for g in gens})))

    # 4. amplify respects its cap
    amp = [g["amplify"] for g in gens if g.get("amplify")]
    ok &= check("amplify within cap",
                all(a["judgments_spent"] <= 10 for a in amp),
                f"max {max((a['judgments_spent'] for a in amp), default=0)}")
    ok &= check("amplify actually ran", any(a["by_vector_seeds"] > 0 for a in amp))

    # 5. logs replay to the same state
    replayed = Ledger.replay([f"F{i:04d}" for i in range(N_FILINGS)], tmp)
    ok &= check("replay reproduces the found set", set(replayed.found()) == found)

    # 6. same seed, same run
    tmp2 = fresh_dir()
    run2, _, _ = run_once(tmp2, budget=120)
    ok &= check("deterministic under a fixed seed",
                set(run2.ledger.found()) == found and run2.judge.used == run.judge.used)

    # 7. a tiny budget stops cleanly mid-generation
    tmp3 = fresh_dir()
    run3, _, _ = run_once(tmp3, budget=7)
    ok &= check("tiny budget stops cleanly",
                run3.judge.used == 7 and run3.exhausted, f"used {run3.judge.used}")

    # 8. breeder plumbing
    print("breeder")
    stub = StubBreeder(seed=1)
    context = {"question": "q", "elites": [{"branch": "bm25", "query": "home demand",
                                            "new_found": 2, "judgments_spent": 10}],
               "dropped": [], "found_excerpts": ["some text"], "rejected_excerpts": []}
    out = stub.breed(context, 3)
    ok &= check("stub returns the requested count", len(out) == 3)
    ok &= check("stub uses valid branches", all(q["branch"] in BRANCHES for q in out))
    ok &= check("malformed queries are dropped",
                _clean([{"branch": "nope", "query": "x"}, {"branch": "bm25", "query": ""},
                        {"branch": "bm25", "query": "ok"}], 5) ==
                [{"branch": "bm25", "query": "ok", "rationale": ""}])
    prompt = build_prompt(context, 3)
    ok &= check("prompt carries grep coaching", "SHORT IDIOMATIC" in prompt)
    ok &= check("prompt names the count", "exactly 3" in prompt)
    ok &= check("default wording is SEC", "US SEC 10-K filings" in system_prompt()
                and "EXCERPTS FROM FILINGS" in prompt)
    pubmed = json.load(open("collections/pubmed/config.json"))["corpus"]
    words = {**SEC, **pubmed}
    other = system_prompt(words) + build_prompt(context, 3, words)
    ok &= check("corpus override leaves no SEC wording",
                not any(w in other.lower() for w in ("filing", "10-k", "compan", "stay-at-home")))

    # 9. an exhausted query must not keep its elite slot forever
    print("elite selection")

    def elites_for(spent_a, spent_b):
        tmp_dir = fresh_dir()
        engine, labels, cfg, _ = make_setup()
        run = EvolutionRun(engine, labels, engine.filing_ids, cfg, StubBreeder(),
                           tmp_dir, 50, "q", seed=7, verbose=False)
        population = [Query("a", "bm25", "x", 0, "gen0"),
                      Query("b", "bm25", "y", 0, "gen0")]
        results = {"a": {"judgments_spent": spent_a, "new_found": 0},
                   "b": {"judgments_spent": spent_b, "new_found": 1}}
        elites, dropped = run.select_elites(population, results)
        run.finish()
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return [q.query_id for q in elites], [q.query_id for q in dropped]

    kept, dropped = elites_for(0, 5)
    ok &= check("a query that spent nothing is dropped", kept == ["b"], f"kept {kept}")
    ok &= check("the exhausted query is reported as dropped", "a" in dropped)
    kept, _ = elites_for(0, 0)
    ok &= check("a fully exhausted branch yields its slot", kept == [], f"kept {kept}")

    # 10. amplify must pick distinctive wording, not boilerplate
    print("amplify word queries")

    class PhraseEngine(FakeEngine):
        """Every filing carries the same boilerplate. Two also carry a rare phrase."""

        def __init__(self):
            super().__init__(n=60)
            boiler = ("the company reported strong financial condition during the "
                      "period and results may vary ")
            rare = "backyard grill sales surged "
            for i, filing_id in enumerate(self.filing_ids):
                for chunk_id in self._chunks[filing_id]:
                    self._text[chunk_id] = boiler * 6 + (rare * 4 if i < 2 else "")

    tmp6 = fresh_dir()
    engine = PhraseEngine()
    cfg = {"search_k": 50, "judge_depth": 5, "amplify_cap": 5, "amplify_k": 20,
           "elites_per_branch": 1, "seed": 7, "max_generations": 2}
    run = EvolutionRun(engine, {f: False for f in engine.filing_ids}, engine.filing_ids,
                       cfg, StubBreeder(), tmp6, 10, "q", seed=7, verbose=False)
    # 3 found filings: all carry the boilerplate, only 2 carry the rare phrase, so a
    # scorer that counts recurrence alone picks the boilerplate.
    out = run.word_queries(["F0000", "F0001", "F0002"])
    run.finish()
    shutil.rmtree(tmp6, ignore_errors=True)
    exact = [q for branch, q in out if branch == "exact"]
    ok &= check("amplify prefers the rare phrase",
                any("backyard" in q for q in exact), f"got {exact}")
    boiler_words = set("the company reported strong financial condition during the "
                       "period and results may vary".split())
    ok &= check("amplify returns no phrase built from the boilerplate",
                not any(set(q.split()) <= boiler_words for q in exact), f"got {exact}")
    from evolve import lift
    ok &= check("lift: wording in every filing scores about chance",
                0.8 < lift(30, 31, 290, 300) < 1.2, f"{lift(30, 31, 290, 300):.2f}")
    ok &= check("lift: wording only found filings use scores high",
                lift(4, 31, 0, 300) > 10, f"{lift(4, 31, 0, 300):.2f}")

    # 11. helper
    hits = [("c2", "F2", 5), ("c1", "F1", 1), ("c3", "F1", 9)]
    ok &= check("best_chunk_per_filing picks the best rank",
                best_chunk_per_filing(hits) == {"F1": "c1", "F2": "c2"})

    # 12. the baseline comparison in the report
    print("report")
    sys.path.insert(0, os.path.join(ROOT, "eval"))
    from report import section_baselines

    def rows(*judged):
        return [{"seq": seq, "filing_id": fid, "relevant": rel} for seq, fid, rel in judged]

    runs_dir = tempfile.mkdtemp(prefix="report_test_")
    # The row past the budget must not count, and grep stops early.
    logs = {"hybrid": rows((1, "A", True), (2, "B", True), (3, "C", False), (101, "D", True)),
            "grep": rows((1, "A", True))}
    for key, judged in logs.items():
        os.makedirs(os.path.join(runs_dir, f"baseline_{key}"))
        with open(os.path.join(runs_dir, f"baseline_{key}", "judgments.jsonl"), "w") as f:
            f.writelines(json.dumps(r) + "\n" for r in judged)
    fake_run = {"meta": {"budget": 100, "relevant_in_scope": 5, "breeder": "claude-test"},
                "judgments": rows((1, "B", True), (2, "E", True), (3, "X", False))}
    out = []
    section_baselines([fake_run], out, runs_dir)
    text = "\n".join(out)
    ok &= check("baseline row counts judgments up to the budget only",
                "| Baseline: all six queries (hybrid) | 2 |" in text)
    ok &= check("evolution row shows mean and range",
                "| Evolution: test | 2.0 (2-2) |" in text)
    ok &= check("win, tie and loss counts are right",
                "0 finished above it, 1 level with it and 0 below it" in text)
    ok &= check("filings gained and lost against hybrid are right",
                "found 1-1 relevant filings the hybrid baseline missed, and missed 1-1" in text)
    ok &= check("an early stop is reported", "stopped after 1 judgments" in text)
    out = []
    section_baselines([fake_run], out, tmp3)
    ok &= check("no baseline logs leaves the section out", out == [])
    shutil.rmtree(runs_dir, ignore_errors=True)

    # metadata amplify: a term shared by relevant filings beats one on everything
    print("metadata amplify")
    engine, labels, cfg, gen0 = make_setup()
    meta = {f: {"common"} | ({"marker"} if labels[f] else set())
            for f in engine.filing_ids}
    tmp4 = fresh_dir()
    run = EvolutionRun(engine, labels, engine.filing_ids, cfg, StubBreeder(seed=1),
                       tmp4, 120, "q", seed=7, verbose=False, metadata=meta)
    found = [f for f in engine.filing_ids if labels[f]][:5]
    terms, hits = run.metadata_hits(found)
    ok &= check("lift picks the marker, not the term every filing has",
                [t["term"] for t in terms] == ["marker"], str(terms))
    ok &= check("metadata hits are exactly the marked filings, with real chunk ids",
                {h[1] for h in hits} == {f for f in engine.filing_ids if labels[f]}
                and all(h[0] in engine.chunks_of(h[1]) for h in hits))
    ok &= check("fewer than two tagged finds gives nothing", run.metadata_hits(found[:1]) == ([], []))
    a, b, c, x, y = engine.filing_ids[:5]
    ok &= check("sources take turns, so metadata is not crowded out by vector rank ties",
                run._take_turns({"vector": {a: 1, b: 1, c: 1}, "words": {},
                                 "metadata": {x: 1, y: 2}}, 4) == [a, x, b, y])
    try:
        run.run(gen0)
    finally:
        run.finish()
    amps = [json.loads(line) for line in open(os.path.join(tmp4, "queries.jsonl"))
            if '"amplify"' in line]
    ok &= check("a run logs the metadata terms amplify used",
                any(a.get("metadata_terms") for a in amps))

    # dedup_queries: no query runs twice, and the default path is untouched
    print("dedup queries")
    ctx = {"question": "q", "elites": [{"branch": "bm25", "query": "home demand",
                                         "new_found": 3, "judgments_spent": 10}],
           "dropped": [], "found_excerpts": ["outdoor bicycle hobby demand surge"],
           "rejected_excerpts": []}
    stub_out = StubBreeder(seed=1).breed(ctx, 6)
    tried = [(c["branch"], c["query"]) for c in stub_out]
    fresh = StubBreeder(seed=1).breed({**ctx, "tried": tried}, 6)
    ok &= check("stub given the history never repeats it",
                fresh and not {(c["branch"], c["query"].lower()) for c in fresh}
                & {(b, q.lower()) for b, q in tried}, str(fresh))
    ok &= check("no history, no tried section in the prompt",
                "ALREADY RUN" not in build_prompt(ctx, 3)
                and "ALREADY RUN" in build_prompt({**ctx, "tried": tried}, 3))
    tmp5 = fresh_dir()
    engine, labels, cfg, gen0 = make_setup()
    cfg["dedup_queries"] = True
    run = EvolutionRun(engine, labels, engine.filing_ids, cfg, StubBreeder(seed=1),
                       tmp5, 300, "test question", seed=7, verbose=False)
    try:
        run.run(gen0)
    finally:
        run.finish()
    born = {}
    for line in open(os.path.join(tmp5, "queries.jsonl")):
        r = json.loads(line)
        if r["branch"] != "amplify":
            born.setdefault((r["branch"], r["query"].lower()), set()).add(r["query_id"])
    ok &= check("with dedup on, each query text runs under one id only",
                all(len(ids) == 1 for ids in born.values()),
                str([k for k, v in born.items() if len(v) > 1]))

    # keep_productive: a query out-finding new ones survives even if not its branch's best
    print("keep productive")
    tmp6 = fresh_dir()
    engine, labels, cfg, gen0 = make_setup()
    cfg["keep_productive"] = True
    run = EvolutionRun(engine, labels, engine.filing_ids, cfg, StubBreeder(seed=1),
                       tmp6, 300, "test question", seed=7, verbose=False)
    pop = [Query(q["query_id"], "bm25", q["query"], 0, "gen0") for q in gen0[:4]]
    pop[3].branch = "exact"
    yields = [9, 8, 2, 1]   # bar = 20/40; the 8 is not its branch's best but beats the bar
    res = {q.query_id: {"generation": 0, "new_found": y, "judgments_spent": 10}
           for q, y in zip(pop, yields)}
    elites, dropped = run.select_elites(pop, res)
    ok &= check("a non-best query above the new-query bar survives; below it is dropped",
                {q.query_id for q in elites} == {pop[0].query_id, pop[1].query_id, pop[3].query_id}
                and [q.query_id for q in dropped] == [pop[2].query_id],
                f"kept {[q.query_id for q in elites]}")
    run.finish()

    # allocate_judgments: same allowance, more of it on the query that is finding
    print("allocate judgments")
    tmp7 = fresh_dir()
    engine, labels, cfg, gen0 = make_setup(depth=10)
    cfg["allocate_judgments"] = True
    good, bad = engine.filing_ids[:60], engine.filing_ids[60:]
    run = EvolutionRun(engine, {f: f in good for f in engine.filing_ids}, engine.filing_ids,
                       cfg, StubBreeder(seed=1), tmp7, 1000, "test question", seed=7,
                       verbose=False)
    hit = lambda ids: [(engine.chunks_of(f)[0], f, i) for i, f in enumerate(ids, 1)]
    res = {"a": {"judgments_spent": 0, "new_found": 0, "found_ids": []},
           "b": {"judgments_spent": 0, "new_found": 0, "found_ids": []}}
    qa, qb = Query("a", "bm25", "x", 0, "gen0"), Query("b", "bm25", "y", 0, "gen0")
    for q, ids in ((qa, good), (qb, bad)):
        run._judge_all(run.ledger.top_unjudged(hit(ids), 2), q.query_id, 0, "search", res[q.query_id])
    run._allocate([(qa, hit(good), res["a"]), (qb, hit(bad), res["b"])], 20, 2, 0)
    spent = res["a"]["judgments_spent"] + res["b"]["judgments_spent"]
    ok &= check("allocation spends exactly the allowance, mostly on the query that finds",
                spent == 20 and res["a"]["judgments_spent"] > res["b"]["judgments_spent"],
                f"a={res['a']['judgments_spent']} b={res['b']['judgments_spent']}")
    run.finish()

    # population_size and bred_depth: 3 fresh queries a generation, each judged 20 deep
    print("population size and bred depth")
    tmp8 = fresh_dir()
    engine, labels, cfg, gen0 = make_setup(depth=10)
    cfg.update(population_size=3, bred_depth=20, elites_per_branch=0)
    run = EvolutionRun(engine, labels, engine.filing_ids, cfg, StubBreeder(seed=1),
                       tmp8, 400, "test question", seed=7, verbose=False)
    try:
        run.run(gen0)
    finally:
        run.finish()
    gens = [json.loads(l) for l in open(os.path.join(tmp8, "generations.jsonl"))]
    rows = [json.loads(l) for l in open(os.path.join(tmp8, "queries.jsonl"))
            if '"amplify"' not in l]
    ok &= check("gen0 keeps its 6, later generations run 3",
                len(gens[0]["population"]) == 6
                and all(len(g["population"]) == 3 for g in gens[1:]), str([len(g["population"]) for g in gens]))
    ok &= check("gen0 judged to judge_depth, bred queries to bred_depth",
                max(r["judgments_spent"] for r in rows if r["generation"] == 0) <= 10
                and max(r["judgments_spent"] for r in rows if r["generation"] > 0) > 10
                and all(r["judgments_spent"] <= 20 for r in rows))

    # history_in_prompt: the breeder sees every query run, with yields summed
    print("history in prompt")
    tmp9 = fresh_dir()
    engine, labels, cfg, gen0 = make_setup()
    cfg["history_in_prompt"] = True
    seen = []

    class Spy(StubBreeder):
        def breed(self, context, n):
            seen.append(context)
            return super().breed(context, n)

    run = EvolutionRun(engine, labels, engine.filing_ids, cfg, Spy(seed=1),
                       tmp9, 300, "test question", seed=7, verbose=False)
    try:
        run.run(gen0)
    finally:
        run.finish()
    rows = [json.loads(l) for l in open(os.path.join(tmp9, "queries.jsonl"))
            if '"amplify"' not in l]
    last = seen[-1]
    spent = sum(r["judgments_spent"] for r in rows if r["generation"] < len(seen))
    ok &= check("history sums every query's judgments up to the last breeding",
                sum(h["judgments_spent"] for h in last["history"]) == spent
                and sum(s for _f, s in last["branch_yield"].values()) == spent)
    prompt = build_prompt(last, 3)
    ok &= check("prompt shows the history and the per-branch yield only when asked",
                "EVERY QUERY RUN SO FAR" in prompt and "PER 100 JUDGED, BY BRANCH" in prompt
                and "EVERY QUERY RUN SO FAR" not in build_prompt(ctx, 3))

    # fuse_population: judge the population's consensus, credit the best-ranked query
    print("fused allocation")
    F = engine.filing_ids
    ranked = {"a": [F[2], F[1], F[3]], "b": [F[4], F[5], F[1]], "c": [F[6], F[7], F[1]]}

    class Scripted(FakeEngine):
        def search(self, branch, query, k=None):
            return [(self.chunks_of(f)[0], f, r) for r, f in enumerate(ranked[query], 1)]

    pop = [Query(q, "bm25", q, 0, "gen0") for q in ranked]
    judged = {}
    for mode, generation in (("all", 0), ("gen0", 1), ("gen0", 0)):
        tmp10 = fresh_dir()
        engine10, labels, cfg, _ = make_setup(depth=1)
        engine10 = Scripted()
        cfg["fuse_population"] = mode
        run = EvolutionRun(engine10, labels, engine10.filing_ids, cfg, StubBreeder(seed=1),
                           tmp10, 100, "test question", seed=7, verbose=False)
        res = run.run_population(pop, generation, {})
        judged[mode, generation] = ({f for f in F[:8] if run.ledger.judgment(f)},
                                    {q: r["judgments_spent"] for q, r in res.items()})
        run.finish()
        shutil.rmtree(tmp10, ignore_errors=True)
    ids, spent = judged["all", 0]
    ok &= check("fused: the filing all three rank 2nd-3rd is judged, within the same allowance",
                ids == {F[1], F[2], F[4]}, str(sorted(ids)))
    ok &= check("fused: each judgment is credited to the query that ranked it best",
                spent == {"a": 2, "b": 1, "c": 0}, str(spent))
    # credited nothing but still has unjudged results: a voter, not an exhausted query
    tmp11 = fresh_dir()
    _e, labels, cfg, _ = make_setup(depth=1)
    cfg["fuse_population"] = "all"
    run = EvolutionRun(Scripted(), labels, F, cfg, StubBreeder(seed=1), tmp11, 100,
                       "test question", seed=7, verbose=False)
    voters = [Query("a", "bm25", "a", 0, "gen0"), Query("c", "exact", "c", 0, "gen0")]
    res = run.run_population(voters, 0, {})
    elites, _dropped = run.select_elites(voters, res)
    ok &= check("fused: a query credited 0 with unjudged results left keeps its branch slot",
                res["c"]["judgments_spent"] == 0 and {q.query_id for q in elites} == {"a", "c"},
                f"c spent {res['c']['judgments_spent']}, elites {[q.query_id for q in elites]}")
    run.finish()
    shutil.rmtree(tmp11, ignore_errors=True)
    ok &= check("fuse_population=gen0 fuses generation 0 only",
                judged["gen0", 0][0] == ids and judged["gen0", 1][0] == {F[2], F[4], F[6]},
                str(sorted(judged["gen0", 1][0])))
    until = {}
    for limit in (0, 100):        # fuse_until: fused while fewer judgments than this are spent
        tmp12 = fresh_dir()
        _e, labels, cfg, _ = make_setup(depth=1)
        cfg["fuse_population"], cfg["fuse_until"] = "all", limit
        run = EvolutionRun(Scripted(), labels, F, cfg, StubBreeder(seed=1), tmp12, 100,
                           "test question", seed=7, verbose=False)
        run.run_population(pop, 1, {})
        until[limit] = {f for f in F[:8] if run.ledger.judgment(f)}
        run.finish()
        shutil.rmtree(tmp12, ignore_errors=True)
    ok &= check("fuse_until: fused below the limit, each query's own top at or past it",
                until[100] == ids and until[0] == {F[2], F[4], F[6]}, str(until))
    second = {}
    for mode in ("all", "archive"):   # gen 0 runs a; gen 1 runs only c
        tmp13 = fresh_dir()
        _e, labels, cfg, _ = make_setup(depth=1)
        cfg["fuse_population"] = mode
        run = EvolutionRun(Scripted(), labels, F, cfg, StubBreeder(seed=1), tmp13, 100,
                           "test question", seed=7, verbose=False)
        run.run_population([Query("a", "bm25", "a", 0, "gen0")], 0, {})
        res = run.run_population([Query("c", "exact", "c", 1, "bred")], 1, {})
        second[mode] = ({f for f in F[:8] if run.ledger.judgment(f)},
                        {q: r["judgments_spent"] for q, r in res.items()})
        run.finish()
        shutil.rmtree(tmp13, ignore_errors=True)
    ok &= check("archive: a retired query still votes (F1, ranked by a and c, beats c's own F6)",
                second["all"][0] == {F[2], F[6]} and second["archive"][0] == {F[2], F[1]},
                str(second))
    ok &= check("archive: the judgment is credited to the archived query that ranked it best",
                second["archive"][1] == {"c": 0, "a": 1}, str(second["archive"][1]))
    # Multi-chunk filings (SEC): fuse on each filing's POSITION among filings, as
    # baseline.py's RRF does, not on its best chunk's rank. F2 sits behind 5 chunks of F1
    # in "a" (chunk rank 6, position 2); F5 has no duplicate chunks ahead of it.
    chunks = {"a": [F[1]] * 5 + [F[2]], "b": [F[3], F[4], F[2]],
              "c": [F[6], F[5]], "d": [F[7], F[0], F[8], F[5]]}

    class MultiChunk(FakeEngine):
        def search(self, branch, query, k=None):
            return [(f"{f}-{r}", f, r) for r, f in enumerate(chunks[query], 1)]

    tmp14 = fresh_dir()
    _e, labels, cfg, _ = make_setup(depth=1)
    cfg["fuse_population"] = "all"
    run = EvolutionRun(MultiChunk(), labels, F, cfg, StubBreeder(seed=1), tmp14, 100,
                       "test question", seed=7, verbose=False)
    run.run_population([Query(q, "bm25", q, 0, "gen0") for q in chunks], 0, {})
    run.finish()
    first = json.loads(open(os.path.join(tmp14, "judgments.jsonl")).readline())["filing_id"]
    shutil.rmtree(tmp14, ignore_errors=True)
    ok &= check("fused: filings fuse on position among filings, not best-chunk rank",
                first == F[2], f"first judged {first}")

    for path in (tmp, tmp2, tmp3, tmp4, tmp5, tmp6, tmp7, tmp8, tmp9):
        shutil.rmtree(path, ignore_errors=True)
    print("\nALL PASS" if ok else "\nFAILURES ABOVE")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
