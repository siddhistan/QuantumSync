import math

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
from src.benchmarking.result_analyzer import results_to_dataframe, summarize_by_profile_and_size
from src.benchmarking.workload_generator import SUPPORTED_PROFILES, generate_workload
from src.core.process import Process


def test_all_schedulers_complete_all_workloads_and_preserve_burst_sum():
    schedulers = [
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

    for profile in SUPPORTED_PROFILES:
        workload = generate_workload(n_processes=15, profile=profile, seed=7)
        expected_busy = sum(p.burst_time for p in workload)
        results = run_single_experiment(schedulers, workload, profile=profile, seed=7, keep_timelines=True)

        assert len(results) == len(schedulers)
        for res in results:
            assert res.metrics.total_busy_time == expected_busy
            assert res.metrics.process_count == 15
            assert res.timeline is not None
            assert 0.0 < res.metrics.jains_fairness_index <= 1.0


def test_srtf_matches_optimal_known_example():
    # Classic SRTF textbook trace
    processes = [
        Process(pid=1, burst_time=8, arrival_time=0),
        Process(pid=2, burst_time=4, arrival_time=1),
        Process(pid=3, burst_time=9, arrival_time=2),
        Process(pid=4, burst_time=5, arrival_time=3),
    ]
    tl = SRTFScheduler().schedule(processes)
    assert tl.total_busy_time == 26
    comp = {p.pid: p.completion_time for p in processes}
    assert comp == {2: 5, 4: 10, 1: 17, 3: 26}
    awt = sum((p.completion_time - p.arrival_time - p.burst_time) for p in processes) / 4
    assert math.isclose(awt, 6.5)


def test_aadrr_matches_paper_illustrative_example():
    # IEEE Access 2025, Table 2 (A=10, B=5, AT=0):
    # P1(BT=8, prio=2) -> Rank 90; P2(BT=4, prio=1) -> Rank 45; P3(BT=6, prio=3) -> Rank 75
    # Expected execution order: P2 (0->4), P3 (4->10), P1 (10->18)
    processes = [
        Process(pid=1, burst_time=8, arrival_time=0, priority=2),
        Process(pid=2, burst_time=4, arrival_time=0, priority=1),
        Process(pid=3, burst_time=6, arrival_time=0, priority=3),
    ]
    tl = AADRRScheduler(weight_burst=10, weight_priority=5).schedule(processes)
    order = [seg.pid for seg in tl.get_segments()]
    assert order == [2, 3, 1]
    assert tl.total_time == 18


def test_mpp_tail_completion_rule():
    # P1(BT=6, prio=1), P2(BT=4, prio=2) -> TQ = min(6, 4) = 4
    # P1 runs 4 -> remaining 2 <= TQ/2 (2.0) -> completes immediately at t=6!
    processes = [
        Process(pid=1, burst_time=6, arrival_time=0, priority=1),
        Process(pid=2, burst_time=4, arrival_time=0, priority=2),
    ]
    tl = MPPScheduler().schedule(processes)
    segs = tl.get_segments()
    assert len(segs) == 2
    assert (segs[0].pid, segs[0].start_time, segs[0].end_time) == (1, 0, 6)
    assert (segs[1].pid, segs[1].start_time, segs[1].end_time) == (2, 6, 10)


def test_benchmark_suite_dataframe_and_summary():
    schedulers = [FCFSScheduler(), SJFScheduler(), MPPScheduler(), AADRRScheduler()]
    results = run_benchmark_suite(
        schedulers=schedulers,
        profiles=["simultaneous_zero", "dynamic_arrival"],
        process_counts=[10, 20],
        seeds=[1, 2],
    )
    df = results_to_dataframe(results)
    assert len(df) == len(schedulers) * 2 * 2 * 2

    summary = summarize_by_profile_and_size(df)
    assert len(summary) == len(schedulers) * 2 * 2
    assert "jains_fairness_index" in summary.columns


def test_aadrr_never_preempts_when_rank_is_pure_burst():
    # Lemma: when A > 0 and B = 0, AADRR selects the job with minimum remaining
    # time, which is always <= round(median(remaining_time)) = DTQ, so it
    # finishes in a single slice and triggers zero preemptions.
    aadrr_pure_burst = AADRRScheduler(weight_burst=1, weight_priority=0)
    for profile in SUPPORTED_PROFILES:
        workload = generate_workload(n_processes=30, profile=profile, seed=3)
        results = run_single_experiment([aadrr_pure_burst], workload, profile=profile, seed=3)
        assert results[0].metrics.preemptions == 0
