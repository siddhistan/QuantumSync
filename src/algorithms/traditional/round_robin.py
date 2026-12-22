"""
round_robin.py — Classical Round Robin (RR) CPU scheduling algorithm.

Each ready process gets up to a fixed `time_quantum` on the CPU before being
moved to the back of the FIFO ready queue. Newly arrived processes are enqueued
before the preempted process is placed back at the tail (standard OS convention).
"""

from collections import deque

from src.core.process import Process
from src.core.scheduler_base import SchedulerBase
from src.core.timeline import Timeline


class RoundRobinScheduler(SchedulerBase):
    """Fixed-quantum Round Robin CPU scheduling algorithm."""

    def __init__(self, time_quantum: int = 4):
        if not isinstance(time_quantum, int) or isinstance(time_quantum, bool):
            raise TypeError("Time quantum must be an integer.")
        if time_quantum <= 0:
            raise ValueError("Time quantum must be positive.")

        self.time_quantum = time_quantum
        super().__init__(f"RR (q={time_quantum})")

    def _execute(self, processes: list[Process], timeline: Timeline) -> None:
        """Execute ready processes cyclically using a fixed time quantum."""
        sorted_processes = sorted(processes, key=lambda p: (p.arrival_time, p.pid))
        ready_queue: deque[Process] = deque()
        next_idx = 0
        current_time = 0

        while next_idx < len(sorted_processes) or ready_queue:
            # Admit any processes arriving at or before current_time
            while next_idx < len(sorted_processes) and sorted_processes[next_idx].arrival_time <= current_time:
                ready_queue.append(sorted_processes[next_idx])
                next_idx += 1

            # Handle CPU idle gap if queue is empty
            if not ready_queue:
                next_arrival = sorted_processes[next_idx].arrival_time
                if current_time < next_arrival:
                    timeline.add_segment(pid=None, start_time=current_time, end_time=next_arrival)
                current_time = next_arrival
                continue

            current_proc = ready_queue.popleft()

            if current_proc.start_time is None:
                current_proc.start_time = current_time

            run_duration = min(self.time_quantum, current_proc.remaining_time)
            start = current_time
            end = current_time + run_duration

            timeline.add_segment(pid=current_proc.pid, start_time=start, end_time=end)
            current_proc.remaining_time -= run_duration
            current_time = end

            # Enqueue any processes that arrived during this slice BEFORE re-queueing current_proc
            while next_idx < len(sorted_processes) and sorted_processes[next_idx].arrival_time <= current_time:
                ready_queue.append(sorted_processes[next_idx])
                next_idx += 1

            if current_proc.remaining_time == 0:
                current_proc.completion_time = current_time
            else:
                ready_queue.append(current_proc)
