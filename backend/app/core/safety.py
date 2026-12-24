"""Reject likely credentials before ingestion; redact known credentials on provider output."""
import re

PATTERNS = [r"AIza[0-9A-Za-z_-]{20,}", r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
            r"(?i)(?:api[_ -]?key|password|secret|token)\s*[:=]\s*\S+",
            r"(?i)bearer\s+[a-z0-9._-]{12,}", r"sk-[A-Za-z0-9_-]{16,}"]


def contains_secret(text: str) -> bool:
    return any(re.search(pattern, text) for pattern in PATTERNS)


def redact(text: str, known_secret: str = "") -> str:
    if known_secret:
        text = text.replace(known_secret, "[REDACTED]")
    for pattern in PATTERNS:
        text = re.sub(pattern, "[REDACTED]", text)
    return text
