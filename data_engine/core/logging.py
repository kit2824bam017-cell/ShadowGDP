from __future__ import annotations

import logging
import sys
from typing import Any

_SENSITIVE_KEYS = {"password", "token", "secret", "key", "credential", "auth"}


def _sanitize_context(context: dict[str, Any]) -> str:
    parts: list[str] = []
    for k, v in context.items():
        if any(s in k.lower() for s in _SENSITIVE_KEYS):
            parts.append(f"{k}=***REDACTED***")
        else:
            parts.append(f"{k}={v}")
    return " ".join(parts)


def get_ingestion_logger(name: str) -> logging.Logger:
    """Return a configured logger for data_engine components."""
    logger = logging.getLogger(name)
    if not logging.getLogger().handlers:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S%z",
            stream=sys.stdout,
        )
    return logger


def log_stage(
    logger: logging.Logger,
    level: int,
    message: str,
    **context: Any,
) -> None:
    """Emit a structured log line with sanitized provenance context."""
    suffix = f" | {_sanitize_context(context)}" if context else ""
    logger.log(level, "%s%s", message, suffix)
