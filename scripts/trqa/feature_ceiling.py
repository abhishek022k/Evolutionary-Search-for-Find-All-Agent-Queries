"""Is there signal left in the reachable pool that our ranker never uses?

The re-rank/explore split (eval/RESULTS_trqa_static_gen0.md) showed that 97.8% of
each answer set is already REACHABLE by the generation-0 population and that 99.1%
of what breeding recovers was reachable all along, just ranked too low. So the
remaining headroom is a RANKING problem, not a retrieval one. This probe asks
whether the features we can compute about a reachable entity are rich enough to
close it, before anyone spends a dollar building an online reranker.

Four arms, all free (no API calls; the qrels are the oracle):

  static    rank the pool by summed consensus RRF -- what the loop does today.
  ceiling   fit on the pool's TRUE labels and rank it. Deliberately cheating and
            in-sample: an upper bound on what a LINEAR combination of these
            features can do. It is always logistic regression, never the boosted
            tree -- a tree with 200 iterations memorises 4,000 points and scores
            100.00 at every budget, which measures capacity, not signal.
            If this is low, no amount of online learning will help.
  cv        5-fold out-of-fold predictions within the query. Same features, no
            cheating about WHICH entities were seen -- does the signal generalise?
  online    the algorithm we would actually ship: judge the top J by static order,
            train on those J (plus Rocchio centroids built from them), re-rank the
            rest, keep judging. Directly comparable to the campaign at the same
            budget, and it spends no LLM calls at all.

Features are label-free except in `online`, where the Rocchio centroids come from
the judged prefix only -- that is true relevance feedback, not an oracle.

  JAVA_HOME=... TRQA_DIR=... .venv/bin/python scripts/trqa/feature_ceiling.py \
      --subset collections/trqa/main50_ids.txt --gen0-dir collections/trqa/gen0_main50 \
      [--against main_campaign] [--baselines ...] [--out ...]
"""
import argparse
import collections
import json
import os
import statistics
import sys
import time
import warnings

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

from engine import TrqaEngine                                     # noqa: E402
from ledger import first_rank_per_filing                          # noqa: E402
from report_campaign import campaign_curve, sign_p                # noqa: E402

warnings.filterwarnings("ignore")

RRF_K = 60
BUDGETS = (100, 200, 400, 600, 800, 1000)
BRANCHES = ("bm25", "embedding", "exact")
TOP = max(BUDGETS)


# -- the pool ---------------------------------------------------------------

def entity_rows(engine, ents):
    """Each entity's corpus row range. Entities are contiguous, so this is a slice."""
    names, start = engine._ent_names, engine._ent_start
    n_rows = len(engine._docids)
    out = []
    for e in ents:
        pos = np.searchsorted(names, e.encode(), sorter=engine._ent_order)
        j = int(engine._ent_order[pos])
        s = int(start[j])
        t = int(start[j + 1]) if j + 1 < len(start) else n_rows
        out.append((s, t))
    return out


def build_pool(engine, population, qvec, search_k):
    """Everything generation 0 can reach, with the features we could compute online."""
    acc = {}
    for q in population:
        hits = engine.search(q["branch"], q["query"], search_k)
        if not hits:
            continue
        npass = collections.Counter(ent for _cid, ent, _r in hits)
        for ent, rank in first_rank_per_filing(hits).items():
            a = acc.get(ent)
            if a is None:
                a = acc[ent] = {"rrf": 0.0, "ranks": [], "branch": collections.Counter(),
                                "pass": 0}
            a["rrf"] += 1.0 / (RRF_K + rank)
            a["ranks"].append(rank)
            a["branch"][q["branch"]] += 1
            a["pass"] += npass[ent]

    ents = sorted(acc, key=lambda e: -acc[e]["rrf"])          # static order
    spans = entity_rows(engine, ents)
    rows = np.concatenate([np.arange(s, t) for s, t in spans])
    bounds = np.cumsum([0] + [t - s for s, t in spans])
    P = np.asarray(engine._vectors[rows], dtype="float32")
    P /= np.linalg.norm(P, axis=1, keepdims=True) + 1e-9
    cos = P @ (qvec / (np.linalg.norm(qvec) + 1e-9))
    seg = bounds[:-1]
    n_pass = np.diff(bounds).astype("float32")
    cos_mean = np.add.reduceat(cos, seg) / n_pass
    cos_max = np.maximum.reduceat(cos, seg)
    E = np.add.reduceat(P, seg, axis=0) / n_pass[:, None]      # entity centroid
    E /= np.linalg.norm(E, axis=1, keepdims=True) + 1e-9

    feats = []
    for i, e in enumerate(ents):
        a = acc[e]
        r = a["ranks"]
        feats.append([
            np.log(a["rrf"]), float(len(r)),
            float(a["branch"]["bm25"]), float(a["branch"]["embedding"]),
            float(a["branch"]["exact"]),
            np.log(min(r)), np.log(statistics.mean(r)), np.log(max(r)),
            np.log(max(r)) - np.log(min(r)),
            float(a["pass"]), n_pass[i], a["pass"] / (len(r) * n_pass[i]),
            float(cos_mean[i]), float(cos_max[i]),
        ])
    return ents, np.asarray(feats, dtype="float32"), E


# -- the arms ---------------------------------------------------------------

def model(kind):
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    if kind == "gbm":
        return HistGradientBoostingClassifier(max_iter=200, max_depth=4,
                                              learning_rate=0.1, random_state=0,
                                              class_weight="balanced")
    return make_pipeline(StandardScaler(),
                         LogisticRegression(max_iter=2000, C=1.0,
                                            class_weight="balanced"))


def recalls(order, rel, n_rel):
    """Recall at every budget for a judging order (a list of entity ids)."""
    return {b: len(rel & set(order[:b])) / n_rel for b in BUDGETS}


def rocchio(E, judged_idx, y):
    """Cosine to the judged-relevant and judged-irrelevant centroids. True labels
    only from what has actually been judged -- not pseudo-relevance feedback."""
    pos = [i for i in judged_idx if y[i] == 1]
    neg = [i for i in judged_idx if y[i] == 0]
    cols = []
    for group in (pos, neg):
        if group:
            c = E[group].mean(axis=0)
            c /= np.linalg.norm(c) + 1e-9
            cols.append(E @ c)
        else:
            cols.append(np.zeros(len(E), dtype="float32"))
    return np.column_stack(cols + [cols[0] - cols[1]])


def run_query(ents, X, E, rel, kind, prime):
    y = np.array([1 if e in rel else 0 for e in ents])
    n_rel = len(rel)
    out = {"static": recalls(ents, rel, n_rel)}

    if y.sum() < 2:                       # nothing to fit on; every arm is static
        for arm in ("ceiling", "cv", "online"):
            out[arm] = out["static"]
        return out, y

    m = model("logreg").fit(X, y)
    p = m.predict_proba(X)[:, 1]
    out["ceiling"] = recalls([ents[i] for i in np.argsort(-p)], rel, n_rel)

    from sklearn.model_selection import StratifiedKFold
    folds = min(5, int(y.sum()))
    oof = np.zeros(len(y))
    for tr, te in StratifiedKFold(n_splits=folds, shuffle=True,
                                  random_state=0).split(X, y):
        oof[te] = model(kind).fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
    out["cv"] = recalls([ents[i] for i in np.argsort(-oof)], rel, n_rel)

    # online: judge `prime` by the static order, learn, re-rank the remainder.
    judged = list(range(min(prime, len(ents))))
    rest = np.array([i for i in range(len(ents)) if i >= prime], dtype=int)
    if y[judged].sum() >= 2 and len(rest):
        Xf = np.hstack([X, rocchio(E, judged, y)])
        mm = model(kind).fit(Xf[judged], y[judged])
        pr = mm.predict_proba(Xf[rest])[:, 1]
        order = [ents[i] for i in judged] + [ents[i] for i in rest[np.argsort(-pr)]]
    else:
        order = ents
    out["online"] = recalls(order, rel, n_rel)
    return out, y


# -- reporting --------------------------------------------------------------

def table(name, per_query, qs, ref=None, ref_name=""):
    print(f"\n{name}")
    head = f"{'budget':>7}" + "".join(f"{a:>10}" for a in ARMS)
    if ref:
        head += f"{ref_name:>11}{'online-ref':>12}{'wins':>6}{'loss':>6}{'sign p':>9}"
    print(head)
    for b in BUDGETS:
        row = f"{b:>7}" + "".join(
            f"{100*statistics.mean(per_query[a][q][b] for q in qs):>10.2f}" for a in ARMS)
        if ref:
            d = [per_query["online"][q][b] - ref[q][b] for q in qs]
            w = sum(v > 1e-9 for v in d)
            l = sum(v < -1e-9 for v in d)
            row += (f"{100*statistics.mean(ref[q][b] for q in qs):>11.2f}"
                    f"{100*statistics.mean(d):>+12.2f}{w:>6}{l:>6}"
                    f"{sign_p(w, w + l):>9.4f}")
        print(row)


ARMS = ("static", "ceiling", "cv", "online")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default=os.path.join(ROOT, "collections/trqa/config.json"))
    p.add_argument("--subset", required=True)
    p.add_argument("--gen0-dir", required=True)
    p.add_argument("--against", help="campaign run id to pair against")
    p.add_argument("--model", default="gbm", choices=("gbm", "logreg"),
                   help="learner for cv and online; ceiling is always logreg")
    p.add_argument("--prime", type=int, default=400,
                   help="judgments spent on the static order before the re-rank")
    p.add_argument("--limit", type=int)
    p.add_argument("--out")
    args = p.parse_args()

    cfg = json.load(open(args.config))
    if os.environ.get("TRQA_DIR"):
        cfg["trqa_dir"] = os.environ["TRQA_DIR"]
    cache = cfg.get("trqa_cache") or os.path.join(cfg["trqa_dir"], "cache")
    key = {}
    for line in open(os.path.join(cache, "labels.jsonl")):
        row = json.loads(line)
        key[row["query_id"]] = set(row["relevant"])
    qtext = {}
    for line in open(os.path.join(cfg["trqa_dir"], "queries_ecommerce_test.jsonl")):
        row = json.loads(line)
        qtext[row["id"]] = row["question"]

    qids = [l.strip() for l in open(args.subset) if l.strip()][: args.limit]
    engine = TrqaEngine(cfg)
    print(f"{len(qids)} queries, model={args.model}, prime={args.prime}", flush=True)

    per_query = {a: {} for a in ARMS}
    pool_size, reach, prevalence = [], [], []
    t0 = time.time()
    for i, qid in enumerate(qids, 1):
        pop = json.load(open(os.path.join(args.gen0_dir, f"{qid}.json")))
        qvec = engine.embedder.encode_queries([qtext[qid]])[0]
        ents, X, E = build_pool(engine, pop, np.asarray(qvec, dtype="float32"),
                                cfg["search_k"])
        rel = key[qid]
        res, y = run_query(ents, X, E, rel, args.model, args.prime)
        for a in ARMS:
            per_query[a][qid] = res[a]
        pool_size.append(len(ents))
        reach.append(y.sum() / len(rel))
        prevalence.append(y.sum() / len(ents))
        if i % 5 == 0:
            print(f"  {i}/{len(qids)}  [{time.time()-t0:.0f}s]", flush=True)

    print(f"\npool: median {statistics.median(pool_size):.0f} entities "
          f"(min {min(pool_size)}, max {max(pool_size)}); "
          f"reachable {100*statistics.mean(reach):.1f}% of the answer set; "
          f"prevalence {100*statistics.mean(prevalence):.2f}%")

    qs = sorted(qids)
    ref, ref_name = None, ""
    if args.against:
        evo = campaign_curve(args.against, BUDGETS)
        qs = sorted(set(qs) & set(evo))
        ref, ref_name = evo, "evolution"
    table(f"recall @ entities examined  ({len(qs)} queries)", per_query, qs,
          ref, ref_name)
    print("\nceiling is fit IN-SAMPLE on true labels: an upper bound, not a result.")
    print(f"online judges the first {args.prime} in static order, "
          f"then re-ranks the rest with {args.model} + Rocchio centroids.")

    if args.out:
        json.dump({a: per_query[a] for a in ARMS}, open(args.out, "w"), indent=2)
        print(f"per-query -> {args.out}")


if __name__ == "__main__":
    main()
