from __future__ import annotations

from typing import Optional

from .models import Session, User


def login(username: str, password: str) -> Optional[User]:
    """Attempt to log in; returns User on success, None on failure."""
    session = Session.get()
    if session.login(username, password):
        return session.user
    return None