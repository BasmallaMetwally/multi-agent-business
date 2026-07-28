"""Small security helpers for the Streamlit deployment."""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from collections import defaultdict, deque


def verify_password(password: str, encoded_hash: str) -> bool:
    """Verify a PBKDF2-SHA256 value formatted as iterations$salt$digest."""
    try:
        iterations, salt, expected = encoded_hash.split("$", 2)
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), salt.encode(), int(iterations)
        ).hex()
        return hmac.compare_digest(actual, expected)
    except (TypeError, ValueError):
        return False


def load_users(raw: str) -> dict[str, dict[str, str]]:
    """Load ``{username: {password_hash, role}}`` from an environment value."""
    if not raw:
        return {}
    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise ValueError("APP_USERS_JSON must be a JSON object")
    return parsed


class RateLimiter:
    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._requests: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, identity: str) -> bool:
        now = time.monotonic()
        history = self._requests[identity]
        while history and history[0] <= now - self.window_seconds:
            history.popleft()
        if len(history) >= self.max_requests:
            return False
        history.append(now)
        return True


class RedisRateLimiter:
    """Atomic distributed sliding-window limiter for multi-instance deployments."""

    def __init__(self, redis_url: str, max_requests: int, window_seconds: int):
        try:
            import redis
        except ImportError as exc:  # pragma: no cover - dependency is production-only
            raise RuntimeError("Install the Redis dependency to use REDIS_URL") from exc
        self._client = redis.Redis.from_url(redis_url, decode_responses=True)
        self.max_requests = max_requests
        self.window_seconds = window_seconds

    def allow(self, identity: str) -> bool:
        now = time.time()
        key = f"consultant:rate:{identity}"
        script = """
        redis.call('ZREMRANGEBYSCORE', KEYS[1], 0, ARGV[1] - ARGV[2])
        if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[3]) then return 0 end
        redis.call('ZADD', KEYS[1], ARGV[1], ARGV[4])
        redis.call('EXPIRE', KEYS[1], ARGV[2])
        return 1
        """
        return bool(self._client.eval(
            script, 1, key, now, self.window_seconds, self.max_requests, f"{now}:{secrets.token_hex(8)}"
        ))
