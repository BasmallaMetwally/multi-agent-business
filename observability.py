"""Structured application logs."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone


def log_event(event: str, **fields: object) -> None:
    payload = {"timestamp": datetime.now(timezone.utc).isoformat(), "event": event, **fields}
    logging.getLogger("consultant").info(json.dumps(payload, default=str))


def configure_observability(sentry_dsn: str = "") -> None:
    logger = logging.getLogger("consultant")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        logger.addHandler(logging.StreamHandler())
    if sentry_dsn:
        import sentry_sdk

        sentry_sdk.init(dsn=sentry_dsn, traces_sample_rate=0.1)
