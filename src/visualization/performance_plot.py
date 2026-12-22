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
