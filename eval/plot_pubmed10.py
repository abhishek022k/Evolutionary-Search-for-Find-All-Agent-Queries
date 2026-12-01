"""F1 over all 10 PubMed questions: recall vs judgments for RRF, evolution and the rewriter.

Reads judgments.jsonl from the run directories (decompress first:
`find eval/runs -name '*.jsonl.xz' -exec xz -dk {} +`). No API calls. The run sets are
the ones eval/paired_ci.py uses for the headline numbers: rrf = cmp_rrf_gen0_<q>,
evolution = lb_haiku_ctl_<q>_s<seed> (Sid's control), rewriter = pubmed_rw150x3c_haiku.
Optional arms (T2 ablations) are drawn when --extra names them and their runs exist.

    .venv/bin/python eval/plot_pubmed10.py
    .venv/bin/python eval/plot_pubmed10.py --extra raw p12 --out-prefix eval/results/t2_pubmed10
"""
import argparse
import json
import os
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RELEVANT = {"water_pollutants": 597, "susceptibility_testing": 592, "antibacterials": 1841,
            "combination_chemo": 451, "antivirals": 1052, "hypoglycemics": 819,
            "kinase_inhibitors": 595, "adherence": 1090, "health_kap": 540,
            "postop_complications": 2037}
TITLES = {"water_pollutants": "Water pollutants", "susceptibility_testing": "Susceptibility tests",
          "antibacterials": "Antibacterials", "combination_chemo": "Combination chemo",
          "antivirals": "Antivirals", "hypoglycemics": "Hypoglycemics",
          "kinase_inhibitors": "Kinase inhibitors", "adherence": "Adherence",
          "health_kap": "Health knowledge/attitudes", "postop_complications": "Postop complications"}
SEEDS = (1, 2, 3)
STEP, BUDGET = 100, 4000
# Run-id pattern, legend label, colour, line style. Colours match plot_t1_pubmed.py.
ARMS = {
    "rrf": ("cmp_rrf_gen0_{q}", "RRF (static, no LLM)", "#8a8a8a", (0, (4, 3))),
    "evo": ("lb_haiku_ctl_{q}_s{s}", "Evolution (~29 LLM calls)", "#257de0", "-"),
    "rw3": ("pubmed_rw150x3c_haiku_{q}_s{s}", "Rewriter, 3 queries/call (~29 calls)",
            "#f2a600", "-"),
    "raw": ("pubmed_raw_haiku_{q}_s{s}", "Evolution, novelty fitness off", "#6a4ce2", "-"),
    "p12": ("pubmed_p12_haiku_{q}_s{s}", "Evolution, population 12", "#00b894", "-"),
}
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"


def curve(run):
    """Found after every STEP judgments up to BUDGET; a run that stopped early holds."""
    path = os.path.join("eval", "runs", run, "judgments.jsonl")
    if not os.path.exists(path):
        return None
    found, out = 0, []
    for i, line in enumerate(open(path), 1):
        found += bool(json.loads(line)["relevant"])
        if i % STEP == 0:
            out.append(found)
        if i >= BUDGET:
            break
    while len(out) < BUDGET // STEP:
        out.append(found)
    return out


def load(arm):
    """{question: [curve per seed]} with recall in %, for the questions this arm has."""
    spec = ARMS[arm][0]
    out = {}
    for q, total in RELEVANT.items():
        runs = [spec.format(q=q)] if "{s}" not in spec else [spec.format(q=q, s=s) for s in SEEDS]
        curves = [curve(r) for r in runs]
        if all(curves):
            out[q] = [[100 * v / total for v in c] for c in curves]
    return out


def style_axis(ax):
    ax.set_xlim(0, BUDGET)
    ax.set_ylim(0, 100)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#bdbdbd")
    ax.tick_params(colors=TEXT2, length=0, pad=6)


def spread(ys, gap):
    order = sorted(range(len(ys)), key=lambda i: ys[i])
    out = list(ys)
    for a, b in zip(order, order[1:]):
        if out[b] - out[a] < gap:
            out[b] = out[a] + gap
    return out


def mean_chart(data, arms, out, title, subtitle):
    xs = [0] + [STEP * (i + 1) for i in range(BUDGET // STEP)]
    qs = [q for q in RELEVANT if all(q in data[a] for a in arms)]
    fig, ax = plt.subplots(figsize=(9, 5.6))
    ends = []
    for arm in arms:
        _, label, color, ls = ARMS[arm]
        n_seeds = len(data[arm][qs[0]])
        per_seed = [[statistics.mean(data[arm][q][s][i] for q in qs)
                     for i in range(BUDGET // STEP)] for s in range(n_seeds)]
        mean = [0] + [statistics.mean(p[i] for p in per_seed) for i in range(BUDGET // STEP)]
        if n_seeds > 1:
            lo = [0] + [min(p[i] for p in per_seed) for i in range(BUDGET // STEP)]
            hi = [0] + [max(p[i] for p in per_seed) for i in range(BUDGET // STEP)]
            ax.fill_between(xs, lo, hi, color=color, alpha=0.16, lw=0, zorder=2)
        ax.plot(xs, mean, color=color, lw=2.2, ls=ls, zorder=3, solid_capstyle="round",
                label=label)
        ends.append((mean[-1], color))
    for (y, color), ly in zip(ends, spread([e[0] for e in ends], gap=3.2)):
        ax.plot([BUDGET], [y], "o", ms=6, color=color, zorder=4, markeredgecolor="white",
                markeredgewidth=1.5)
        # A key dot beside each label, so stacked labels still map to their line.
        ax.plot([BUDGET + 90], [ly], "o", ms=5, color=color, clip_on=False, zorder=4)
        ax.annotate(f"{y:.1f}%", xy=(BUDGET, y), xytext=(BUDGET + 160, ly), fontsize=10,
                    color=TEXT, va="center", annotation_clip=False)
    style_axis(ax)
    ax.set_xticks([0, 1000, 2000, 3000, 4000])
    ax.set_xticklabels(["0", "1,000", "2,000", "3,000", "4,000"])
    ax.set_xlabel("Judgments spent", color=TEXT2)
    ax.set_ylabel(f"Recall, mean of {len(qs)} questions (%)", color=TEXT2)
    ax.legend(loc="lower right", frameon=False, fontsize=10, labelcolor=TEXT)
    fig.suptitle(title, x=0.075, ha="left", y=0.985, fontsize=12.5, color=TEXT)
    fig.text(0.075, 0.935, subtitle, ha="left", va="top", fontsize=9.5, color=TEXT2,
             linespacing=1.5)
    fig.tight_layout(rect=(0, 0, 0.95, 0.86))
    fig.savefig(out, dpi=180, facecolor="white")
    plt.close(fig)
    print(f"wrote {out}")


def panel_chart(data, arms, out, title):
    xs = [0] + [STEP * (i + 1) for i in range(BUDGET // STEP)]
    fig, axes = plt.subplots(2, 5, figsize=(16, 7.2), sharex=True, sharey=True)
    for ax, q in zip(axes.flat, RELEVANT):
        for arm in arms:
            if q not in data[arm]:
                continue
            _, label, color, ls = ARMS[arm]
            seeds = data[arm][q]
            mean = [0] + [statistics.mean(s[i] for s in seeds) for i in range(BUDGET // STEP)]
            if len(seeds) > 1:
                lo = [0] + [min(s[i] for s in seeds) for i in range(BUDGET // STEP)]
                hi = [0] + [max(s[i] for s in seeds) for i in range(BUDGET // STEP)]
                ax.fill_between(xs, lo, hi, color=color, alpha=0.16, lw=0, zorder=2)
            ax.plot(xs, mean, color=color, lw=1.8, ls=ls, zorder=3)
        ax.set_title(f"{TITLES[q]} · {RELEVANT[q]:,}", loc="left", fontsize=10, color=TEXT)
        style_axis(ax)
        ax.set_xticks([0, 2000, 4000])
        ax.set_xticklabels(["0", "2k", "4k"])
    for ax in axes[1]:
        ax.set_xlabel("Judgments", color=TEXT2)
    for ax in axes[:, 0]:
        ax.set_ylabel("Recall (%)", color=TEXT2)
    handles = [plt.Line2D([], [], color=ARMS[a][2], lw=2, ls=ARMS[a][3]) for a in arms]
    fig.legend(handles, [ARMS[a][1] for a in arms], loc="upper left", ncol=len(arms),
               frameon=False, bbox_to_anchor=(0.04, 0.95), fontsize=10, labelcolor=TEXT)
    fig.suptitle(title, x=0.04, ha="left", y=0.995, fontsize=12.5, color=TEXT)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(out, dpi=170, facecolor="white")
    plt.close(fig)
    print(f"wrote {out}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--extra", nargs="*", default=[], choices=["raw", "p12"])
    p.add_argument("--out-prefix", default="eval/results/f1_pubmed10")
    args = p.parse_args()
    arms = ["rrf", "evo", "rw3"] + args.extra
    data = {a: load(a) for a in arms}
    for a in arms:
        print(f"{a}: {len(data[a])} questions with complete logs")
    sub = ("Haiku 5.5, budget 4,000, 3 seeds (band = range over seeds).\nPaired 95% CIs at "
           "4,000: evolution − RRF +10.9 [+7.4, +14.6]; rewriter − evolution +2.1 [+0.8, +3.5]")
    title = "PubMed, 10 questions: iterating beats RRF; a rewriter edges evolution"
    if args.extra:
        sub = "Haiku 5.5, budget 4,000, 3 seeds (band = range over seeds)."
        title = "PubMed, 10 questions: evolution ablations against the default loop"
    mean_chart(data, arms, f"{args.out_prefix}_mean.png", title, sub)
    panel_chart(data, arms, f"{args.out_prefix}_panels.png",
                "PubMed, recall vs judgments, per question (relevant count after the name)")


if __name__ == "__main__":
    main()
