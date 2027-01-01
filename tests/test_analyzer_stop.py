""" The analyzer's thread has to end at shutdown, whether it is idle or behind with its work """
import threading

import numpy as np
import pytest

from analyzer import Analyzer, Measure


@pytest.mark.parametrize("waiting", [0, 50])
def test_analyzer_stops(waiting):
    analyzer, started, handled = Analyzer(), threading.Event(), []
    proceed = threading.Event()

    def handle(job):
        handled.append(job)
        started.set()
        proceed.wait(10)
    analyzer.handle = handle
    for _ in range(waiting):
        analyzer.queue.put(Measure(np.zeros((4, 4, 3), np.uint8)))
    thread = threading.Thread(target=analyzer.process, daemon=True)
    thread.start()
    if waiting:
        assert started.wait(10)
    analyzer.stop()
    proceed.set()
    thread.join(timeout=10)
    assert not thread.is_alive()
    assert len(handled) == min(waiting, 1)  # finishes the current image, drops the rest
