"""
research_experiments.py — Empirical critique and QSAS validation experiments.

Runs three experiments and writes all tables, figures, and a summary report
into `results/research/`:
  - Experiment A: AADRR (A, B) weight-sensitivity sweep vs. SJF.
  - Experiment B: QSAS vs. 8 baselines across all 7 profiles, N in {100, 500},
                  30 seeds, 95% confidence intervals, and paired Wilcoxon tests.
  - Experiment C: QSAS probe-quantum sensitivity across {1, 2, 4, 8}.
"""

import math
from pathlib import Path

import pandas as pd
from scipy.stats import wilcoxon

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
from src.benchmarking.result_analyzer import results_to_dataframe, save_results_csv
from src.benchmarking.workload_generator import SUPPORTED_PROFILES, generate_workload
from src.visualization.performance_plot import plot_heatmap, plot_pareto


OUT_DIR = Path(__file__).resolve().parent / "results" / "research"


def run_experiment_a_aadrr_sweep() -> pd.DataFrame:
    """Sweep AADRR weights (A, B) and compare directly to SJF."""
    a_values = [1, 2, 5, 10]
    b_values = [0, 5, 10, 25, 50, 100, 250]
    profiles = ["dynamic_arrival", "starvation_prone", "mixed"]
    n_proc = 100
    seeds = list(range(1, 11))

    rows: list[dict[str, float | int | str]] = []
    sjf = SJFScheduler()

    for profile in profiles:
        for seed in seeds:
            wl = generate_workload(n_processes=n_proc, profile=profile, seed=seed)
            sjf_res = run_single_experiment([sjf], wl, profile=profile, seed=seed)[0]
            sjf_awt = sjf_res.metrics.average_waiting_time

            for a_val in a_values:
                for b_val in b_values:
                    aadrr = AADRRScheduler(weight_burst=a_val, weight_priority=b_val)
                    res = run_single_experiment([aadrr], wl, profile=profile, seed=seed)[0]
                    m = res.metrics
                    awt_ratio = (m.average_waiting_time / sjf_awt) if sjf_awt > 0 else 1.0
                    rows.append({
                        "profile": profile,
                        "seed": seed,
                        "n_processes": n_proc,
                        "A": a_val,
                        "B": b_val,
                        "avg_waiting_time": m.average_waiting_time,
                        "avg_response_time": m.average_response_time,
                        "jains_fairness_index": m.jains_fairness_index,
                        "preemptions": m.preemptions,
                        "preemptions_per_process": m.preemptions / n_proc,
                        "sjf_awt": sjf_awt,
                        "awt_ratio_vs_sjf": awt_ratio,
                    })

    raw_df = pd.DataFrame(rows)
    agg_df = (
        raw_df.groupby(["profile", "A", "B"], as_index=False)[
            [
                "avg_waiting_time",
                "avg_response_time",
                "jains_fairness_index",
                "preemptions",
                "preemptions_per_process",
                "awt_ratio_vs_sjf",
            ]
        ]
        .mean()
        .sort_values(["profile", "A", "B"])
        .reset_index(drop=True)
    )
    save_results_csv(agg_df, OUT_DIR / "aadrr_weight_sweep.csv")

    for profile in ["dynamic_arrival", "starvation_prone"]:
        sub = agg_df[agg_df["profile"] == profile]
        p_pre = sub.pivot(index="A", columns="B", values="preemptions_per_process")
        p_rat = sub.pivot(index="A", columns="B", values="awt_ratio_vs_sjf")

        plot_heatmap(
            p_pre,
            title=f"AADRR Preemptions per Process ({profile}, N=100, 10 seeds)",
            cbar_label="Preemptions / Process",
            output_path=OUT_DIR / f"aadrr_heatmap_preemptions_{profile}.png",
            fmt="{:.3f}",
        )
        plot_heatmap(
            p_rat,
            title=f"AADRR AWT / SJF Ratio ({profile}, N=100, 10 seeds)",
            cbar_label="AWT Ratio vs. SJF",
            output_path=OUT_DIR / f"aadrr_heatmap_awt_ratio_{profile}.png",
            fmt="{:.2f}",
        )

    return agg_df


def run_experiment_b_qsas_comparison() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compare QSAS(2,4) against all 8 existing schedulers across 30 seeds."""
    schedulers = [
        FCFSScheduler(),
        SJFScheduler(),
        SRTFScheduler(),
        PriorityScheduler(),
        PreemptivePriorityScheduler(),
        RoundRobinScheduler(time_quantum=4),
        MPPScheduler(),
        AADRRScheduler(),
        QSASScheduler(probe_quantum=2, min_quantum=4),
    ]
    profiles = list(SUPPORTED_PROFILES)
    process_counts = [100, 500]
    seeds = list(range(1, 31))

    results = run_benchmark_suite(
        schedulers=schedulers,
        profiles=profiles,
        process_counts=process_counts,
        seeds=seeds,
    )
    raw_df = results_to_dataframe(results)
    save_results_csv(raw_df, OUT_DIR / "qsas_comparison_raw.csv")

    metrics_cols = [
        "avg_waiting_time",
        "max_waiting_time",
        "avg_response_time",
        "context_switches",
        "preemptions",
        "jains_fairness_index",
        "algorithm_runtime_ms",
    ]
    sqrt_n = math.sqrt(len(seeds))
    summary_rows: list[dict[str, float | int | str]] = []

    for (profile, n_proc, sched), grp in raw_df.groupby(
        ["profile", "n_processes", "scheduler"]
    ):
        row: dict[str, float | int | str] = {
            "profile": profile,
            "n_processes": int(n_proc),
            "scheduler": sched,
        }
        for col in metrics_cols:
            mean_val = float(grp[col].mean())
            std_val = float(grp[col].std(ddof=1)) if len(grp) > 1 else 0.0
            ci95 = 1.96 * std_val / sqrt_n
            row[f"{col}_mean"] = round(mean_val, 4)
            row[f"{col}_std"] = round(std_val, 4)
            row[f"{col}_ci95"] = round(ci95, 4)
        summary_rows.append(row)

    summary_df = (
        pd.DataFrame(summary_rows)
        .sort_values(["profile", "n_processes", "avg_waiting_time_mean"])
        .reset_index(drop=True)
    )
    save_results_csv(summary_df, OUT_DIR / "qsas_comparison_summary.csv")

    # Paired Wilcoxon signed-rank tests: QSAS vs MPP, RR (q=4), SJF
    baselines = ["MPP", "RR (q=4)", "SJF"]
    sig_metrics = ["avg_waiting_time", "avg_response_time", "context_switches"]
    sig_rows: list[dict[str, float | int | str | bool]] = []

    for profile in profiles:
        for n_proc in process_counts:
            q_sub = (
                raw_df[
                    (raw_df["profile"] == profile)
                    & (raw_df["n_processes"] == n_proc)
                    & (raw_df["scheduler"] == "QSAS")
                ]
                .sort_values("seed")
            )
            for base in baselines:
                b_sub = (
                    raw_df[
                        (raw_df["profile"] == profile)
                        & (raw_df["n_processes"] == n_proc)
                        & (raw_df["scheduler"] == base)
                    ]
                    .sort_values("seed")
                )
                for metric in sig_metrics:
                    qv = q_sub[metric].to_numpy()
                    bv = b_sub[metric].to_numpy()
                    q_mean = float(qv.mean())
                    b_mean = float(bv.mean())
                    try:
                        _, p_val = wilcoxon(qv, bv)
                        p_val = float(p_val)
                    except ValueError:
                        p_val = float("nan")
                    sig_rows.append({
                        "profile": profile,
                        "n": int(n_proc),
                        "baseline": base,
                        "metric": metric,
                        "qsas_mean": round(q_mean, 4),
                        "baseline_mean": round(b_mean, 4),
                        "p_value": p_val,
                        "qsas_better": bool(q_mean < b_mean),
                    })

    sig_df = pd.DataFrame(sig_rows)
    save_results_csv(sig_df, OUT_DIR / "qsas_significance.csv")

    # Pareto plots at N = 100
    pareto_df = summary_df.rename(
        columns={
            "avg_waiting_time_mean": "avg_waiting_time",
            "avg_response_time_mean": "avg_response_time",
            "context_switches_mean": "context_switches",
        }
    )
    plot_pareto(
        pareto_df,
        profile="dynamic_arrival",
        n_processes=100,
        x_metric="avg_response_time",
        y_metric="context_switches",
        xlabel="Average Response Time (lower is better)",
        ylabel="Context Switches (log scale, lower is better)",
        title="Pareto Trade-off: Response Time vs. Context Switches (dynamic_arrival, N=100)",
        output_path=OUT_DIR / "pareto_art_vs_cs_dynamic_arrival.png",
        log_y=True,
    )
    plot_pareto(
        pareto_df,
        profile="heavy_tailed",
        n_processes=100,
        x_metric="avg_response_time",
        y_metric="context_switches",
        xlabel="Average Response Time (lower is better)",
        ylabel="Context Switches (log scale, lower is better)",
        title="Pareto Trade-off: Response Time vs. Context Switches (heavy_tailed, N=100)",
        output_path=OUT_DIR / "pareto_art_vs_cs_heavy_tailed.png",
        log_y=True,
    )
    plot_pareto(
        pareto_df,
        profile="dynamic_arrival",
        n_processes=100,
        x_metric="avg_waiting_time",
        y_metric="avg_response_time",
        xlabel="Average Waiting Time (lower is better)",
        ylabel="Average Response Time (lower is better)",
        title="Pareto Trade-off: Waiting Time vs. Response Time (dynamic_arrival, N=100)",
        output_path=OUT_DIR / "pareto_awt_vs_art_dynamic_arrival.png",
        log_y=False,
    )

    return summary_df, sig_df


def run_experiment_c_probe_sensitivity() -> pd.DataFrame:
    """Measure QSAS sensitivity to probe_quantum in {1, 2, 4, 8} (min_quantum=4)."""
    probe_values = [1, 2, 4, 8]
    profiles = ["dynamic_arrival", "heavy_tailed"]
    n_proc = 100
    seeds = list(range(1, 11))

    rows: list[dict[str, float | int | str]] = []
    for profile in profiles:
        for seed in seeds:
            wl = generate_workload(n_processes=n_proc, profile=profile, seed=seed)
            for pq in probe_values:
                qsas = QSASScheduler(probe_quantum=pq, min_quantum=4)
                res = run_single_experiment([qsas], wl, profile=profile, seed=seed)[0]
                m = res.metrics
                rows.append({
                    "profile": profile,
                    "seed": seed,
                    "probe_quantum": pq,
                    "min_quantum": 4,
                    "avg_waiting_time": m.average_waiting_time,
                    "max_waiting_time": m.max_waiting_time,
                    "avg_response_time": m.average_response_time,
                    "context_switches": m.context_switches,
                    "preemptions": m.preemptions,
                    "jains_fairness_index": m.jains_fairness_index,
                })

    raw_df = pd.DataFrame(rows)
    agg_df = (
        raw_df.groupby(["profile", "probe_quantum", "min_quantum"], as_index=False)[
            [
                "avg_waiting_time",
                "max_waiting_time",
                "avg_response_time",
                "context_switches",
                "preemptions",
                "jains_fairness_index",
            ]
        ]
        .mean()
        .sort_values(["profile", "probe_quantum"])
        .reset_index(drop=True)
    )
    save_results_csv(agg_df, OUT_DIR / "qsas_probe_sensitivity.csv")
    return agg_df


def write_summary(
    sweep_df: pd.DataFrame,
    summary_df: pd.DataFrame,
    sig_df: pd.DataFrame,
    probe_df: pd.DataFrame,
) -> None:
    lines: list[str] = []
    lines.append("QuantumSync Research Experiments Summary")
    lines.append("=" * 60)

    lines.append("\n1. AADRR Preemption Fraction at Paper Default (A=10, B=5, N=100, 10 seeds)")
    default_aadrr = sweep_df[(sweep_df["A"] == 10) & (sweep_df["B"] == 5)]
    lines.append(default_aadrr.to_string(index=False))

    lines.append("\n2. AADRR Max Preemptions per Process Across Full Sweep")
    sweep_max = sweep_df.groupby("profile", as_index=False)[
        ["preemptions_per_process", "awt_ratio_vs_sjf"]
    ].max()
    lines.append(sweep_max.to_string(index=False))

    lines.append("\n3. QSAS vs. Baselines (dynamic_arrival & heavy_tailed, N=100, 30 seeds)")
    sub_b = summary_df[
        (summary_df["n_processes"] == 100)
        & (summary_df["profile"].isin(["dynamic_arrival", "heavy_tailed"]))
    ][
        [
            "profile",
            "scheduler",
            "avg_waiting_time_mean",
            "avg_waiting_time_ci95",
            "avg_response_time_mean",
            "context_switches_mean",
            "preemptions_mean",
            "jains_fairness_index_mean",
            "algorithm_runtime_ms_mean",
        ]
    ]
    lines.append(sub_b.to_string(index=False))

    lines.append("\n4. Significant Wins (Paired Wilcoxon p < 0.05 and qsas_better=True)")
    total_per_base = sig_df.groupby("baseline").size()
    wins_per_base = (
        sig_df[(sig_df["p_value"] < 0.05) & (sig_df["qsas_better"])]
        .groupby("baseline")
        .size()
    )
    for base in total_per_base.index:
        lines.append(
            f"  QSAS vs {base}: {int(wins_per_base.get(base, 0))} / {int(total_per_base[base])} significant wins"
        )

    lines.append("\n5. QSAS Probe Quantum Sensitivity (N=100, min_quantum=4, 10 seeds)")
    lines.append(probe_df.to_string(index=False))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("Running Experiment A: AADRR weight-sensitivity sweep...")
    sweep_df = run_experiment_a_aadrr_sweep()
    print("Running Experiment B: QSAS vs 8 baselines (30 seeds, Wilcoxon tests)...")
    summary_df, sig_df = run_experiment_b_qsas_comparison()
    print("Running Experiment C: QSAS probe-quantum sensitivity...")
    probe_df = run_experiment_c_probe_sensitivity()
    write_summary(sweep_df, summary_df, sig_df, probe_df)
    print(f"All research experiments complete! Outputs saved to {OUT_DIR}")


if __name__ == "__main__":
    main()
