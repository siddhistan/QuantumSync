from dataclasses import dataclass, field


# @dataclass automatically generates __init__, __repr__, and __eq__ from the fields below.
# Example: Process(pid=1, burst_time=5) sets arrival_time=0 and priority=0 by default.
@dataclass
class Process:
    """Represents an individual process in CPU scheduling."""

    # Input attributes (passed when creating a Process)
    pid: int
    burst_time: int
    arrival_time: int = 0
    priority: int = 0

    # Runtime attributes: field(init=False) means the caller does NOT pass these to Process(...).
    # `int | None` means the value can be an integer or None.
    remaining_time: int = field(init=False)
    start_time: int | None = field(default=None, init=False)
    completion_time: int | None = field(default=None, init=False)

    # __post_init__ runs automatically right after the @dataclass-generated __init__.
    def __post_init__(self):
        # Check `isinstance(..., bool)` too because in Python, bool is a subclass of int (True == 1).
        if not isinstance(self.pid, int) or isinstance(self.pid, bool):
            raise TypeError("PID must be an integer.")
        if self.pid < 1:
            raise ValueError("PID must be positive.")

        if not isinstance(self.burst_time, int) or isinstance(self.burst_time, bool):
            raise TypeError("Burst time must be an integer.")
        if self.burst_time <= 0:
            raise ValueError("Burst time must be positive.")

        if not isinstance(self.arrival_time, int) or isinstance(self.arrival_time, bool):
            raise TypeError("Arrival time must be an integer.")
        if self.arrival_time < 0:
            raise ValueError("Arrival time cannot be negative.")

        if not isinstance(self.priority, int) or isinstance(self.priority, bool):
            raise TypeError("Priority must be an integer.")

        self.remaining_time = self.burst_time

    # @property lets you access a method like a normal attribute (without parentheses).
    # Example: `if process.is_completed:` instead of `if process.is_completed():`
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
