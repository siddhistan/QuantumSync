"""
mpp.py — Modified Priority Preemptive (MPP) CPU scheduling algorithm.

Reference:
    K. Chandiramani, R. Verma, and M. Sivagami,
    "A Modified Priority Preemptive Algorithm for CPU Scheduling,"
    Procedia Computer Science, vol. 165, pp. 363-369, 2019.

Summary of algorithm (Section 3.1):
    1. Set dynamic time quantum TQ = shortest remaining burst time among
       currently available ready processes (equals min(BT) when all AT = 0).
    2. Order ready processes by priority (lower number = higher priority)
       and execute them in Round Robin order for at most TQ time units.
    3. Tail-completion rule: after executing a slice, if the remaining burst
       time satisfies `0 < remaining_time <= 0.5 * TQ`, finish the process
       immediately without preempting it back into the ready queue.
    4. Repeat until all processes complete (admitting newly arrived processes
       as the simulation clock advances).
"""

from collections import deque

from src.core.process import Process
from src.core.scheduler_base import SchedulerBase
from src.core.timeline import Timeline


class MPPScheduler(SchedulerBase):
    """Modified Priority Preemptive (MPP) hybrid priority-RR scheduler."""

    def __init__(self, dynamic_tq_per_round: bool = True):
        """
        Args:
            dynamic_tq_per_round:
                If True (default), recompute TQ = min(remaining_time) of ready
                processes at the start of each round (adapts cleanly to dynamic
                arrivals). If False, use the initial batch min(burst_time) once.
        """
        self.dynamic_tq_per_round = dynamic_tq_per_round
        super().__init__("MPP")

    def _execute(self, processes: list[Process], timeline: Timeline) -> None:
        sorted_processes = sorted(processes, key=lambda p: (p.arrival_time, p.pid))
        ready_queue: deque[Process] = deque()
        next_idx = 0
        current_time = 0

        # Static fallback TQ if user requests strict Step 2 behavior on AT=0 sets
        fixed_tq = min(p.burst_time for p in sorted_processes)
        needs_priority_sort = False

        while next_idx < len(sorted_processes) or ready_queue:
            # Admit all processes that have arrived by current_time
            while (
                next_idx < len(sorted_processes)
                and sorted_processes[next_idx].arrival_time <= current_time
            ):
                ready_queue.append(sorted_processes[next_idx])
                next_idx += 1
                needs_priority_sort = True

            # Handle CPU idle time
            if not ready_queue:
                next_arrival = sorted_processes[next_idx].arrival_time
                if current_time < next_arrival:
                    timeline.add_segment(
                        pid=None, start_time=current_time, end_time=next_arrival
                    )
                current_time = next_arrival
                continue

            # Order ready queue by priority (lower number = higher priority)
            # Re-sort whenever new processes entered since the last round
            if needs_priority_sort:
                ordered = sorted(
                    ready_queue, key=lambda p: (p.priority, p.arrival_time, p.pid)
                )
                ready_queue = deque(ordered)
                needs_priority_sort = False

            # Determine time quantum for this round
            if self.dynamic_tq_per_round:
                time_quantum = max(1, min(p.remaining_time for p in ready_queue))
            else:
                time_quantum = fixed_tq

            # Execute one full Round Robin pass over the current ready processes
            round_count = len(ready_queue)
            for _ in range(round_count):
                proc = ready_queue.popleft()

                if proc.start_time is None:
                    proc.start_time = current_time

                slice_len = min(time_quantum, proc.remaining_time)
                after_slice = proc.remaining_time - slice_len

                # MPP tail-completion rule:
                # If remaining burst after the quantum slice is <= TQ / 2, finish immediately
                if 0 < after_slice <= (time_quantum / 2.0):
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

                # Admit processes arriving during this slice for the next round
                while (
                    next_idx < len(sorted_processes)
                    and sorted_processes[next_idx].arrival_time <= current_time
                ):
                    ready_queue.append(sorted_processes[next_idx])
                    next_idx += 1
                    needs_priority_sort = True
