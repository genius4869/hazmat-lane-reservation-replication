"""Render Figure 6 from the case-level results."""
from sensitivity_figures import save
import math
from collections import defaultdict
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, MaxNLocator, FixedLocator

STYLES = {12: ("#2F6B9A", "o"), 18: ("#F58518", "s"), 24: ("#59A14F", "^")}
SIZES = {18: 6.4, 12: 5.0, 24: 4.2}  # stacked so coincident markers stay visible
ORDER = (18, 12, 24)


def setup_style():
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.edgecolor": "#333333",
            "axes.linewidth": 0.9,
            "figure.facecolor": "white",
            "savefig.facecolor": "white",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "mathtext.fontset": "dejavusans",
        }
    )


def plot_curve(ax, rows, color, marker, small=False):
    x = [p["B"] for p in rows]
    y = [p["objective"] if p["status"] == "CERTIFIED_OPTIMAL" else math.nan for p in rows]
    ax.plot(
        x,
        y,
        color=color,
        marker=marker,
        markersize=3.2 if small else 5.0,
        linewidth=1.25 if small else 2.0,
        markeredgewidth=0.45 if small else 0.55,
        markeredgecolor="white",
        zorder=3,
    )


def budget_panel(ax, budget):
    values = []
    for n, (color, marker) in STYLES.items():
        plot_curve(ax, budget[n], color, marker)
        values.extend(p["objective"] for p in budget[n] if p["status"] == "CERTIFIED_OPTIMAL")
    ax.axvline(10000, color="#8A8A8A", linestyle="--", linewidth=1.0, alpha=0.7)
    ax.set_title("(c) Lane-reservation budget", fontsize=11.5, pad=8)
    ax.set_xlabel(r"$B$", fontsize=10.5)
    ax.set_ylabel("Optimal objective value", fontsize=10.5)
    ax.grid(True, axis="both", alpha=0.22, linewidth=0.7)
    ax.tick_params(axis="both", labelsize=9.5)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.yaxis.set_major_locator(MaxNLocator(5))
    lo, hi = min(values), max(values)
    pad = max((hi - lo) * 0.14, hi * 0.015)
    ax.set_ylim(lo - pad, hi + pad)
    ax.margins(x=0.04)
    ax.set_xticks([0, 2000, 4000, 6000, 8000, 10000])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.tick_params(axis="x", labelsize=8.6)
    small = ax.inset_axes([0.40, 0.56, 0.56, 0.36])
    subset = []
    for n, (color, marker) in STYLES.items():
        pts = [p for p in budget[n] if 0 <= p["B"] <= 2000]
        plot_curve(small, pts, color, marker, small=True)
        subset.extend(p["objective"] for p in pts if p["status"] == "CERTIFIED_OPTIMAL")
    small.set_xlim(-50, 2050)
    ymin, ymax = min(subset), max(subset)
    small.set_ylim(ymin - 0.12 * (ymax - ymin), ymax + 0.12 * (ymax - ymin))
    small.set_xticks([0, 500, 1000, 2000])
    small.yaxis.set_major_locator(MaxNLocator(3))
    small.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v / 1000:.0f}k"))
    small.tick_params(axis="both", labelsize=7, pad=1.5, length=2)
    small.grid(alpha=0.17, linewidth=0.5)
    small.set_facecolor("white")
    small.set_title(r"$0\leq B\leq 2000$", fontsize=8, pad=3)
    for spine in small.spines.values():
        spine.set_linewidth(0.7)
        spine.set_color("#666666")


def draw(data, directory):
    impact, budget = defaultdict(dict), defaultdict(list)
    for r in data["impact"]:
        assert r["status"] == "CERTIFIED_OPTIMAL"
        impact[r["tasks"]][r["K_I"]] = (r["D0"], r["risk"])
    for r in data["budget"]:
        budget[r["tasks"]].append(r)
    for pts in budget.values():
        pts.sort(key=lambda r: r["B"])
    setup_style()
    fig, axes = plt.subplots(1, 3, figsize=(11.8, 4.35), dpi=260)
    for z, n in enumerate(ORDER):
        color, marker = STYLES[n]
        ks = sorted(impact[n])
        base = impact[n][1.0]
        imp = [100 * (impact[n][k][0] / base[0] - 1) for k in ks]
        risk = [100 * (impact[n][k][1] / base[1] - 1) for k in ks]
        for ax, y in zip(axes[:2], (imp, risk)):
            ax.plot(
                ks,
                y,
                color=color,
                marker=marker,
                markersize=SIZES[n],
                linewidth=2.0,
                markeredgewidth=0.55,
                markeredgecolor="white",
                zorder=3 + z,
            )
    for ax, title in zip(axes[:2], ("(a) Traffic impact $D_0$", "(b) Robust risk")):
        ax.set_xscale("log")
        ax.xaxis.set_major_locator(FixedLocator([0.5, 1, 10, 100, 1000]))
        ax.xaxis.set_minor_locator(FixedLocator([2, 5, 20, 50, 200, 500]))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
        ax.axvline(1, color="#8A8A8A", linestyle="--", linewidth=1.0, alpha=0.7)
        ax.axhline(0, color="#BBBBBB", linewidth=0.8, zorder=1)
        ax.set_title(title, fontsize=11.5, pad=8)
        ax.set_xlabel(r"$K_I$", fontsize=10.5)
        ax.set_ylabel(r"Change relative to $K_I=1$ (%)", fontsize=10.5)
        ax.grid(True, axis="both", alpha=0.22, linewidth=0.7)
        ax.tick_params(axis="both", labelsize=9.5)
    axes[0].set_ylim(-104, 8)
    axes[1].set_ylim(-2.5, 33)
    budget_panel(axes[2], budget)
    handles = [
        Line2D([], [], color=c, marker=m, markersize=5, linewidth=2, label=f"{s} tasks")
        for s, (c, m) in STYLES.items()
    ]
    handles.append(Line2D([], [], color="#8A8A8A", linestyle="--", linewidth=1, label="Baseline setting"))
    fig.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.995),
        ncol=4,
        frameon=False,
        fontsize=9.5,
        columnspacing=2.0,
    )
    fig.subplots_adjust(left=0.07, right=0.985, bottom=0.19, top=0.82, wspace=0.42)
    save(fig, directory, "figure_6_traffic_and_budget")
