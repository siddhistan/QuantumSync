"""
priority.py — Non-Preemptive Priority CPU scheduling algorithm.

Convention: Lower priority integer means HIGHER priority (e.g., priority 1 runs
before priority 2), matching the textbook OS convention and the AADRR paper.
"""

from src.core.process import Process
from src.core.scheduler_base import SchedulerBase
from src.core.timeline import Timeline


class PriorityScheduler(SchedulerBase):
    """Non-Preemptive Priority CPU scheduling algorithm."""

    def __init__(self):
        super().__init__("Priority-NP")

    def _execute(self, processes: list[Process], timeline: Timeline) -> None:
        """Select and run the highest-priority arrived process to completion."""
        sorted_processes = sorted(processes, key=lambda p: (p.arrival_time, p.pid))
        ready_queue: list[Process] = []
        next_idx = 0
        current_time = 0

        while next_idx < len(sorted_processes) or ready_queue:
            while next_idx < len(sorted_processes) and sorted_processes[next_idx].arrival_time <= current_time:
                ready_queue.append(sorted_processes[next_idx])
                next_idx += 1

            if not ready_queue:
                next_arrival = sorted_processes[next_idx].arrival_time
                if current_time < next_arrival:
                    timeline.add_segment(pid=None, start_time=current_time, end_time=next_arrival)
                current_time = next_arrival
                continue

            # Lower priority value = higher urgency (tie-break: arrival_time, pid)
            selected = min(
                ready_queue,
                key=lambda p: (p.priority, p.arrival_time, p.pid),
            )
            ready_queue.remove(selected)

            selected.start_time = current_time
            selected.completion_time = current_time + selected.burst_time
            selected.remaining_time = 0

            timeline.add_segment(
                pid=selected.pid,
                start_time=selected.start_time,
                end_time=selected.completion_time,
            )
            current_time = selected.completion_time
