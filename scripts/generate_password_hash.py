"""Generate an APP_USERS_JSON-compatible PBKDF2 password hash."""
from __future__ import annotations

import getpass
import hashlib
import secrets


password = getpass.getpass("Password: ")
salt = secrets.token_hex(16)
iterations = 600_000
digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), iterations).hex()
print(f"{iterations}${salt}${digest}")
