"""What does an adaptive generation 0 buy, in recall?

RESULTS_trqa_starvation.md rejected the fixed back-loaded schedule: at 20 judgments
11 of 50 campaigns reach generation 1 with zero positives and the breeder writes
blind. It proposed instead ending generation 0 when it has k positives, capped at
the current allowance, and RESULTS_trqa_adaptive_gen0.md showed that rule is not a
tuned constant -- smooth in k, same k on the tuning set, and it transfers across an
860x density difference.

What neither measured is whether the freed budget is worth anything. This does, on
the cached rankings, against the same `progressive` arm every schedule was compared
on.

THE STOP IS COMPUTED ON THIS REPLAY'S OWN GENERATION-0 ORDER, not on the logged
run's. The replay fuses the gen-0 archive rows and walks down that list; the stop
fires on the k-th relevant entity it meets. That is exactly the information the live
loop has -- the judge returns relevant/not for every entity it pays for -- and it
keeps the arm internally consistent, which reading the stop out of judgments.jsonl
would not (that stream includes the amplify step, which no replay arm models).

Not leakage. The rule reads judgment OUTCOMES, which the ledger already exposes to
the loop. It never reads the answer key for an entity it has not paid to judge.

THE CAVEAT IS UNCHANGED AND IT IS THE BIG ONE. The archive is frozen at what a run
spending a full generation 0 actually bred. An early stop would change the breeding,
and no log contains the result. This bounds what the freed budget is worth if the
breeder is unharmed; RESULTS_trqa_starvation.md is the evidence that it would not be
harmed much, and the live run is still the only honest test.

Free: no API calls, no searches. Reuses the fusion-sweep pickle.

  .venv/bin/python scripts/trqa/replay_adaptive_recall.py \
      --subset collections/trqa/main50_ids.txt --cache <ranks_main50.pkl>
"""
import argparse
import collections
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

import pickle                                                     # noqa: E402
from replay_sweep2 import BUDGETS, TOP, fuse, progressive, scale, SCHEDULES  # noqa: E402
from report_campaign import campaign_curve, sign_p                # noqa: E402

GEN0_CAP = 100          # the current allowance; the rule never spends more
POP = 12                # population size, collections/trqa/config.json


# Shape for generations 1..6 when `backload` is on, from the hard back-loaded
# schedule. Starving LATE generations is far safer than starving generation 0:
# evolve.py:544 falls back to `ledger.found()`, so once anything has been found at
# all the excerpt slots stay filled whatever a later generation spends.
BACKLOAD = (60, 110, 170, 200, 220, 220)


def adaptive(rows, rel, k, c, cap=GEN0_CAP, total=TOP, backload=False):
    """progressive(), but generation 0 stops on evidence instead of on a number.

    Everything after generation 0 is the current flat shape over whatever is left,
    so the ONLY difference from the `current` arm is where generation 0 ends.
    """
    gens = sorted({r["generation"] for r in rows})
    order, seen = [], set()

    g0 = [r for r in rows if r["generation"] <= gens[0]]
    found = 0
    for ent in fuse(g0):
        if len(order) >= cap:
            break
        if ent in seen:
            continue
        seen.add(ent)
        order.append(ent)
        found += ent in rel
        if found >= k and len(order) >= c * POP:
            break
    spent0 = len(order)

    later = gens[1:]
    if later:
        rest = total - spent0
        if backload:
            w = [BACKLOAD[min(i, len(BACKLOAD) - 1)] for i in range(len(later))]
            quotas = [rest * x / sum(w) for x in w]
        else:
            quotas = [rest / len(later)] * len(later)
        budget = float(spent0)
        for g, q in zip(later, quotas):
            budget += q
            pool = [r for r in rows if r["generation"] <= g]
            for ent in fuse(pool):
                if len(order) >= min(TOP, int(round(budget))):
                    break
                if ent not in seen:
                    seen.add(ent)
                    order.append(ent)
    for ent in fuse(rows):                      # finish on the full archive
        if len(order) >= TOP:
            break
        if ent not in seen:
            seen.add(ent)
            order.append(ent)
    return order, spent0, found


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default=os.path.join(ROOT, "collections/trqa/config.json"))
    p.add_argument("--subset", required=True)
    p.add_argument("--cache", required=True)
    p.add_argument("--against", default="main_campaign")
    args = p.parse_args()

    cfg = json.load(open(args.config))
    if os.environ.get("TRQA_DIR"):
        cfg["trqa_dir"] = os.environ["TRQA_DIR"]
    cdir = cfg.get("trqa_cache") or os.path.join(cfg["trqa_dir"], "cache")
    key = {}
    for line in open(os.path.join(cdir, "labels.jsonl")):
        row = json.loads(line)
        key[row["query_id"]] = set(row["relevant"])

    qids = [l.strip() for l in open(args.subset) if l.strip()]
    data = pickle.load(open(args.cache, "rb"))

    # (k, c, cap). The cap is the second half of the tradeoff: it decides what
    # happens to a campaign whose generation 0 never finds k positives. A low cap
    # hands those campaigns over starved, which is the fixed schedule's failure
    # mode re-entering through the back door, so recall and risk are reported side
    # by side and no single winner is named.
    RULES = [("adaptive k=1", 1, 0, 100), ("adaptive k=2", 2, 0, 100),
             ("adaptive k=3", 3, 0, 100), ("adaptive k=4", 4, 0, 100),
             ("adaptive k=3 c=2", 3, 2, 100), ("adaptive k=5 c=2", 5, 2, 100),
             ("adaptive k=2 cap60", 2, 0, 60), ("adaptive k=3 cap60", 3, 0, 60),
             ("adaptive k=2 cap40", 2, 0, 40), ("adaptive k=3 cap40", 3, 0, 40),
             ("adaptive k=3 cap20", 3, 0, 20),
             ("k=1 +backload", 1, 0, 100, True),
             ("k=2 +backload", 2, 0, 100, True),
             ("k=3 +backload", 3, 0, 100, True),
             ("k=3 cap60 +backload", 3, 0, 60, True),
             ("k=4 +backload", 4, 0, 100, True)]
    RULES = [r if len(r) == 5 else (*r, False) for r in RULES]
    REF = ["current  100/150*6", "back-loaded", "hard back-loaded"]

    rec = collections.defaultdict(dict)
    spent = collections.defaultdict(list)
    blind = collections.defaultdict(list)
    full = {}
    for qid in qids:
        rows = data.get(qid) or []
        if not rows:
            continue
        rel = key[qid]
        n = len(rel)
        for name in REF:
            a = SCHEDULES[name]
            o = progressive(rows, a)
            rec[name][qid] = {b: len(rel & set(o[:b])) / n for b in BUDGETS}
            spent[name].append(a[0])
            # how many positives THIS arm had found when generation 0 handed over
            seen, got = set(), 0
            for ent in fuse([r for r in rows if r["generation"] == 0]):
                if len(seen) >= a[0]:
                    break
                seen.add(ent)
                got += ent in rel
            blind[name].append(got)
        for name, k, c, cap, bl in RULES:
            o, s0, got = adaptive(rows, rel, k, c, cap=cap, backload=bl)
            rec[name][qid] = {b: len(rel & set(o[:b])) / n for b in BUDGETS}
            spent[name].append(s0)
            blind[name].append(got)
        o = fuse(rows)
        full[qid] = {b: len(rel & set(o[:b])) / n for b in BUDGETS}

    qs = sorted(rec[REF[0]])
    evo = campaign_curve(args.against, BUDGETS)
    base = REF[0]
    print(f"{len(qs)} campaigns. Baseline is the `{base}` progressive arm; "
          f"`evolution` is the paid run.\n")
    print(f"{'arm':>20}{'gen0':>7}{'blind':>7}{'<3':>5}" + "".join(f"{b:>8}" for b in BUDGETS)
          + f"{'d@100':>8}{'p@100':>8}{'d@400':>8}{'p@400':>8}")
    for name in REF + [r[0] for r in RULES]:
        bl = blind[name]
        row = (f"{name:>20}{statistics.median(spent[name]):>7.0f}"
               f"{100*sum(g == 0 for g in bl)/len(bl):>7.0f}"
               f"{100*sum(g < 3 for g in bl)/len(bl):>5.0f}"
               + "".join(f"{100*statistics.mean(rec[name][q][b] for q in qs):>8.2f}"
                         for b in BUDGETS))
        for b in (100, 400):
            d = [rec[name][q][b] - rec[base][q][b] for q in qs]
            w = sum(v > 1e-9 for v in d)
            l = sum(v < -1e-9 for v in d)
            row += f"{100*statistics.mean(d):>+8.2f}{sign_p(w, w+l):>8.4f}"
        print(row)
    print(f"{'full archive (bound)':>20}{'-':>7}{'-':>7}{'-':>5}"
          + "".join(f"{100*statistics.mean(full[q][b] for q in qs):>8.2f}" for b in BUDGETS))
    print(f"{'evolution (paid)':>20}{'-':>7}{'-':>7}{'-':>5}"
          + "".join(f"{100*statistics.mean(evo[q][b] for q in qs if q in evo):>8.2f}"
                    for b in BUDGETS))
    print("\n'gen0' is the MEDIAN judgments generation 0 took before handing over.")
    print("'blind' is the % of campaigns handing over with ZERO positives -- the")
    print("breeder writing generation 1 with no excerpts. '<3' is the % handing over")
    print("with fewer than three, which is half the excerpt slots empty.")
    print("'full archive' lets every query vote from judgment 1, which no run can do.")
    print("\nMULTIPLE COMPARISONS: same 50 campaigns, more variants. Any winner here")
    print("is a hypothesis for the 40 untouched held-out ids, not a result.")


if __name__ == "__main__":
    main()
