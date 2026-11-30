"""Offline tests for coverage_map and rethink_on_stall. No index, no API key, no spend.

Run from the project root:  .venv/bin/python scripts/test_coverage.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from breeder import SCHEMA, SEC, StubBreeder, build_prompt, schema_for  # noqa: E402
from evolve import EvolutionRun  # noqa: E402
from test_evolve import check, fresh_dir, make_setup  # noqa: E402


def run_once(extra_cfg, budget=200):
    tmp = fresh_dir()
    engine, labels, cfg, gen0 = make_setup()
    cfg.update(extra_cfg)
    run = EvolutionRun(engine, labels, engine.filing_ids, cfg, StubBreeder(seed=1), tmp,
                       budget, "test question", seed=7, verbose=False)
    try:
        run.run(gen0)
    finally:
        run.finish()
    return run, tmp


def rows(tmp, name):
    return [json.loads(line) for line in open(os.path.join(tmp, name))]


def main():
    ok = True
    print("coverage_map and rethink_on_stall, offline")

    # Off by default: nothing about the call changes.
    base = {"question": "Q", "elites": [], "dropped": [], "found_excerpts": ["a"],
            "rejected_excerpts": []}
    ok &= check("off: schema is the default object", schema_for(base) is SCHEMA)
    prompt = build_prompt(base, 3)
    ok &= check("off: prompt has no map, no stall note, the old last line",
                "SUB-TOPIC" not in prompt and "STALLING" not in prompt
                and prompt.endswith("naming what it reaches that the previous queries did not."))

    # The switches change only the prompt: with the stub breeder (whose queries do not
    # read the map) the runs judge exactly the same filings in the same order.
    _, t_off = run_once({})
    run_on, t_on = run_once({"coverage_map": True, "rethink_on_stall": True,
                             "stall_window": 1})
    same = ([(r["filing_id"], r["via"]) for r in rows(t_off, "judgments.jsonl")]
            == [(r["filing_id"], r["via"]) for r in rows(t_on, "judgments.jsonl")])
    ok &= check("on: same judgments as off with the stub breeder", same)
    ok &= check("off: no notes log", not os.path.exists(os.path.join(t_off, "breeder_notes.jsonl")))

    # Bookkeeping: every bred query is tagged, and the map's counts add up from the log.
    queries = rows(t_on, "queries.jsonl")
    bred = [q for q in queries if q["origin"] == "bred"]
    ok &= check("on: every bred query run carries a facet", bred and all(q.get("facet") for q in bred),
                f"{len(bred)} bred runs")
    ctx = run_on.build_context([], [], {}, [])
    sums = {}
    for q in bred:
        s = sums.setdefault(q["facet"].lower(), [set(), 0, 0])
        s[0].add(q["query_id"])
        s[1] += q["new_found"]
        s[2] += q["judgments_spent"]
    ok &= check("on: map counts match the query log",
                all([c["queries"], c["new_found"], c["judgments_spent"]] ==
                    [len(sums[c["facet"].lower()][0]), sums[c["facet"].lower()][1],
                     sums[c["facet"].lower()][2]] for c in ctx["coverage"] if c["queries"]))
    ok &= check("on: the map holds only names and judged counts",
                all(set(c) == {"facet", "queries", "new_found", "judgments_spent"}
                    for c in ctx["coverage"]))
    notes = rows(t_on, "breeder_notes.jsonl")
    ok &= check("on: one notes row per breeding step", len(notes) == len(run_on.generations) - 1
                or len(notes) == len(run_on.generations), f"{len(notes)} rows, "
                f"{len(run_on.generations)} generations")
    ok &= check("on: stalls logged with a diagnosis",
                all(n["diagnosis"] for n in notes if n["stall"]) and run_on.rethinks ==
                sum(1 for n in notes if n["stall"]), f"{run_on.rethinks} rethinks")

    # A run that stalls (ratio set so every eligible generation counts as a stall).
    run_st, t_st = run_once({"rethink_on_stall": True, "stall_window": 1, "stall_ratio": 99})
    notes = rows(t_st, "breeder_notes.jsonl")
    fired = [n["generation"] for n in notes if n["stall"]]
    ok &= check("forced stall: rethink fires, every second generation (cooldown)",
                len(fired) >= 2 and all(b - a == 2 for a, b in zip(fired, fired[1:])), str(fired))
    ok &= check("forced stall: each stalled call returned a diagnosis",
                all(n["diagnosis"] == "stub diagnosis" for n in notes if n["stall"])
                and all(n["diagnosis"] is None for n in notes if not n["stall"]))
    ok &= check("rethink alone: no map in the notes", all("facets" not in n for n in notes))

    # The stall rule itself.
    engine, labels, cfg, _ = make_setup()
    cfg["stall_window"] = 2
    r = EvolutionRun(engine, labels, engine.filing_ids, cfg, StubBreeder(), fresh_dir(), 10,
                     "q", verbose=False)
    r._fresh_yield = [(1, 10, 20), (2, 10, 20), (3, 2, 20), (4, 1, 20)]
    s = r.stall(5)
    ok &= check("stall: fires when fresh yield halves",
                s and round(s["recent"], 1) == 7.5 and round(s["earlier"], 1) == 50.0, str(s))
    r._last_rethink = 4
    ok &= check("stall: cooldown of window+1 generations", r.stall(6) is None and r.stall(7))
    r._last_rethink = None
    r._fresh_yield = [(1, 10, 20), (2, 10, 20), (3, 6, 20), (4, 5, 20)]
    ok &= check("stall: quiet when yield holds above half", r.stall(5) is None)
    r._fresh_yield = [(1, 10, 20), (2, 1, 20), (3, 1, 20)]
    ok &= check("stall: needs 2 x window generations of fresh queries", r.stall(4) is None)
    r.finish()

    # Schema and prompt when on.
    cov = dict(base, coverage=[])
    sch = schema_for(cov)
    ok &= check("schema: facets before queries, facet required on each query",
                list(sch["properties"]) == ["facets", "queries"]
                and "facet" in sch["properties"]["queries"]["items"]["required"]
                and "facet" not in SCHEMA["properties"]["queries"]["items"]["required"])
    st = dict(cov, stall={"window": 2, "recent": 3.0, "earlier": 21.0})
    ok &= check("schema: diagnosis first when stalled",
                list(schema_for(st)["properties"]) == ["diagnosis", "facets", "queries"])
    ok &= check("prompt: empty map asks for 8-15 sub-topics",
                "SUB-TOPIC MAP: none yet" in build_prompt(cov, 3, SEC))
    full = dict(cov, coverage=[{"facet": "beta-lactams", "queries": 2, "new_found": 9,
                                "judgments_spent": 50},
                               {"facet": "plant extracts", "queries": 0, "new_found": 0,
                                "judgments_spent": 0}])
    p = build_prompt(full, 3, SEC)
    ok &= check("prompt: map lists counts and untried sub-topics",
                "beta-lactams: 2 queries, 9 new in 50 judgments" in p
                and "plant extracts: no queries yet" in p and 'Tag each with "facet"' in p)
    p = build_prompt(st, 3, SEC)
    ok &= check("prompt: stall note shows both rates",
                "THE SEARCH IS STALLING" in p and "3.0 new relevant" in p and "21.0 per 100" in p)

    print("ALL PASS" if ok else "SOME TESTS FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
