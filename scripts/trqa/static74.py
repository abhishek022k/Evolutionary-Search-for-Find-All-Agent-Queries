"""The control archive fusion created: 74 queries written BLIND, then fused.

eval/RESULTS_trqa_archive_fusion.md fuses every query a campaign ever wrote -- a
median of 74 -- and beats the 12-query live population by +12.27 at k=100 and the
full paid loop by +2.70 at k=1,000. But those 74 queries were produced BY the loop:
bred from judged feedback, selected by fitness, seeded from elites. So the headline
has an untested alternative explanation:

    is the gain evolutionary search, or merely 74 queries instead of 12?

If an LLM writing the same number of queries with NO judge feedback fuses just as
well, then breeding, fitness, elite selection and the whole feedback loop add
nothing over asking for more queries -- which is Arnav's PubMed result ("the lead
is batch size, not selection") arriving here after all. eval/RESULTS_trqa_improvement
_arms.md arm B tested more queries per round INSIDE the loop, with feedback, and was
a null at equal judgments. That is a different question from this one.

THE ABLATION REMOVES EXACTLY ONE THING. Same model, same prompt builder, same branch
guidance, same mechanism note, same number of calls, and -- per campaign -- the same
number of queries as that campaign's real archive. What is withheld is every channel
carrying judge outcomes: no elites, no dropped queries, no found or rejected
excerpts, no per-branch yield, no progress. The model still sees what it has already
written, because the real breeder does too (`tried`, for dedup) and that carries no
label information.

Generation 0 is reused as written: those 12 queries were composed before any label
was seen, so they belong to the blind arm by construction.

Scoring is identical to the archive replay -- engine.search at search_k,
first_rank_per_filing, RRF k0=60 over entities -- so any difference is the feedback.

COSTS MONEY: one breeding-shaped call per generation per campaign, no judgments.

  JAVA_HOME=... TRQA_DIR=... .venv/bin/python scripts/trqa/static74.py \
      --subset collections/trqa/prog10_ids.txt --gen0-dir collections/trqa/gen0_main50 \
      --match-archive main_campaign --out local.json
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
from judge import CostTracker                                     # noqa: E402
from trqa_loop import make_trqa_breeder                           # noqa: E402
from report_campaign import campaign_curve, sign_p                # noqa: E402
from run_evolution import load_env                                # noqa: E402

RRF_K = 60
BUDGETS = (100, 200, 400, 600, 800, 1000)
CALLS = 6              # generations 1..6 in a real campaign


def archive_size(run, qid):
    """How many DISTINCT queries that campaign actually wrote (gen0 + bred)."""
    ids = set()
    path = os.path.join(ROOT, "eval", "runs", run, qid, "queries.jsonl")
    for line in open(path):
        r = json.loads(line)
        if r.get("origin") in ("gen0", "bred"):
            ids.add(r["query_id"])
    return len(ids)


def blind_context(cfg, question, tried):
    """A breeding context with every judge-derived channel emptied."""
    return {
        "question": question,
        "elites": [], "dropped": [],
        "found_excerpts": [], "rejected_excerpts": [],
        "tried": tried,
        "explain_mechanism": bool(cfg.get("explain_mechanism")),
        "fused": bool(cfg.get("fuse_population")),
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default=os.path.join(ROOT, "collections/trqa/config.json"))
    p.add_argument("--subset", required=True)
    p.add_argument("--gen0-dir", required=True)
    p.add_argument("--match-archive", default="main_campaign",
                   help="Run whose per-campaign archive size this arm matches.")
    p.add_argument("--against", default="main_campaign")
    p.add_argument("--out", help="Per-query recalls + queries (keep LOCAL).")
    args = p.parse_args()

    load_env(os.path.join(ROOT, ".env"))
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is not set and .env did not supply it.")

    cfg = json.load(open(args.config))
    if os.environ.get("TRQA_DIR"):
        cfg["trqa_dir"] = os.environ["TRQA_DIR"]
    cache = cfg.get("trqa_cache") or os.path.join(cfg["trqa_dir"], "cache")
    key, qtext = {}, {}
    for line in open(os.path.join(cache, "labels.jsonl")):
        row = json.loads(line)
        key[row["query_id"]] = set(row["relevant"])
    for line in open(os.path.join(cfg["trqa_dir"], "queries_ecommerce_test.jsonl")):
        row = json.loads(line)
        qtext[row["id"]] = row["question"]

    qids = [l.strip() for l in open(args.subset) if l.strip()]
    engine = TrqaEngine(cfg)
    cost = CostTracker()
    breeder = make_trqa_breeder(cfg, cost)
    print(f"{len(qids)} campaigns, {CALLS} blind calls each, "
          f"model {cfg['breeder_model']}", flush=True)

    static, sizes, fallbacks = {}, [], 0
    keep = {}
    t0 = time.time()
    for i, qid in enumerate(qids, 1):
        target = archive_size(args.match_archive, qid)
        pop = json.load(open(os.path.join(args.gen0_dir, f"{qid}.json")))
        queries = [{"branch": q["branch"], "query": q["query"]} for q in pop]
        want = max(0, target - len(queries))
        per = math.ceil(want / CALLS) if want else 0

        for c in range(CALLS):
            need = min(per, target - len(queries))
            if need <= 0:
                break
            tried = [(q["branch"], q["query"]) for q in queries]
            before = breeder.fallbacks_used
            out = breeder.breed(blind_context(cfg, qtext[qid], tried), need)
            fallbacks += breeder.fallbacks_used - before
            seen = {(q["branch"], q["query"].lower().strip()) for q in queries}
            for q in out:
                k = (q["branch"], q["query"].lower().strip())
                if k not in seen:
                    seen.add(k)
                    queries.append({"branch": q["branch"], "query": q["query"]})

        score = collections.defaultdict(float)
        for q in queries:
            hits = engine.search(q["branch"], q["query"], cfg["search_k"])
            if not hits:
                continue
            for ent, rank in first_rank_per_filing(hits).items():
                score[ent] += 1.0 / (RRF_K + rank)
        fused = sorted(score, key=lambda e: -score[e])
        rel = key[qid]
        static[qid] = {b: len(rel & set(fused[:b])) / len(rel) for b in BUDGETS}
        sizes.append((len(queries), target))
        keep[qid] = {"queries": queries, "recall": static[qid], "archive_target": target}
        print(f"  {i}/{len(qids)}  {len(queries)}/{target} queries  "
              f"r@1000 {100*static[qid][1000]:.1f}  [{time.time()-t0:.0f}s]", flush=True)

    c = cost.summary()
    print(f"\ncost ${c['dollars']:.4f} over {c['calls']} calls; "
          f"breeder fallbacks {fallbacks} (must be 0)")
    print(f"queries written: mean {statistics.mean(n for n, _ in sizes):.1f} "
          f"against archive target mean {statistics.mean(t for _, t in sizes):.1f}")

    evo = campaign_curve(args.against, BUDGETS)
    qs = sorted(set(evo) & set(static))
    print(f"\nstatic-74 (blind) vs {args.against} -> {len(qs)} paired campaigns\n")
    print(f"{'budget':>7}{'static-74':>11}{'evolution':>11}{'diff':>9}"
          f"{'wins':>7}{'loss':>6}{'ties':>6}{'sign p':>9}")
    for b in BUDGETS:
        s = [static[q][b] for q in qs]
        e = [evo[q][b] for q in qs]
        d = [x - y for x, y in zip(e, s)]          # evolution minus static
        w = sum(v > 1e-9 for v in d)
        l = sum(v < -1e-9 for v in d)
        print(f"{b:>7}{100*statistics.mean(s):>11.2f}{100*statistics.mean(e):>11.2f}"
              f"{100*statistics.mean(d):>+9.2f}{w:>7}{l:>6}{len(qs)-w-l:>6}"
              f"{sign_p(w, w + l):>9.4f}")
    print("\ndiff is EVOLUTION minus STATIC-74: positive means the feedback loop")
    print("earns its place at matched query count. The archive-fusion arm is the")
    print("other comparison and is scored free by replay_archive.py on these ids.")

    if args.out:
        json.dump(keep, open(args.out, "w"), indent=2)
        print(f"per-query -> {args.out}  (CONTAINS TRQA QUERY TEXT: keep local)")


if __name__ == "__main__":
    main()
