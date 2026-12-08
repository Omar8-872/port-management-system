"""Click-to-sort headings and CSV export for every table."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from core.tables import sort_rows, write_csv

ARROWS = {False: " ▲", True: " ▼"}


def trees(widget):
    for child in widget.winfo_children():
        if isinstance(child, tk.Toplevel):
            continue
        if isinstance(child, ttk.Treeview):
            yield child
        else:
            yield from trees(child)


def apply_sort(tree: ttk.Treeview) -> None:
    tree._sort_pending = False
    state = getattr(tree, "_sort", None)
    if state is None:
        return
    column, reverse = state
    rows = [(tree.set(item, column), item) for item in tree.get_children()]
    striped = any("odd" in tree.item(item, "tags") for _, item in rows)
    for position, (_, item) in enumerate(sort_rows(rows, reverse)):
        tree.move(item, "", position)
        if striped:
            tree.item(item, tags=("odd",) if position % 2 else ())


def set_sort(tree: ttk.Treeview, column: str, reverse: bool) -> None:
    tree._sort = (column, reverse)
    for name, title in tree._titles.items():
        tree.heading(name, text=title + (ARROWS[reverse] if name == column else ""))
    apply_sort(tree)


def _clicked(tree: ttk.Treeview, column: str) -> None:
    previous = getattr(tree, "_sort", None)
    set_sort(tree, column, previous == (column, False))


def make_sortable(tree: ttk.Treeview) -> None:
    columns = [str(c) for c in tree["columns"]]
    tree._titles = {c: str(tree.heading(c, "text")) for c in columns}
    for column in columns:
        tree.heading(column, command=lambda c=column: _clicked(tree, c))

    original_insert = tree.insert

    def insert(*args, **kw):
        item = original_insert(*args, **kw)
        # a refresh refills the table: sort again once, after the last row
        if getattr(tree, "_sort", None) and not getattr(tree, "_sort_pending", False):
            tree._sort_pending = True
            tree.after_idle(lambda: tree.winfo_exists() and apply_sort(tree))
        return item

    tree.insert = insert


def enhance(view) -> None:
    for tree in trees(view):
        make_sortable(tree)


def visible_tree(view):
    """The table the user is looking at (the focused one wins)."""
    shown = [t for t in trees(view) if t.winfo_viewable()]
    focus = view.focus_get()
    return focus if focus in shown else (shown[0] if shown else None)


def export(tree: ttk.Treeview, path: str) -> int:
    columns = [str(c) for c in tree["columns"]]
    titles = getattr(tree, "_titles", None)
    headings = [titles[c] if titles else str(tree.heading(c, "text")) for c in columns]
    rows = []
    for item in tree.get_children():
        # raw Tcl strings: keeps leading zeros that Python conversion would drop
        values = tree.tk.splitlist(tree.tk.call(tree._w, "item", item, "-values"))
        rows.append([str(v) for v in values])
    return write_csv(path, headings, rows)
