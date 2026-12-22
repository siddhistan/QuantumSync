"""
timeline.py — Records CPU execution history (used for Gantt charts and metrics).
Timeline = The full list of those blocks + summary stats
"""

from dataclasses import dataclass


@dataclass(frozen=True)  # frozen=True: read-only once created
class ExecutionSegment:
    """Represents one continuous CPU block (a process run or an idle gap)."""
    # ExecutionSegment = One block on the Gantt chart
    pid: int | None  # Process ID, or None if CPU was idle
    start_time: int
    end_time: int

    def __post_init__(self):
        # Validate types and bounds right after creation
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

    @property
    def duration(self) -> int:
        """How long this block lasted (end_time - start_time)."""
        return self.end_time - self.start_time

    @property
    def is_idle(self) -> bool:
        """True if the CPU was idle during this block."""
        return self.pid is None


class Timeline:
    """Stores all ExecutionSegments in chronological order."""
    # Timeline = The full list of those blocks + summary stats

    def __init__(self):
        # Internal list of segments (use add_segment / get_segments to access)
        self._segments: list[ExecutionSegment] = []

    def add_segment(self, pid: int | None, start_time: int, end_time: int) -> None:
        """Add a process run or idle block, ensuring segments never overlap."""
        segment = ExecutionSegment(pid=pid, start_time=start_time, end_time=end_time)

        if self._segments and segment.start_time < self._segments[-1].end_time:
            raise ValueError("Execution segments cannot overlap or go backwards.")

        self._segments.append(segment)

    def get_segments(self) -> list[ExecutionSegment]:
        """Return a copy of all segments (protects internal list from edits)."""
        return self._segments.copy()

    def clear(self) -> None:
        """Remove all recorded segments."""
        self._segments.clear()

    @property
    def total_time(self) -> int:
        """Total elapsed time from 0 to the end of the last segment."""
        return self._segments[-1].end_time if self._segments else 0

    @property
    def total_busy_time(self) -> int:
        """Total time the CPU spent running processes (excluding idle gaps)."""
        return sum(seg.duration for seg in self._segments if not seg.is_idle)

    @property
    def total_idle_time(self) -> int:
        """Total time the CPU spent idle."""
        return sum(seg.duration for seg in self._segments if seg.is_idle)

    def __len__(self) -> int:
        """Lets you call len(timeline) to get the number of segments."""
        return len(self._segments)

    def __repr__(self) -> str:
        """Controls what print(timeline) displays."""
        return f"Timeline(segments={len(self._segments)})"
    
# Later, gantt_charts.py and metrics.py will read this Timeline to draw the Gantt chart and calculate CPU Utilization and Context Switches!