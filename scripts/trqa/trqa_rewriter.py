"""The adaptive baseline on TRQA: one writer, no population, no novelty selection.

endterm_plan.md:25 calls "no adaptive baseline" the biggest hole in the project, and
:182 names the iterative LLM rewriter the sharp one -- "it has everything we have
except population + novelty selection, so it isolates our actual contribution". Lane A
built it and ran it on PubMed, where it BEATS evolution at equal calls (+2.1 over 10
questions, p=0.004). It has never been run on TRQA, so our lane's headline is still
evolution against STATIC baselines only. This closes that.

Two things have to be right or the comparison is worthless.

1 THE BRANCH GUIDE. rewriter.build_rewrite_prompt uses breeder.BRANCH_GUIDE, which is
  SEC-shaped: it calls `exact` COMPLETE, when on TRQA that branch is cut at k and the
  four phrases the config offered as examples were 72-97.6% truncated. Running the
  baseline with that guide would quietly cripple it -- the exact failure
  endterm_plan.md:189 warns is "the cheapest way for a reviewer to dismiss the paper".
  TrqaBreeder already swaps it; so does TrqaRewriter here, through the prompt_for hook.

2 ENTITY SCORING. TRQA budgets ENTITIES, not passages, and aggregates a product's ~6.89
  passages with RRF. That lives in TrqaEvolutionRun, so TrqaRewriterRun inherits from
  both: the rewriter's run() loop over TRQA's run_population.

WHAT IS DELIBERATELY NOT GIVEN TO IT. The baseline keeps round-robin allocation, which
is what Lane A measured on PubMed. Our loop uses consensus/archive fusion, worth +7.4
points at k=100 on its own (RESULTS_trqa_improvement_arms.md), so a win here is partly
allocation and must not be reported as if it were all selection. The free follow-up is
to fuse THIS run's queries under archive fusion and score them, which separates "our
queries are better" from "our allocation is better" at no cost -- the static-74 method
(RESULTS_trqa_static74.md) pointed at the rewriter instead of at a blind writer.

PROTOCOL, FIXED BEFORE ANY NUMBER EXISTS (endterm_plan.md:188 insists on this):
  equal budget   = judgments. Both arms get judgment_budget and are scored on entities.
  max_calls      = 7, the mean breeding calls per campaign in main_campaign (7.02).
  queries/call   = 10, so it writes ~70 against the archive's ~67. Lane A's best on
                   PubMed was 3/call; at 7 calls that is 21 queries against our 67,
                   which would stack the later fusion replay in our favour.
  round_depth    = 150, one generation's allowance.
  model          = the config's breeder_model (Sonnet). Handicapping the baseline's
                   model is the weak-baseline failure the plan warns about.

  JAVA_HOME=... TRQA_DIR=... .venv/bin/python scripts/trqa/trqa_rewriter.py \
      --subset collections/trqa/abl25_ids.txt --gen0-dir collections/trqa/gen0_main50 \
      --run-id rewriter_n25 [--stub] [--queries-per-call 10] [--max-calls 7]
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

from engine import TrqaEngine                                      # noqa: E402
from judge import CostTracker                                      # noqa: E402
from rewriter import (LLMRewriter, RewriterRun, StubRewriter,      # noqa: E402
                      build_rewrite_prompt)
from run_evolution import load_env                                 # noqa: E402
from trqa_loop import (SHARED_BRANCH_GUIDE, TrqaEvolutionRun,      # noqa: E402
                       branch_guide)


class TrqaRewriter(LLMRewriter):
    """LLMRewriter with TRQA's branch guide. Only `prompt_for` differs."""

    def prompt_for(self, context):
        base = build_rewrite_prompt(context, self.words)
        shared = SHARED_BRANCH_GUIDE.format(
            **{**self.words, "DOCS": self.words["docs"].upper()})
        if shared not in base:
            raise AssertionError(
                "shared branch guide not found in the rewrite prompt; breeder.py "
                "BRANCH_GUIDE changed shape, update scripts/trqa/trqa_rewriter.py")
        return base.replace(shared, branch_guide(self.words), 1)


class TrqaRewriterRun(RewriterRun, TrqaEvolutionRun):
    """The rewriter's run() loop over TRQA's entity-aware run_population.

    MRO is TrqaRewriterRun -> RewriterRun -> TrqaEvolutionRun -> EvolutionRun, so
    RewriterRun.__init__'s super() call lands on TrqaEvolutionRun and both
    initialisers run.
    """

    def _allowance(self, generation, size):
        """Round 0 is evolution's generation 0 exactly; later rounds get round_depth.

        TrqaEvolutionRun._allowance reads `generation_allowance`, a list indexed by
        generation whose last entry repeats -- which would override the rewriter's
        round depth on every round. Round 0 must keep it, so that round 0 reproduces
        our generation 0 judgment for judgment, which is the whole basis of the
        comparison. Later rounds fall through to judge_depth x size, and RewriterRun
        swaps judge_depth to round_depth // queries_per_call before calling.
        """
        if generation == 0:
            sched = self.cfg.get("generation_allowance")
            if sched:
                return int(sched[0])
        return self.cfg["judge_depth"] * size


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default=os.path.join(ROOT, "collections/trqa/config.json"))
    p.add_argument("--subset", required=True)
    p.add_argument("--gen0-dir", required=True, help="Cached gen0, shared with the campaign.")
    p.add_argument("--run-id", required=True)
    p.add_argument("--budget", type=int)
    p.add_argument("--max-calls", type=int, default=7)
    p.add_argument("--queries-per-call", type=int, default=10)
    p.add_argument("--round-depth", type=int, default=150)
    p.add_argument("--stub", action="store_true")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--set", action="append", default=[], metavar="KEY=JSON")
    args = p.parse_args()

    load_env(os.path.join(ROOT, ".env"))
    if not args.stub and not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is not set and .env did not supply it.")

    cfg = json.load(open(args.config))
    if os.environ.get("TRQA_DIR"):
        cfg["trqa_dir"] = os.environ["TRQA_DIR"]
    for item in args.set:
        k, _, raw = item.partition("=")
        try:
            cfg[k] = json.loads(raw)
        except json.JSONDecodeError:
            cfg[k] = raw
    budget = args.budget if args.budget is not None else cfg["judgment_budget"]

    cache = cfg.get("trqa_cache") or os.path.join(cfg["trqa_dir"], "cache")
    key, questions = {}, {}
    for line in open(os.path.join(cache, "labels.jsonl")):
        row = json.loads(line)
        key[row["query_id"]] = set(row["relevant"])
    for line in open(os.path.join(cfg["trqa_dir"], "queries_ecommerce_test.jsonl")):
        row = json.loads(line)
        questions[row["id"]] = row["question"]

    qids = [q.strip() for q in open(args.subset) if q.strip()]
    unknown = [q for q in qids if q not in key]
    if unknown:
        raise SystemExit(f"{len(unknown)} query ids are not in the answer key.")

    out_root = os.path.join(ROOT, "eval", "runs", args.run_id)
    os.makedirs(out_root, exist_ok=args.resume)

    t0 = time.time()
    engine = TrqaEngine(cfg)
    entities = engine.entity_ids()
    print(f"{args.run_id}: engine up in {time.time()-t0:.0f}s, {len(qids)} campaigns, "
          f"budget {budget}, max_calls {args.max_calls}, {args.queries_per_call}/call, "
          f"round_depth {args.round_depth}, "
          f"writer {'stub' if args.stub else cfg['breeder_model']}", flush=True)

    cost = CostTracker()
    words = cfg.get("corpus") or {}
    rows = []
    for n, qid in enumerate(qids, 1):
        log_dir = os.path.join(out_root, qid)
        done = os.path.join(log_dir, "result.json")
        if args.resume and os.path.exists(done):
            rows.append(json.load(open(done)))
            print(f"  [{n}/{len(qids)}] {qid}  (resumed)", flush=True)
            continue
        gen0 = json.load(open(os.path.join(args.gen0_dir, f"{qid}.json")))
        os.makedirs(log_dir, exist_ok=True)
        json.dump(gen0, open(os.path.join(log_dir, "gen0.json"), "w"), indent=2)

        relevant = key[qid]
        labels = {e: (e in relevant) for e in entities}
        writer = (StubRewriter() if args.stub
                  else TrqaRewriter(cfg["breeder_model"], cost, words=words))
        t = time.time()
        # Only four positionals: RewriterRun injects breeder=None as a KEYWORD, so
        # log_dir/budget/question_text must be keywords too or log_dir lands in the
        # breeder slot and EvolutionRun gets two values for it.
        run = TrqaRewriterRun(engine, labels, entities, cfg,
                              log_dir=log_dir, budget=budget,
                              question_text=questions[qid], seed=cfg.get("seed", 0),
                              writer=writer, round_depth=args.round_depth,
                              max_calls=args.max_calls,
                              queries_per_call=args.queries_per_call)
        try:
            run.run(gen0)
        finally:
            run.finish()
        found = len(run.ledger.found())
        row = {"query_id": qid, "relevant": len(relevant), "found": found,
               "recall": found / len(relevant) if relevant else 0.0,
               "judgments": run.judge.used, "rounds": run.rounds,
               "writer_calls": run.writer_calls,
               "seconds": round(time.time() - t, 1)}
        json.dump(row, open(done, "w"), indent=2)
        rows.append(row)
        print(f"  [{n}/{len(qids)}] {qid}  {found}/{len(relevant)} "
              f"recall {row['recall']:.3f}  {row['judgments']} judged  "
              f"{row['rounds']} rounds, {row['writer_calls']} calls  "
              f"{row['seconds']:.0f}s  ${cost.summary()['dollars']:.4f}", flush=True)

    c = cost.summary()
    mean = sum(r["recall"] for r in rows) / len(rows) if rows else 0.0
    json.dump({"run_id": args.run_id, "queries": len(rows), "budget": budget,
               "max_calls": args.max_calls, "queries_per_call": args.queries_per_call,
               "round_depth": args.round_depth, "mean_recall": mean,
               "writer_cost": c, "per_query": rows},
              open(os.path.join(out_root, "summary.json"), "w"), indent=2)
    print(f"\nmean entity recall {mean:.4f} over {len(rows)} campaigns   "
          f"[{time.time()-t0:.0f}s]  ${c['dollars']:.4f} over {c['calls']} calls")


if __name__ == "__main__":
    main()
