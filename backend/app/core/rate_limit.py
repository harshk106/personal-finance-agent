"""A small in-memory limiter for failed attempts.

State is per process and lost on restart. Move it to Redis before running more than one worker.
"""

import time
from collections import defaultdict, deque
from threading import Lock


class FailureLimiter:
    def __init__(self, max_failures: int, window_seconds: float) -> None:
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self._failures: defaultdict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def _recent(self, key: str) -> deque[float]:
        failures = self._failures[key]
        cutoff = time.monotonic() - self.window_seconds
        while failures and failures[0] < cutoff:
            failures.popleft()
        return failures

    def try_acquire(self, key: str) -> bool:
        """Count an attempt before it is made. False if the key has used up its failures.

        Checking and counting happen together, so parallel requests cannot all slip through.
        Call `reset` when the attempt succeeds.
        """
        with self._lock:
            failures = self._recent(key)
            if len(failures) >= self.max_failures:
                return False
            failures.append(time.monotonic())
            return True

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._failures.clear()
            else:
                self._failures.pop(key, None)
