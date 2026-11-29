"""Run evolutionary campaigns over TRQA. One campaign per TRQA query.

A TRQA "query" is a find-all task: a question whose answer is a set of products.
So one TRQA query == one campaign == one EvolutionRun, judged against that query's
entity-level answer key.

Two things this driver exists to get right.

**The engine is built once and reused across every campaign.** Loading the 5.6 GB
HNSW index costs ~50 s, and the first searches after that cost ~500 ms each while
the graph pages fault in, settling to ~20 ms once warm. Per-process that is a
one-off; per-campaign it would dominate everything. It also means campaigns run
sequentially in one process by design -- resident set is ~7.8 GB of an 11 GB
machine, so a second process would swap.

**gen0 is generated from the question text, not hand-written.** On SEC and PubMed
generation-0 queries are hand-written per question before anyone sees a label. With
100 campaigns that is impossible, so the breeder writes gen0 from the question
alone. That still honours the leakage rule -- the question is what a real agent is
given -- but it is a different protocol from the other two collections and is
recorded as such in LANE_C.md and must be stated in the report.

  TRQA_DIR=... JAVA_HOME=... .venv/bin/python scripts/trqa/run_campaign.py \
      --queries 10 --stub --budget 200
"""
import argparse
import collections
import json
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

from engine import TrqaEngine                                      # noqa: E402
from trqa_loop import TrqaEvolutionRun, make_trqa_breeder          # noqa: E402
from judge import CostTracker                                      # noqa: E402

from run_evolution import git_commit, load_env                     # noqa: E402

DEFAULT_BRANCH_QUOTA = {"bm25": 2, "embedding": 2, "exact": 2}


def branch_quota(cfg):
    """Per-branch gen0 counts. Overridable so the mix itself can be ablated.

    This used to be a BRANCH_PLAN tuple that was only ever read for its LENGTH --
    the branch on each query came from the breeder, not the plan, so the name
    promised an allocation nothing enforced. Measured consequence: 4 of 20 TRQA
    gen0 populations came back 3 exact / 2 bm25 / 1 embedding, and `exact` is the
    weakest branch we have (1.18 finds per 100 judged against bm25's 1.96).
    """
    q = dict(DEFAULT_BRANCH_QUOTA)
    q.update(cfg.get("gen0_branch_quota") or {})
    return {b: int(c) for b, c in q.items() if int(c) > 0}


def stub_gen0(question):
    """Deterministic gen0 for --stub, so engine tests cost nothing and repeat exactly.

    Not a serious query writer: it exists so the plumbing can be exercised without
    an API call. Real runs use the breeder.
    """
    words = [w.strip(",.?\"'").lower() for w in question.split()]
    content = [w for w in words if len(w) > 3]
    pairs = [" ".join(content[i:i + 2]) for i in range(0, max(len(content) - 1, 1), 2)]
    out = []
    plan = [b for b, c in DEFAULT_BRANCH_QUOTA.items() for _ in range(c)]
    for i, branch in enumerate(plan):
        if branch == "exact":
            text = pairs[i % len(pairs)] if pairs else question[:20]
        elif branch == "bm25":
            text = " ".join(content[i::2]) or question
        else:
            text = question
        out.append({"query_id": f"g0-{i+1}", "branch": branch, "query": text})
    return out


def seeded_gen0(cfg, question):
    """The question itself, issued verbatim on the branches config names.

    The baseline's entire move is to run the question against the retriever, and it
    beats our whole opening population at low budget: generation 0 scores 0.174 at a
    budget of 100 entities where RRF scores 0.251. Withholding the question from our
    own method was not a design choice, it was an oversight. The question is what any
    agent is handed, so this reads no label and breaks no leakage rule.
    """
    return [{"query_id": f"g0-seed-{b}", "branch": b, "query": question}
            for b in (cfg.get("gen0_seed_question") or [])]


def breeder_gen0(breeder, question, quota, seeded=(), cfg=None):
    """Ask the breeder for the opening population, from the question text alone.

    The quota is passed into the prompt rather than applied afterwards: the branch
    determines how the query text must be written (`exact` wants 2-3 words, the
    embedding branch wants a sentence), so a query cannot be moved between branches
    once written. A deviation is reported by the caller, never silently repaired.
    """
    n = sum(quota.values())
    context = {"question": question, "found_excerpts": [], "missed_excerpts": [],
               "rejected_excerpts": [], "elites": [], "dropped": [], "generation": 0,
               "branch_notes": "", "examples": [], "found": 0, "budget_left": 0,
               "branch_quota": quota, "gen0": True, "seeded": list(seeded),
               "free_branch": bool((cfg or {}).get("free_branch_choice")),
               "explain_mechanism": bool((cfg or {}).get("explain_mechanism")),
               "fused": bool((cfg or {}).get("fuse_population"))}
    queries = breeder.breed(context, n)
    return [{"query_id": f"g0-{i+1}", "branch": q["branch"], "query": q["query"]}
            for i, q in enumerate(queries)]


def load_or_make_gen0(args, cfg, breeder, qid, question, quota):
    """gen0 for one query, reused across arms when --gen0-dir is given.

    Both arms of an ablation have to open from the same queries. If each arm let its
    own breeder write gen0, a breeder-model comparison would measure gen0 quality and
    breeding quality together, and the pairing that makes a 10-query sign test valid
    would be gone.
    """
    cached = os.path.join(args.gen0_dir, f"{qid}.json") if args.gen0_dir else None
    if cached and os.path.exists(cached):
        return json.load(open(cached))
    if args.stub:
        gen0 = stub_gen0(question)
    else:
        seeds = seeded_gen0(cfg, question)
        # The seeded slots come out of the quota, they do not add to the population.
        left = collections.Counter(quota)
        left.subtract(collections.Counter(q["branch"] for q in seeds))
        left = {b: c for b, c in left.items() if c > 0}
        gen0 = seeds + breeder_gen0(breeder, question, left,
                                    seeded=[q["branch"] for q in seeds], cfg=cfg)
    got = collections.Counter(q["branch"] for q in gen0)
    if (not args.stub and not cfg.get("free_branch_choice")
            and got != collections.Counter(quota)):
        # Loud, not repaired: the text is written for the branch it came back on.
        print(f"    WARNING {qid}: gen0 branch mix {dict(got)} != requested {quota}",
              flush=True)
    if cached:
        json.dump(gen0, open(cached, "w"), indent=2)
    return gen0


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default=os.path.join(ROOT, "collections/trqa/config.json"))
    p.add_argument("--queries", type=int, default=10,
                   help="How many TRQA queries to sample (random, see --sample-seed).")
    p.add_argument("--sample-seed", type=int, default=0,
                   help="Seed for the query sample. Same seed = same queries.")
    p.add_argument("--query-ids", help="Comma-separated TRQA query ids; overrides --queries.")
    p.add_argument("--subset", help="File with one TRQA query id per line (the frozen set).")
    p.add_argument("--budget", type=int)
    p.add_argument("--seed", type=int)
    p.add_argument("--max-generations", type=int)
    p.add_argument("--breeder-model")
    p.add_argument("--fitness-mode", choices=["novelty", "raw"])
    p.add_argument("--elite-mode", choices=["per_branch", "global"])
    p.add_argument("--stub", action="store_true", help="Deterministic breeder, no API calls.")
    p.add_argument("--gen0-dir",
                   help="Reuse/persist gen0 per query id here. Both arms of an "
                        "ablation must share one, or they start from different "
                        "openers and the comparison is confounded.")
    p.add_argument("--resume", action="store_true",
                   help="Skip campaigns that already wrote a result. For paid runs.")
    p.add_argument("--run-id")
    p.add_argument("--set", action="append", default=[], metavar="KEY=JSON",
                   help="Override a config key, e.g. --set elite_tiebreak_recent=true. "
                        "Keeps an ablation's arms in the command that ran them instead "
                        "of in a config file that drifts between runs.")
    args = p.parse_args()

    load_env(os.path.join(ROOT, ".env"))
    if not args.stub and not os.environ.get("ANTHROPIC_API_KEY"):
        # Fail here, not after the 50 s index load and the first campaign's searches.
        raise SystemExit("ANTHROPIC_API_KEY is not set and .env did not supply it. "
                         "Pass --stub to run without a breeder.")

    cfg = json.load(open(args.config))
    if os.environ.get("TRQA_DIR"):
        cfg["trqa_dir"] = os.environ["TRQA_DIR"]
    for key, value in (("breeder_model", args.breeder_model),
                       ("fitness_mode", args.fitness_mode),
                       ("elite_mode", args.elite_mode),
                       ("seed", args.seed)):
        if value is not None:
            cfg[key] = value
    for item in args.set:
        key, _, raw = item.partition("=")
        try:
            cfg[key] = json.loads(raw)
        except json.JSONDecodeError:
            cfg[key] = raw            # bare strings need no quoting
    budget = args.budget if args.budget is not None else cfg["judgment_budget"]
    seed = cfg.get("seed", 0)

    cache = cfg.get("trqa_cache") or os.path.join(cfg["trqa_dir"], "cache")
    key = {}
    for line in open(os.path.join(cache, "labels.jsonl")):
        row = json.loads(line)
        key[row["query_id"]] = set(row["relevant"])
    questions = {}
    for line in open(os.path.join(cfg["trqa_dir"], "queries_ecommerce_test.jsonl")):
        row = json.loads(line)
        questions[row["id"]] = row["question"]

    if args.query_ids:
        qids = [q.strip() for q in args.query_ids.split(",") if q.strip()]
    elif args.subset:
        qids = [q.strip() for q in open(args.subset) if q.strip()]
    else:
        # Random, NOT sorted(key)[:n]. Query ids carry the product category, so the
        # alphabetical prefix is one category: sorted(key)[:10] is 9/10 SUNG and
        # sorted(key)[:100] covers 9 of 63 categories. Sampling alphabetically would
        # have measured one category and called it TRQA.
        qids = sorted(random.Random(args.sample_seed).sample(sorted(key), args.queries))
    unknown = [q for q in qids if q not in key]
    if unknown:
        raise SystemExit(f"{len(unknown)} query ids are not in the answer key: {unknown[:3]}")

    run_id = args.run_id or f"trqa_{time.strftime('%Y%m%d_%H%M%S')}"
    out_root = os.path.join(ROOT, "eval", "runs", run_id)
    os.makedirs(out_root, exist_ok=args.resume)
    if args.gen0_dir:
        os.makedirs(args.gen0_dir, exist_ok=True)

    t0 = time.time()
    engine = TrqaEngine(cfg)
    entities = engine.entity_ids()
    print(f"{run_id}: engine up in {time.time()-t0:.0f}s, {len(entities):,} entities, "
          f"{len(qids)} campaigns, budget {budget}, "
          f"breeder {'stub' if args.stub else cfg['breeder_model']}", flush=True)

    cost = CostTracker()
    breeder = make_trqa_breeder(cfg, cost, stub=args.stub)
    quota = branch_quota(cfg)
    print(f"gen0 branch quota {quota}", flush=True)
    rows = []
    for n, qid in enumerate(qids, 1):
        question, relevant = questions[qid], key[qid]
        log_dir = os.path.join(out_root, qid)
        done = os.path.join(log_dir, "result.json")
        if args.resume and os.path.exists(done):
            rows.append(json.load(open(done)))
            print(f"  [{n}/{len(qids)}] {qid}  (resumed)", flush=True)
            continue
        labels = {e: (e in relevant) for e in entities}
        gen0 = load_or_make_gen0(args, cfg, breeder, qid, question, quota)
        os.makedirs(log_dir, exist_ok=True)
        json.dump(gen0, open(os.path.join(log_dir, "gen0.json"), "w"), indent=2)

        t = time.time()
        run = TrqaEvolutionRun(engine, labels, entities, cfg, breeder, log_dir, budget,
                               question, seed=seed)
        try:
            run.run(gen0, max_generations=args.max_generations or cfg["max_generations"])
        finally:
            run.finish()
        found = len(run.ledger.found())
        row = {"query_id": qid, "relevant": len(relevant), "found": found,
               "recall": found / len(relevant) if relevant else 0.0,
               "judgments": run.judge.used, "generations": len(run.generations),
               "seconds": round(time.time() - t, 1)}
        json.dump(row, open(done, "w"), indent=2)
        rows.append(row)
        print(f"  [{n}/{len(qids)}] {qid}  {found}/{len(relevant)} "
              f"recall {row['recall']:.3f}  {row['judgments']} judged  "
              f"{row['generations']} gens  {row['seconds']:.0f}s", flush=True)

    mean = sum(r["recall"] for r in rows) / len(rows) if rows else 0.0
    summary = {"run_id": run_id, "git_commit": git_commit(), "queries": len(rows),
               "config_overrides": args.set,
               "budget": budget, "seed": seed,
               "breeder": "stub" if args.stub else cfg["breeder_model"],
               "fitness_mode": cfg.get("fitness_mode", "novelty"),
               "elite_mode": cfg.get("elite_mode", "per_branch"),
               "mean_recall": mean, "breeding_cost": cost.summary(),
               "seconds": round(time.time() - t0, 1), "per_query": rows}
    json.dump(summary, open(os.path.join(out_root, "summary.json"), "w"), indent=2)
    print(f"\nmean entity recall {mean:.4f} over {len(rows)} queries   "
          f"[{time.time()-t0:.0f}s]  -> eval/runs/{run_id}/summary.json")


if __name__ == "__main__":
    main()
