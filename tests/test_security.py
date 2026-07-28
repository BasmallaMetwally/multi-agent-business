import hashlib

from security import RateLimiter, load_users, verify_password


def test_verify_password_accepts_a_valid_pbkdf2_hash():
    salt = "test-salt"
    digest = hashlib.pbkdf2_hmac("sha256", b"correct", salt.encode(), 1000).hex()
    encoded = f"1000${salt}${digest}"
    assert verify_password("correct", encoded)
    assert not verify_password("incorrect", encoded)


def test_load_users_and_rate_limit():
    users = load_users('{"analyst":{"password_hash":"x","role":"analyst"}}')
    assert users["analyst"]["role"] == "analyst"
    limiter = RateLimiter(max_requests=2, window_seconds=60)
    assert limiter.allow("analyst")
    assert limiter.allow("analyst")
    assert not limiter.allow("analyst")
