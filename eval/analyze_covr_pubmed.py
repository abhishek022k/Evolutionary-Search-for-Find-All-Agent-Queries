"""Free analysis of the RAAC-inspired arm (history + coverage map + rethink on stall).

Compares it with evolution and with Sid's evolution + history on one question, then
looks inside: which sub-topics got queries, and what the queries written at a stall
found on their first run against fresh queries written just before.

    .venv/bin/python eval/analyze_covr_pubmed.py [question]
"""
import glob
import json
import os
import statistics
import sys

MARKS = (500, 1000, 2000, 3000, 4000)
RELEVANT = {"antibacterials": 1841, "water_pollutants": 597,
            "susceptibility_testing": 592, "combination_chemo": 451}


def load(path):
    return [json.loads(line) for line in open(path)]


def dirs(arm, q):
    return [d for d in sorted(glob.glob(f"eval/runs/pubmed_{arm}_haiku_{q}_s*"))
            if os.path.exists(os.path.join(d, "summary.json"))]


def at_marks(run_dir):
    found, out = 0, {}
    for i, j in enumerate(load(os.path.join(run_dir, "judgments.jsonl")), 1):
        found += bool(j["relevant"])
        if i in MARKS:
            out[i] = found
    return out


def first_runs(queries):
    """query_id -> its first search row (the generation it was born in)."""
    out = {}
    for r in queries:
        if r["branch"] != "amplify" and r["query_id"] not in out:
            out[r["query_id"]] = r
    return out


def main():
    q = sys.argv[1] if len(sys.argv) > 1 else "antibacterials"
    total = RELEVANT[q]
    print(f"=== {q} ({total} relevant) ===\n")
    print(f"{'arm':<28} " + " ".join(f"{m:>6}" for m in MARKS) + "   found at 4,000 by seed")
    for arm, name in (("evo", "evolution"), ("hist", "evolution + history (Sid)"),
                      ("covr", "history + map + rethink")):
        ds = dirs(arm, q)
        if not ds:
            continue
        finals = [json.load(open(os.path.join(d, "summary.json")))["found"] for d in ds]
        if all(os.path.exists(os.path.join(d, "judgments.jsonl")) for d in ds):
            marks = [at_marks(d) for d in ds]
            cells = [f"{100 * statistics.mean(m[k] for m in marks) / total:>6.1f}" for k in MARKS]
        else:  # Sid's per-judgment logs are on his machine; only the end point is here
            cells = [f"{'-':>6}"] * 4 + [f"{100 * statistics.mean(finals) / total:>6.1f}"]
        print(f"{name:<28} " + " ".join(cells) + f"   {finals} mean {statistics.mean(finals):.0f}")

    for d in dirs("covr", q):
        queries = load(os.path.join(d, "queries.jsonl"))
        notes = load(os.path.join(d, "breeder_notes.jsonl"))
        summ = json.load(open(os.path.join(d, "summary.json")))
        print(f"\n--- {os.path.basename(d)}: {summ['found']} found, "
              f"{summ['breeding_cost']['calls']} calls, ${summ['breeding_cost']['dollars']:.4f}, "
              f"{summ.get('breeder_fallbacks', 0)} fallbacks, {summ.get('rethinks', 0)} rethinks")
        spent = {}
        for r in queries:
            b = r["branch"]
            s = spent.setdefault(b, [0, 0])
            s[0] += r["judgments_spent"]
            s[1] += r["new_found"]
        tot = sum(v[0] for v in spent.values())
        print("  judgments by branch: " + ", ".join(
            f"{b} {100 * v[0] / tot:.0f}% ({100 * v[1] / v[0]:.0f}/100)" if v[0] else f"{b} 0%"
            for b, v in sorted(spent.items())))

        facets = notes[-1]["facets"] if notes and "facets" in notes[-1] else []
        by_facet = {}
        for r in queries:
            if r.get("facet"):
                f = by_facet.setdefault(r["facet"].lower(), [set(), 0, 0])
                f[0].add(r["query_id"])
                f[1] += r["new_found"]
                f[2] += r["judgments_spent"]
        used = sum(1 for f in facets if f.lower() in by_facet)
        print(f"  sub-topics in the final map: {len(facets)}; with at least one query: {used}")
        for name, (ids, nf, sp) in sorted(by_facet.items(), key=lambda kv: -kv[1][1])[:8]:
            print(f"    {nf:>4} new in {sp:>4} ({len(ids)} queries)  {name[:80]}")
        never = [f for f in facets if f.lower() not in by_facet]
        if never:
            print(f"  never queried: {'; '.join(n[:50] for n in never[:6])}"
                  + (" ..." if len(never) > 6 else ""))

        # Fresh queries' first runs: those written at a stall against those just before.
        first = first_runs(queries)
        stall_gens = [n["generation"] for n in notes if n["stall"]]
        born = {}
        for qid, r in first.items():
            if r["origin"] == "bred":
                born.setdefault(r["generation"], []).append(r)
        def rate(rows):
            sp = sum(r["judgments_spent"] for r in rows)
            return (100 * sum(r["new_found"] for r in rows) / sp, sp) if sp else (0.0, 0)
        at = [r for g in stall_gens for r in born.get(g + 1, [])]
        before = [r for g in stall_gens for gg in (g - 1, g) for r in born.get(gg, [])]
        after = [r for g in stall_gens for gg in (g + 2, g + 3) for r in born.get(gg, [])]
        if stall_gens:
            print(f"  stalls at generations {stall_gens}")
            for label, rows in (("2 gens before", before), ("written at the stall", at),
                                ("2 gens after", after)):
                y, sp = rate(rows)
                print(f"    fresh queries {label:<22} {y:5.1f} new/100 over {sp} judgments")
            for n in notes:
                if n["stall"] and n.get("diagnosis"):
                    print(f"    gen {n['generation']} diagnosis: {n['diagnosis'][:240]}")


if __name__ == "__main__":
    main()
