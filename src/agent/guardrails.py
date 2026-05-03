"""
Guardrails for the SRAG report agent.

Implements:
  - Input sanitisation (block prompt injection attempts)
  - Output validation (ensure report contains required sections)
  - PII detection and redaction (prevent patient-level data leakage)
  - Rate limiting (prevent runaway tool calls)
"""

import logging
import re
import time

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Prompt injection / jailbreak patterns
# ---------------------------------------------------------------------------
_INJECTION_PATTERNS = [
    r"ignore (previous|above|prior) instructions",
    r"disregard (your|the) (system|previous) (prompt|instructions)",
    r"you are now",
    r"act as (a|an)(?! AI|n AI)",
    r"DAN mode",
    r"jailbreak",
    r"<\|im_start\|>",
    r"<\|endoftext\|>",
]
_INJECTION_RE = re.compile("|".join(_INJECTION_PATTERNS), re.IGNORECASE)

# Patterns that suggest PII in tool output
_PII_PATTERNS = [
    r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b",  # CPF
    r"\bRG\s*:?\s*\d{5,9}\b",           # RG
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",  # e-mail
]
_PII_RE = re.compile("|".join(_PII_PATTERNS))

# Required sections a valid report must have
_REQUIRED_SECTIONS = [
    "taxa de aumento",
    "mortalidade",
    "ocupação de uti",
    "vacinação",
]

# ---------------------------------------------------------------------------
# Rate limiter (per-tool call budget)
# ---------------------------------------------------------------------------
class _RateLimiter:
    def __init__(self, max_calls: int = 20, window_seconds: int = 300):
        self._max = max_calls
        self._window = window_seconds
        self._calls: list[float] = []

    def check(self) -> None:
        now = time.monotonic()
        self._calls = [t for t in self._calls if now - t < self._window]
        if len(self._calls) >= self._max:
            raise RuntimeError(
                f"Rate limit exceeded: {self._max} tool calls per {self._window}s."
            )
        self._calls.append(now)


_rate_limiter = _RateLimiter(max_calls=30, window_seconds=600)

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def validate_input(user_input: str) -> str:
    """
    Sanitise agent input.

    Raises ValueError if the input contains prompt injection patterns.
    Returns the cleaned input string.
    """
    if _INJECTION_RE.search(user_input):
        logger.warning("Prompt injection attempt detected in input.")
        raise ValueError(
            "A entrada contém padrões não permitidos. "
            "Por favor, reformule sua solicitação."
        )
    # Truncate excessively long inputs to prevent token flooding
    if len(user_input) > 2000:
        logger.warning("Input truncated from %d to 2000 chars.", len(user_input))
        user_input = user_input[:2000]
    return user_input


def check_rate_limit() -> None:
    """Raise RuntimeError if the tool call rate limit is exceeded."""
    _rate_limiter.check()


def redact_pii(text: str) -> str:
    """Replace PII patterns with [REDACTED] placeholders."""
    redacted = _PII_RE.sub("[REDACTED]", text)
    if redacted != text:
        logger.info("PII redacted from tool output.")
    return redacted


def validate_report(report_text: str) -> tuple[bool, list[str]]:
    """
    Check that the generated report contains all required metric sections.

    Returns (is_valid, list_of_missing_sections).
    """
    lower = report_text.lower()
    missing = [sec for sec in _REQUIRED_SECTIONS if sec not in lower]
    return (len(missing) == 0, missing)
