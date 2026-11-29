"""In-Memory Rate Limiter and Quota Tracker.

Implements:
1. Per-IP sliding window rate limiting (default: 10 requests per minute).
2. Global daily request cap (default: 200 requests per day) resetting at midnight UTC.
3. Thread-safe in-memory counters with zero database or disk dependencies.
"""

import time
from collections import defaultdict, deque
from datetime import datetime, timezone
import threading
from typing import Dict, Tuple

class RateLimiter:
    def __init__(
        self,
        requests_per_minute: int = 10,
        daily_cap: int = 200
    ):
        self.rpm = requests_per_minute
        self.daily_cap = daily_cap
        self._lock = threading.Lock()
        
        # IP -> deque of request timestamps (within 60s)
        self._ip_windows: Dict[str, deque] = defaultdict(deque)
        
        # Daily tracking: day string (YYYY-MM-DD) -> total requests
        self._current_day: str = self._get_utc_day()
        self._daily_count: int = 0

    @staticmethod
    def _get_utc_day() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")

    def check_and_record(self, client_ip: str) -> Tuple[bool, str]:
        """Check if request from client_ip is allowed.

        Returns:
            (allowed: bool, reason: str)
            reason is 'ok', 'rate_limited', or 'daily_cap_exceeded'
        """
        now = time.time()
        current_day = self._get_utc_day()

        with self._lock:
            # 1. Reset daily count if day has rolled over
            if current_day != self._current_day:
                self._current_day = current_day
                self._daily_count = 0
                self._ip_windows.clear()

            # 2. Check global daily cap
            if self._daily_count >= self.daily_cap:
                return (False, "daily_cap_exceeded")

            # 3. Check per-IP sliding window (last 60 seconds)
            ip_window = self._ip_windows[client_ip]
            while ip_window and (now - ip_window[0] > 60.0):
                ip_window.popleft()

            if len(ip_window) >= self.rpm:
                return (False, "rate_limited")

            # 4. Record the request
            ip_window.append(now)
            self._daily_count += 1
            return (True, "ok")

    def get_stats(self) -> Dict[str, int]:
        with self._lock:
            return {
                "active_ips": len(self._ip_windows),
                "daily_requests_used": self._daily_count,
                "daily_cap": self.daily_cap,
                "rate_limit_per_min": self.rpm
            }

    def reset(self):
        """Reset all in-memory counters (for testing)."""
        with self._lock:
            self._ip_windows.clear()
            self._daily_count = 0
            self._current_day = self._get_utc_day()
