"""Two campaigns, paired at every budget, plus the population-collapse diagnostics.

Built for the `fitness_mode` ablation: recall alone does not show whether the
pathology fired, so this also reports elite turnover and how much budget was spent
after the last generation that found anything.

Pairs on the query ids the two runs share, so a 25-query arm can be read against a
50-query control. Emits aggregates ONLY -- the generation logs hold TRQA query text
and must not be printed.

  .venv/bin/python scripts/trqa/compare_runs.py <control_id> <treatment_id> [baselines.json]
"""
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

from report_campaign import campaign_curve, sign_p            # noqa: E402

BUDGETS = (100, 200, 400, 600, 800, 1000)


def diagnostics(run_id, qids):
    """Collapse signature, averaged over queries. Aggregates only, no query text."""
    root = os.path.join(ROOT, "eval", "runs", run_id)
    zero_yield, gen0_held, turnover, wasted, gens = [], [], [], [], []
    gen0_held_dry = []          # conditioned on zero-yield generations, cf. the 86% figure
    for qid in qids:
        rows = [json.loads(l) for l in open(os.path.join(root, qid, "generations.jsonl"))]
        if not rows:
            continue
        gens.append(len(rows))
        zero_yield.append(sum(r["new_found_this_generation"] == 0 for r in rows) / len(rows))
        # Immortality: a generation-0 query still holding an elite slot after gen 0.
        later = [r for r in rows if r["generation"] > 0]
        if later:
            gen0_held.append(sum(any(str(e).startswith("g0-") for e in r["elites"])
                                 for r in later) / len(later))
            changed = sum(set(later[i]["elites"]) != set(rows[i]["elites"])
                          for i in range(len(later)))
            turnover.append(changed / len(later))
            # Same statistic as the 86% reported over the bake-off campaigns: among
            # generations that found NOTHING, how often is a gen-0 query still elite?
            dry = [r for r in later if r["new_found_this_generation"] == 0]
            if dry:
                gen0_held_dry.append(
                    sum(any(str(e).startswith("g0-") for e in r["elites"])
                        for r in dry) / len(dry))
        # Budget spent after the last generation that found anything.
        total = rows[-1]["judgments_cumulative"]
        productive = [r for r in rows if r["new_found_this_generation"] > 0]
        last = productive[-1]["judgments_cumulative"] if productive else 0
        wasted.append((total - last) / total if total else 0.0)
    mean = lambda xs: statistics.mean(xs) if xs else float("nan")
    return {"generations": mean(gens), "zero_yield": mean(zero_yield),
            "gen0_elite_held": mean(gen0_held), "gen0_elite_held_dry": mean(gen0_held_dry),
            "elite_turnover": mean(turnover), "budget_after_last_find": mean(wasted)}


def main():
    ctrl_id, treat_id = sys.argv[1], sys.argv[2]
    base = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else None
    budgets = list(BUDGETS)

    ctrl = campaign_curve(ctrl_id, budgets)
    treat = campaign_curve(treat_id, budgets)
    qs = sorted(set(ctrl) & set(treat))
    print(f"{ctrl_id} (n={len(ctrl)}) vs {treat_id} (n={len(treat)}) "
          f"-> {len(qs)} paired queries\n")

    head = f"{'budget':>7}{'control':>9}{'treat':>9}{'diff':>9}{'wins':>7}{'loss':>6}{'ties':>6}{'sign p':>9}"
    if base:
        head += f"{'RRF':>9}{'treat-RRF':>11}"
    print(head)
    for b in budgets:
        c = [ctrl[q][b] for q in qs]
        t = [treat[q][b] for q in qs]
        d = [x - y for x, y in zip(t, c)]
        w = sum(v > 1e-9 for v in d)
        l = sum(v < -1e-9 for v in d)
        row = (f"{b:>7}{100*statistics.mean(c):>9.2f}{100*statistics.mean(t):>9.2f}"
               f"{100*statistics.mean(d):>+9.2f}{w:>7}{l:>6}{len(qs)-w-l:>6}"
               f"{sign_p(w, w + l):>9.4f}")
        if base:
            rr = [base["rrf"][q][str(b)] for q in qs]
            row += (f"{100*statistics.mean(rr):>9.2f}"
                    f"{100*(statistics.mean(t)-statistics.mean(rr)):>+11.2f}")
        print(row)

    print(f"\n{'':<26}{'control':>10}{'treatment':>11}")
    dc, dt = diagnostics(ctrl_id, qs), diagnostics(treat_id, qs)
    labels = {"generations": "generations run",
              "zero_yield": "generations finding nothing",
              "gen0_elite_held": "gen-0 query holds an elite",
              "gen0_elite_held_dry": "  ...in a dry generation",
              "elite_turnover": "elite set changed",
              "budget_after_last_find": "budget after last find"}
    for k, label in labels.items():
        fmt = "{:>10.2f}{:>11.2f}" if k == "generations" else "{:>9.1f}%{:>10.1f}%"
        vals = (dc[k], dt[k]) if k == "generations" else (100*dc[k], 100*dt[k])
        print(f"{label:<26}" + fmt.format(*vals))

    for rid in (ctrl_id, treat_id):
        s = json.load(open(os.path.join(ROOT, "eval", "runs", rid, "summary.json")))
        print(f"{rid}: ${s['breeding_cost']['dollars']:.4f}, "
              f"fitness_mode={s.get('fitness_mode')}, "
              f"fallbacks {s.get('breeder_fallbacks', 0)}")


if __name__ == "__main__":
    main()
