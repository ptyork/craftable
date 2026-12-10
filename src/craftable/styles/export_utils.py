"""Helpers shared by the document styles."""

import re
from datetime import datetime
from math import isfinite
from typing import Any

# Control characters and lone surrogates that XML-based formats can't contain
_INVALID_CHARS = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff￾￿]")


def clean_text(text: str) -> str:
    """Remove characters that can't be stored in a document."""
    return _INVALID_CHARS.sub("", text)


def to_native(value: Any) -> Any:
    """Convert a NumPy scalar to the matching Python type."""
    if type(value).__module__ == "numpy" and getattr(value, "ndim", None) == 0:
        return value.item()
    return value


def is_storable(value: Any) -> bool:
    """False for numbers and dates that spreadsheets can't store as such.

    That is NaN, infinity, NaT and datetimes with a time zone.
    """
    if isinstance(value, datetime):
        # pandas' NaT is a datetime that isn't equal to itself
        return value == value and value.tzinfo is None  # noqa: PLR0124
    try:
        return isfinite(value)
    except (TypeError, ValueError, OverflowError):
        return True
