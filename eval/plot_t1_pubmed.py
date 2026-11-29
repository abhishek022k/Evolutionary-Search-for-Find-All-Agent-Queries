"""F1 for PubMed: recall vs judgments, one panel per question. Reads the curves file
written by analyze_t1_pubmed.py. No API calls. Two charts: the T1 arms, and the arms
matched at ~29 LLM calls. Each arm keeps one color across both charts.

    .venv/bin/python eval/plot_t1_pubmed.py
"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RELEVANT = {"antibacterials": 1841, "water_pollutants": 597,
            "susceptibility_testing": 592, "combination_chemo": 451}
TITLES = {"antibacterials": "Antibacterial agents", "water_pollutants": "Water pollutants",
          "susceptibility_testing": "Susceptibility testing",
          "combination_chemo": "Combination chemotherapy"}
# Baseline in neutral gray; each learning arm keeps its categorical slot in both charts.
STYLE = {
    "rrf": ("RRF (static)", "#8a8a8a", (0, (4, 3))),
    "evo": ("Evolution (~29 calls)", "#257de0", "-"),
    "evoG": ("Evolution, global elites (~27 calls)", "#ee7fac", "-"),
    "rw150c": ("Rewriter, 1 query/call (capped ~29)", "#6a4ce2", "-"),
    "rw150x3c": ("Rewriter, 3 queries/call (capped ~29)", "#f2a600", "-"),
    "rw150": ("Rewriter 150 (~97 calls)", "#f47230", "-"),
    "rw25": ("Rewriter 25 (~300 calls)", "#00b894", "-"),
}
CHARTS = {
    "eval/results/t1_pubmed_f1.png": (
        ["rrf", "evo", "rw150", "rw25"],
        "PubMed: recall vs judgments (Haiku writer; mean of 3 seeds, band = range; "
        "end labels = papers found)"),
    "eval/results/t1_pubmed_equal_calls.png": (
        ["rrf", "evo", "evoG", "rw150c", "rw150x3c"],
        "PubMed at equal LLM calls (~29 per run, ~$0.02-0.03): recall vs judgments"),
}
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"


def spread(ys, gap):
    """Nudge end labels apart so they never overlap; keeps their order."""
    order = sorted(range(len(ys)), key=lambda i: ys[i])
    out = list(ys)
    for a, b in zip(order, order[1:]):
        if out[b] - out[a] < gap:
            out[b] = out[a] + gap
    return out


def main():
    curves = json.load(open("eval/results/t1_pubmed_curves.json"))
    for out, (arms, title) in CHARTS.items():
        draw(curves, arms, title, out)


def draw(curves, arms, title, out):
    plt.rcParams.update({"font.size": 10, "font.family": "sans-serif"})
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.6), sharex=True, sharey=True)
    for ax, (q, total) in zip(axes.flat, RELEVANT.items()):
        ends = []
        xs_ideal = list(range(0, 4001, 100))
        ax.plot(xs_ideal, [100 * min(x, total) / total for x in xs_ideal], color="#c4c4c4",
                lw=1, ls=":", zorder=1)
        for arm in arms:
            name, color, ls = STYLE[arm]
            c = curves[q].get(arm)
            if not c:
                continue
            xs = [0] + c["judgments"]
            mean = [0] + [100 * v / total for v in c["mean"]]
            if c["seeds"] > 1:
                lo = [0] + [100 * v / total for v in c["min"]]
                hi = [0] + [100 * v / total for v in c["max"]]
                ax.fill_between(xs, lo, hi, color=color, alpha=0.14, lw=0, zorder=2)
            ax.plot(xs, mean, color=color, lw=2, ls=ls, zorder=3,
                    solid_capstyle="round")
            ends.append((mean[-1], c["mean"][-1], name, color))
        ys = spread([e[0] for e in ends], gap=4.2)
        for (y, found, name, color), ly in zip(ends, ys):
            ax.plot([4000], [y], "o", ms=5, color=color, zorder=4,
                    markeredgecolor="white", markeredgewidth=1.5)
            ax.annotate(f"{found:.0f}", xy=(4000, y), xytext=(4080, ly), fontsize=9,
                        color=TEXT, va="center")
        ax.set_title(f"{TITLES[q]}  ·  {total:,} relevant", loc="left", fontsize=11,
                     color=TEXT, pad=8)
        ax.set_xlim(0, 4000)
        ax.set_ylim(0, 100)
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color("#bdbdbd")
        ax.tick_params(colors=TEXT2, length=0, pad=6)
    for ax in axes[1]:
        ax.set_xlabel("Judgments spent", color=TEXT2)
        ax.set_xticks([0, 1000, 2000, 3000, 4000])
        ax.set_xticklabels(["0", "1,000", "2,000", "3,000", "4,000"])
    for ax in axes[:, 0]:
        ax.set_ylabel("Recall (%)", color=TEXT2)
    handles = [plt.Line2D([], [], color=STYLE[a][1], lw=2, ls=STYLE[a][2]) for a in arms]
    handles.append(plt.Line2D([], [], color="#c4c4c4", lw=1, ls=":"))
    labels = [STYLE[a][0] for a in arms] + ["Perfect (every judgment relevant)"]
    fig.legend(handles, labels, loc="upper left", ncol=3, frameon=False,
               bbox_to_anchor=(0.06, 0.955), fontsize=9.5, labelcolor=TEXT)
    fig.suptitle(title, x=0.06, ha="left", y=0.995, fontsize=12, color=TEXT)
    fig.tight_layout(rect=(0, 0, 0.97, 0.93))
    fig.savefig(out, dpi=180, facecolor="white")
    plt.close(fig)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
