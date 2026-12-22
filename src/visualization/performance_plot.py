"""
performance_plot.py — Comparative benchmarking plots across workloads and scales.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def plot_metric_by_profile(
    summary_df: pd.DataFrame,
    metric: str,
    ylabel: str,
    title: str,
    n_processes: int,
    output_path: str | Path,
) -> Path:
    """Grouped bar chart comparing all schedulers across workload profiles at fixed N."""
    subset = summary_df[summary_df["n_processes"] == n_processes].copy()
    profiles = list(dict.fromkeys(subset["profile"].tolist()))
    schedulers = list(dict.fromkeys(subset["scheduler"].tolist()))

    pivot = subset.pivot_table(index="profile", columns="scheduler", values=metric)
    pivot = pivot.reindex(index=profiles, columns=schedulers)

    x = np.arange(len(profiles))
    width = 0.8 / max(1, len(schedulers))
    cmap = plt.get_cmap("tab10")

    fig, ax = plt.subplots(figsize=(11.5, 4.8), dpi=220)
    for idx, sched in enumerate(schedulers):
        offset = (idx - (len(schedulers) - 1) / 2.0) * width
        vals = pivot[sched].values
        ax.bar(x + offset, vals, width=width * 0.92, label=sched, color=cmap(idx % 10))

    ax.set_xticks(x)
    ax.set_xticklabels([p.replace("_", "\n") for p in profiles], fontsize=8.5)
    ax.set_ylabel(ylabel, fontsize=9.5, fontweight="bold")
    ax.set_title(title, fontsize=11, fontweight="bold", pad=46)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)
    ax.legend(
        ncol=min(4, len(schedulers)),
        fontsize=8,
        frameon=True,
        loc="lower center",
        bbox_to_anchor=(0.5, 1.01),
    )

    plt.tight_layout()
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=220, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_scaling_curve(
    summary_df: pd.DataFrame,
    profile: str,
    metric: str,
    ylabel: str,
    title: str,
    output_path: str | Path,
) -> Path:
    """Line chart showing how a metric evolves as process count N grows."""
    subset = summary_df[summary_df["profile"] == profile].sort_values("n_processes")
    schedulers = list(dict.fromkeys(subset["scheduler"].tolist()))
    cmap = plt.get_cmap("tab10")

    fig, ax = plt.subplots(figsize=(9.5, 4.8), dpi=220)
    for idx, sched in enumerate(schedulers):
        s_data = subset[subset["scheduler"] == sched].sort_values("n_processes")
        ax.plot(
            s_data["n_processes"],
            s_data[metric],
            marker="o",
            linewidth=2.0,
            markersize=5,
            label=sched,
            color=cmap(idx % 10),
        )

    ax.set_xlabel("Number of Processes (N)", fontsize=9.5, fontweight="bold")
    ax.set_ylabel(ylabel, fontsize=9.5, fontweight="bold")
    ax.set_title(title, fontsize=11, fontweight="bold")
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend(ncol=2, fontsize=8, frameon=True)

    plt.tight_layout()
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=220, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_pareto(
    summary_df: pd.DataFrame,
    profile: str,
    n_processes: int,
    x_metric: str,
    y_metric: str,
    xlabel: str,
    ylabel: str,
    title: str,
    output_path: str | Path,
    log_y: bool = False,
) -> Path:
    """Scatter plot comparing schedulers on two metrics, highlighting QSAS."""
    subset = summary_df[
        (summary_df["profile"] == profile) & (summary_df["n_processes"] == n_processes)
    ].copy()

    fig, ax = plt.subplots(figsize=(8.8, 5.4), dpi=220)
    cmap = plt.get_cmap("tab10")

    # Deterministic label offsets so clustered schedulers never overlap
    label_offsets = {
        "QSAS": (8, -4),
        "MPP": (7, -10),
        "RR (q=4)": (7, 6),
        "SJF": (7, -12),
        "SRTF": (-28, 8),
        "AADRR": (8, 5),
        "FCFS": (-30, 7),
        "Priority-NP": (8, -12),
        "Priority-P": (8, 8),
    }

    for idx, row in enumerate(subset.itertuples(index=False)):
        sched = getattr(row, "scheduler")
        x_val = getattr(row, x_metric)
        y_val = getattr(row, y_metric)
        is_qsas = sched == "QSAS"

        ax.scatter(
            x_val,
            y_val,
            s=190 if is_qsas else 85,
            color="#DC2626" if is_qsas else cmap(idx % 10),
            marker="*" if is_qsas else "o",
            edgecolor="#0F172A",
            linewidth=0.8,
            zorder=5 if is_qsas else 3,
            label=sched,
        )
        dx, dy = label_offsets.get(sched, (6, 6 if idx % 2 == 0 else -11))
        ax.annotate(
            sched,
            (x_val, y_val),
            xytext=(dx, dy),
            textcoords="offset points",
            fontsize=8.2,
            fontweight="bold" if is_qsas else "normal",
            color="#991B1B" if is_qsas else "#1E293B",
        )

    if log_y:
        ax.set_yscale("log")

    ax.set_xlabel(xlabel, fontsize=9.5, fontweight="bold")
    ax.set_ylabel(ylabel, fontsize=9.5, fontweight="bold")
    ax.set_title(title, fontsize=11, fontweight="bold", pad=12)
    ax.grid(True, linestyle="--", alpha=0.4, which="both")
    ax.set_axisbelow(True)

    plt.tight_layout()
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=220, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_heatmap(
    pivot_df: pd.DataFrame,
    title: str,
    cbar_label: str,
    output_path: str | Path,
    fmt: str = "{:.2f}",
) -> Path:
    """Annotated heatmap with rows = A weights and columns = B weights."""
    data = pivot_df.values.astype(float)
    fig, ax = plt.subplots(figsize=(8.6, 4.6), dpi=220)

    im = ax.imshow(data, cmap="YlOrRd", aspect="auto")
    cbar = fig.colorbar(im, ax=ax)
    cbar.set_label(cbar_label, fontsize=9, fontweight="bold")

    ax.set_xticks(np.arange(len(pivot_df.columns)))
    ax.set_xticklabels([str(c) for c in pivot_df.columns], fontsize=9)
    ax.set_yticks(np.arange(len(pivot_df.index)))
    ax.set_yticklabels([str(r) for r in pivot_df.index], fontsize=9)
    ax.set_xlabel("Priority Weight (B)", fontsize=9.5, fontweight="bold")
    ax.set_ylabel("Burst Weight (A)", fontsize=9.5, fontweight="bold")
    ax.set_title(title, fontsize=11, fontweight="bold", pad=10)

    vmin, vmax = np.nanmin(data), np.nanmax(data)
    mid = vmin + (vmax - vmin) * 0.55 if vmax > vmin else vmin + 1.0
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            val = data[i, j]
            text_color = "white" if val > mid else "#0F172A"
            ax.text(
                j,
                i,
                fmt.format(val),
                ha="center",
                va="center",
                color=text_color,
                fontsize=8.2,
                fontweight="bold",
            )

    plt.tight_layout()
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=220, bbox_inches="tight")
    plt.close(fig)
    return path
