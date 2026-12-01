from __future__ import annotations

import calendar
import re
from datetime import date, datetime


_MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}


def month_bounds(year: int, month: int) -> tuple[date, date]:
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last_day)


def parse_indian_financial_year(fy_text: str) -> tuple[date, date]:
    """Parse Indian FY strings like '2024-25' or '2024-2025' -> (2024-04-01, 2025-03-31)."""
    match = re.search(r"(\d{4})\s*[-/]\s*(\d{2,4})", fy_text.strip())
    if not match:
        raise ValueError(f"Invalid Indian financial year string: {fy_text!r}")
    start_year = int(match.group(1))
    end_raw = match.group(2)
    end_year = int(end_raw) if len(end_raw) == 4 else (start_year // 100) * 100 + int(end_raw)
    if end_year < start_year:
        end_year += 100
    return date(start_year, 4, 1), date(end_year, 3, 31)


def indian_fy_quarter_bounds(fy_text: str, quarter: str) -> tuple[date, date]:
    """Convert Indian FY + Q1..Q4 into calendar period_start and period_end.

    Indian FY quarters:
    Q1 = Apr–Jun (start_year)
    Q2 = Jul–Sep (start_year)
    Q3 = Oct–Dec (start_year)
    Q4 = Jan–Mar (start_year + 1)
    """
    fy_start, _ = parse_indian_financial_year(fy_text)
    y = fy_start.year
    q = quarter.strip().upper()
    if q == "Q1":
        return date(y, 4, 1), date(y, 6, 30)
    if q == "Q2":
        return date(y, 7, 1), date(y, 9, 30)
    if q == "Q3":
        return date(y, 10, 1), date(y, 12, 31)
    if q == "Q4":
        return date(y + 1, 1, 1), date(y + 1, 3, calendar.monthrange(y + 1, 3)[1])
    raise ValueError(f"Unsupported quarter label: {quarter!r}")


def parse_month_year_text(text: str) -> tuple[date, date] | None:
    """Parse strings like 'October, 2026', 'Oct-2026', 'Sep 2026'."""
    match = re.search(r"([A-Za-z]+)[,\s\-_/]+(\d{4})", text.strip())
    if not match:
        return None
    month_num = _MONTH_MAP.get(match.group(1).lower())
    if month_num is None:
        return None
    year = int(match.group(2))
    return month_bounds(year, month_num)


def parse_flexible_date(text: str) -> date | None:
    """Parse common Indian official report date formats into `datetime.date`."""
    cleaned = text.strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d-%b-%Y", "%d %B %Y"):
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None
