"""
metrics.py — Calculates per-process and aggregate CPU scheduling performance metrics.

Reads the finished Process objects (with start_time and completion_time) and the
Timeline produced by any SchedulerBase implementation, so every algorithm is measured
by the exact same formulas.
"""

from collections.abc import Sequence
from dataclasses import dataclass
import math
import statistics

from src.core.process import Process
from src.core.timeline import Timeline


@dataclass(frozen=True)
class ProcessMetrics:
    """Performance metrics for a single completed process."""

    pid: int
    arrival_time: int
    burst_time: int
    priority: int
    start_time: int
    completion_time: int
    turnaround_time: int  # TAT = completion_time - arrival_time
    waiting_time: int     # WT  = turnaround_time - burst_time
    response_time: int    # RT  = start_time - arrival_time


@dataclass(frozen=True)
class ScheduleMetrics:
    """Aggregate performance metrics for one scheduling run."""

    scheduler_name: str
    process_count: int
    total_time: int
    total_busy_time: int
    total_idle_time: int
    average_waiting_time: float
    max_waiting_time: int
    average_turnaround_time: float
    average_response_time: float
    cpu_utilization: float           # Percentage in [0.0, 100.0]
    throughput: float                # Completed processes per time unit
    context_switches: int            # Transitions between distinct running PIDs
    waiting_time_variance: float     # Population variance of WT across processes
    turnaround_time_variance: float  # Population variance of TAT across processes
    jains_fairness_index: float      # Jain's Fairness Index on waiting times (1.0 = perfectly fair)
    turnaround_fairness_index: float # Jain's Fairness Index on turnaround times
    per_process: tuple[ProcessMetrics, ...]
    algorithm_runtime_ms: float = 0.0  # Wall-clock execution overhead of the scheduler
    preemptions: int = 0               # Total preemptions: sum(runs_per_pid - 1)

    def to_dict(self) -> dict[str, float | int | str]:
        """Return a flat dictionary suitable for pandas DataFrames and CSV export."""
        return {
            "scheduler": self.scheduler_name,
            "process_count": self.process_count,
            "total_time": self.total_time,
            "total_busy_time": self.total_busy_time,
            "total_idle_time": self.total_idle_time,
            "avg_waiting_time": round(self.average_waiting_time, 4),
            "max_waiting_time": self.max_waiting_time,
            "avg_turnaround_time": round(self.average_turnaround_time, 4),
            "avg_response_time": round(self.average_response_time, 4),
            "cpu_utilization": round(self.cpu_utilization, 4),
            "throughput": round(self.throughput, 6),
            "context_switches": self.context_switches,
            "preemptions": self.preemptions,
            "waiting_time_variance": round(self.waiting_time_variance, 4),
            "turnaround_time_variance": round(self.turnaround_time_variance, 4),
            "jains_fairness_index": round(self.jains_fairness_index, 4),
            "turnaround_fairness_index": round(self.turnaround_fairness_index, 4),
            "algorithm_runtime_ms": round(self.algorithm_runtime_ms, 4),
        }


def jains_fairness_index(values: Sequence[float | int]) -> float:
    """
    Compute Jain's Fairness Index:
        J(x) = (sum(x_i))^2 / (n * sum(x_i^2))

    Returns a value in [1/n, 1.0], where 1.0 means completely equal allocation.
    If the list is empty or all values are 0 (e.g., zero waiting time for every
    process), fairness is defined as 1.0.
    """
    if not values:
        return 1.0

    n = len(values)
    total = sum(values)
    sum_sq = sum(v * v for v in values)

    if sum_sq == 0:
        return 1.0

    return (total * total) / (n * sum_sq)


def count_context_switches(timeline: Timeline) -> int:
    """
    Count context switches from a Timeline.

    Each time the CPU moves from running one process (pid != None) to running a
    different process (pid != None), we count 1 context switch. Adjacent segments
    for the same PID (e.g., consecutive Round Robin slices when only one process
    is ready) are NOT counted as a switch.
    """
    switches = 0
    previous_pid: int | None = None

    for segment in timeline.get_segments():
        if segment.is_idle:
            continue
        if previous_pid is not None and segment.pid != previous_pid:
            switches += 1
        previous_pid = segment.pid

    return switches


def count_preemptions(timeline: Timeline) -> int:
    """
    Count preemptions from a Timeline.

    Idle segments are skipped and consecutive non-idle segments with the same
    PID are merged into a single run. Returns sum(runs_per_pid - 1).
    """
    runs: dict[int, int] = {}
    previous_pid: int | None = None

    for segment in timeline.get_segments():
        if segment.is_idle:
            continue
        assert segment.pid is not None
        if segment.pid != previous_pid:
            runs[segment.pid] = runs.get(segment.pid, 0) + 1
            previous_pid = segment.pid

    return sum(count - 1 for count in runs.values())


def calculate_metrics(
    processes: Sequence[Process],
    timeline: Timeline,
    scheduler_name: str = "Unknown",
    algorithm_runtime_ms: float = 0.0,
) -> ScheduleMetrics:
    """
    Compute all per-process and aggregate scheduling metrics for a completed run.

    Raises:
        ValueError: If any process has not completed execution (missing start_time,
                    missing completion_time, or remaining_time > 0).
    """
    if not processes:
        return ScheduleMetrics(
            scheduler_name=scheduler_name,
            process_count=0,
            total_time=timeline.total_time,
            total_busy_time=timeline.total_busy_time,
            total_idle_time=timeline.total_idle_time,
            average_waiting_time=0.0,
            max_waiting_time=0,
            average_turnaround_time=0.0,
            average_response_time=0.0,
            cpu_utilization=0.0,
            throughput=0.0,
            context_switches=0,
            waiting_time_variance=0.0,
            turnaround_time_variance=0.0,
            jains_fairness_index=1.0,
            turnaround_fairness_index=1.0,
            per_process=(),
            algorithm_runtime_ms=algorithm_runtime_ms,
            preemptions=0,
        )

    per_process_list: list[ProcessMetrics] = []
    waiting_times: list[int] = []
    turnaround_times: list[int] = []
    response_times: list[int] = []

    for proc in processes:
        if not proc.is_completed or proc.start_time is None or proc.completion_time is None:
            raise ValueError(
                f"Process P{proc.pid} has not finished executing; cannot compute metrics."
            )

        tat = proc.completion_time - proc.arrival_time
        wt = tat - proc.burst_time
        rt = proc.start_time - proc.arrival_time

        if tat < 0 or wt < 0 or rt < 0:
            raise ValueError(
                f"Process P{proc.pid} produced negative timing metric "
                f"(TAT={tat}, WT={wt}, RT={rt}). Check scheduler implementation."
            )

        per_process_list.append(
            ProcessMetrics(
                pid=proc.pid,
                arrival_time=proc.arrival_time,
                burst_time=proc.burst_time,
                priority=proc.priority,
                start_time=proc.start_time,
                completion_time=proc.completion_time,
                turnaround_time=tat,
                waiting_time=wt,
                response_time=rt,
            )
        )
        waiting_times.append(wt)
        turnaround_times.append(tat)
        response_times.append(rt)

    # Sort per-process records by PID for deterministic reporting
    per_process_list.sort(key=lambda m: m.pid)

    n = len(processes)
    total_time = timeline.total_time
    total_busy = timeline.total_busy_time
    total_idle = timeline.total_idle_time

    avg_wt = statistics.fmean(waiting_times)
    max_wt = max(waiting_times)
    avg_tat = statistics.fmean(turnaround_times)
    avg_rt = statistics.fmean(response_times)

    cpu_util = (total_busy / total_time) * 100.0 if total_time > 0 else 0.0
    throughput = n / total_time if total_time > 0 else 0.0
    cs = count_context_switches(timeline)
    preemptions = count_preemptions(timeline)

    wt_var = statistics.pvariance(waiting_times) if n > 1 else 0.0
    tat_var = statistics.pvariance(turnaround_times) if n > 1 else 0.0

    # Handle NaN guard defensively
    wt_jfi = jains_fairness_index(waiting_times)
    tat_jfi = jains_fairness_index(turnaround_times)
    if math.isnan(wt_jfi):
        wt_jfi = 1.0

    return ScheduleMetrics(
        scheduler_name=scheduler_name,
        process_count=n,
        total_time=total_time,
        total_busy_time=total_busy,
        total_idle_time=total_idle,
        average_waiting_time=avg_wt,
        max_waiting_time=max_wt,
        average_turnaround_time=avg_tat,
        average_response_time=avg_rt,
        cpu_utilization=cpu_util,
        throughput=throughput,
        context_switches=cs,
        waiting_time_variance=wt_var,
        turnaround_time_variance=tat_var,
        jains_fairness_index=wt_jfi,
        turnaround_fairness_index=tat_jfi,
        per_process=tuple(per_process_list),
        algorithm_runtime_ms=algorithm_runtime_ms,
        preemptions=preemptions,
    )
