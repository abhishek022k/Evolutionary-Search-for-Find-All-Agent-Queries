"""Does the breeder degrade when generation 0 hands it almost nothing?

eval/RESULTS_trqa_sweep2.md found that back-loading `generation_allowance` is worth
+9.55 recall at k=100 -- in REPLAY, which holds the archive fixed at what a run
spending 100 judgments in generation 0 actually bred. A live back-loaded run would
enter generation 1 having spent 20 judgments at a ~7% hit rate: ~1.4 confirmed
positives. The replay is blind to what that does to breeding, by construction.

breeder.py:89 build_prompt shows the two channels this would cut:

  found_excerpts   evolve.py:544 passes up to 6 excerpts of text judged RELEVANT.
                   With 1-2 positives the breeder has 1-2 excerpts of in-domain
                   vocabulary instead of 6.
  fitness signal   every elite and dropped query is rendered as "-> N new in M
                   judgments". Spread 20 judgments over 12 queries and nearly every
                   query reads "0 new in 1", which tells the breeder nothing AND
                   leaves select_elites (evolve.py:466) picking among ties.

The 50 finished campaigns are a natural experiment on both. Every one ran a
100-judgment generation 0, but what that produced varies widely across queries --
some hand the breeder 15 positives, some hand it 1. So we can ask what bred-query
quality does as a function of what was available when it was bred.

CONFOUND, stated up front: a campaign that finds few positives early is usually a
HARD campaign, and hard campaigns breed worse queries for reasons that have nothing
to do with starvation. Three things are done about it: (1) the campaign's own gen-0
query precision is used as a pre-breeding difficulty control, (2) the pooled
regression carries generation dummies, (3) a campaign fixed-effects specification
throws away all between-campaign variation. None of these makes this a randomised
experiment. It bounds the concern; it does not settle it.

Quality is measured as REALIZED PRECISION, (new_found + rediscovered) /
judgments_spent, not new_found alone: eval/RESULTS_trqa_fitness_ablation.md showed
new_found collapses across generations through judgment ORDER rather than query
quality, so it is the wrong outcome for this question.

Free: no API calls, no searches. Reads finished campaign logs only.

  .venv/bin/python scripts/trqa/replay_starvation.py --run main_campaign
      [--subset collections/trqa/main50_ids.txt] [--out local.json]
"""
import argparse
import collections
import json
import os
import statistics
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

from report_campaign import sign_p                                   # noqa: E402

EXCERPT_CAP = 6          # evolve.py:544
MAXGEN = 7


def campaign(run_dir):
    """One campaign -> per-generation breeding inputs and the quality that followed.

    Birth rows only. queries.jsonl writes one row per generation a query was ALIVE,
    so a long-lived elite appears up to six times; its row at its BIRTH generation is
    the one that measures the query the breeder just wrote. This is the same trap
    replay_archive.py had to fix, one level down.
    """
    rows = [json.loads(l) for l in open(os.path.join(run_dir, "queries.jsonl"))]
    seen, birth = set(), []
    for r in rows:
        if r["query_id"] in seen:
            continue
        seen.add(r["query_id"])
        birth.append(r)

    judged = [json.loads(l) for l in open(os.path.join(run_dir, "judgments.jsonl"))]
    spent_in = collections.Counter()
    found_in = collections.Counter()
    for j in judged:
        g = j.get("generation", 0)
        spent_in[g] += 1
        found_in[g] += bool(j["relevant"])

    def quality(gen, origin):
        """Realized precision of the queries born at `gen`, pooled over the cohort."""
        c = [r for r in birth if r.get("generation", 0) == gen and r.get("origin") == origin]
        s = sum(r.get("judgments_spent") or 0 for r in c)
        g = sum((r.get("new_found") or 0) + (r.get("rediscovered") or 0) for r in c)
        return (g / s if s else None), len(c), s

    out = []
    gen0_prec, _, _ = quality(0, "gen0")
    for g in range(1, MAXGEN):
        prec, n_q, n_spent = quality(g, "bred")
        if prec is None:
            continue
        pos_before = sum(found_in[k] for k in range(g))
        spent_before = sum(spent_in[k] for k in range(g))
        # what build_prompt would actually have shown, per evolve.py:544
        n_exc = min(EXCERPT_CAP, found_in[g - 1] or pos_before)
        # selection resolution: of the queries ALIVE in the previous generation, how
        # many had a nonzero new_found for select_elites and the prompt to read?
        prev = [r for r in rows if r.get("generation", 0) == g - 1]
        informative = sum(1 for r in prev if (r.get("new_found") or 0) > 0)
        out.append({
            "gen": g, "prec": prec, "n_queries": n_q, "spent_by_cohort": n_spent,
            "pos_before": pos_before, "spent_before": spent_before,
            "n_excerpts": n_exc, "spent_prev": spent_in[g - 1],
            "alive_prev": len(prev), "informative_prev": informative,
            "gen0_prec": gen0_prec,
        })
    return out


def ols(y, X, names):
    """Plain OLS with t-stats. X already carries its intercept column."""
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    dof = len(y) - X.shape[1]
    s2 = float(resid @ resid) / dof
    cov = s2 * np.linalg.pinv(X.T @ X)
    se = np.sqrt(np.diag(cov))
    return [(n, float(b), float(e), float(b / e) if e else 0.0)
            for n, b, e in zip(names, beta, se)], dof


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", default="main_campaign")
    p.add_argument("--subset")
    p.add_argument("--out", help="Per-campaign rows (contains query ids: keep local).")
    args = p.parse_args()

    root = os.path.join(ROOT, "eval", "runs", args.run)
    qids = ([l.strip() for l in open(args.subset) if l.strip()] if args.subset
            else sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d))))

    data = {}
    for qid in qids:
        d = os.path.join(root, qid)
        if os.path.isdir(d):
            data[qid] = campaign(d)
    obs = [(q, r) for q, rows in data.items() for r in rows]
    print(f"{args.run}: {len(data)} campaigns, {len(obs)} (campaign, generation) "
          f"breeding events\n")

    # ---------------------------------------------------------------- 1. the cell
    g1 = [(q, r) for q, r in obs if r["gen"] == 1]
    xs = [r["pos_before"] for _, r in g1]
    print(f"GENERATION 1 -- what gen 0's 100 judgments handed the breeder, n={len(g1)}")
    print(f"  positives available: min {min(xs)}, median {statistics.median(xs):.0f}, "
          f"max {max(xs)}, mean {statistics.mean(xs):.1f}")
    lo = [r for _, r in g1 if r["pos_before"] <= 2]
    print(f"  campaigns at or below 2 positives (the region back-loading moves us "
          f"into): {len(lo)}")
    if lo:
        print(f"    their gen-1 bred precision {100*statistics.mean(r['prec'] for r in lo):>6.2f}%"
              f"  vs their own gen-0 {100*statistics.mean(r['gen0_prec'] or 0 for r in lo):>6.2f}%")
        rest = [r for _, r in g1 if r["pos_before"] > 2]
        print(f"    everyone else       {100*statistics.mean(r['prec'] for r in rest):>6.2f}%"
              f"  vs their own gen-0 {100*statistics.mean(r['gen0_prec'] or 0 for r in rest):>6.2f}%")

    # ------------------------------------------------------------- 2. binned means
    print(f"\nBRED-QUERY REALIZED PRECISION BY WHAT WAS AVAILABLE (all generations)")
    bins = [(0, 2), (3, 5), (6, 10), (11, 20), (21, 10**6)]
    print(f"{'positives before':>18}{'n':>6}{'bred prec':>11}{'gen0 prec':>11}"
          f"{'lift':>8}{'mean gen':>10}{'excerpts':>10}")
    for a, b in bins:
        cell = [r for _, r in obs if a <= r["pos_before"] <= b]
        if not cell:
            continue
        bp = statistics.mean(r["prec"] for r in cell)
        zp = statistics.mean(r["gen0_prec"] for r in cell if r["gen0_prec"] is not None)
        label = f"{a}-{b}" if b < 10**6 else f"{a}+"
        print(f"{label:>18}{len(cell):>6}{100*bp:>11.2f}{100*zp:>11.2f}"
              f"{100*(bp-zp):>+8.2f}{statistics.mean(r['gen'] for r in cell):>10.2f}"
              f"{statistics.mean(r['n_excerpts'] for r in cell):>10.2f}")
    print("  lift = bred precision minus THIS campaign's own gen-0 precision, which")
    print("  is the difficulty control: it asks whether breeding beat its own start.")

    # ------------------------------------------------------- 3. regressions
    gens = sorted({r["gen"] for _, r in obs})
    y = np.array([r["prec"] for _, r in obs])
    def design(xname):
        cols = [np.ones(len(obs)), np.array([float(r[xname]) for _, r in obs])]
        names = ["const", xname]
        for g in gens[1:]:
            cols.append(np.array([1.0 if r["gen"] == g else 0.0 for _, r in obs]))
            names.append(f"gen={g}")
        cols.append(np.array([r["gen0_prec"] or 0.0 for _, r in obs]))
        names.append("gen0_prec")
        return np.column_stack(cols), names

    for xname in ("pos_before", "n_excerpts"):
        X, names = design(xname)
        res, dof = ols(y, X, names)
        n, b, se, t = res[1]
        print(f"\nOLS  prec ~ {xname} + generation dummies + gen0_prec   (n={len(obs)}, "
              f"dof={dof})")
        print(f"  coefficient on {xname}: {b:+.5f}  (se {se:.5f}, t {t:+.2f})")
        sd = statistics.pstdev([float(r[xname]) for _, r in obs])
        print(f"  one SD of {xname} ({sd:.2f}) moves bred precision by "
              f"{100*b*sd:+.2f} points")

    # campaign fixed effects: within-campaign only, no difficulty left to confound
    camps = sorted({q for q, _ in obs})
    idx = {c: i for i, c in enumerate(camps)}
    for xname in ("pos_before", "n_excerpts"):
        cols = [np.array([float(r[xname]) for _, r in obs])]
        names = [xname]
        for g in gens[1:]:
            cols.append(np.array([1.0 if r["gen"] == g else 0.0 for _, r in obs]))
            names.append(f"gen={g}")
        for c in camps[1:]:
            cols.append(np.array([1.0 if q == c else 0.0 for q, _ in obs]))
            names.append(f"c:{c}")
        cols.append(np.ones(len(obs)))
        names.append("const")
        X = np.column_stack(cols)
        res, dof = ols(y, X, names)
        n, b, se, t = res[0]
        print(f"\nCAMPAIGN FIXED EFFECTS  prec ~ {xname} + gen dummies + campaign dummies")
        print(f"  coefficient on {xname}: {b:+.5f}  (se {se:.5f}, t {t:+.2f}, dof {dof})")

    # ------------------------------------------- 4. the second channel: selection
    print(f"\nSELECTION RESOLUTION -- can select_elites and the prompt tell queries apart?")
    print(f"{'judgments in prev gen':>23}{'n':>6}{'alive':>8}{'with new_found>0':>18}"
          f"{'% informative':>15}{'next prec':>11}")
    for a, b in [(0, 30), (31, 60), (61, 100), (101, 150), (151, 10**6)]:
        cell = [r for _, r in obs if a <= r["spent_prev"] <= b]
        if not cell:
            continue
        label = f"{a}-{b}" if b < 10**6 else f"{a}+"
        inf = statistics.mean(r["informative_prev"] for r in cell)
        alive = statistics.mean(r["alive_prev"] for r in cell)
        print(f"{label:>23}{len(cell):>6}{alive:>8.1f}{inf:>18.2f}"
              f"{100*inf/alive if alive else 0:>15.1f}{100*statistics.mean(r['prec'] for r in cell):>11.2f}")
    print("  A back-loaded generation 0 spends 20 judgments over 12 queries, which is")
    print("  the TOP row. That row is what the live risk looks like in existing data.")

    # ------------------------------------------- 5. what 20 judgments actually buys
    #
    # This is not an extrapolation. Consensus allocation judges strictly top-down a
    # fused ranking, and generation 0's fusion is the same 12 queries whatever the
    # schedule, so a back-loaded run's first 20 judgments are LITERALLY the first 20
    # rows of judgments.jsonl. The budget-prefix property again, one level in.
    print(f"\nWHAT A TRUNCATED GENERATION 0 HANDS THE BREEDER (exact, not modelled)")
    print(f"{'gen-0 budget':>13}{'positives':>11}{'excerpts':>10}{'queries with':>14}"
          f"{'campaigns with':>16}")
    print(f"{'':>13}{'(median)':>11}{'of 6':>10}{'a positive':>14}{'0 positives':>16}")
    for n in (20, 40, 60, 100):
        pos, inf, zero = [], [], 0
        for qid in data:
            rows = [json.loads(l) for l in
                    open(os.path.join(root, qid, "judgments.jsonl"))]
            g0 = [r for r in rows if r.get("generation", 0) == 0][:n]
            hits = [r for r in g0 if r["relevant"]]
            pos.append(len(hits))
            inf.append(len({r["query_id"] for r in hits}))
            zero += not hits
        print(f"{n:>13}{statistics.median(pos):>11.1f}"
              f"{min(EXCERPT_CAP, statistics.median(pos)):>10.1f}"
              f"{statistics.median(inf):>14.1f}{zero:>16}")
    print("  'queries with a positive' is what select_elites and the prompt's")
    print("  '-> N new in M judgments' lines have to rank 12 queries on.")

    if args.out:
        json.dump(data, open(args.out, "w"), indent=2)
        print(f"\nper-campaign -> {args.out}")


if __name__ == "__main__":
    main()
