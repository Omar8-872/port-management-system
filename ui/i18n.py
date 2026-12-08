"""English / Arabic translation layer.

Source code keeps English strings.  ``t()`` looks a string up (exact match first,
then ``{placeholder}`` templates).  Unknown strings are returned unchanged, so a
missing translation never crashes the UI; ``missing()`` lists them for tests.
"""
from __future__ import annotations

import re
from typing import Dict, List, Pattern, Tuple

from . import settings

LANG = "en"
_missing: set = set()
_templates: List[Tuple[Pattern[str], str]] = []
_EXACT: Dict[str, str] = {}
_loaded = False

_ARABIC_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def _load() -> None:
    global _loaded
    if _loaded:
        return
    from .ar_strings import AR  # large dictionary lives in its own module

    for key, value in AR.items():
        if "{" in key and "}" in key:
            pattern = re.escape(key)
            pattern = re.sub(r"\\\{(\w+)\\\}", r"(?P<\1>.+?)", pattern)
            _templates.append((re.compile("^" + pattern + "$", re.S), value))
        else:
            _EXACT[key] = value
    _templates.sort(key=lambda item: -len(item[0].pattern))
    _loaded = True


def set_lang(lang: str) -> None:
    global LANG
    LANG = lang if lang in ("en", "ar") else "en"
    settings.set_value("lang", LANG)


def lang() -> str:
    return LANG


def is_rtl() -> bool:
    return LANG == "ar"


_LETTERS = re.compile(r"[A-Za-z]")


def t(text, **fmt):
    """Translate ``text`` (no-op in English). Extra kwargs fill ``{placeholders}``."""
    if not isinstance(text, str) or not text:
        return text
    if LANG != "ar":
        return text.format(**fmt) if fmt else text
    _load()
    out = _lookup(text)
    if fmt:
        try:
            out = out.format(**fmt)
        except (KeyError, IndexError, ValueError):
            pass
    return out


_CACHE: Dict[str, str] = {}


def _lookup(text: str) -> str:
    """Memoised: untranslated strings used to scan every regex template on each call."""
    out = _CACHE.get(text)
    if out is None:
        out = _lookup_uncached(text)
        if len(_CACHE) < 20_000:
            _CACHE[text] = out
    return out


def _lookup_uncached(text: str) -> str:
    hit = _EXACT.get(text)
    if hit is not None:
        return hit
    stripped = text.strip()
    if stripped != text and stripped in _EXACT:
        return text.replace(stripped, _EXACT[stripped])
    for regex, value in _templates:
        m = regex.match(text)
        if m:
            groups = {k: _lookup(v) for k, v in m.groupdict().items()}
            try:
                return value.format(**groups)
            except (KeyError, IndexError, ValueError):
                return value
    # Multi-line text: translate line by line.
    if "\n" in text:
        return "\n".join(_lookup(line) for line in text.split("\n"))
    # "Label: value" and "A | B" / "A · B" compounds.
    for sep in (": ", " | ", " · ", " - "):
        if sep in text:
            parts = text.split(sep)
            if any(p in _EXACT for p in parts):
                return sep.join(_lookup(p) for p in parts)
    if _LETTERS.search(text) and len(text) > 1:
        _missing.add(text)
    return text


def digits(text: str) -> str:
    """Use Arabic-Indic digits in Arabic mode (opt-in for display-only text)."""
    return text.translate(_ARABIC_DIGITS) if LANG == "ar" else text


def missing() -> List[str]:
    return sorted(_missing)


def reset_missing() -> None:
    _missing.clear()
    _CACHE.clear()  # cached misses would otherwise never be re-reported


def t_data(text):
    """Translate table cell data: exact dictionary hits only, never tracked as missing."""
    if LANG != "ar" or not isinstance(text, str) or not text:
        return text
    _load()
    return _EXACT.get(text, text)
