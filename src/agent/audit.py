"""
Structured audit logger for agent decisions.

Every tool call and LLM invocation is written to a rotating log file
so that decisions can be reviewed, reproduced, and audited.
"""

import json
import logging
import logging.handlers
import os
from datetime import datetime
from pathlib import Path

LOGS_DIR = Path("logs")
LOGS_DIR.mkdir(exist_ok=True)

_AUDIT_LOGGER_NAME = "srag.audit"


def setup_logging(level: int = logging.INFO) -> None:
    """Configure root and audit loggers."""
    fmt = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    logging.basicConfig(level=level, format=fmt)

    audit_handler = logging.handlers.TimedRotatingFileHandler(
        filename=LOGS_DIR / "agent_audit.log",
        when="midnight",
        backupCount=30,
        encoding="utf-8",
    )
    audit_handler.setFormatter(logging.Formatter(fmt))

    audit_logger = logging.getLogger(_AUDIT_LOGGER_NAME)
    audit_logger.setLevel(logging.DEBUG)
    audit_logger.addHandler(audit_handler)
    audit_logger.propagate = True


def log_event(event_type: str, payload: dict) -> None:
    """Write a structured JSON audit event."""
    audit_logger = logging.getLogger(_AUDIT_LOGGER_NAME)
    record = {
        "ts": datetime.utcnow().isoformat() + "Z",
        "event": event_type,
        **payload,
    }
    audit_logger.info(json.dumps(record, ensure_ascii=False, default=str))
