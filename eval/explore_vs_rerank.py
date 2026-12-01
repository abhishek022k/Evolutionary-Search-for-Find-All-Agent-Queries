"""Does breeding explore or re-rank? Free: re-runs only the gen0 searches.

    .venv/bin/python eval/explore_vs_rerank.py            # PubMed, 10 questions
    .venv/bin/python eval/explore_vs_rerank.py sec        # SEC, stay_home_boom, seeds 1-10

For each run: the relevant documents it found within its budget that static RRF
(gen0 fused, judged top-down, same budget) did not. Each such "extra" find is either
reachable (in some gen0 query's top `search_k` results, so RRF merely ranked it too
low) or new territory (no gen0 query reached it). TRQA's version of this found 109 of
110 extras reachable (eval/RESULTS_trqa_static_gen0.md): breeding re-ranked.
"""
import json
import os
import sys

sys.path[:0] = [".", "eval"]
from search import SearchEngine  # noqa: E402  (before anything that imports torch)
from judge import load_labels  # noqa: E402
from paired_ci import QUESTIONS, RUNS, runs_of  # noqa: E402

PRESETS = {
    "pubmed": {"config": "collections/pubmed/config.json", "questions": QUESTIONS,
               "gen0": "collections/pubmed/gen0_{q}.json", "rrf": "cmp_rrf_gen0_{q}",
               "arms": {"evolution": lambda q: runs_of("haiku_ctl", q).values(),
                        "rw3": lambda q: runs_of("rw3", q).values()}},
    "sec": {"config": "collections/sec/config.json", "questions": ("stay_home_boom",),
            "gen0": "collections/sec/gen0.json", "rrf": "sec_rrf_gen0",
            "arms": {"evolution": lambda q: [f"lb_sec_ctl_s{s}" for s in range(1, 11)],
                     "rw3": lambda q: [f"lb_sec_rw3_s{s}" for s in range(1, 11)]}},
}


def judged(run):
    """[(filing_id, relevant, via)] in judgment order, or None if the run has no log."""
    path = os.path.join(RUNS, run, "judgments.jsonl")
    if not os.path.exists(path):
        return None
    return [(r["filing_id"], r["relevant"], r["via"]) for r in map(json.loads, open(path))]


def split(found, rrf_found, pool):
    """Extra finds over RRF -> (reachable from gen0, new territory)."""
    extra = found - rrf_found
    return len(extra & pool), len(extra - pool)


assert split({1, 2, 3, 4}, {1}, {2, 3}) == (2, 1)


def main(preset):
    p = PRESETS[preset]
    cfg = json.load(open(p["config"]))
    engine = SearchEngine(cfg)
    totals = {arm: [0, 0, 0, 0, 0] for arm in p["arms"]}   # runs, extra, reachable, new, new via amplify
    print("| question | answer set | in gen0 pool | arm | runs | extra over RRF | reachable | new | new found by amplify |")
    print("|---|---:|---:|---|---:|---:|---:|---:|---:|")
    for q in p["questions"]:
        rel = {f for f, v in load_labels(cfg["labels_path"], q).items() if v is True or v == 1}
        gen0 = json.load(open(p["gen0"].format(q=q)))
        pool = {fid for g in gen0 for _, fid, _ in engine.search(g["branch"], g["query"], cfg["search_k"])}
        rrf_found = {f for f, ok, _ in judged(p["rrf"].format(q=q)) if ok}
        for arm, runs in p["arms"].items():
            rows = [log for log in map(judged, runs(q)) if log]
            if not rows:
                continue
            ext = reach = new = new_amp = 0
            for log in rows:
                found = {f for f, ok, _ in log if ok}
                a, b = split(found, rrf_found, pool)
                ext += a + b; reach += a; new += b
                new_amp += sum(1 for f, ok, via in log
                               if ok and via == "amplify" and f not in rrf_found and f not in pool)
            t = totals[arm]
            t[0] += len(rows); t[1] += ext; t[2] += reach; t[3] += new; t[4] += new_amp
            n = len(rows)
            print(f"| {q} | {len(rel):,} | {100 * len(rel & pool) / len(rel):.0f}% | {arm} | {n} | "
                  f"{ext / n:.0f} | {100 * reach / max(ext, 1):.0f}% | {100 * new / max(ext, 1):.0f}% | "
                  f"{100 * new_amp / max(new, 1):.0f}% |", flush=True)
    for arm, (n, ext, reach, new, new_amp) in totals.items():
        if n:
            print(f"\n{arm}: {n} runs, {ext / n:.1f} extra finds per run; {100 * reach / max(ext, 1):.0f}% "
                  f"reachable from gen0, {100 * new / max(ext, 1):.0f}% new territory "
                  f"({100 * new_amp / max(new, 1):.0f}% of that found by amplify)")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "pubmed")
