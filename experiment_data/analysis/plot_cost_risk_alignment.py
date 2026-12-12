"""Render Figure 4 from the case-level results."""
from sensitivity_figures import save
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

BLUE, ORANGE, GREEN, GREY = "#2F6B9A", "#F58518", "#59A14F", "#8A8A8A"
RHOS = [-1.0, -0.5, 0.0, 0.5, 1.0]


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


def draw(rows, directory):
    def pct(r, a, b="SL"):
        return 100 * (r[a + "_objective"] - r[b + "_objective"]) / r[b + "_objective"]

    main_rows = {rho: [r for r in rows if r["mode"] == "main" and r["rho"] == rho] for rho in RHOS}
    ctrl = [r for r in rows if r["mode"] == "propmid"]
    setup_style()
    fig, axes = plt.subplots(1, 3, figsize=(11.8, 3.9), dpi=260)
    x = np.arange(len(RHOS))
    labels = [f"{r:g}" for r in RHOS]
    # (a) deviating tasks
    ax = axes[0]
    dev = [sum(r["SL_deviating"] for r in main_rows[rho]) for rho in RHOS]
    ax.bar(x, dev, width=0.62, color=BLUE, zorder=3)
    cdev = sum(r["SL_deviating"] for r in ctrl)
    ax.bar([len(RHOS) + 0.35], [cdev], width=0.62, color="white", edgecolor=GREY, hatch="///", zorder=3)
    for xi, v in list(zip(x, dev)) + [(len(RHOS) + 0.35, cdev)]:
        ax.annotate(f"{v}", (xi, v), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=9)
    ax.set_xticks(list(x) + [len(RHOS) + 0.35])
    ax.set_xticklabels(labels + ["Control"], fontsize=9.5)
    ax.set_ylim(0, 70)
    ax.set_xlabel(r"Cost-risk correlation $\rho$", fontsize=10.5)
    ax.set_ylabel("Deviating tasks in SL (of 150)", fontsize=10.5)
    ax.set_title("(a) Carrier deviations", fontsize=11.5, pad=8)
    ax.grid(True, axis="y", alpha=0.22, linewidth=0.7)
    ax.tick_params(labelsize=9.5)
    # (b) price of autonomy and value of anticipation, instances with deviations
    ax = axes[1]
    for k, (key, color, marker, off, lab) in enumerate(
        [
            ("pa", BLUE, "o", -0.14, r"$Z_{\rm BL}$ vs. $Z_{\rm SL}$"),
            ("voa", ORANGE, "s", 0.14, r"Realized SL vs. $Z_{\rm BL}$"),
        ]
    ):
        for xi, rho in zip(x, RHOS):
            c = [r for r in main_rows[rho] if r["SL_deviating"] > 0]
            vals = [pct(r, "BL") if key == "pa" else pct(r, "NV", "BL") for r in c]
            jitter = np.linspace(-0.05, 0.05, len(vals)) if len(vals) > 1 else [0]
            ax.scatter(
                xi + off + np.array(jitter),
                vals,
                s=16,
                color=color,
                marker=marker,
                alpha=0.45,
                edgecolor="none",
                zorder=2,
            )
            ax.plot(
                [xi + off - 0.1, xi + off + 0.1], [np.mean(vals)] * 2, color=color, linewidth=2.2, zorder=3
            )
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_xlabel(r"Cost-risk correlation $\rho$", fontsize=10.5)
    ax.set_ylabel("Difference (%)", fontsize=10.5)
    ax.set_title("(b) Objective differences", fontsize=11.5, pad=8)
    ax.grid(True, axis="y", alpha=0.22, linewidth=0.7)
    ax.tick_params(labelsize=9.5)
    ax.legend(
        handles=[
            Line2D(
                [],
                [],
                color=BLUE,
                marker="o",
                linestyle="-",
                linewidth=2,
                markersize=4,
                label=r"$Z_{\rm BL}$ vs. $Z_{\rm SL}$",
            ),
            Line2D(
                [],
                [],
                color=ORANGE,
                marker="s",
                linestyle="-",
                linewidth=2,
                markersize=4,
                label=r"Realized SL vs. $Z_{\rm BL}$",
            ),
        ],
        loc="upper left",
        frameon=False,
        fontsize=8.8,
    )
    # (c) screening: cheap arcs in SL reserved network
    ax = axes[2]
    share = [100 * np.mean([r["SL_cheapQ1"] / r["SL_lanes"] for r in main_rows[rho]]) for rho in RHOS]
    lanes = [np.mean([r["SL_lanes"] for r in main_rows[rho]]) for rho in RHOS]
    ax.plot(
        x, share, color=GREEN, marker="o", linewidth=2.0, markersize=5, markeredgecolor="white", zorder=3
    )
    ax.set_ylabel("Cheapest-quarter arcs among\nSL reserved arcs (%)", fontsize=10)
    ax.set_ylim(0, 32)
    ax.tick_params(axis="y", labelsize=9.5)
    ax2 = ax.twinx()
    ax2.plot(
        x,
        lanes,
        color=GREY,
        marker="s",
        linewidth=1.6,
        markersize=4.5,
        linestyle="--",
        markeredgecolor="white",
        zorder=3,
    )
    ax2.set_ylabel("SL reserved arcs", fontsize=10)
    ax2.set_ylim(20, 44)
    ax2.tick_params(axis="y", labelsize=9.5)
    ax.legend(
        handles=[
            Line2D([], [], color=GREEN, marker="o", linewidth=2.0, markersize=5, label="Share (left axis)"),
            Line2D(
                [],
                [],
                color=GREY,
                marker="s",
                linewidth=1.6,
                linestyle="--",
                markersize=4.5,
                label="Reserved arcs (right axis)",
            ),
        ],
        loc="upper left",
        frameon=False,
        fontsize=8.8,
    )
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.tick_params(axis="x", labelsize=9.5)
    ax.set_xlabel(r"Cost-risk correlation $\rho$", fontsize=10.5)
    ax.set_title("(c) Reserved network under SL", fontsize=11.5, pad=8)
    ax.grid(True, axis="y", alpha=0.22, linewidth=0.7)
    fig.subplots_adjust(left=0.06, right=0.94, bottom=0.2, top=0.88, wspace=0.42)
    save(fig, directory, "figure_4_cost_risk_alignment")
