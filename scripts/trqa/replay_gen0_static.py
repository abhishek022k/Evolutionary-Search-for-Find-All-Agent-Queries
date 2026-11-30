"""The missing control: generation 0's fused ranking, judged deep, with NO breeding.

"Evolution beats RRF" is established. "Evolution beats a static ensemble of the same
12 LLM-written queries" is not -- the headline compares them at different budgets.
This builds that control. It takes the cached generation-0 population, fuses the
queries' entity rankings exactly as the loop's consensus allocation does, and then
keeps going down the fused list to the full budget instead of stopping at generation
0's allowance.

Free: no API calls. The gen0 queries are cached and the labels are the oracle key.

Reproduces the loop's generation-0 step exactly -- engine.search at the config's
search_k, first_rank_per_filing, RRF at k0=60 -- so any difference is the breeding,
not the retrieval. What it does NOT include is the amplify step, which spends 25
judgments inside generation 0: this arm is strictly the 12 fused queries.

  JAVA_HOME=... TRQA_DIR=... .venv/bin/python scripts/trqa/replay_gen0_static.py \
      --subset collections/trqa/main50_ids.txt --gen0-dir collections/trqa/gen0_main50 \
      [--against main_campaign] [--baselines baselines_main100.json] [--out out.json]
"""
import argparse
import collections
import json
import math
import os
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

from engine import TrqaEngine                                     # noqa: E402
from ledger import first_rank_per_filing                          # noqa: E402
from report_campaign import campaign_curve, sign_p                # noqa: E402

RRF_K = 60
BUDGETS = (100, 200, 400, 600, 800, 1000)


def fuse_gen0(engine, population, search_k):
    """The loop's consensus step: fuse every query's entity ranking with RRF."""
    score = collections.defaultdict(float)
    votes = collections.Counter()
    for q in population:
        hits = engine.search(q["branch"], q["query"], search_k)
        if not hits:
            continue
        for ent, rank in first_rank_per_filing(hits).items():
            score[ent] += 1.0 / (RRF_K + rank)
            votes[ent] += 1
    return sorted(score, key=lambda e: -score[e]), votes


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default=os.path.join(ROOT, "collections/trqa/config.json"))
    p.add_argument("--subset", required=True)
    p.add_argument("--gen0-dir", required=True)
    p.add_argument("--against", help="Campaign run id to pair against.")
    p.add_argument("--baselines", help="baselines json, for the RRF column.")
    p.add_argument("--out", help="Per-query recalls (contains query ids: keep local).")
    args = p.parse_args()

    cfg = json.load(open(args.config))
    if os.environ.get("TRQA_DIR"):
        cfg["trqa_dir"] = os.environ["TRQA_DIR"]
    cache = cfg.get("trqa_cache") or os.path.join(cfg["trqa_dir"], "cache")
    key = {}
    for line in open(os.path.join(cache, "labels.jsonl")):
        row = json.loads(line)
        key[row["query_id"]] = set(row["relevant"])

    qids = [l.strip() for l in open(args.subset) if l.strip()]
    engine = TrqaEngine(cfg)
    budgets = list(BUDGETS)
    top = max(budgets)
    print(f"{len(qids)} queries, static gen0 fusion to depth {top}", flush=True)

    static, vote_depth = {}, []
    t0 = time.time()
    for i, qid in enumerate(qids, 1):
        pop = json.load(open(os.path.join(args.gen0_dir, f"{qid}.json")))
        fused, votes = fuse_gen0(engine, pop, cfg["search_k"])
        rel = key[qid]
        static[qid] = {b: len(rel & set(fused[:b])) / len(rel) for b in budgets}
        vote_depth.append(len(fused))
        if i % 10 == 0:
            print(f"  {i}/{len(qids)}  [{time.time()-t0:.0f}s]", flush=True)

    print(f"\nentities reachable by the fused gen0 population: "
          f"median {statistics.median(vote_depth):.0f}, min {min(vote_depth)}, "
          f"max {max(vote_depth)}  (budget is {top})")

    base = json.load(open(args.baselines)) if args.baselines else None
    if not args.against:
        print(f"\n{'budget':>7}{'static gen0':>13}")
        for b in budgets:
            print(f"{b:>7}{100*statistics.mean(static[q][b] for q in qids):>13.2f}")
    else:
        evo = campaign_curve(args.against, budgets)
        qs = sorted(set(evo) & set(static))
        print(f"\nstatic gen0 vs {args.against} -> {len(qs)} paired queries\n")
        head = (f"{'budget':>7}{'static':>9}{'evolution':>11}{'diff':>9}"
                f"{'wins':>7}{'loss':>6}{'ties':>6}{'sign p':>9}")
        if base:
            head += f"{'RRF':>9}{'static-RRF':>12}"
        print(head)
        for b in budgets:
            s = [static[q][b] for q in qs]
            e = [evo[q][b] for q in qs]
            d = [x - y for x, y in zip(e, s)]            # evolution minus static
            w = sum(v > 1e-9 for v in d)
            l = sum(v < -1e-9 for v in d)
            row = (f"{b:>7}{100*statistics.mean(s):>9.2f}{100*statistics.mean(e):>11.2f}"
                   f"{100*statistics.mean(d):>+9.2f}{w:>7}{l:>6}{len(qs)-w-l:>6}"
                   f"{sign_p(w, w + l):>9.4f}")
            if base:
                rr = [base["rrf"][q][str(b)] for q in qs]
                row += (f"{100*statistics.mean(rr):>9.2f}"
                        f"{100*(statistics.mean(s)-statistics.mean(rr)):>+12.2f}")
            print(row)
        print("\ndiff is EVOLUTION minus STATIC: positive means breeding paid.")

    if args.out:
        json.dump(static, open(args.out, "w"), indent=2)
        print(f"per-query -> {args.out}")


if __name__ == "__main__":
    main()
