"""Aggregate every local TRQA campaign into eval/latency/trqa_campaigns.csv.

TRQA run directories are gitignored and must stay that way: their per-query
subdirectory names ARE TRQA query ids. This script emits arm-level rows only --
counts, dollars, tokens and timing quantiles -- so the campaign record survives
in a public repo without any TRQA content. It asserts that before writing.

Two cost schemas exist and both must be read:
  run_campaign.py      -> "breeding_cost"   (the evolutionary loop)
  trqa_rewriter.py     -> "writer_cost"     (the IQ-Agent / rewriter baseline)
Reading only the first makes every rewriter arm look like a free stub run.

WARNING: this reads whatever campaigns are on THIS disk. Run directories are
gitignored and get cleaned up; a campaign deleted locally silently disappears from
the regenerated CSV. The script refuses to shrink the committed file for that
reason -- pass --force if the loss is intended.

Usage: python3 scripts/trqa/aggregate_campaigns.py
"""
import csv, json, os, re, statistics, sys

ROOT = "eval/runs"
OUT = "eval/latency/trqa_campaigns.csv"
QID = re.compile(r"^\d+_[A-Za-z0-9]+$")


def quart(xs, i):
    return round(statistics.quantiles(xs, n=4)[i], 1) if len(xs) > 3 else None


def main():
    rows = []
    for d in sorted(os.listdir(ROOT)):
        path = os.path.join(ROOT, d, "summary.json")
        if not os.path.exists(path):
            continue
        try:
            s = json.load(open(path))
        except (json.JSONDecodeError, OSError):
            continue
        pq = s.get("per_query")
        # A TRQA campaign is the only run shape with a per_query list of query_id rows.
        if not isinstance(pq, list) or not pq or "query_id" not in pq[0]:
            continue

        secs = [r["seconds"] for r in pq if r.get("seconds") is not None]
        gens = [r["generations"] for r in pq if r.get("generations") is not None]
        rounds = [r["rounds"] for r in pq if r.get("rounds") is not None]
        cost = s.get("breeding_cost") or s.get("writer_cost") or {}
        path_kind = "evolution" if ("breeding_cost" in s or gens) else "rewriter"
        calls = cost.get("calls", 0)
        model = s.get("breeder") or ("stub" if not calls else "unrecorded")

        rows.append({
            "arm": s.get("run_id", d),
            "path": path_kind,
            "queries": s.get("queries", len(pq)),
            "budget": s.get("budget"),
            "seed": s.get("seed"),
            "model": model,
            "fitness_mode": s.get("fitness_mode"),
            "elite_mode": s.get("elite_mode"),
            "mean_recall": round(s["mean_recall"], 4) if s.get("mean_recall") is not None else None,
            "llm_calls": calls,
            "dollars": round(cost.get("dollars", 0.0), 4),
            "input_tokens": cost.get("input_tokens", 0),
            "output_tokens": cost.get("output_tokens", 0),
            "campaign_seconds": s.get("seconds"),
            "q_mean_s": round(statistics.mean(secs), 1) if secs else None,
            "q_median_s": round(statistics.median(secs), 1) if secs else None,
            "q_p25_s": quart(secs, 0),
            "q_p75_s": quart(secs, 2),
            "median_rounds": statistics.median(gens or rounds) if (gens or rounds) else None,
        })

    if not rows:
        sys.exit("no TRQA campaigns found under eval/runs/")

    leaks = [(r["arm"], k, v) for r in rows for k, v in r.items()
             if isinstance(v, str) and QID.match(v)]
    if leaks:
        sys.exit(f"REFUSING TO WRITE -- query-id-shaped values: {leaks}")

    if os.path.exists(OUT) and "--force" not in sys.argv:
        with open(OUT) as f:
            existing = sum(1 for _ in f) - 1
        if len(rows) < existing:
            sys.exit(f"REFUSING TO WRITE -- would shrink {OUT} from {existing} to "
                     f"{len(rows)} rows. Campaigns were deleted from eval/runs/ since "
                     f"it was written. Re-run with --force only if that loss is intended.")

    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    live = [r for r in rows if r["llm_calls"]]
    print(f"{len(rows)} campaigns ({len(live)} live, {len(rows) - len(live)} stub/free), "
          f"{sum(r['queries'] for r in rows)} query-runs, "
          f"{sum(r['llm_calls'] for r in rows)} LLM calls, "
          f"${sum(r['dollars'] for r in rows):.2f}")
    print(f"leak check clean -> {OUT}")


if __name__ == "__main__":
    main()
