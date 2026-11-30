"""Does breeding explore or re-rank on PubMed? Free: re-runs only the gen0 searches.

    .venv/bin/python eval/explore_vs_rerank.py

For each run: the relevant abstracts it found within 4,000 judgments that static RRF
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
from paired_ci import QUESTIONS, RUNS, runs_of  # noqa: E402

CONFIG = "collections/pubmed/config.json"
ARMS = ("haiku_ctl", "rw3")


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


def main():
    cfg = json.load(open(CONFIG))
    engine = SearchEngine(cfg)
    relevant = dict.fromkeys(QUESTIONS, 0)
    for line in open(cfg["labels_path"]):
        labels = json.loads(line)["labels"]
        for q in QUESTIONS:
            relevant[q] += labels[q]["answer"]
    totals = {arm: [0, 0, 0, 0, 0] for arm in ARMS}   # runs, extra, reachable, new, new via amplify
    print("| question | answer set | in gen0 pool | arm | runs | extra over RRF | reachable | new | new found by amplify |")
    print("|---|---:|---:|---|---:|---:|---:|---:|---:|")
    for q in QUESTIONS:
        gen0 = json.load(open(f"collections/pubmed/gen0_{q}.json"))
        pool = {fid for g in gen0 for _, fid, _ in engine.search(g["branch"], g["query"], cfg["search_k"])}
        rrf_found = {f for f, rel, _ in judged(f"cmp_rrf_gen0_{q}") if rel}
        answers_in_pool = sum(1 for line in open(cfg["labels_path"])
                              if (r := json.loads(line))["labels"][q]["answer"] and r["filing_id"] in pool)
        for arm in ARMS:
            rows = [judged(r) for r in runs_of(arm, q).values()]
            rows = [r for r in rows if r]
            if not rows:
                continue
            ext = reach = new = new_amp = 0
            for log in rows:
                found = {f for f, rel, _ in log if rel}
                a, b = split(found, rrf_found, pool)
                ext += a + b; reach += a; new += b
                new_amp += sum(1 for f, rel, via in log
                               if rel and via == "amplify" and f not in rrf_found and f not in pool)
            t = totals[arm]
            t[0] += len(rows); t[1] += ext; t[2] += reach; t[3] += new; t[4] += new_amp
            n = len(rows)
            print(f"| {q} | {relevant[q]:,} | {100 * answers_in_pool / relevant[q]:.0f}% | {arm} | {n} | "
                  f"{ext / n:.0f} | {100 * reach / max(ext, 1):.0f}% | {100 * new / max(ext, 1):.0f}% | "
                  f"{100 * new_amp / max(new, 1):.0f}% |", flush=True)
    for arm, (n, ext, reach, new, new_amp) in totals.items():
        print(f"\n{arm}: {n} runs, {ext / n:.0f} extra finds per run; {100 * reach / ext:.0f}% reachable "
              f"from gen0, {100 * new / ext:.0f}% new territory ({100 * new_amp / max(new, 1):.0f}% of "
              f"that found by amplify)")


if __name__ == "__main__":
    main()
