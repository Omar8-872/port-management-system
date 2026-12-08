"""Pure helpers for table sorting and CSV export."""
from __future__ import annotations

import csv
import re

# "12", "1,200 kg", "3/50": the leading number decides. Dates and IDs do not match.
_NUMBER = re.compile(r"^(-?\d+(?:\.\d+)?)(?:$|\s|/)")
_EMPTY = {"", "—"}


def sort_key(value: str):
    text = str(value).strip()
    match = _NUMBER.match(text.replace(",", ""))
    if match:
        return (0, float(match.group(1)), "")
    return (1, 0.0, text.casefold())


def sort_rows(rows: list, reverse: bool = False) -> list:
    """Sort ``(value, item)`` pairs; empty values stay last in both directions."""
    filled = [r for r in rows if str(r[0]).strip() not in _EMPTY]
    empty = [r for r in rows if str(r[0]).strip() in _EMPTY]
    return sorted(filled, key=lambda r: sort_key(r[0]), reverse=reverse) + empty


def _safe(value) -> str:
    """Stop spreadsheet programs from running a cell as a formula."""
    text = str(value)
    if text[:1] in ("=", "+", "-", "@") and not _NUMBER.match(text):
        return "'" + text
    return text


def write_csv(path: str, headings: list, rows: list) -> int:
    # utf-8-sig so Excel shows Arabic correctly
    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow([_safe(h) for h in headings])
        writer.writerows([_safe(v) for v in row] for row in rows)
    return len(rows)
