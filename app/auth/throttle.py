"""In-process login throttling.

The API runs as a single uvicorn process, so a process-local counter is
enough; a multi-worker deployment would need the same table in Redis.
"""

import threading
import time
from collections import deque


class LoginThrottle:
    """Count failed sign-ins per key inside a sliding window."""

    def __init__(self, max_attempts: int, window_seconds: int) -> None:
        """Configure the window and its limit.

        :param max_attempts: Failures allowed before the key is locked.
        :param window_seconds: Length of the sliding window.
        """
        self._max_attempts = max_attempts
        self._window = window_seconds
        self._failures: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> deque[float]:
        attempts = self._failures.setdefault(key, deque())
        while attempts and now - attempts[0] > self._window:
            attempts.popleft()
        return attempts

    def is_locked(self, key: str) -> bool:
        """Report whether the key exhausted its attempts.

        :param key: Throttle key, normally ``username|client-ip``.
        :returns: ``True`` while the key must be refused.
        :rtype: bool
        """
        with self._lock:
            return len(self._recent(key, time.monotonic())) >= self._max_attempts

    def record_failure(self, key: str) -> int:
        """Count one failed attempt.

        :param key: Throttle key.
        :returns: Failures inside the current window, including this one.
        :rtype: int
        """
        with self._lock:
            attempts = self._recent(key, time.monotonic())
            attempts.append(time.monotonic())
            return len(attempts)

    def reset(self, key: str) -> None:
        """Forget the failures of a key after a successful sign-in.

        :param key: Throttle key.
        """
        with self._lock:
            self._failures.pop(key, None)

    def retry_after(self, key: str) -> int:
        """Return the seconds until the oldest failure leaves the window.

        :param key: Throttle key.
        :returns: Seconds to advertise in ``Retry-After``.
        :rtype: int
        """
        with self._lock:
            attempts = self._recent(key, time.monotonic())
            if not attempts:
                return 0
            return max(1, int(self._window - (time.monotonic() - attempts[0])) + 1)
