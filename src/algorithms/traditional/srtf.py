"""
srtf.py — Preemptive Shortest Remaining Time First (SRTF) CPU scheduling algorithm.

At every moment, the CPU runs the arrived process with the smallest remaining_time.
If a new process arrives with a shorter remaining time than the running process,
the running process is preempted immediately.
"""

from src.core.process import Process
from src.core.scheduler_base import SchedulerBase
from src.core.timeline import Timeline


class SRTFScheduler(SchedulerBase):
    """Preemptive Shortest Remaining Time First (SRTF) scheduler."""

    def __init__(self):
        super().__init__("SRTF")

    def _execute(self, processes: list[Process], timeline: Timeline) -> None:
        """
        Execute processes preemptively, always choosing the ready process
        with the smallest remaining burst time.

        Uses event-based stepping (jumping directly to the next arrival or
        process completion) so even large workloads with long bursts stay fast
        and produce coalesced ExecutionSegments.
        """
        sorted_processes = sorted(processes, key=lambda p: (p.arrival_time, p.pid))
        ready_queue: list[Process] = []
        next_idx = 0
        current_time = 0

        # Track the currently open segment so consecutive runs of the same PID merge cleanly
        active_pid: int | None = None
        active_start = 0

        def flush_segment(end_time: int) -> None:
            nonlocal active_pid
            if active_pid is not None and end_time > active_start:
                timeline.add_segment(pid=active_pid, start_time=active_start, end_time=end_time)
            active_pid = None

        while next_idx < len(sorted_processes) or ready_queue:
            # Admit all processes that have arrived by current_time
            while next_idx < len(sorted_processes) and sorted_processes[next_idx].arrival_time <= current_time:
                ready_queue.append(sorted_processes[next_idx])
                next_idx += 1

            # Handle CPU idle gap if nothing is ready
            if not ready_queue:
                flush_segment(current_time)
                next_arrival = sorted_processes[next_idx].arrival_time
                if current_time < next_arrival:
                    timeline.add_segment(pid=None, start_time=current_time, end_time=next_arrival)
                current_time = next_arrival
                continue

            # Pick the ready process with smallest remaining_time (tie-break: arrival, pid)
            selected = min(
                ready_queue,
                key=lambda p: (p.remaining_time, p.arrival_time, p.pid),
            )

            # Record first time this process touches the CPU
            if selected.start_time is None:
                selected.start_time = current_time

            # If we switched from another PID, close the previous segment
            if active_pid != selected.pid:
                flush_segment(current_time)
                active_pid = selected.pid
                active_start = current_time

            # Jump to either completion of `selected` or the next process arrival
            time_to_completion = selected.remaining_time
            if next_idx < len(sorted_processes):
                time_to_next_arrival = sorted_processes[next_idx].arrival_time - current_time
                run_duration = min(time_to_completion, time_to_next_arrival)
            else:
                run_duration = time_to_completion

            current_time += run_duration
            selected.remaining_time -= run_duration

            # If the process finished, record completion and remove from ready queue
            if selected.remaining_time == 0:
                selected.completion_time = current_time
                ready_queue.remove(selected)
                flush_segment(current_time)

        flush_segment(current_time)
