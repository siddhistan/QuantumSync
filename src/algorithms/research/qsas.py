"""
qsas.py — QuantumSync Adaptive Scheduler (QSAS).

A two-level hybrid CPU scheduler designed to balance the trade-offs observed
in QuantumSync's empirical critique of MPP (2019) and AADRR (2025):

    Level 0 (Probe Queue, FIFO — inspired by MLFQ):
        Every newly arriving process receives an immediate short probe slice
        (`probe_quantum`). Short interactive jobs finish here with low response
        time, preventing the poor responsiveness of SJF/AADRR.

    Level 1 (Main Pool, Aged Shortest-Remaining with Quantum Clamp):
        Processes that outlive their probe slice move to the main pool. When
        the probe queue is empty, QSAS computes a clamped median dynamic
        quantum:
            q = max(min_quantum, lower_median(remaining_times))
        and selects the process minimizing:
            score = remaining_time - aging_rate * (t - last_run_end[pid])
        preventing the TQ=1 context-switch explosion seen in MPP while keeping
        average waiting time close to SJF.

    Tail-Completion Rule (adopted from MPP):
        If a process's remaining burst after its slice is <= q / 2, it runs to
        completion immediately without an extra preemption cycle.
"""

from collections import deque

from src.core.process import Process
from src.core.scheduler_base import SchedulerBase
from src.core.timeline import Timeline


class QSASScheduler(SchedulerBase):
    """Two-level QuantumSync Adaptive Scheduler (QSAS)."""

    def __init__(
        self,
        probe_quantum: int = 2,
        min_quantum: int = 4,
        aging_rate: float = 0.0,
    ):
        if not isinstance(probe_quantum, int) or isinstance(probe_quantum, bool):
            raise TypeError("probe_quantum must be an integer.")
        if probe_quantum <= 0:
            raise ValueError("probe_quantum must be positive.")

        if not isinstance(min_quantum, int) or isinstance(min_quantum, bool):
            raise TypeError("min_quantum must be an integer.")
        if min_quantum <= 0:
            raise ValueError("min_quantum must be positive.")

        if not isinstance(aging_rate, (int, float)) or isinstance(aging_rate, bool):
            raise TypeError("aging_rate must be a real number.")
        if aging_rate < 0:
            raise ValueError("aging_rate cannot be negative.")

        self.probe_quantum = probe_quantum
        self.min_quantum = min_quantum
        self.aging_rate = float(aging_rate)
        super().__init__("QSAS")

    def _execute(self, processes: list[Process], timeline: Timeline) -> None:
        sorted_processes = sorted(processes, key=lambda p: (p.arrival_time, p.pid))
        probe_queue: deque[Process] = deque()
        main_pool: list[Process] = []
        last_run_end: dict[int, int] = {}
        next_idx = 0
        current_time = 0

        while next_idx < len(sorted_processes) or probe_queue or main_pool:
            # Admit all newly arrived processes into Level 0 (probe queue)
            while (
                next_idx < len(sorted_processes)
                and sorted_processes[next_idx].arrival_time <= current_time
            ):
                probe_queue.append(sorted_processes[next_idx])
                next_idx += 1

            # Handle CPU idle gap when both levels are empty
            if not probe_queue and not main_pool:
                next_arrival = sorted_processes[next_idx].arrival_time
                if current_time < next_arrival:
                    timeline.add_segment(
                        pid=None, start_time=current_time, end_time=next_arrival
                    )
                current_time = next_arrival
                continue

            if probe_queue:
                proc = probe_queue.popleft()
                q = self.probe_quantum
            else:
                rem = sorted(x.remaining_time for x in main_pool)
                q = max(self.min_quantum, rem[(len(rem) - 1) // 2])
                proc = min(
                    main_pool,
                    key=lambda x: (
                        x.remaining_time - self.aging_rate * (current_time - last_run_end[x.pid]),
                        x.arrival_time,
                        x.pid,
                    ),
                )
                main_pool.remove(proc)

            if proc.start_time is None:
                proc.start_time = current_time

            run = min(q, proc.remaining_time)
            after = proc.remaining_time - run
            # Tail-completion rule: finish immediately if remaining <= q / 2
            if 0 < after <= q / 2.0:
                run = proc.remaining_time

            timeline.add_segment(
                pid=proc.pid,
                start_time=current_time,
                end_time=current_time + run,
            )
            current_time += run
            proc.remaining_time -= run

            if proc.remaining_time == 0:
                proc.completion_time = current_time
            else:
                last_run_end[proc.pid] = current_time
                main_pool.append(proc)
