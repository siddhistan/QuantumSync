
from dataclasses import dataclass


# frozen=True makes each segment read-only (immutable) after creation.
# Example: seg = ExecutionSegment(pid=1, start_time=0, end_time=5) -> seg.end_time = 10 raises an error.
@dataclass(frozen=True)
class ExecutionSegment:
    """Represents one continuous CPU execution interval."""

    # `pid` is the process ID, or None when the CPU is idle.
    pid: int | None
    start_time: int
    end_time: int

    # __post_init__ runs automatically after @dataclass creates the object, to validate values.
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

    # @property lets you read `seg.duration` like a variable instead of calling `seg.duration()`.
    @property
    def duration(self) -> int:
        """Return the duration of this execution segment."""
        return self.end_time - self.start_time

    # Example: ExecutionSegment(pid=None, start_time=3, end_time=7).is_idle -> True
    @property
    def is_idle(self) -> bool:
        """Check whether the CPU was idle during this segment."""
        return self.pid is None


class Timeline:
    """Stores the chronological execution history of the CPU."""

    def __init__(self):
        # Leading underscore `_segments` signals this list is internal; use add_segment/get_segments.
        self._segments: list[ExecutionSegment] = []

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

        # Prevent overlapping or out-of-order segments (self._segments[-1] is the last segment).
        if self._segments:
            previous_segment = self._segments[-1]

            if segment.start_time < previous_segment.end_time:
                raise ValueError("Execution segments cannot overlap or go backwards.")

        self._segments.append(segment)

    def get_segments(self) -> list[ExecutionSegment]:
        """Return a copy of all recorded execution segments."""
        # .copy() prevents external callers from accidentally mutating self._segments.
        return self._segments.copy()

    def clear(self) -> None:
        """Remove all recorded execution segments."""
        self._segments.clear()

    @property
    def total_time(self) -> int:
        """Return the total elapsed time covered by the timeline."""
        if not self._segments:
            return 0

        return self._segments[-1].end_time

    @property
    def total_busy_time(self) -> int:
        """Return the total time for which the CPU was executing processes."""
        # Generator expression: sums duration only for non-idle segments.
        return sum(
            segment.duration
            for segment in self._segments
            if not segment.is_idle
        )

    @property
    def total_idle_time(self) -> int:
        """Return the total time for which the CPU was idle."""
        return sum(
            segment.duration
            for segment in self._segments
            if segment.is_idle
        )

    # __len__ allows calling len(timeline) directly to get the segment count.
    def __len__(self) -> int:
        """Return the number of recorded execution segments."""
        return len(self._segments)

    # __repr__ controls what print(timeline) displays (e.g., "Timeline(segments=3)").
    def __repr__(self) -> str:
        return f"Timeline(segments={len(self._segments)})"
