"""Lane A, T1 on PubMed: evolution vs the two rewriter baselines, Haiku breeder.

4 questions x 3 seeds x 3 arms. The RRF baseline is separate (baseline.py, free).
Runs `--workers` at a time, skips any run directory that already exists, and stops
launching new runs once the summed writer/breeder cost passes --max-dollars.

    .venv/bin/python -u eval/run_t1_pubmed.py --workers 3
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

PY = ".venv/bin/python"
CONFIG = "collections/pubmed/config.json"
QUESTIONS = ["antibacterials", "water_pollutants", "susceptibility_testing",
             "combination_chemo"]
# Sid's 6 added questions (RESULTS_endterm_stage1.md); their labels need the 10-question
# key, so pass --labels with a labels file built under it.
ADDED = ["antivirals", "hypoglycemics", "kinase_inhibitors", "adherence", "health_kap",
         "postop_complications"]
SEEDS = [1, 2, 3]
MODEL = "claude-haiku-5-5"
ARMS = {
    "evo": ["run_evolution.py"],
    "rw150": ["rewriter.py", "--round-depth", "150"],
    "rw25": ["rewriter.py", "--round-depth", "25"],
    # Rewriter 150 with the same number of LLM calls as the matching evolution run.
    "rw150c": ["rewriter.py", "--round-depth", "150"],
    # Same, but 3 queries per call (50 judged each), like evolution's 3 new per generation.
    "rw150x3c": ["rewriter.py", "--round-depth", "150", "--queries-per-call", "3"],
    # T2: the 3 survivors are the best 3 overall instead of the best 1 per method.
    "evoG": ["run_evolution.py", "--elite-mode", "global", "--elites-per-branch", "3"],
    # RAAC-inspired (arXiv 2608.15191): Sid's history prompt plus a sub-topic map and a
    # diagnose-and-pivot prompt when fresh queries' yield halves.
    "covr": ["run_evolution.py", "--history-in-prompt", "--coverage-map", "--rethink-on-stall"],
    # T2: score by precision over the query's own top k instead of new finds per judgment.
    "raw": ["run_evolution.py", "--fitness-mode", "raw"],
    # T2: population vs generations, 12 per generation after gen0 (~half the generations).
    "p12": ["run_evolution.py", "--population-size", "12"],
}
CAPPED = {"rw150c", "rw150x3c"}  # writer calls capped at the matching evolution run's
DEFAULT_ARMS = ["evo", "rw150", "rw25"]


def evo_calls(question, seed):
    path = os.path.join("eval", "runs", run_id("evo", question, seed), "summary.json")
    return json.load(open(path))["breeding_cost"]["calls"]
lock = threading.Lock()


def say(msg):
    with lock:
        print(msg, flush=True)


def run_id(arm, question, seed):
    return f"pubmed_{arm}_haiku_{question}_s{seed}"


def spent():
    total = 0.0
    for path in glob.glob("eval/runs/pubmed_*_haiku_*/summary.json"):
        total += json.load(open(path))["breeding_cost"]["dollars"]
    return total


def one(arm, question, seed, max_dollars, labels=None):
    rid = run_id(arm, question, seed)
    if os.path.exists(os.path.join("eval", "runs", rid)):
        say(f"skip  {rid} (exists)")
        return
    if spent() > max_dollars:
        say(f"STOP  {rid} not started: spend ${spent():.2f} > ${max_dollars:.2f}")
        return
    cmd = [PY, "-u", *ARMS[arm], "--config", CONFIG, "--question", question,
           "--gen0", f"collections/pubmed/gen0_{question}.json", "--seed", str(seed),
           "--breeder-model", MODEL, "--run-id", rid]
    if labels:
        cmd += ["--labels", labels]
    if arm in CAPPED:
        cmd += ["--max-calls", str(evo_calls(question, seed))]
    say(f"start {rid}" + (f" (max {cmd[-1]} calls)" if arm in CAPPED else ""))
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    next_mark, tail = 1000, []
    for line in proc.stdout:
        tail = (tail + [line.rstrip()])[-15:]
        if "found total" in line or " judged, " in line:
            n = _judged_so_far(rid)
            if n >= next_mark:
                found = re.findall(r"(\d+) found", line)
                say(f"  {rid}: {n} judged, {found[-1] if found else '?'} found")
                next_mark = (n // 1000 + 1) * 1000
        if "failed" in line or "Traceback" in line or "Error" in line:
            say(f"  {rid}: {line.rstrip()}")
    proc.wait()
    if proc.returncode != 0:
        say(f"FAIL  {rid} exit {proc.returncode}\n" + "\n".join(tail))
        return
    s = json.load(open(os.path.join("eval", "runs", rid, "summary.json")))
    c = s["breeding_cost"]
    say(f"done  {rid}: {s['found']}/{s['relevant_in_scope']} found "
        f"(recall {s['recall']:.3f}), {c['calls']} calls ${c['dollars']:.4f}, "
        f"{s.get('breeder_fallbacks', 0)} fallbacks | total spend ${spent():.3f}")


def _judged_so_far(rid):
    path = os.path.join("eval", "runs", rid, "judgments.jsonl")
    try:
        return sum(1 for _ in open(path))
    except OSError:
        return 0


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--max-dollars", type=float, default=5.0)
    p.add_argument("--arms", nargs="+", choices=list(ARMS), default=DEFAULT_ARMS)
    p.add_argument("--questions", nargs="+", choices=QUESTIONS + ADDED + ["all"],
                   default=QUESTIONS)
    p.add_argument("--labels", help="labels file (needed for the added questions)")
    args = p.parse_args()
    if "all" in args.questions:
        args.questions = QUESTIONS + ADDED

    # The two rewriters on antibacterials first, next to the evolution run already done.
    jobs = [j for j in (("rw150", "antibacterials", 1), ("rw25", "antibacterials", 1))
            if j[0] in args.arms]
    jobs = [j for j in jobs if j[1] in args.questions]
    for question in args.questions:
        for seed in SEEDS:
            for arm in args.arms:
                if (arm, question, seed) not in jobs:
                    jobs.append((arm, question, seed))
    say(f"{len(jobs)} runs queued, {args.workers} at a time, stop above "
        f"${args.max_dollars:.2f}; spend so far ${spent():.3f}")
    with ThreadPoolExecutor(args.workers) as pool:
        list(pool.map(lambda j: one(*j, args.max_dollars, args.labels), jobs))
    say(f"ALL DONE. total spend ${spent():.3f}")


if __name__ == "__main__":
    sys.exit(main())
