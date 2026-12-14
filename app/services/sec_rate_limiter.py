"""Process-wide, host-independent SEC request pacing.

This coordinates threads and all SECClient instances in this Python process.
It does not coordinate separate processes or hosts; production collection must
run through one SEC worker unless a shared limiter is introduced.
"""
from __future__ import annotations

import threading
import time
from collections.abc import Callable


class SECRateLimiter:
    def __init__(self, requests_per_second: float = 10.0, *,
                 monotonic: Callable[[], float] = time.monotonic,
                 sleeper: Callable[[float], None] = time.sleep):
        if requests_per_second <= 0 or requests_per_second > 10:
            raise ValueError("SEC request rate must be greater than zero and no more than 10 per second")
        self.interval = 1.0 / requests_per_second
        self._monotonic = monotonic
        self._sleep = sleeper
        self._lock = threading.Lock()
        self._next_allowed_at = 0.0

    def acquire(self) -> None:
        # Hold the lock while sleeping so another thread cannot claim the same slot.
        with self._lock:
            now = self._monotonic()
            delay = max(0.0, self._next_allowed_at - now)
            if delay:
                self._sleep(delay)
                now = self._monotonic()
            self._next_allowed_at = max(now, self._next_allowed_at) + self.interval


# Shared by all default SEC clients, regardless of SEC host.
SEC_RATE_LIMITER = SECRateLimiter(10.0)
