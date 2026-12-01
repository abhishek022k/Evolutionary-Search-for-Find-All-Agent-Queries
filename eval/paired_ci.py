"""Paired confidence intervals for PubMed arm comparisons. Free: reads logs only.

    .venv/bin/python eval/paired_ci.py                 # the comparisons the report makes
    .venv/bin/python eval/paired_ci.py hist rw3        # one comparison, A minus B

Runs pair up by question and seed (same seed = same gen0 and the same rng start).
An arm with one run per question (RRF, Sonnet) pairs with every seed of the other.

Two numbers per comparison and budget, in recall points (A minus B):
  CI  95% bootstrap over questions, then seeds within each question. Questions are
      resampled because they, not seeds, are what varies most; with 4 of them the
      interval is honest and wide.
  p   exact sign-flip test over the 4 per-question mean differences. With 4
      questions the smallest two-sided p possible is 2/16 = 0.125, so no PubMed
      comparison can reach p < 0.05 at the question level. Say so in the report.

Recall at budget b comes from judgments.jsonl (restore with
`find eval/runs -name '*.jsonl.xz' -exec xz -dk {} +`). Arms with only summary.json
(Lane A's) have recall only where they stopped, at 4,000. A run that stalled before
b carries its final recall forward.
"""
import itertools
import json
import os
import random
import statistics as st
import sys

RUNS = "eval/runs"
# Needs all 10 questions' labels; PUBMED_LABELS points at another file built the same way.
LABELS = os.environ.get("PUBMED_LABELS", "collections/pubmed/data/labels_mesh.jsonl")
QUESTIONS = ("water_pollutants", "susceptibility_testing", "antibacterials", "combination_chemo",
             # added 2026-11-29; a comparison uses the questions both arms were run on
             "antivirals", "hypoglycemics", "kinase_inhibitors", "adherence", "health_kap",
             "postop_complications")
SEEDS = (1, 2, 3)
BUDGETS = (250, 500, 1000, 2000, 4000)
ARMS = {
    "rrf": "cmp_rrf_gen0_{q}",                       # static: gen0 fused, judged top-down
    "evo": "pubmed_evo_haiku_{q}_s{s}",              # Lane A: default loop, Haiku
    "rw1": "pubmed_rw150c_haiku_{q}_s{s}",           # Lane A: rewriter 1/call, 29 calls
    "rw3": "pubmed_rw150x3c_haiku_{q}_s{s}",         # Lane A: rewriter 3/call, 29 calls
    "no_survivors": "pubmed_evo0_haiku_{q}_s{s}",    # --elites-per-branch 0
    "d50": "pubmed_d50_haiku_{q}_s{s}",              # no survivors, 3 x 50 deep
    "hist": "pubmed_hist_haiku_{q}_s{s}",            # --history-in-prompt
    "sonnet": {"water_pollutants": "paid_sonnet_old_water_pollutants",
               "susceptibility_testing": "paid_sonnet_old_susceptibility_testing",
               "antibacterials": "paid_sonnet_antibacterials",
               "combination_chemo": "paid_sonnet_old_combination_chemo"},
    "sonnet_hist": "paid_sonnet_hist_{q}",
    # stub breeder, so these isolate metadata amplify (RESULTS_endterm_stage1.md)
    "meta_off": "lb_meta_off_{q}_s{s}",
    "meta_own": "lb_meta_own_{q}_s{s}",              # --metadata-amplify, own key hidden
    "meta_all4": "lb_meta_all4_{q}_s{s}",            # ... all four questions' keys hidden
    "fuse_all": "lb_fuse_all_{q}_s{s}",              # --fuse-population all (stub)
    "fuse_gen0": "lb_fuse_gen0_{q}_s{s}",            # --fuse-population gen0 (stub)
    "haiku_ctl": "lb_haiku_ctl_{q}_s{s}",            # default loop, Haiku, with curves
    "haiku_fuse": "lb_haiku_fuse_all_{q}_s{s}",      # --fuse-population all, Haiku
    "stub_new": "lb_stub_new_{q}_s{s}",              # stub smoke runs, the 6 added questions
    "raw": "pubmed_raw_haiku_{q}_s{s}",              # Lane A T2: --fitness-mode raw
    "p12": "pubmed_p12_haiku_{q}_s{s}",              # Lane A T2: --population-size 12
    "sonnet_rw3": "pubmed_rw150x3c_sonnet_{q}_s2020",  # Lane A: rewriter 3/call, Sonnet, capped
    "fuse500": "lb_fuse500_{q}_s{s}",
    "rw3fuse500": "lb_rw3fuse500_{q}_s{s}",          # rw3 + --fuse-population all --fuse-until 500, Haiku
    "rw3archive": "lb_rw3archive_{q}_s{s}",          # rw3 + --fuse-population archive, Haiku
    "sonnet_archive": "pubmed_archive_sonnet_{q}_s2020",       # evolution + archive, Sonnet
    "sonnet_rw3archive": "pubmed_rw3archive_sonnet_{q}_s2020",  # rw3 + archive, Sonnet
    # rw3 with full judgment logs on all 10 (Lane A's original-4 runs kept summary.json only)
    "rw3_logged": {q: ("lb_rw3_{q}_s{s}" if q in QUESTIONS[:4] else "pubmed_rw150x3c_haiku_{q}_s{s}")
                   for q in QUESTIONS},
}
COMPARISONS = (("evo", "rrf"), ("sonnet", "rrf"), ("rw3", "evo"), ("rw1", "evo"),
               ("hist", "evo"), ("hist", "rw3"), ("no_survivors", "evo"), ("d50", "evo"),
               ("sonnet_hist", "sonnet"), ("meta_own", "meta_off"), ("meta_all4", "meta_off"),
               ("meta_all4", "meta_own"), ("fuse_all", "meta_off"), ("fuse_gen0", "meta_off"),
               ("fuse_all", "fuse_gen0"), ("haiku_fuse", "haiku_ctl"), ("haiku_ctl", "evo"),
               ("haiku_fuse", "rrf"), ("haiku_ctl", "rrf"), ("raw", "haiku_ctl"),
               ("p12", "haiku_ctl"), ("sonnet_rw3", "sonnet"), ("sonnet_rw3", "rw3"),
               ("rw3archive", "rw3_logged"), ("rw3archive", "rw3fuse500"), ("rw3archive", "haiku_ctl"),
               ("sonnet_archive", "sonnet"), ("sonnet_rw3archive", "sonnet_rw3"),
               ("sonnet_rw3archive", "sonnet_archive"), ("sonnet_rw3archive", "sonnet"))


def runs_of(arm, q):
    """{seed or None: run id} for one arm and question ({} if the arm has none)."""
    spec = ARMS[arm]
    if isinstance(spec, dict):            # per-question run id or template
        if q not in spec:
            return {}
        spec = spec[q]
    if "{s}" not in spec:
        return {None: spec.format(q=q)}
    return {s: spec.format(q=q, s=s) for s in SEEDS}


def found_at(run, budget):
    """Relevant found within the first `budget` judgments, or None if unknowable."""
    path = os.path.join(RUNS, run, "judgments.jsonl")
    if os.path.exists(path):
        return sum(1 for line in open(path)
                   if (row := json.loads(line))["seq"] <= budget and row["relevant"])
    path = os.path.join(RUNS, run, "summary.json")
    if os.path.exists(path):
        summary = json.load(open(path))
        if summary["judgments_used"] <= budget:   # stopped at or before b: final count
            return summary["found"]
    return None


def cluster_ci(diffs, reps=10000, seed=0):
    """95% interval for the mean of {question: [paired differences]}, resampling
    questions and then the pairs within each question."""
    rng = random.Random(seed)
    keys = sorted(diffs)
    means = []
    for _ in range(reps):
        vals = []
        for q in rng.choices(keys, k=len(keys)):
            vals += rng.choices(diffs[q], k=len(diffs[q]))
        means.append(st.fmean(vals))
    means.sort()
    return means[int(0.025 * reps)], means[int(0.975 * reps) - 1]


def sign_flip_p(question_means):
    """Exact two-sided p: the share of sign patterns whose mean is at least as far
    from zero as the observed one."""
    observed = abs(st.fmean(question_means))
    patterns = list(itertools.product((1, -1), repeat=len(question_means)))
    hits = sum(abs(st.fmean([s * m for s, m in zip(p, question_means)])) >= observed - 1e-12
               for p in patterns)
    return hits / len(patterns)


assert cluster_ci({"a": [2.0, 2.0], "b": [2.0]}, reps=200) == (2.0, 2.0)
assert sign_flip_p([1.0, 2.0, 3.0, 4.0]) == 2 / 16
assert sign_flip_p([1.0, -1.0]) == 1.0


def questions_of(a, b):
    """The questions both arms have at least one run directory for."""
    def has(arm, q):
        return any(os.path.isdir(os.path.join(RUNS, r)) for r in runs_of(arm, q).values())
    return [q for q in QUESTIONS if has(a, q) and has(b, q)]


def compare(a, b, relevant, budget, questions=QUESTIONS):
    """{question: [A minus B in recall points]} over the pairs both arms have."""
    out = {}
    for q in questions:
        ra, rb = runs_of(a, q), runs_of(b, q)
        seeds = sorted(set(ra) & set(rb), key=str) or (
            [None] if set(ra) == {None} == set(rb) else sorted(s for s in set(ra) | set(rb) if s))
        for s in seeds:
            fa = found_at(ra.get(s, ra.get(None)), budget)
            fb = found_at(rb.get(s, rb.get(None)), budget)
            if fa is not None and fb is not None:
                out.setdefault(q, []).append(100 * (fa - fb) / relevant[q])
    return out


def main(argv):
    relevant = dict.fromkeys(QUESTIONS, 0)
    for line in open(LABELS):
        labels = json.loads(line)["labels"]
        for q in QUESTIONS:
            relevant[q] += labels[q]["answer"]
    pairs = [tuple(argv[:2])] if len(argv) >= 2 else COMPARISONS
    print("| A minus B | budget | mean (points) | 95% CI | p (sign-flip, 4 q) | A ahead | "
          "per question: water / suscept. / antibact. / combo, or named |")
    print("|---|---:|---:|---|---:|---:|---|")
    for a, b in pairs:
        qs = questions_of(a, b)
        for budget in BUDGETS:
            diffs = compare(a, b, relevant, budget, qs)
            if not qs or set(diffs) != set(qs):
                continue          # this arm has no curve at this budget (summary only)
            flat = [d for q in qs for d in diffs[q]]
            lo, hi = cluster_ci(diffs)
            per_q = [st.fmean(diffs[q]) for q in qs]
            print(f"| {a} − {b} | {budget:,} | {st.fmean(flat):+.1f} | [{lo:+.1f}, {hi:+.1f}] | "
                  f"{sign_flip_p(per_q):.3f}{'' if len(qs) == 4 else f' ({len(qs)} q)'} | {sum(d > 0 for d in flat)}/{len(flat)} | "
                  + " / ".join(f"{m:+.1f}" if qs == list(QUESTIONS[:4]) else f"{q} {m:+.1f}"
                               for q, m in zip(qs, per_q)) + " |")


if __name__ == "__main__":
    main(sys.argv[1:])
