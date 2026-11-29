"""Paired sign test over two bake-off arms, at several judgment budgets.

The loop reads `remaining` only as a stop condition, so a budget-1000 run's first
k judgments are exactly what a budget-k run would have spent. judgments.jsonl is
ordered by seq, so recall@k is recoverable for every k <= budget at zero cost.
That matters on TRQA: answer sets are <=50 entities (median 20), so budget 1000 is
~50x the median and both arms can sit on the ceiling, where a sign test is blind.
"""
import json, math, os, sys
ROOT = "/home/abhis/NextGen/Evolutionary-Search-for-Find-All-Agent-Queries"
KS = [100, 200, 300, 500, 1000]


def recalls(run_id):
    """{query_id: {k: recall}} plus {query_id: n_relevant}."""
    root = os.path.join(ROOT, "eval/runs", run_id)
    out, rel = {}, {}
    for qid in sorted(os.listdir(root)):
        d = os.path.join(root, qid)
        if not os.path.isdir(d):
            continue
        n = json.load(open(os.path.join(d, "result.json")))["relevant"]
        hits = [0] * (max(KS) + 1)
        for line in open(os.path.join(d, "judgments.jsonl")):
            r = json.loads(line)
            if r["relevant"] and r["seq"] <= max(KS):
                hits[r["seq"]] = 1
        run = 0
        cum = []
        for s in range(max(KS) + 1):
            run += hits[s]
            cum.append(run)
        out[qid] = {k: (cum[k] / n if n else 0.0) for k in KS}
        rel[qid] = n
    return out, rel


def sign_p(wins, n):
    """Exact two-sided binomial, p=0.5. Ties excluded by the caller."""
    if n == 0:
        return 1.0
    k = max(wins, n - wins)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n)


if __name__ == "__main__":
    a_id, b_id = sys.argv[1], sys.argv[2]
    A, rel = recalls(a_id)
    B, _ = recalls(b_id)
    ids = [q for q in sorted(A) if q in B]

    print(f"{len(ids)} paired queries   arm A = {a_id}   arm B = {b_id}\n")
    print(f"{'query':<14}{'rel':>5}" + "".join(f"{'A@'+str(k):>9}{'B@'+str(k):>9}" for k in KS))
    for q in ids:
        print(f"{q:<14}{rel[q]:>5}" + "".join(f"{A[q][k]:>9.3f}{B[q][k]:>9.3f}" for k in KS))

    print(f"\n{'budget':>8}{'meanA':>9}{'meanB':>9}{'diff':>9}{'B wins':>9}{'ties':>7}{'p':>9}  verdict")
    for k in KS:
        wins = sum(B[q][k] - A[q][k] > 1e-9 for q in ids)
        ties = sum(abs(B[q][k] - A[q][k]) <= 1e-9 for q in ids)
        n_eff = len(ids) - ties
        ma = sum(A[q][k] for q in ids) / len(ids)
        mb = sum(B[q][k] for q in ids) / len(ids)
        p = sign_p(wins, n_eff)
        v = "B" if p < 0.05 and wins * 2 > n_eff else ("A" if p < 0.05 else "no call")
        print(f"{k:>8}{ma:>9.4f}{mb:>9.4f}{mb-ma:>+9.4f}{wins:>5}/{n_eff:<3}{ties:>7}{p:>9.4f}  {v}")

    print()
    for name in (a_id, b_id):
        s = json.load(open(os.path.join(ROOT, "eval/runs", name, "summary.json")))
        c = s["breeding_cost"]
        print(f"{name:<22}{c['calls']:>5} calls  ${c['dollars']:.4f}  {s['seconds']:.0f}s")
