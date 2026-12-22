import pytest

from src.algorithms.research.qsas import QSASScheduler
from src.core.process import Process


def test_qsas_hand_trace():
    # probe_quantum=2, min_quantum=4:
    # t=0: P1(BT=10, AT=0) runs probe 0->2 (rem=8 -> main_pool)
    # t=2: P2(BT=3, AT=1) runs probe 2->4, rem=1 <= q/2=1 -> tail completion 2->5
    # t=5: P3(BT=1, AT=2) runs probe 5->6 (completes)
    # t=6: P1(rem=8) runs in main_pool, q=max(4,8)=8 -> completes 6->14
    processes = [
        Process(pid=1, burst_time=10, arrival_time=0),
        Process(pid=2, burst_time=3, arrival_time=1),
        Process(pid=3, burst_time=1, arrival_time=2),
    ]
    tl = QSASScheduler(probe_quantum=2, min_quantum=4).schedule(processes)
    segs = [(s.pid, s.start_time, s.end_time) for s in tl.get_segments()]
    assert segs == [(1, 0, 2), (2, 2, 5), (3, 5, 6), (1, 6, 14)]
    assert {p.pid: p.completion_time for p in processes} == {1: 14, 2: 5, 3: 6}


def test_qsas_invalid_parameters():
    with pytest.raises(ValueError):
        QSASScheduler(probe_quantum=0)
    with pytest.raises(ValueError):
        QSASScheduler(probe_quantum=-2)
    with pytest.raises(TypeError):
        QSASScheduler(probe_quantum=True)
    with pytest.raises(ValueError):
        QSASScheduler(min_quantum=0)
    with pytest.raises(ValueError):
        QSASScheduler(min_quantum=-1)
    with pytest.raises(TypeError):
        QSASScheduler(min_quantum=2.5)
    with pytest.raises(ValueError):
        QSASScheduler(aging_rate=-0.1)
    with pytest.raises(TypeError):
        QSASScheduler(aging_rate=False)
