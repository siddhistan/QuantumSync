"""
preemptive_priority.py — Preemptive Priority CPU scheduling algorithm.

Convention: Lower priority integer means HIGHER priority (e.g., priority 1 preempts
priority 2). Uses event-based stepping and segment coalescing for clean timelines.
"""

from src.core.process import Process
from src.core.scheduler_base import SchedulerBase
from src.core.timeline import Timeline


class PreemptivePriorityScheduler(SchedulerBase):
    """Preemptive Priority CPU scheduling algorithm."""

    def __init__(self):
        super().__init__("Priority-P")

    def _execute(self, processes: list[Process], timeline: Timeline) -> None:
        """Always execute the arrived process with the highest priority (lowest number)."""
        sorted_processes = sorted(processes, key=lambda p: (p.arrival_time, p.pid))
        ready_queue: list[Process] = []
        next_idx = 0
        current_time = 0

        active_pid: int | None = None
        active_start = 0

        def flush_segment(end_time: int) -> None:
            nonlocal active_pid
            if active_pid is not None and end_time > active_start:
                timeline.add_segment(pid=active_pid, start_time=active_start, end_time=end_time)
            active_pid = None

        while next_idx < len(sorted_processes) or ready_queue:
            while next_idx < len(sorted_processes) and sorted_processes[next_idx].arrival_time <= current_time:
                ready_queue.append(sorted_processes[next_idx])
                next_idx += 1

            if not ready_queue:
                flush_segment(current_time)
                next_arrival = sorted_processes[next_idx].arrival_time
                if current_time < next_arrival:
                    timeline.add_segment(pid=None, start_time=current_time, end_time=next_arrival)
                current_time = next_arrival
                continue

            selected = min(
                ready_queue,
                key=lambda p: (p.priority, p.arrival_time, p.pid),
            )

            if selected.start_time is None:
                selected.start_time = current_time

            if active_pid != selected.pid:
                flush_segment(current_time)
                active_pid = selected.pid
                active_start = current_time

            if next_idx < len(sorted_processes):
                time_to_next_arrival = sorted_processes[next_idx].arrival_time - current_time
                run_duration = min(selected.remaining_time, time_to_next_arrival)
            else:
                run_duration = selected.remaining_time

            current_time += run_duration
            selected.remaining_time -= run_duration

            if selected.remaining_time == 0:
                selected.completion_time = current_time
                ready_queue.remove(selected)
                flush_segment(current_time)

        flush_segment(current_time)
