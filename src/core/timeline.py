"""
timeline.py — CPU Execution Logbook (Gantt Chart Data)

What this file does:
- Records what the CPU is doing at every moment while a scheduling algorithm runs.
- Every time a process runs (or the CPU sits idle), it is saved as an `ExecutionSegment`.
- `Timeline` collects all segments in order, prevents overlapping times, and computes
  summary totals (`total_time`, `total_busy_time`, `total_idle_time`) for metrics & charts.
"""

from dataclasses import dataclass


# =============================================================================
# SECTION 1: ExecutionSegment — Represents ONE block/bar on the Gantt chart
# Example: ExecutionSegment(pid=1, start_time=0, end_time=5) -> P1 ran from 0 to 5
#          ExecutionSegment(pid=None, start_time=5, end_time=7) -> CPU was idle 5 to 7
# =============================================================================
@dataclass(frozen=True)  # frozen=True makes each segment read-only after creation
class ExecutionSegment:
    """Represents one continuous CPU execution interval."""

    pid: int | None  # Process ID, or None when the CPU is idle
    start_time: int
    end_time: int

    # Runs automatically after creation to reject invalid inputs (negative times, bad PID, etc.)
    def __post_init__(self):
        if self.pid is not None:
            if not isinstance(self.pid, int) or isinstance(self.pid, bool):
                raise TypeError("PID must be an integer or None.")

            if self.pid < 1:
                raise ValueError("PID must be positive.")

        if not isinstance(self.start_time, int) or isinstance(self.start_time, bool):
            raise TypeError("Start time must be an integer.")

        if not isinstance(self.end_time, int) or isinstance(self.end_time, bool):
            raise TypeError("End time must be an integer.")

        if self.start_time < 0:
            raise ValueError("Start time cannot be negative.")

        if self.end_time <= self.start_time:
            raise ValueError("End time must be greater than start time.")

    # How long this single block lasted (e.g., 5 - 0 = 5)
    @property
    def duration(self) -> int:
        """Return the duration of this execution segment."""
        return self.end_time - self.start_time

    # True if CPU was idle during this block (pid is None), False if a process was running
    @property
    def is_idle(self) -> bool:
        """Check whether the CPU was idle during this segment."""
        return self.pid is None


# =============================================================================
# SECTION 2: Timeline — Stores the full chronological list of segments
# =============================================================================
class Timeline:
    """Stores the chronological execution history of the CPU."""

    # --- Setup: start with an empty list of segments ---
    def __init__(self):
        # Leading underscore `_segments` means internal list; access via methods below
        self._segments: list[ExecutionSegment] = []

    # --- Recording: add a new CPU run or idle block, ensuring time never overlaps ---
    def add_segment(
        self,
        pid: int | None,
        start_time: int,
        end_time: int
    ) -> None:
        """Add a process execution or CPU idle segment."""

        segment = ExecutionSegment(
            pid=pid,
            start_time=start_time,
            end_time=end_time
        )

        # Check against the last recorded segment (self._segments[-1]) so segments don't overlap
        if self._segments:
            previous_segment = self._segments[-1]

            if segment.start_time < previous_segment.end_time:
                raise ValueError("Execution segments cannot overlap or go backwards.")

        self._segments.append(segment)

    # --- Reading & Resetting: safely inspect or clear recorded segments ---
    def get_segments(self) -> list[ExecutionSegment]:
        """Return a copy of all recorded execution segments."""
        # .copy() prevents outside code from accidentally modifying self._segments
        return self._segments.copy()

    def clear(self) -> None:
        """Remove all recorded execution segments."""
        self._segments.clear()

    # --- Summary Stats: total elapsed time, busy time, and idle time ---
    @property
    def total_time(self) -> int:
        """Return the total elapsed time covered by the timeline."""
        if not self._segments:
            return 0

        return self._segments[-1].end_time

    @property
    def total_busy_time(self) -> int:
        """Return the total time for which the CPU was executing processes."""
        # Sums durations of all segments where a process was running (not idle)
        return sum(
            segment.duration
            for segment in self._segments
            if not segment.is_idle
        )

    @property
    def total_idle_time(self) -> int:
        """Return the total time for which the CPU was idle."""
        # Sums durations of all idle segments (pid is None)
        return sum(
            segment.duration
            for segment in self._segments
            if segment.is_idle
        )

    # --- Python Built-in Helpers: support len(timeline) and print(timeline) ---
    def __len__(self) -> int:
        """Return the number of recorded execution segments."""
        return len(self._segments)

    def __repr__(self) -> str:
        return f"Timeline(segments={len(self._segments)})"
