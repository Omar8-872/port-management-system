"""Shared UI layer: theme (light/dark), i18n (en/ar + RTL), icons and logo."""
from . import settings, theme, i18n, icons, assets, hooks  # noqa: F401


def init(root) -> None:
    """Load saved preferences, install hooks and apply the theme to ``root``."""
    settings.load()
    theme.set_mode(settings.get("theme"))
    i18n.set_lang(settings.get("lang"))
    hooks.install()
    theme.apply(root)
    assets.window_icon(root)
