"""Free analysis of the T1 PubMed runs: no API calls, reads only eval/runs.

1. Which search method each arm spent its judgments on, and what each one found.
2. Found-vs-judgments curves (F1), mean and range over seeds.

    .venv/bin/python eval/analyze_t1_pubmed.py
Writes eval/results/t1_pubmed_curves.json and prints the tables.
"""
import glob
import json
import os
import statistics

QUESTIONS = ["antibacterials", "water_pollutants", "susceptibility_testing",
             "combination_chemo"]
ARMS = {"rrf": "RRF", "evo": "evolution", "evoG": "evo global",
        "rw150c": "rw150 cap x1", "rw150x3c": "rw150 cap x3",
        "rw150": "rewriter 150", "rw25": "rewriter 25"}
METHODS = ["bm25", "embedding", "exact", "amplify"]
STEP = 100
BUDGET = 4000


def load(path):
    return [json.loads(line) for line in open(path)]


def run_dirs(arm, question):
    if arm == "rrf":
        d = f"eval/runs/pubmed_baseline_hybrid_{question}"
        return [d] if os.path.isdir(d) else []
    dirs = sorted(glob.glob(f"eval/runs/pubmed_{arm}_haiku_{question}_s*"))
    return [d for d in dirs if os.path.exists(os.path.join(d, "summary.json"))]


def curve(judgments):
    found, out = 0, []
    for i, j in enumerate(judgments, 1):
        found += bool(j["relevant"])
        if i % STEP == 0:
            out.append(found)
    return out


def method_mix(run_dir):
    """Judgments and finds per search method, amplify counted as its own method."""
    branch = {q["query_id"]: q["branch"] for q in load(os.path.join(run_dir, "queries.jsonl"))}
    spent = {m: 0 for m in METHODS}
    found = {m: 0 for m in METHODS}
    for j in load(os.path.join(run_dir, "judgments.jsonl")):
        m = "amplify" if j["via"] == "amplify" else branch[j["query_id"]]
        spent[m] += 1
        found[m] += bool(j["relevant"])
    distinct = {m: len({q["query"].strip().lower() for q in
                        load(os.path.join(run_dir, "queries.jsonl")) if q["branch"] == m})
                for m in METHODS if m != "amplify"}
    return spent, found, distinct


def main():
    curves = {}
    for question in QUESTIONS:
        print(f"\n=== {question} ===")
        print(f"{'arm':<13} {'seeds':>5}  {'judgments by method (bm25/emb/exact/amp)':<42} "
              f"{'finds by method':<26} {'yield per judgment':<26} distinct queries")
        curves[question] = {}
        for arm, name in ARMS.items():
            dirs = run_dirs(arm, question)
            if not dirs:
                continue
            cs = [curve(load(os.path.join(d, "judgments.jsonl"))) for d in dirs]
            n = min(len(c) for c in cs)
            curves[question][arm] = {
                "judgments": [STEP * (i + 1) for i in range(n)],
                "mean": [statistics.mean(c[i] for c in cs) for i in range(n)],
                "min": [min(c[i] for c in cs) for i in range(n)],
                "max": [max(c[i] for c in cs) for i in range(n)],
                "seeds": len(dirs),
            }
            if arm == "rrf":
                print(f"{name:<13} {len(dirs):>5}  (one fused list, no per-method split)")
                continue
            mixes = [method_mix(d) for d in dirs]
            sp = {m: statistics.mean(x[0][m] for x in mixes) for m in METHODS}
            fd = {m: statistics.mean(x[1][m] for x in mixes) for m in METHODS}
            dq = {m: statistics.mean(x[2][m] for x in mixes) for m in METHODS if m != "amplify"}
            tot = sum(sp.values())
            pct = "/".join(f"{100 * sp[m] / tot:.0f}%" for m in METHODS)
            fds = "/".join(f"{fd[m]:.0f}" for m in METHODS)
            yld = "/".join(f"{fd[m] / sp[m]:.2f}" if sp[m] else "-" for m in METHODS)
            dqs = "/".join(f"{dq[m]:.0f}" for m in ("bm25", "embedding", "exact"))
            print(f"{name:<13} {len(dirs):>5}  {pct:<42} {fds:<26} {yld:<26} {dqs}")
        print("found at judgments:      500   1000   2000   3000   4000")
        for arm, c in curves[question].items():
            pts = [c["mean"][k // STEP - 1] for k in (500, 1000, 2000, 3000, 4000)
                   if k // STEP <= len(c["mean"])]
            print(f"  {ARMS[arm]:<20} " + " ".join(f"{p:>6.0f}" for p in pts))

    os.makedirs("eval/results", exist_ok=True)
    with open("eval/results/t1_pubmed_curves.json", "w") as f:
        json.dump(curves, f)
    print("\ncurves written to eval/results/t1_pubmed_curves.json")


if __name__ == "__main__":
    main()
