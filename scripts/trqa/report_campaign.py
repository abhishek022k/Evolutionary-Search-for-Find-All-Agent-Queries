"""The headline table: a campaign against the baselines, paired, at every budget.

Both sides are scored on entities examined and with the same passage-to-entity
aggregation, which is what makes the comparison fair -- the two mistakes that
flattered us earlier were scoring the baseline over retrieved PASSAGES while the
campaign spent its budget on ENTITIES, and leaving the baseline on first-occurrence
ranking after the engine had moved to summed passage evidence.

  .venv/bin/python scripts/trqa/report_campaign.py <run_id> <baselines.json>
"""
import json
import math
import os
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def sign_p(wins, n):
    """Exact two-sided binomial, p=0.5. Ties excluded by the caller."""
    if n == 0:
        return 1.0
    k = max(wins, n - wins)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n)


def campaign_curve(run_id, budgets):
    root = os.path.join(ROOT, "eval", "runs", run_id)
    out = {}
    for qid in sorted(os.listdir(root)):
        d = os.path.join(root, qid)
        if not os.path.isdir(d):
            continue
        n = json.load(open(os.path.join(d, "result.json")))["relevant"]
        top = max(budgets)
        hits = [0] * (top + 1)
        for line in open(os.path.join(d, "judgments.jsonl")):
            r = json.loads(line)
            if r["relevant"] and r["seq"] <= top:
                hits[r["seq"]] = 1
        cum, run = [], 0
        for s in range(top + 1):
            run += hits[s]
            cum.append(run)
        out[qid] = {b: (cum[b] / n if n else 0.0) for b in budgets}
    return out


def main():
    run_id, baseline_path = sys.argv[1], sys.argv[2]
    base = json.load(open(baseline_path))
    budgets = sorted(int(b) for b in next(iter(base["rrf"].values())))
    evo = campaign_curve(run_id, budgets)
    qs = sorted(evo)
    print(f"{run_id}: {len(qs)} queries\n")
    print(f"{'budget':>7}{'BM25':>9}{'dense':>9}{'RRF':>9}{'evolution':>11}"
          f"{'vs RRF':>9}{'wins':>7}{'loss':>6}{'ties':>6}{'sign p':>9}")
    for b in budgets:
        ev = [evo[q][b] for q in qs]
        rr = [base["rrf"][q][str(b)] for q in qs]
        d = [x - y for x, y in zip(ev, rr)]
        w = sum(v > 1e-9 for v in d)
        l = sum(v < -1e-9 for v in d)
        print(f"{b:>7}"
              f"{100*statistics.mean(base['bm25'][q][str(b)] for q in qs):>9.2f}"
              f"{100*statistics.mean(base['dense'][q][str(b)] for q in qs):>9.2f}"
              f"{100*statistics.mean(rr):>9.2f}{100*statistics.mean(ev):>11.2f}"
              f"{100*statistics.mean(d):>+9.2f}{w:>7}{l:>6}{len(qs)-w-l:>6}"
              f"{sign_p(w, w + l):>9.4f}")
    s = json.load(open(os.path.join(ROOT, "eval", "runs", run_id, "summary.json")))
    c = s["breeding_cost"]
    print(f"\ncost ${c['dollars']:.4f} over {c['calls']} calls; "
          f"breeder fallbacks {s.get('breeder_fallbacks', 0)} (must be 0)")


if __name__ == "__main__":
    main()
