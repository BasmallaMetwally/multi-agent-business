"""
Central configuration for the Multi-Agent Business Consultant.

Every tunable lives here so agents/graph code never reads os.environ
directly.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    # --- Anthropic / Claude ---
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    model: str = os.getenv("CLAUDE_MODEL", "claude-sonnet-5")
    max_tokens: int = int(os.getenv("CLAUDE_MAX_TOKENS", "1500"))
    api_timeout_seconds: float = float(os.getenv("CLAUDE_API_TIMEOUT_SECONDS", "60"))
    api_max_retries: int = int(os.getenv("CLAUDE_API_MAX_RETRIES", "2"))

    # --- Agentic loop ---
    max_tool_iterations: int = int(os.getenv("MAX_TOOL_ITERATIONS", "3"))
    max_discussion_rounds: int = int(os.getenv("MAX_DISCUSSION_ROUNDS", "1"))
    max_sql_query_chars: int = int(os.getenv("MAX_SQL_QUERY_CHARS", "10000"))
    sql_timeout_seconds: float = float(os.getenv("SQL_TIMEOUT_SECONDS", "5"))

    # --- RAG ---
    rag_chunk_size: int = int(os.getenv("RAG_CHUNK_SIZE", "800"))
    rag_chunk_overlap: int = int(os.getenv("RAG_CHUNK_OVERLAP", "120"))
    rag_top_k: int = int(os.getenv("RAG_TOP_K", "4"))

    # --- Paths ---
    output_dir: str = os.getenv("OUTPUT_DIR", "outputs")
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "25"))
    upload_dir: str = os.getenv("UPLOAD_DIR", "/tmp/multi-agent-consultant")
    auth_required: bool = os.getenv("APP_AUTH_REQUIRED", "false").lower() == "true"
    app_users_json: str = os.getenv("APP_USERS_JSON", "")
    rate_limit_requests: int = int(os.getenv("RATE_LIMIT_REQUESTS", "10"))
    rate_limit_window_seconds: int = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "3600"))
    redis_url: str = os.getenv("REDIS_URL", "")
    sentry_dsn: str = os.getenv("SENTRY_DSN", "")
    sso_user_header: str = os.getenv("SSO_USER_HEADER", "")
    sso_role_header: str = os.getenv("SSO_ROLE_HEADER", "X-Forwarded-Groups")


settings = Settings()

# $ per million tokens (input, output). Source: https://platform.claude.com/docs/en/about-claude/pricing
# (checked live -- Sonnet 5 is on introductory pricing through Aug 31, 2026,
# then reverts to the $3/$15 row). Update this table if pricing changes.
MODEL_PRICING_USD_PER_MTOK: dict[str, tuple[float, float]] = {
    "claude-sonnet-5": (2.0, 10.0),  # introductory, through 2026-08-31
    "claude-opus-4-8": (5.0, 25.0),
    "claude-haiku-4-5-20251001": (1.0, 5.0),
}
DEFAULT_PRICING = (3.0, 15.0)  # fallback for unrecognized/future model strings
