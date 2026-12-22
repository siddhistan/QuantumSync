"""
gantt_charts.py — Renders horizontal Gantt charts from QuantumSync Timeline objects.
"""

from pathlib import Path

import matplotlib.pyplot as plt

from src.core.timeline import Timeline


def plot_gantt_chart(
    timeline: Timeline,
    title: str = "CPU Execution Gantt Chart",
    output_path: str | Path | None = None,
) -> Path | None:
    """Plot a single scheduler's Timeline as a crisp horizontal Gantt chart."""
    segments = timeline.get_segments()
    if not segments:
        return None

    unique_pids = sorted({seg.pid for seg in segments if seg.pid is not None})
    cmap = plt.get_cmap("tab20")
    pid_colors = {pid: cmap(idx % 20) for idx, pid in enumerate(unique_pids)}

    fig, ax = plt.subplots(figsize=(10, 2.8), dpi=200)
    for seg in segments:
        if seg.is_idle:
            color = "#E2E8F0"
            label = "IDLE"
        else:
            color = pid_colors[seg.pid]
            label = f"P{seg.pid}"

        ax.barh(
            y=0,
            width=seg.duration,
            left=seg.start_time,
            height=0.55,
            color=color,
            edgecolor="#1E293B",
            linewidth=0.7,
        )
        if seg.duration >= max(1, timeline.total_time * 0.03):
            ax.text(
                seg.start_time + seg.duration / 2.0,
                0,
                label,
                ha="center",
                va="center",
                fontsize=7.5,
                fontweight="bold",
                color="#0F172A",
            )

    ax.set_yticks([])
    ax.set_xlabel("Time Units")
    ax.set_title(title, fontsize=11, fontweight="bold")
    ax.set_xlim(0, timeline.total_time)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.grid(axis="x", linestyle="--", alpha=0.4)

    plt.tight_layout()
    saved_path: Path | None = None
    if output_path is not None:
        saved_path = Path(output_path)
        saved_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(saved_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return saved_path
