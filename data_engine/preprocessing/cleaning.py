from __future__ import annotations

import math
import re
from typing import Any


def parse_numeric(value: Any) -> float | None:
    """Safely parse numbers from spreadsheets, PDFs, and APIs.

    Returns None for blanks, placeholders (`NA`, `-`, `--`, `Nil`), or NaN/Inf.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        num = float(value)
        return num if math.isfinite(num) else None

    text = str(value).strip()
    if not text or text.lower() in {"na", "n/a", "nil", "null", "-", "--", "...", "*"}:
        return None

    # Strip common formatting commas, footnote markers, and whitespace
    cleaned = re.sub(r"[,\s]", "", text)
    cleaned = cleaned.rstrip("*#")
    try:
        num = float(cleaned)
    except ValueError:
        return None
    return num if math.isfinite(num) else None


def clean_label(value: Any) -> str:
    """Collapse internal newlines and repeated whitespace from table headers/cells."""
    if value is None:
        return ""
    return " ".join(str(value).replace("\xa0", " ").split())
