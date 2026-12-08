"""Keep what the user typed/selected across a theme or language rebuild.

Widgets are matched by creation order, which is the same each time a view is
built (RTL mirroring only moves them).
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from . import tables


def _walk(widget):
    for child in widget.winfo_children():
        if isinstance(child, tk.Toplevel):
            continue  # dialogs are not part of the page
        yield child
        yield from _walk(child)


def _kind(widget):
    if isinstance(widget, ttk.Notebook):
        return "tab"
    if isinstance(widget, ttk.Treeview):
        return "rows"
    if isinstance(widget, ttk.Combobox):  # before Entry: it is a subclass
        return "combo"
    if isinstance(widget, (ttk.Entry, tk.Entry)):
        return "entry"
    if isinstance(widget, tk.Text):
        return "text"
    return None


def _widgets(view):
    return [(_kind(w), w) for w in _walk(view) if _kind(w)]


def capture(view) -> list:
    saved = []
    for kind, w in _widgets(view):
        value = None
        if kind == "tab" and w.tabs():
            value = w.index(w.select())
        elif kind == "rows":
            value = (getattr(w, "_sort", None), [w.index(item) for item in w.selection()])
        elif kind == "combo":
            value = (w.current(), w.get())  # position survives translation
        elif kind == "entry" and str(w.cget("state")) == "normal":
            value = w.get()
        elif kind == "text" and str(w.cget("state")) == "normal":
            value = w.get("1.0", "end-1c")
        saved.append((kind, value))
    return saved


def _fill(pairs) -> None:
    for kind, w, value in pairs:
        if kind == "combo":
            index, text = value
            if 0 <= index < len(w.cget("values")):
                w.current(index)
            else:
                w.set(text)
        elif kind == "entry":
            w.delete(0, "end")
            w.insert(0, value)
        elif kind == "text":
            w.delete("1.0", "end")
            w.insert("1.0", value)


def restore(view, saved: list, refresh=None) -> None:
    current = _widgets(view)
    if [k for k, _ in current] != [k for k, _ in saved]:
        return  # layout differs: restoring could put values in the wrong field
    pairs = [(k, w, v) for (k, w), (_, v) in zip(current, saved) if v is not None]
    for kind, w, value in pairs:
        if kind == "tab":
            w.select(value)
    _fill(pairs)
    if refresh:
        refresh()  # re-apply search boxes and filters to the tables
    for kind, w, value in pairs:
        if kind == "rows":
            order, selected = value
            if order:
                tables.set_sort(w, *order)  # sort first: positions refer to it
            rows = w.get_children()
            chosen = [rows[i] for i in selected if i < len(rows)]
            if chosen:
                w.selection_set(chosen)
    view.update()  # let <<TreeviewSelect>> handlers run first ...
    _fill(pairs)  # ... then what the user typed wins
