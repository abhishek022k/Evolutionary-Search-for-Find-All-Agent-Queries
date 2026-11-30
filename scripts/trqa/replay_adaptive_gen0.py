"""Is the adaptive generation-0 rule a constant in disguise?

RESULTS_trqa_starvation.md proposed ending generation 0 when it has found k=3
positives instead of after a fixed 100 judgments. The obvious objection: k=3 was
read off 50 TRQA campaigns whose answer sets are 4-50 entities at 0.005% density.
A collection with far more or far fewer relevant entities might need a different k,
in which case nothing has been fixed -- one collection-specific constant has been
swapped for another.

Three things are checked here, all free.

  1 SENSITIVITY  sweep k and c over the same campaigns. If the stopping point is a
                 smooth function of k with no cliff, the exact value is not load
                 bearing. If recall peaks at exactly 3, it is overfit.

  2 TUNING SPLIT main50 is the EVALUATION set -- drawn from the 880 queries never
                 used for tuning. Choosing a constant on it un-holds-out the
                 headline. The 20 bake-off queries (n20_* runs) are the legitimate
                 tuning set, so the rule is derived there and reported on main50.

  3 TRANSFER     the SEC campaigns are the same loop on a collection with 129
                 relevant filings in 3,000 -- 4.30% density against TRQA's 0.005%,
                 about 860x. If the rule is sound, k=3 should cost very FEW
                 judgments there and many on TRQA: that difference is the rule
                 doing its job, not a failure of transfer.

The rule has two conditions, and the reason for two is that the breeder's two
starvation channels do not scale together (breeder.py:89 build_prompt):

  positives >= k      fills the excerpt slots. EXCERPT_CAP is 6 in evolve.py:544,
                      so this is a property of the PROMPT, not of the collection:
                      an LLM needs a few examples of relevant text whether the
                      answer set is 4 documents or 4,000.
  judgments >= c*pop  gives select_elites something to rank. On a dense collection
                      k is reached in a handful of judgments, long before any query
                      has been tried enough for "N new in M judgments" to separate
                      them. This condition is what stops the rule firing too early
                      where positives are cheap.

Neither constant is read from the answer set. The constant being REPLACED -- a flat
100-judgment generation 0 -- is the one that encodes a density assumption.

Free: no API calls, no searches. Reads finished campaign logs only.

  .venv/bin/python scripts/trqa/replay_adaptive_gen0.py \
      --run main_campaign --subset collections/trqa/main50_ids.txt \
      --also n20_ctrl --flat sonnet_s2020 sonnet_s2021 ...
"""
import argparse
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

KS = (1, 2, 3, 4, 5, 6)
CS = (0, 1, 2, 3)


def gen0_stream(d):
    """(ordered relevance flags for generation 0, population size)."""
    rows = [json.loads(l) for l in open(os.path.join(d, "judgments.jsonl"))]
    flags = [bool(r["relevant"]) for r in rows if r.get("generation", 0) == 0]
    pop = 0
    gpath = os.path.join(d, "generations.jsonl")
    if os.path.exists(gpath):
        for line in open(gpath):
            g = json.loads(line)
            if g.get("generation") == 0:
                pop = len(g.get("population") or [])
                break
    return flags, pop


def stop_at(flags, pop, k, c):
    """First index satisfying both conditions; the full allowance if never."""
    floor = c * pop
    seen = 0
    for i, rel in enumerate(flags, 1):
        seen += rel
        if seen >= k and i >= floor:
            return i, seen, False
    return len(flags), seen, True


def collect(name, dirs):
    out = []
    for d in dirs:
        flags, pop = gen0_stream(d)
        if flags:
            out.append((flags, pop))
    return name, out


def report(name, camps):
    if not camps:
        return
    alw = statistics.median(len(f) for f, _ in camps)
    pop = statistics.median(p for _, p in camps if p) if any(p for _, p in camps) else 0
    dens = 100 * statistics.mean(sum(f) / len(f) for f, _ in camps)
    print(f"\n{name}: {len(camps)} campaigns, median gen-0 allowance {alw:.0f}, "
          f"population {pop:.0f}, gen-0 hit rate {dens:.2f}%")
    print(f"{'k':>3}{'c':>3}{'median stop':>13}{'mean':>8}{'p90':>6}"
          f"{'% capped':>10}{'% freed':>9}{'0-positive':>12}")
    for k in KS:
        for c in CS:
            res = [stop_at(f, p, k, c) for f, p in camps]
            stops = [r[0] for r in res]
            capped = sum(r[2] for r in res)
            zero = sum(1 for r in res if r[1] == 0)
            stops_s = sorted(stops)
            freed = 100 * (1 - statistics.mean(
                s / len(f) for s, (f, _) in zip(stops, camps)))
            print(f"{k:>3}{c:>3}{statistics.median(stops):>13.0f}"
                  f"{statistics.mean(stops):>8.1f}"
                  f"{stops_s[min(len(stops_s)-1, int(.9*len(stops_s)))]:>6}"
                  f"{100*capped/len(camps):>10.1f}{freed:>9.1f}"
                  f"{100*zero/len(camps):>12.1f}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", default="main_campaign")
    p.add_argument("--subset")
    p.add_argument("--also", nargs="*", default=[], help="Other per-query runs.")
    p.add_argument("--flat", nargs="*", default=[],
                   help="Single-question runs (SEC): judgments.jsonl at the top.")
    args = p.parse_args()

    runs = os.path.join(ROOT, "eval", "runs")

    def perquery(run, subset=None):
        root = os.path.join(runs, run)
        ids = ([l.strip() for l in open(subset) if l.strip()] if subset
               else sorted(os.listdir(root)))
        return [os.path.join(root, q) for q in ids
                if os.path.isdir(os.path.join(root, q))]

    groups = [(f"TRQA {args.run} (EVALUATION set)", perquery(args.run, args.subset))]
    for r in args.also:
        groups.append((f"TRQA {r} (tuning set)", perquery(r)))
    if args.flat:
        groups.append(("SEC seeds (4.30% density, one question)",
                       [os.path.join(runs, r) for r in args.flat]))

    for name, dirs in groups:
        report(*collect(name, dirs))

    print("\n'% freed' is the share of the generation-0 allowance released to later")
    print("generations, where archive fusion has many more voters. '0-positive' is")
    print("the share of campaigns that reach the stop with NOTHING to breed from --")
    print("the blind-breeding case; it is nonzero only when the cap binds.")


if __name__ == "__main__":
    main()
