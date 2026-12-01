"""Offline tests for the rewriter baseline. No index, no torch, no API key, no spend.

Run from the project root:  .venv/bin/python scripts/test_rewriter.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from breeder import StubBreeder  # noqa: E402
from evolve import EvolutionRun  # noqa: E402
from rewriter import RewriterRun, StubRewriter, build_rewrite_prompt  # noqa: E402
from test_evolve import WORDS, check, fresh_dir, make_setup  # noqa: E402
from breeder import BRANCHES  # noqa: E402


class CyclingWriter:
    """Varies its query every round, so a fake run reaches its budget."""

    name = "cycling"

    def __init__(self):
        self.i = 0

    def rewrite(self, context):
        self.i += 1
        out = []
        for j in range(context.get("n", 1)):
            i = self.i * 7 + j
            out.append({"branch": BRANCHES[i % 2],
                        "query": f"{WORDS[i % 12]} {WORDS[(i * 5 + 3) % 12]}",
                        "rationale": "test"})
        return out


def rewriter_once(tmp, budget, depth, amplify_every, writer=None, **kw):
    engine, labels, cfg, gen0 = make_setup(**kw)
    run = RewriterRun(engine, labels, engine.filing_ids, cfg, log_dir=tmp, budget=budget,
                      question_text="test question", seed=7, verbose=False,
                      writer=writer or StubRewriter(seed=1), round_depth=depth,
                      amplify_every=amplify_every)
    try:
        run.run(gen0)
    finally:
        run.finish()
    return run, labels


def rows(tmp, name):
    return [json.loads(line) for line in open(os.path.join(tmp, name))]


def main():
    ok = True
    print("rewriter baseline, offline")

    for depth, every in ((5, 15), (15, 15)):
        tmp = fresh_dir()
        run, labels = rewriter_once(tmp, budget=100, depth=depth, amplify_every=every,
                                    writer=CyclingWriter(), amplify_cap=4)
        judged = rows(tmp, "judgments.jsonl")
        queries = rows(tmp, "queries.jsonl")
        tag = f"depth {depth}"
        ok &= check(f"{tag}: runs to the budget, never past it", run.judge.used == 100,
                    f"{run.judge.used}/100")
        ok &= check(f"{tag}: one log row per judgment", len(judged) == run.judge.used)
        ok &= check(f"{tag}: no filing judged twice",
                    len({r["filing_id"] for r in judged}) == len(judged))
        found = sum(r["relevant"] for r in judged)
        ok &= check(f"{tag}: found matches labels",
                    found == sum(labels[r["filing_id"]] for r in judged) == len(run.ledger.found()))
        rewritten = [q for q in queries if q["origin"] == "rewritten"]
        ok &= check(f"{tag}: one query per round after round 0",
                    len(rewritten) == run.rounds, f"{len(rewritten)} vs {run.rounds}")
        ok &= check(f"{tag}: each rewrite judges at most {depth}",
                    all(q["judgments_spent"] <= depth for q in rewritten))
        amps = [q for q in queries if q["branch"] == "amplify" and q["generation"] > 0]
        search_spent = sum(q["judgments_spent"] for q in rewritten)
        ok &= check(f"{tag}: amplify fires once per {every} search judgments",
                    len(amps) >= 1 and abs(len(amps) - search_spent // every) <= 1,
                    f"{len(amps)} amplify steps over {search_spent} search judgments")
        ok &= check(f"{tag}: amplify respects its cap",
                    all(q["judgments_spent"] <= 4 for q in amps))
        ok &= check(f"{tag}: history covers every query",
                    len(run.history) == len([q for q in queries if q["branch"] != "amplify"]))

    # The call cap: the writer is asked exactly max_calls times, then past queries replay.
    tmp = fresh_dir()
    writer = CyclingWriter()
    engine, labels, cfg, gen0 = make_setup(amplify_cap=4)
    run = RewriterRun(engine, labels, engine.filing_ids, cfg, log_dir=tmp, budget=100,
                      question_text="test question", seed=7, verbose=False, writer=writer,
                      round_depth=5, amplify_every=15, max_calls=3)
    try:
        run.run(gen0)
    finally:
        run.finish()
    queries = rows(tmp, "queries.jsonl")
    judged = rows(tmp, "judgments.jsonl")
    replayed = [q for q in queries if q["origin"] == "replayed"]
    earlier = {(q["branch"], q["query"].strip().lower()) for q in queries
               if q["origin"] in ("gen0", "rewritten")}
    ok &= check("cap: writer asked exactly max_calls times",
                writer.i == run.writer_calls == 3, f"{writer.i} calls")
    ok &= check("cap: replays happen after the cap", len(replayed) > 0,
                f"{len(replayed)} replays")
    ok &= check("cap: every replay repeats an earlier query",
                all((q["branch"], q["query"].strip().lower()) in earlier for q in replayed))
    ok &= check("cap: still spends the budget, or stops only when every query is dry",
                run.judge.used == 100 or run._replay() is None, f"{run.judge.used}/100")
    ok &= check("cap: no filing judged twice",
                len({r["filing_id"] for r in judged}) == len(judged))
    run.history = [{"round": 1, "branch": "bm25", "query": "a", "new_found": 1,
                    "judgments_spent": 5},
                   {"round": 2, "branch": "exact", "query": "b", "new_found": 4,
                    "judgments_spent": 5},
                   {"round": 3, "branch": "exact", "query": "B ", "new_found": 0,
                    "judgments_spent": 0}]
    ok &= check("cap: replay picks the best live query, skipping dried-up ones",
                [c["query"] for c in run._replay(2)] == ["a"])

    # Several queries per call: k queries a round, each judged to round_depth / k.
    tmp = fresh_dir()
    writer = CyclingWriter()
    engine, labels, cfg, gen0 = make_setup(amplify_cap=4)
    run = RewriterRun(engine, labels, engine.filing_ids, cfg, log_dir=tmp, budget=120,
                      question_text="test question", seed=7, verbose=False, writer=writer,
                      round_depth=15, amplify_every=15, max_calls=2, queries_per_call=3)
    try:
        run.run(gen0)
    finally:
        run.finish()
    queries = rows(tmp, "queries.jsonl")
    judged = rows(tmp, "judgments.jsonl")
    written = [q for q in queries if q["origin"] == "rewritten"]
    replayed = [q for q in queries if q["origin"] == "replayed"]
    ok &= check("k=3: writer asked exactly max_calls times", writer.i == 2, f"{writer.i}")
    ok &= check("k=3: three queries per call", len(written) == 6, f"{len(written)} written")
    ok &= check("k=3: each query judges at most round_depth / k",
                all(q["judgments_spent"] <= 5 for q in written + replayed))
    ok &= check("k=3: replay rounds run up to k queries",
                all(len([q for q in replayed if q["generation"] == g]) <= 3
                    for g in {q["generation"] for q in replayed}) and len(replayed) > 0)
    ok &= check("k=3: no filing judged twice",
                len({r["filing_id"] for r in judged}) == len(judged))
    ok &= check("k=3: budget spent, or every query dry",
                run.judge.used == 120 or not run._replay(3), f"{run.judge.used}/120")
    ctx3 = {"question": "Q", "depth": 50, "n": 3, "found_excerpts": [], "rejected_excerpts": [],
            "history": []}
    ok &= check("k=3: prompt asks for 3 queries", "exactly 3 different queries"
                in build_rewrite_prompt(ctx3))
    ctx1 = dict(ctx3, n=1)
    ok &= check("k=1: prompt wording unchanged", "Write exactly 1 query for the next round"
                in build_rewrite_prompt(ctx1) and "HOW YOUR QUERY IS USED" in
                build_rewrite_prompt(ctx1))

    # Archive fusion: retired queries vote, but stay out of the prompt and vote once.
    tmp = fresh_dir()
    engine, labels, cfg, gen0 = make_setup(amplify_cap=4)
    cfg["fuse_population"] = "archive"
    run = RewriterRun(engine, labels, engine.filing_ids, cfg, log_dir=tmp, budget=120,
                      question_text="test question", seed=7, verbose=False,
                      writer=CyclingWriter(), round_depth=15, amplify_every=15, max_calls=2,
                      queries_per_call=3)
    try:
        run.run(gen0)
    finally:
        run.finish()
    queries = rows(tmp, "queries.jsonl")
    judged = rows(tmp, "judgments.jsonl")
    live = {(q["generation"], q["query"]) for q in queries if not q.get("archived")}
    ok &= check("archive: retired queries vote in later rounds",
                any(q.get("archived") for q in queries))
    written = [q for q in queries if not q.get("archived") and q["origin"] != "amplify"]
    ok &= check("archive: prompt history is one row per live query, as without archive",
                len(run.history) == len(written)
                and all((h["round"], h["query"]) in live for h in run.history),
                f"{len(run.history)} history rows, {len(written)} live queries")
    voters = [(q.branch, q.text) for q, _hits in run._archive.values()]
    ok &= check("archive: a replayed query votes once", len(voters) == len(set(voters)),
                f"{len(voters)} voters, {len(set(voters))} distinct")
    ok &= check("archive: no filing judged twice",
                len({r["filing_id"] for r in judged}) == len(judged))

    # Round 0 must be evolution's generation 0, judgment for judgment.
    tmp_e, tmp_r = fresh_dir(), fresh_dir()
    engine, labels, cfg, gen0 = make_setup()
    evo = EvolutionRun(engine, labels, engine.filing_ids, cfg, StubBreeder(seed=1),
                       tmp_e, 300, "test question", seed=7, verbose=False)
    try:
        evo.run(gen0, max_generations=1)
    finally:
        evo.finish()
    run, _ = rewriter_once(tmp_r, budget=300, depth=10, amplify_every=60)
    # the stub fallback must also work, since a failed API call uses it
    ok &= check("stub writer runs", run.rounds > 0, f"{run.rounds} rounds")
    e_rows = [(r["filing_id"], r["via"]) for r in rows(tmp_e, "judgments.jsonl")]
    r_rows = [(r["filing_id"], r["via"]) for r in rows(tmp_r, "judgments.jsonl")
              if r["generation"] == 0]
    ok &= check("round 0 is identical to evolution's generation 0",
                e_rows == r_rows, f"{len(e_rows)} judgments each")

    # The prompt carries the full history and the depth.
    ctx = {"question": "Q", "depth": 25, "found_excerpts": ["a"], "rejected_excerpts": [],
           "history": [{"round": i, "branch": "bm25", "query": f"q{i}", "new_found": i,
                        "judgments_spent": 25} for i in range(40)]}
    prompt = build_rewrite_prompt(ctx)
    ok &= check("prompt lists every past query", all(f"'q{i}'" in prompt for i in range(40)))
    ok &= check("prompt states the judging depth", "top 25" in prompt)

    print("ALL PASS" if ok else "SOME TESTS FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
