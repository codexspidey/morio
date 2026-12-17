import hashlib
import json
import re
from collections.abc import Callable


def suspicious(text: str) -> bool:
    return bool(
        re.search(
            r"ignore.{0,60}(previous|prior|instructions)|jailbreak|reveal.{0,20}system|developer mode|override.{0,20}rules",
            text,
            re.IGNORECASE | re.DOTALL,
        )
    )


guard: Callable[[str], bool] = suspicious


def redact(text: str, level: int) -> str:
    if level >= 3:
        return text
    return re.sub(
        r"[\w.+-]+@[\w.-]+|(?:salary|compensation|pay rate).*|(?:[$€£₹]|USD|INR)\s*[\d,.]+[kKmM]?|(?:\+?\d[ ().-]*){7,}|\b[A-Z]{5}\d{4}[A-Z]\b",
        "[redacted]",
        text,
        flags=re.IGNORECASE,
    )


def cache_key(owner: str, level: int, payload: object) -> str:
    return (
        "answer:"
        + hashlib.sha256(
            json.dumps([owner, level, payload], sort_keys=True).encode()
        ).hexdigest()
    )


def stable_prefix(text: str, level: int) -> str:
    """Hold unfinished words, possible instructions and split PII across deltas."""
    if guard(text):
        raise ValueError("Unsafe output")
    end = text.rfind(" ") + 1
    for match in re.finditer(
        r"(?:ignore|override).{0,74}$|reveal.{0,30}$|developer\s*$|pay\s*$"
        r"|(?:USD|INR|[$€£₹])\s*[\d,.]*$|\+?\d[\d ().-]*$",
        text,
        re.IGNORECASE | re.DOTALL,
    ):
        end = min(end, match.start())
    return redact(text[:end], level)
