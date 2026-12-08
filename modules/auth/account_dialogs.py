"""Shared helpers for the Admin panel (small modal form, role mapping)."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from modules.customs.service import User as CustomsUser
from ui import i18n, rtl


def customs_user(session_user) -> CustomsUser:
    """Map the project role (admin/user) to the customs role (manager/officer)."""
    return CustomsUser(session_user.username, "manager" if session_user.role == "admin" else "officer")


def _form(parent, title, fields):
    """Modal form with masked/unmasked fields; returns a dict or None if cancelled."""
    win = tk.Toplevel(parent)
    win.title(i18n.t(title))
    win.transient(parent)
    win.resizable(False, False)
    body = ttk.Frame(win, padding=16)
    body.pack(fill="both", expand=True)
    entries, result = {}, {}
    for row, (key, label, secret) in enumerate(fields):
        ttk.Label(body, text=label).grid(row=row, column=0, sticky="w", pady=4, padx=(0, 10))
        entry = ttk.Entry(body, show="*" if secret else "", width=26)
        entry.grid(row=row, column=1, pady=4)
        entries[key] = entry
    buttons = ttk.Frame(body)
    buttons.grid(row=len(fields), column=0, columnspan=2, pady=(12, 0))

    def ok(_e=None):
        result.update({k: e.get() for k, e in entries.items()})
        win.destroy()

    ttk.Button(buttons, text="Save", style="Accent.TButton", command=ok).pack(side="left", padx=4)
    ttk.Button(buttons, text="Cancel", command=win.destroy).pack(side="left", padx=4)
    win.bind("<Return>", ok)
    win.bind("<Escape>", lambda _e: win.destroy())
    first = next(iter(entries.values()))
    first.focus_set()
    rtl.apply(win)
    win.grab_set()
    parent.wait_window(win)
    return result or None
