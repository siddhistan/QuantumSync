import math

from src.algorithms.traditional.fcfs import FCFSScheduler
from src.algorithms.traditional.round_robin import RoundRobinScheduler
from src.core.metrics import (
    calculate_metrics,
    count_context_switches,
    count_preemptions,
    jains_fairness_index,
)
from src.core.process import Process
from src.core.timeline import Timeline


def test_jains_fairness_index_bounds():
    assert math.isclose(jains_fairness_index([10, 10, 10, 10]), 1.0)
    assert math.isclose(jains_fairness_index([10, 0]), 0.5)
    assert math.isclose(jains_fairness_index([0, 0, 0]), 1.0)
    assert math.isclose(jains_fairness_index([]), 1.0)


def test_count_context_switches_ignores_idle_and_same_pid():
    tl = Timeline()
    tl.add_segment(pid=1, start_time=0, end_time=4)
    tl.add_segment(pid=1, start_time=4, end_time=6)  # Same PID: not a switch
    tl.add_segment(pid=None, start_time=6, end_time=8)  # Idle gap
    tl.add_segment(pid=2, start_time=8, end_time=12)  # Switch P1 -> P2
    tl.add_segment(pid=1, start_time=12, end_time=15)  # Switch P2 -> P1
    assert count_context_switches(tl) == 2


def test_count_preemptions():
    tl_preempted = Timeline()
    tl_preempted.add_segment(pid=1, start_time=0, end_time=2)
    tl_preempted.add_segment(pid=2, start_time=2, end_time=4)
    tl_preempted.add_segment(pid=1, start_time=4, end_time=6)
    assert count_preemptions(tl_preempted) == 1

    tl_contiguous = Timeline()
    tl_contiguous.add_segment(pid=1, start_time=0, end_time=2)
    tl_contiguous.add_segment(pid=1, start_time=2, end_time=4)
    assert count_preemptions(tl_contiguous) == 0


def test_calculate_metrics_fcfs_known_values():
    processes = [
        Process(pid=1, burst_time=6, arrival_time=0),
        Process(pid=2, burst_time=4, arrival_time=2),
    ]
    tl = FCFSScheduler().schedule(processes)
    m = calculate_metrics(processes, tl, scheduler_name="FCFS")

    assert m.total_time == 10
    assert m.cpu_utilization == 100.0
    assert math.isclose(m.throughput, 0.2)
    assert math.isclose(m.average_waiting_time, 2.0)  # (0 + 4) / 2
    assert m.max_waiting_time == 4
    assert math.isclose(m.average_turnaround_time, 7.0)  # (6 + 8) / 2
    assert math.isclose(m.average_response_time, 2.0)  # (0 + 4) / 2
    assert m.context_switches == 1
    assert math.isclose(m.jains_fairness_index, 0.5)


def test_calculate_metrics_with_idle_gap():
    processes = [
        Process(pid=1, burst_time=3, arrival_time=2),
        Process(pid=2, burst_time=5, arrival_time=10),
    ]
    tl = RoundRobinScheduler(time_quantum=2).schedule(processes)
    m = calculate_metrics(processes, tl, scheduler_name="RR (q=2)")

    assert m.total_time == 15
    assert m.total_busy_time == 8
    assert m.total_idle_time == 7
    assert math.isclose(m.cpu_utilization, (8 / 15) * 100.0)
    assert m.average_waiting_time == 0.0
    assert m.jains_fairness_index == 1.0
