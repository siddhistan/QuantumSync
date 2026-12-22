"""
aadrr.py — Agent-Based Adaptive Dynamic Round Robin (AADRR) CPU scheduling algorithm.

Reference:
    Z. I. Khan, M. Khan, and S. N. M. Shah,
    "Agent-Based Adaptive Dynamic Round Robin (AADRR) Scheduling Algorithm,"
    IEEE Access, vol. 13, pp. 18308-18324, 2025.

Summary of algorithm (pages 18312-18313):
    1. Autonomous agent calculates each ready process's rank:
           Rank(p) = A * remaining_time + B * priority
       (default balanced weights from the paper: A = 10, B = 5; lower rank runs first).
    2. Ready queue is sorted ascending by Rank (Quick Sort / Timsort).
    3. Dynamic Time Quantum (DTQ) is set to the median remaining burst time of
       processes currently in the ready queue (rounded to a positive integer tick).
    4. Dispatch the lowest-ranked process for up to DTQ units.
    5. Tail-completion rule: if remaining burst after the slice is <= sqrt(DTQ),
       execute it to completion immediately instead of re-queueing.
    6. At the next cycle, admit new arrivals, recalculate ranks and DTQ, and repeat.
"""

from collections import deque
import math
import statistics

from src.core.process import Process
from src.core.scheduler_base import SchedulerBase
from src.core.timeline import Timeline


class AADRRScheduler(SchedulerBase):
    """Agent-Based Adaptive Dynamic Round Robin (AADRR) scheduler."""

    def __init__(self, weight_burst: float = 10.0, weight_priority: float = 5.0):
        """
        Args:
            weight_burst: Weight A applied to remaining CPU burst time (default 10.0).
            weight_priority: Weight B applied to process priority (default 5.0).
        """
        if weight_burst < 0 or weight_priority < 0:
            raise ValueError("Rank weights A and B cannot be negative.")
        if weight_burst == 0 and weight_priority == 0:
            raise ValueError("At least one rank weight (A or B) must be positive.")

        self.weight_burst = weight_burst
        self.weight_priority = weight_priority
        super().__init__("AADRR")

    def _compute_rank(self, proc: Process) -> float:
        """Compute composite agent rank: Rank = A * rem_burst + B * priority."""
        return self.weight_burst * proc.remaining_time + self.weight_priority * proc.priority

    def _compute_dtq(self, ready_queue: deque[Process]) -> int:
        """Compute Dynamic Time Quantum (DTQ) as the median remaining burst time."""
        med = statistics.median(p.remaining_time for p in ready_queue)
        return max(1, int(round(med)))

    def _execute(self, processes: list[Process], timeline: Timeline) -> None:
        sorted_processes = sorted(processes, key=lambda p: (p.arrival_time, p.pid))
        ready_queue: deque[Process] = deque()
        next_idx = 0
        current_time = 0

        while next_idx < len(sorted_processes) or ready_queue:
            # Admit all processes arriving at or before current_time
            while (
                next_idx < len(sorted_processes)
                and sorted_processes[next_idx].arrival_time <= current_time
            ):
                ready_queue.append(sorted_processes[next_idx])
                next_idx += 1

            # Handle CPU idle gap if ready queue is empty
            if not ready_queue:
                next_arrival = sorted_processes[next_idx].arrival_time
                if current_time < next_arrival:
                    timeline.add_segment(
                        pid=None, start_time=current_time, end_time=next_arrival
                    )
                current_time = next_arrival
                continue

            # Agent Step 1 & 2: Compute rank for every ready process and sort ascending
            ranked = sorted(
                ready_queue,
                key=lambda p: (self._compute_rank(p), p.arrival_time, p.pid),
            )
            ready_queue = deque(ranked)

            # Agent Step 3: Compute DTQ = median(remaining_time)
            dtq = self._compute_dtq(ready_queue)

            # Agent Step 4: Dispatch lowest-rank process for up to DTQ
            proc = ready_queue.popleft()
            if proc.start_time is None:
                proc.start_time = current_time

            slice_len = min(dtq, proc.remaining_time)
            after_slice = proc.remaining_time - slice_len

            # Agent Step 5: Tail-completion threshold (rem <= sqrt(DTQ))
            if 0 < after_slice <= math.sqrt(dtq):
                run_duration = proc.remaining_time
            else:
                run_duration = slice_len

            start = current_time
            end = current_time + run_duration
            timeline.add_segment(pid=proc.pid, start_time=start, end_time=end)

            proc.remaining_time -= run_duration
            current_time = end

            if proc.remaining_time == 0:
                proc.completion_time = current_time
            else:
                ready_queue.append(proc)
