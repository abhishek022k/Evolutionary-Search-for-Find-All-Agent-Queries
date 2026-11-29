"""Would immigrants have helped the campaigns we actually ran?

`analyse_kmeans.py` estimates immigrant yield by hiding a RANDOM half of each
query's relevant entities and ranking cells on the other half. That is optimistic:
in a real campaign the entities found so far are not a random half, they are the
ones retrieval reaches easily, and the ones still missing are missing precisely
because they sit somewhere the queries do not reach. If the misses live in
different cells from the finds, ranking cells on the finds points the wrong way.

This replays the real thing. For each finished campaign:

  * take the entities the campaign had FOUND by the end of generation `--after`,
  * rank cells using only those,
  * and measure the yield on the relevant entities the campaign NEVER found,
    over the unjudged entities in the targeted cells.

Nothing here runs in a loop; it reads finished logs and the answer key offline.
The number it reports is what an immigrant drawing from those cells would have
earned with the budget the campaign actually wasted after it converged.

  TRQA_DIR=... .venv/bin/python scripts/trqa/immigrant_replay.py \
      --runs bakeoff_sonnet_n10 bakeoff2_sonnet_n10 --k 4096 --top-cells 1
"""
import argparse
import json
import os
import statistics

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default=os.path.join(ROOT, "collections/trqa/config.json"))
    p.add_argument("--runs", nargs="+", required=True)
    p.add_argument("--k", type=int, default=4096)
    p.add_argument("--top-cells", type=int, default=1)
    p.add_argument("--after", type=int, default=3,
                   help="Rank cells on what was found by the end of this generation.")
    args = p.parse_args()

    cfg = json.load(open(args.config))
    if os.environ.get("TRQA_DIR"):
        cfg["trqa_dir"] = os.environ["TRQA_DIR"]
    cache = cfg.get("trqa_cache") or os.path.join(cfg["trqa_dir"], "cache")

    meta = np.load(os.path.join(cache, "meta.npz"))
    names = [n.decode() for n in meta["ent_names"]]
    row_of = {n: i for i, n in enumerate(names)}
    cells = np.load(os.path.join(cache, f"kmeans{args.k}.npz"))["entity_cell"]
    sizes = np.bincount(cells, minlength=args.k).astype(float)

    key = {}
    for line in open(os.path.join(cache, "labels.jsonl")):
        r = json.loads(line)
        key[r["query_id"]] = set(r["relevant"])

    yields, lifts, pools, covered = [], [], [], []
    print(f"{'query':<13}{'found@g':>8}{'missed':>8}{'pool':>8}{'hit':>5}{'per 100':>9}")
    for run in args.runs:
        root = os.path.join(ROOT, "eval", "runs", run)
        for qid in sorted(os.listdir(root)):
            d = os.path.join(root, qid)
            if not os.path.isdir(d):
                continue
            judged, found_early = set(), set()
            for line in open(os.path.join(d, "judgments.jsonl")):
                r = json.loads(line)
                judged.add(r["filing_id"])
                if r["relevant"] and r["generation"] <= args.after:
                    found_early.add(r["filing_id"])
            found_all = {r["filing_id"] for r in
                         (json.loads(l) for l in open(os.path.join(d, "judgments.jsonl")))
                         if r["relevant"]}
            missed = {e for e in key[qid] if e not in found_all}
            seen_rows = [row_of[e] for e in found_early if e in row_of]
            miss_rows = [row_of[e] for e in missed if e in row_of]
            if not seen_rows or not miss_rows:
                continue

            counts = np.bincount(cells[seen_rows], minlength=args.k)
            top = np.argsort(-counts)[:args.top_cells]
            # entities in the targeted cells that the campaign had not judged
            in_top = np.isin(cells, top)
            pool = int(in_top.sum() - sum(1 for e in judged
                                          if e in row_of and in_top[row_of[e]]))
            hit = int(np.isin(cells[miss_rows], top).sum())
            if pool <= 0:
                continue
            y = 100 * hit / pool
            yields.append(y)
            pools.append(pool)
            covered.append(hit / len(miss_rows))
            lifts.append(y / (100 * len(missed) / len(cells)))
            print(f"{qid:<13}{len(found_early):>8}{len(missed):>8}{pool:>8}{hit:>5}{y:>9.3f}")

    print(f"\n{len(yields)} campaigns with misses left")
    print(f"  immigrant yield   {statistics.mean(yields):.3f} finds per 100 judged "
          f"(median {statistics.median(yields):.3f})")
    print(f"  lift over uniform {statistics.mean(lifts):.0f}x")
    print(f"  draw pool         {statistics.mean(pools):,.0f} unjudged entities")
    print(f"  of the missed entities, {100*statistics.mean(covered):.1f}% sit in the "
          f"targeted cell(s)")
    print("\nBranch yields for comparison (20 Sonnet campaigns): bm25 1.96, "
          "embedding 1.61,\nexact 1.18, amplify 2.08 -- but late-campaign yield is "
          "what immigrants would\nreplace: 0.46 at generation 4, 0.22 at 6, 0.00 from 7.")


if __name__ == "__main__":
    main()
