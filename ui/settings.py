"""Persist the user's UI preferences (theme + language) in a small JSON file."""
from __future__ import annotations

import json
import os
from pathlib import Path

_DEFAULTS = {"theme": "light", "lang": "en"}
_state = dict(_DEFAULTS)


def _path() -> Path:
    override = os.environ.get("PORT_SETTINGS_FILE")
    if override:
        return Path(override)
    return Path.home() / ".port_management_settings.json"


def load() -> dict:
    _state.update(_DEFAULTS)
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
        if data.get("theme") in ("light", "dark"):
            _state["theme"] = data["theme"]
        if data.get("lang") in ("en", "ar"):
            _state["lang"] = data["lang"]
    except (OSError, ValueError):
        pass
    return dict(_state)


def save() -> None:
    try:
        _path().write_text(json.dumps(_state), encoding="utf-8")
    except OSError:
        pass


def get(key: str) -> str:
    return _state[key]


def set_value(key: str, value: str) -> None:
    if key in _state:
        _state[key] = value
        save()
