"""
workload_generator.py — Configurable, reproducible synthetic workload generator.

Generates deterministic Process lists (given a seed) across distinct workload
profiles so every scheduler in QuantumSync can be stress-tested fairly on
identical inputs rather than hand-picked AT=0 toy examples.
"""

import random

from src.core.process import Process

SUPPORTED_PROFILES = (
    "simultaneous_zero",
    "uniform",
    "variable",
    "dynamic_arrival",
    "heavy_tailed",
    "starvation_prone",
    "mixed",
)


def generate_workload(
    n_processes: int,
    profile: str = "mixed",
    seed: int = 42,
    priority_levels: int = 5,
) -> list[Process]:
    """
    Generate a reproducible list of `n_processes` Process objects for `profile`.

    Profiles:
        - simultaneous_zero: All AT = 0, varied bursts (mirrors paper test tables).
        - uniform:           Similar burst times (8–12), staggered arrivals.
        - variable:          Wide burst spread (1–50), moderate arrival spread.
        - dynamic_arrival:   Bursts 1–25, random arrivals in [0, N // 2]
                             (mirrors Gonzalez-Rodriguez et al., 2024).
        - heavy_tailed:      80% short interactive jobs (1–8), 20% heavy batch (40–100).
        - starvation_prone:  Inverse priority correlation: long jobs get HIGH priority (1–2),
                             short jobs get LOW priority (4–5), arriving continuously.
        - mixed:             Heterogeneous burst, arrival, and priority mix.
    """
    if n_processes < 1:
        raise ValueError("n_processes must be at least 1.")
    if profile not in SUPPORTED_PROFILES:
        raise ValueError(
            f"Unknown profile '{profile}'. Supported: {', '.join(SUPPORTED_PROFILES)}"
        )

    rng = random.Random(seed)
    processes: list[Process] = []
    max_arrival = max(1, n_processes // 2)

    for pid in range(1, n_processes + 1):
        if profile == "simultaneous_zero":
            arrival_time = 0
            burst_time = rng.randint(1, 30)
            priority = rng.randint(1, priority_levels)

        elif profile == "uniform":
            arrival_time = rng.randint(0, max_arrival)
            burst_time = rng.randint(8, 12)
            priority = rng.randint(1, priority_levels)

        elif profile == "variable":
            arrival_time = rng.randint(0, max_arrival)
            burst_time = rng.randint(1, 50)
            priority = rng.randint(1, priority_levels)

        elif profile == "dynamic_arrival":
            arrival_time = rng.randint(0, max_arrival)
            burst_time = rng.randint(1, 25)
            priority = rng.randint(1, priority_levels)

        elif profile == "heavy_tailed":
            arrival_time = rng.randint(0, max_arrival)
            if rng.random() < 0.80:
                burst_time = rng.randint(1, 8)     # Short interactive burst
            else:
                burst_time = rng.randint(40, 100)  # Heavy CPU-bound batch job
            priority = rng.randint(1, priority_levels)

        elif profile == "starvation_prone":
            # Staggered long high-priority jobs continually threaten short low-priority jobs
            arrival_time = rng.randint(0, max_arrival)
            if rng.random() < 0.35:
                burst_time = rng.randint(25, 60)
                priority = rng.randint(1, 2)       # High priority (lower integer)
            else:
                burst_time = rng.randint(1, 10)
                priority = rng.randint(max(2, priority_levels - 1), priority_levels)

        else:  # "mixed"
            arrival_time = rng.randint(0, max(1, n_processes))
            burst_time = rng.choice([
                rng.randint(1, 6),
                rng.randint(8, 20),
                rng.randint(25, 55),
            ])
            priority = rng.randint(1, priority_levels)

        processes.append(
            Process(
                pid=pid,
                burst_time=burst_time,
                arrival_time=arrival_time,
                priority=priority,
            )
        )

    return processes


def clone_workload(processes: list[Process]) -> list[Process]:
    """Return fresh, independent Process clones so schedulers never share mutable state."""
    return [proc.clone() for proc in processes]
