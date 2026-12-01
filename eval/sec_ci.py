"""Paired comparisons on SEC (one question, stay_home_boom): seeds are the units.

    .venv/bin/python eval/sec_ci.py                 # every comparison below
    .venv/bin/python eval/sec_ci.py rw3 evolution   # one, A minus B

Recall (of 129) at each budget from judgments.jsonl; pairs by seed; an arm with one run
(RRF) pairs with every seed. 95% bootstrap over seeds and an exact sign-flip test over
seeds (10 seeds: floor 2/1024; 5 seeds: 2/32 = 0.0625). One question: these are seed-level intervals, not
question-level ones.
"""
import json
import os
import statistics as st
import sys

sys.path.insert(0, "eval")
from paired_ci import RUNS, cluster_ci, sign_flip_p  # noqa: E402

SEEDS = list(range(1, 11)) + list(range(4001, 4006))   # Haiku 1-10; Sonnet and midterm 4001-4005
BUDGETS = (100, 200, 300, 500, 750, 1000)
RELEVANT = 129
ARMS = {"rrf": "sec_rrf_gen0", "evolution": "lb_sec_ctl_s{s}", "rw3": "lb_sec_rw3_s{s}",
        "fuse_all": "lb_sec_fuse_all_s{s}", "archive": "lb_sec_archive_s{s}",
        "sonnet_midterm": "v4_sonnet_s{s}", "opus_midterm": "v4_opus_s{s}",       # default loop, Nov 4 code
        "archive_sonnet": "lb_sec_archive_sonnet_s{s}", "rw3_sonnet": "lb_sec_rw3_sonnet_s{s}",
        "rw3archive": "lb_sec_rw3archive_s{s}", "rw3archive_sonnet": "lb_sec_rw3archive_sonnet_s{s}"}
COMPARISONS = (("evolution", "rrf"), ("rw3", "rrf"), ("rw3", "evolution"),
               ("fuse_all", "evolution"), ("archive", "evolution"), ("archive", "fuse_all"),
               ("archive", "rw3"), ("archive_sonnet", "sonnet_midterm"), ("rw3_sonnet", "sonnet_midterm"),
               ("archive_sonnet", "rw3_sonnet"), ("archive_sonnet", "rrf"), ("rw3_sonnet", "rrf"),
               ("rw3archive", "rw3"), ("rw3archive", "archive"), ("rw3archive", "evolution"),
               ("rw3archive_sonnet", "rw3_sonnet"), ("rw3archive_sonnet", "archive_sonnet"),
               ("rw3archive_sonnet", "sonnet_midterm"))


def curve(run):
    path = os.path.join(RUNS, run, "judgments.jsonl")
    if not os.path.exists(path):
        return None
    hits = [json.loads(l)["relevant"] for l in open(path)]
    return {b: 100 * sum(hits[:b]) / RELEVANT for b in BUDGETS}


def main(pairs):
    print("| A minus B | budget | mean (points) | 95% CI | p (sign-flip, seeds) | seeds A ahead |")
    print("|---|---:|---:|---|---:|---:|")
    for a, b in pairs:
        ca = {s: curve(ARMS[a].format(s=s)) for s in SEEDS}
        cb = {s: curve(ARMS[b].format(s=s)) for s in SEEDS}
        seeds = [s for s in SEEDS if ca[s] and cb[s]]
        if not seeds:
            continue
        for budget in BUDGETS:
            d = {s: [ca[s][budget] - cb[s][budget]] for s in seeds}
            flat = [v[0] for v in d.values()]
            lo, hi = cluster_ci(d)
            print(f"| {a} − {b} | {budget:,} | {st.fmean(flat):+.1f} | [{lo:+.1f}, {hi:+.1f}] | "
                  f"{sign_flip_p(flat):.3f} | {sum(x > 0 for x in flat)}/{len(flat)} |")


if __name__ == "__main__":
    main([tuple(sys.argv[1:3])] if len(sys.argv) > 2 else COMPARISONS)
