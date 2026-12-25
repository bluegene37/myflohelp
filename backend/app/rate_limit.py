# Gene - Dec 15, 2026: Thread-safe sliding-window in-memory rate limiter for sensitive endpoints
from collections import defaultdict, deque
import math
import threading
import time
from fastapi import HTTPException, Request, status
# Gene - Dec, 17, 2026: Read proxy trust setting before honoring forwarded IP headers
from .config import get_settings


def get_client_ip(request: Request) -> str:
    """Resolve client IP from X-Forwarded-For (behind IIS/HAProxy) or direct socket."""
    # xff = (request.headers.get("x-forwarded-for") or "").strip()
    # if xff:
    #     first_ip = xff.split(",")[0].strip()
    #     if first_ip:
    #         return first_ip
    # xri = (request.headers.get("x-real-ip") or "").strip()
    # if xri:
    #     return xri
    if get_settings().myflo_trust_proxy_headers:
        xff = (request.headers.get("x-forwarded-for") or "").strip()
        if xff:
            # first_ip = xff.split(",")[0].strip()
            # if first_ip:
            #     return first_ip
            # Gene - Dec, 25, 2026: use rightmost X-Forwarded-For IP appended by IIS ARR so clients cannot spoof rate limits
            parts = [p.strip() for p in xff.split(",") if p.strip()]
            if parts:
                return parts[-1]
        # xri = (request.headers.get("x-real-ip") or "").strip()
        # if xri:
        #     return xri
    return request.client.host if request.client and request.client.host else "unknown"


class RateLimiter:
    """Thread-safe sliding-window rate limiter keyed by client IP."""

    def __init__(self, max_requests: int, window_seconds: int, name: str = "endpoint") -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.name = name
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._checks = 0

    def check(self, request: Request) -> None:
        """Record a request hit and raise HTTP 429 if the window quota is exceeded."""
        ip = get_client_ip(request)
        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            self._checks += 1
            if self._checks % 256 == 0:
                self._prune_locked(cutoff)

            q = self._hits[ip]
            while q and q[0] <= cutoff:
                q.popleft()

            if len(q) >= self.max_requests:
                retry_after = max(1, math.ceil(q[0] + self.window_seconds - now))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please wait a moment and try again.",
                    headers={"Retry-After": str(retry_after)},
                )
            q.append(now)

    def allow(self, request: Request) -> bool:
        """Return True and record a hit if under quota, or False when over quota without raising."""
        # Gene - Dec, 25, 2026: non-raising check for throttling public search_logs writes
        ip = get_client_ip(request)
        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            self._checks += 1
            if self._checks % 256 == 0:
                self._prune_locked(cutoff)

            q = self._hits[ip]
            while q and q[0] <= cutoff:
                q.popleft()

            if len(q) >= self.max_requests:
                return False
            q.append(now)
            return True

    def _prune_locked(self, cutoff: float) -> None:
        stale = [key for key, q in self._hits.items() if not q or q[-1] <= cutoff]
        for key in stale:
            del self._hits[key]

    def reset(self) -> None:
        """Clear all recorded hits (used by automated tests)."""
        with self._lock:
            self._hits.clear()


# Gene - Dec 22, 2026: Endpoint-specific rate limiters for auth and feedback
login_limiter = RateLimiter(max_requests=15, window_seconds=300, name="login")
feedback_limiter = RateLimiter(max_requests=20, window_seconds=300, name="feedback")
# Gene - Dec, 17, 2026: Rate limit outgoing emails and password reset token checks
email_send_limiter = RateLimiter(max_requests=30, window_seconds=300, name="email_send")
password_reset_limiter = RateLimiter(max_requests=20, window_seconds=300, name="password_reset")
# Gene - Dec, 17, 2026: Strict rate limit on public forgot-password requests
forgot_password_limiter = RateLimiter(max_requests=5, window_seconds=300, name="forgot_password")
# Gene - Dec, 25, 2026: Throttle per-IP writes to search_logs under burst traffic
search_log_limiter = RateLimiter(max_requests=60, window_seconds=60, name="search_log")


def reset_all_rate_limiters() -> None:
    """Reset all rate limiter buckets (used in test fixtures)."""
    for limiter in (
        login_limiter,
        feedback_limiter,
        email_send_limiter,
        password_reset_limiter,
        forgot_password_limiter,
        search_log_limiter,
    ):
        limiter.reset()
