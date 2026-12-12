"""Render Figure 3 from the case-level results."""
from sensitivity_figures import save
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

BLUE, ORANGE, GREEN, GREY = "#2F6B9A", "#F58518", "#59A14F", "#8A8A8A"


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
    obj = np.array([r["objective_increase_pct"] for r in rows])
    route = np.array([r["route_arcs_changed_pct"] for r in rows])
    lane = np.array([r["reserved_arcs_changed_pct"] for r in rows])
    risk_bl = np.array([r["bl_risk_change_pct"] for r in rows])
    risk_nv = np.array([r["realized_sl_risk_change_pct"] for r in rows])
    setup_style()
    fig, axes = plt.subplots(1, 2, figsize=(11.8, 4.35), dpi=260)
    # (a) objective change vs decision change
    ax = axes[0]
    ax.scatter(
        obj,
        route,
        s=34,
        color=BLUE,
        marker="o",
        edgecolor="white",
        linewidth=0.55,
        zorder=3,
        label="Route arcs changed",
    )
    ax.scatter(
        obj,
        lane,
        s=34,
        color=ORANGE,
        marker="s",
        edgecolor="white",
        linewidth=0.55,
        zorder=3,
        label="Reserved arcs changed",
    )
    ax.set_xscale("log")
    ax.set_xlim(0.01, 2.5)
    ax.set_ylim(0, 40)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.set_xlabel("Increase in government objective from SL to BL (%)", fontsize=10.5)
    ax.set_ylabel("Share of decisions changed (%)", fontsize=10.5)
    ax.set_title("(a) Objective change and decision change", fontsize=11.5, pad=8)
    ax.grid(True, alpha=0.22, linewidth=0.7)
    ax.tick_params(labelsize=9.5)
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    # (b) risk relative to the risk anticipated by SL
    ax = axes[1]
    for a, b in zip(risk_bl, risk_nv):
        ax.plot([0, 1], [a, b], color=GREY, linewidth=0.9, alpha=0.55, zorder=1)
    ax.scatter(np.zeros(12), risk_bl, s=34, color=BLUE, edgecolor="white", linewidth=0.55, zorder=3)
    ax.scatter(
        np.ones(12), risk_nv, s=34, color=ORANGE, marker="s", edgecolor="white", linewidth=0.55, zorder=3
    )
    for x, v, c in [(0, risk_bl.mean(), BLUE), (1, risk_nv.mean(), ORANGE)]:
        ax.plot([x - 0.12, x + 0.12], [v, v], color=c, linewidth=2.2, zorder=4)
        ax.annotate(f"mean {v:.3f}%", (x + 0.14, v), va="center", fontsize=9, color=c)
    ax.axhline(0, color=GREY, linestyle="--", linewidth=1.0, alpha=0.7)
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["BL design", "SL design after\ncarrier deviations"], fontsize=10)
    ax.set_xlim(-0.45, 1.6)
    ax.set_ylim(-0.2, 3.4)
    ax.set_ylabel("Risk change vs. risk anticipated by SL (%)", fontsize=10.5)
    ax.set_title("(b) Conservative transportation risk", fontsize=11.5, pad=8)
    ax.grid(True, axis="y", alpha=0.22, linewidth=0.7)
    ax.tick_params(labelsize=9.5)
    fig.subplots_adjust(left=0.07, right=0.985, bottom=0.17, top=0.88, wspace=0.28)
    save(fig, directory, "figure_3_carrier_deviations")
