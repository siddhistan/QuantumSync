"""
experiment_runner.py — Executes multiple schedulers on identical cloned workloads.

Records ScheduleMetrics (including wall-clock execution time) and optionally retains
Timelines so visualization and result analysis share one deterministic experiment pipeline.
"""

from collections.abc import Sequence
from dataclasses import dataclass
import time

from src.benchmarking.workload_generator import clone_workload, generate_workload
from src.core.metrics import ScheduleMetrics, calculate_metrics
from src.core.process import Process
from src.core.scheduler_base import SchedulerBase
from src.core.timeline import Timeline


@dataclass
class ExperimentResult:
    """Result of executing one scheduler on one workload instance."""

    profile: str
    seed: int
    n_processes: int
    metrics: ScheduleMetrics
    timeline: Timeline | None = None

    def to_dict(self) -> dict[str, float | int | str]:
        row = self.metrics.to_dict()
        row["profile"] = self.profile
        row["seed"] = self.seed
        row["n_processes"] = self.n_processes
        return row


def run_single_experiment(
    schedulers: Sequence[SchedulerBase],
    workload: list[Process],
    profile: str = "custom",
    seed: int = 0,
    keep_timelines: bool = False,
) -> list[ExperimentResult]:
    """
    Run every scheduler in `schedulers` on fresh clones of `workload`.

    Measures algorithm wall-clock execution time in milliseconds using
    time.perf_counter() so sorting/agent overhead at large N is captured.
    """
    results: list[ExperimentResult] = []

    for scheduler in schedulers:
        cloned = clone_workload(workload)

        t0 = time.perf_counter()
        timeline = scheduler.schedule(cloned)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        metrics = calculate_metrics(
            processes=cloned,
            timeline=timeline,
            scheduler_name=scheduler.name,
            algorithm_runtime_ms=elapsed_ms,
        )

        results.append(
            ExperimentResult(
                profile=profile,
                seed=seed,
                n_processes=len(workload),
                metrics=metrics,
                timeline=timeline if keep_timelines else None,
            )
        )

    return results


def run_benchmark_suite(
    schedulers: Sequence[SchedulerBase],
    profiles: Sequence[str],
    process_counts: Sequence[int],
    seeds: Sequence[int],
    priority_levels: int = 5,
) -> list[ExperimentResult]:
    """
    Execute a full factorial sweep across profiles x process_counts x seeds.
    Every scheduler sees the exact same generated workload for each cell.
    """
    all_results: list[ExperimentResult] = []

    for profile in profiles:
        for n in process_counts:
            for seed in seeds:
                workload = generate_workload(
                    n_processes=n,
                    profile=profile,
                    seed=seed,
                    priority_levels=priority_levels,
                )
                all_results.extend(
                    run_single_experiment(
                        schedulers=schedulers,
                        workload=workload,
                        profile=profile,
                        seed=seed,
                        keep_timelines=False,
                    )
                )

    return all_results
