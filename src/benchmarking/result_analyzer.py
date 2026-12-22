"""
result_analyzer.py — Aggregates benchmark runs into comparison tables and CSV exports.
"""

from collections.abc import Sequence
from pathlib import Path

import pandas as pd

from src.benchmarking.experiment_runner import ExperimentResult


NUMERIC_COLUMNS = [
    "avg_waiting_time",
    "max_waiting_time",
    "avg_turnaround_time",
    "avg_response_time",
    "cpu_utilization",
    "throughput",
    "context_switches",
    "preemptions",
    "waiting_time_variance",
    "turnaround_time_variance",
    "jains_fairness_index",
    "turnaround_fairness_index",
    "algorithm_runtime_ms",
]


def results_to_dataframe(results: Sequence[ExperimentResult]) -> pd.DataFrame:
    """Convert a list of ExperimentResult objects into a tidy pandas DataFrame."""
    return pd.DataFrame([r.to_dict() for r in results])


def summarize_by_profile_and_size(df: pd.DataFrame) -> pd.DataFrame:
    """Compute mean metrics across seeds grouped by (profile, n_processes, scheduler)."""
    summary = (
        df.groupby(["profile", "n_processes", "scheduler"], as_index=False)[NUMERIC_COLUMNS]
        .mean()
        .sort_values(["profile", "n_processes", "avg_waiting_time"])
        .reset_index(drop=True)
    )
    return summary


def summarize_overall_by_profile(df: pd.DataFrame) -> pd.DataFrame:
    """Compute mean metrics across seeds and process counts per (profile, scheduler)."""
    summary = (
        df.groupby(["profile", "scheduler"], as_index=False)[NUMERIC_COLUMNS]
        .mean()
        .sort_values(["profile", "avg_waiting_time"])
        .reset_index(drop=True)
    )
    return summary


def compute_rank_table(summary_df: pd.DataFrame, metric: str = "avg_waiting_time", ascending: bool = True) -> pd.DataFrame:
    """
    Rank schedulers inside each (profile, n_processes) group for the specified metric.
    1 = best rank.
    """
    ranked = summary_df.copy()
    ranked["rank"] = ranked.groupby(["profile", "n_processes"])[metric].rank(
        method="min", ascending=ascending
    )
    return ranked.pivot_table(
        index=["profile", "n_processes"],
        columns="scheduler",
        values="rank",
    )


def save_results_csv(df: pd.DataFrame, output_path: str | Path) -> Path:
    """Save a DataFrame to CSV, creating parent directories automatically."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return path
