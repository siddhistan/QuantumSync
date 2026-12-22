"""
main.py — QuantumSync benchmarking entry point.

Runs all traditional and research-based CPU scheduling algorithms across
seven workload profiles, multiple process counts, and repeated random seeds.
Saves raw/summary CSVs and publication-ready comparison plots into `results/`.
"""

from pathlib import Path

from src.algorithms.research.aadrr import AADRRScheduler
from src.algorithms.research.mpp import MPPScheduler
from src.algorithms.research.qsas import QSASScheduler
from src.algorithms.traditional.fcfs import FCFSScheduler
from src.algorithms.traditional.preemptive_priority import PreemptivePriorityScheduler
from src.algorithms.traditional.priority import PriorityScheduler
from src.algorithms.traditional.round_robin import RoundRobinScheduler
from src.algorithms.traditional.sjf import SJFScheduler
from src.algorithms.traditional.srtf import SRTFScheduler
from src.benchmarking.experiment_runner import run_benchmark_suite, run_single_experiment
from src.benchmarking.result_analyzer import (
    results_to_dataframe,
    save_results_csv,
    summarize_by_profile_and_size,
    summarize_overall_by_profile,
)
from src.benchmarking.workload_generator import SUPPORTED_PROFILES, generate_workload
from src.visualization.gantt_charts import plot_gantt_chart
from src.visualization.performance_plot import plot_metric_by_profile, plot_scaling_curve


def build_schedulers():
    return [
        FCFSScheduler(),
        SJFScheduler(),
        SRTFScheduler(),
        PriorityScheduler(),
        PreemptivePriorityScheduler(),
        RoundRobinScheduler(time_quantum=4),
        MPPScheduler(),
        AADRRScheduler(),
        QSASScheduler(),
    ]


def main() -> None:
    root = Path(__file__).resolve().parent
    exp_dir = root / "results" / "experiments"
    rep_dir = root / "results" / "reports"

    schedulers = build_schedulers()
    profiles = list(SUPPORTED_PROFILES)
    process_counts = [25, 100, 250, 500]
    seeds = list(range(1, 11))  # 10 independent workloads per (profile, N)

    print(
        f"Running QuantumSync benchmark: {len(schedulers)} schedulers x "
        f"{len(profiles)} profiles x {len(process_counts)} sizes x {len(seeds)} seeds "
        f"= {len(schedulers) * len(profiles) * len(process_counts) * len(seeds)} runs..."
    )

    results = run_benchmark_suite(
        schedulers=schedulers,
        profiles=profiles,
        process_counts=process_counts,
        seeds=seeds,
    )

    df = results_to_dataframe(results)
    summary_ps = summarize_by_profile_and_size(df)
    summary_p = summarize_overall_by_profile(df)

    save_results_csv(df, exp_dir / "raw_results.csv")
    save_results_csv(summary_ps, exp_dir / "summary_by_profile_size.csv")
    save_results_csv(summary_p, exp_dir / "summary_by_profile.csv")

    # Comparative bar charts at N = 100
    plot_metric_by_profile(
        summary_ps,
        metric="avg_waiting_time",
        ylabel="Average Waiting Time (time units)",
        title="Average Waiting Time Across Workload Profiles (N = 100, 10-seed mean)",
        n_processes=100,
        output_path=rep_dir / "awt_by_profile_n100.png",
    )
    plot_metric_by_profile(
        summary_ps,
        metric="max_waiting_time",
        ylabel="Maximum Waiting Time (time units)",
        title="Starvation Exposure: Max Waiting Time Across Profiles (N = 100, 10-seed mean)",
        n_processes=100,
        output_path=rep_dir / "max_wt_starvation_n100.png",
    )
    plot_metric_by_profile(
        summary_ps,
        metric="jains_fairness_index",
        ylabel="Jain's Fairness Index (WT)",
        title="Waiting-Time Fairness (Jain's Index) Across Profiles (N = 100, 10-seed mean)",
        n_processes=100,
        output_path=rep_dir / "fairness_by_profile_n100.png",
    )
    plot_metric_by_profile(
        summary_ps,
        metric="context_switches",
        ylabel="Context Switches",
        title="Context-Switching Overhead Across Profiles (N = 100, 10-seed mean)",
        n_processes=100,
        output_path=rep_dir / "context_switches_by_profile_n100.png",
    )

    # Scaling curves under realistic staggered arrivals
    plot_scaling_curve(
        summary_ps,
        profile="dynamic_arrival",
        metric="algorithm_runtime_ms",
        ylabel="Scheduler Execution Time (ms)",
        title="Algorithmic Overhead Scaling (dynamic_arrival profile)",
        output_path=rep_dir / "runtime_scaling_dynamic_arrival.png",
    )
    plot_scaling_curve(
        summary_ps,
        profile="dynamic_arrival",
        metric="avg_waiting_time",
        ylabel="Average Waiting Time (time units)",
        title="Average Waiting Time Scaling (dynamic_arrival profile)",
        output_path=rep_dir / "awt_scaling_dynamic_arrival.png",
    )

    # Small sample Gantt charts (N = 8, dynamic_arrival) for visual inspection
    sample_wl = generate_workload(n_processes=8, profile="dynamic_arrival", seed=42)
    sample_runs = run_single_experiment(
        [RoundRobinScheduler(4), MPPScheduler(), AADRRScheduler()],
        sample_wl,
        profile="dynamic_arrival",
        seed=42,
        keep_timelines=True,
    )
    for run in sample_runs:
        if run.timeline is not None:
            safe_name = run.metrics.scheduler_name.lower().replace(" ", "_").replace("(", "").replace(")", "").replace("=", "")
            plot_gantt_chart(
                run.timeline,
                title=f"Gantt Chart — {run.metrics.scheduler_name} (dynamic_arrival, N=8, seed=42)",
                output_path=rep_dir / f"gantt_sample_{safe_name}.png",
            )

    print("Benchmark complete! Saved CSVs to results/experiments/ and plots to results/reports/.")
    print("\n=== N = 100 Summary (sorted by profile, avg_waiting_time) ===")
    n100 = summary_ps[summary_ps["n_processes"] == 100][
        [
            "profile",
            "scheduler",
            "avg_waiting_time",
            "max_waiting_time",
            "avg_turnaround_time",
            "avg_response_time",
            "context_switches",
            "jains_fairness_index",
            "algorithm_runtime_ms",
        ]
    ]
    print(n100.to_string(index=False))


if __name__ == "__main__":
    main()
