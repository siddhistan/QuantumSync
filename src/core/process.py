
class Process:
    """Represents an individual process in CPU scheduling."""

    def __init__(
        self,
        pid: int,
        burst_time: int,
        arrival_time: int = 0,
        priority: int = 0
    ):
        if not isinstance(pid, int) or isinstance(pid, bool):
            raise TypeError("PID must be an integer.")
        if pid < 1:
            raise ValueError("PID must be positive.")

        if not isinstance(burst_time, int) or isinstance(burst_time, bool):
            raise TypeError("Burst time must be an integer.")
        if burst_time <= 0:
            raise ValueError("Burst time must be positive.")

        if not isinstance(arrival_time, int) or isinstance(arrival_time, bool):
            raise TypeError("Arrival time must be an integer.")
        if arrival_time < 0:
            raise ValueError("Arrival time cannot be negative.")

        if not isinstance(priority, int) or isinstance(priority, bool):
            raise TypeError("Priority must be an integer.")

        # Input attributes
        self.pid = pid
        self.burst_time = burst_time
        self.arrival_time = arrival_time
        self.priority = priority

        # Runtime attributes
        self.remaining_time = burst_time
        self.start_time: int | None = None
        self.completion_time: int | None = None

    @property
    def is_completed(self) -> bool:
        return self.remaining_time == 0

    def reset(self):
        """Reset execution state for another scheduling run."""
        self.remaining_time = self.burst_time
        self.start_time = None
        self.completion_time = None

    def clone(self):
        """Create an independent process with fresh execution state."""
        return Process(
            pid=self.pid,
            burst_time=self.burst_time,
            arrival_time=self.arrival_time,
            priority=self.priority
        )

    def __repr__(self) -> str:
        return (
            f"Process(pid={self.pid}, burst_time={self.burst_time}, "
            f"arrival_time={self.arrival_time}, priority={self.priority})"
        )
