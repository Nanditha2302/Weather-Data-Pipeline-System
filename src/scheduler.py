"""Tiny dependency-free scheduler: runs jobs at fixed intervals until stopped."""
from __future__ import annotations

import logging
import signal
import threading
import time
from typing import Callable, List, Tuple

log = logging.getLogger("weather.scheduler")


class Scheduler:
    def __init__(self):
        self._jobs: List[list] = []        # [name, fn, interval_s, next_run_monotonic]
        self._stop = threading.Event()

    def add_job(self, name: str, fn: Callable[[], object], interval_minutes: float,
                run_immediately: bool = True) -> None:
        interval = interval_minutes * 60
        first = time.monotonic() + (0 if run_immediately else interval)
        self._jobs.append([name, fn, interval, first])

    def stop(self, *_args) -> None:
        log.info("Stop requested")
        self._stop.set()

    def run_forever(self, max_ticks: int | None = None) -> None:
        """Block until stop() / SIGINT / SIGTERM. A failing job never kills the loop."""
        if threading.current_thread() is threading.main_thread():
            signal.signal(signal.SIGINT, self.stop)
            signal.signal(signal.SIGTERM, self.stop)
        log.info("Scheduler started with jobs: %s", ", ".join(f"{j[0]} every {j[2] / 60:g}m" for j in self._jobs))
        ticks = 0
        while not self._stop.is_set():
            now = time.monotonic()
            for job in self._jobs:
                name, fn, interval, due = job
                if now >= due:
                    try:
                        log.info("Running job '%s'", name)
                        fn()
                    except Exception:
                        log.exception("Job '%s' raised; will retry next interval", name)
                    job[3] = time.monotonic() + interval
            ticks += 1
            if max_ticks is not None and ticks >= max_ticks:
                break
            wait = max(0.0, min(j[3] for j in self._jobs) - time.monotonic())
            self._stop.wait(min(wait, 30))
        log.info("Scheduler stopped")
