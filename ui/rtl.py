"""Post-build right-to-left mirroring (grid columns, tree columns).

``pack`` sides/anchors and grid ``sticky``/``padx`` are mirrored at call time by
``ui.hooks``; grid *columns* need the final column count, so they are flipped here
once a screen is fully built.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from . import i18n

_FLAG = "_rtl_mirrored"


def _grid_cfg(widget, index):
    cfg = widget.grid_columnconfigure(index)
    return {
        "weight": cfg.get("weight", 0),
        "minsize": cfg.get("minsize", 0),
        "pad": cfg.get("pad", 0),
        "uniform": cfg.get("uniform", "") or "",
    }


def _mirror_grid(widget) -> None:
    if getattr(widget, _FLAG, False):
        return
    kids = [k for k in widget.winfo_children() if k.winfo_manager() == "grid"]
    if not kids:
        return
    infos = [(k, k.grid_info()) for k in kids]
    ncols = max(int(i["column"]) + int(i["columnspan"]) for _, i in infos)
    ncols = max(ncols, widget.grid_size()[0])
    cfgs = [_grid_cfg(widget, c) for c in range(ncols)]
    for kid, info in infos:
        kid.grid_configure(column=ncols - int(info["column"]) - int(info["columnspan"]))
    for c in range(ncols):
        widget.grid_columnconfigure(c, **cfgs[ncols - 1 - c])
    setattr(widget, _FLAG, True)


def _mirror_tree(tree: ttk.Treeview) -> None:
    if getattr(tree, _FLAG, False):
        return
    try:
        columns = list(tree["columns"])
        shown = tree["displaycolumns"]
        if columns and (not shown or shown in ("#all", ("#all",))):
            tree["displaycolumns"] = tuple(reversed(columns))
        setattr(tree, _FLAG, True)
    except tk.TclError:
        pass


def apply(widget) -> None:
    """Mirror ``widget`` and every descendant (no-op in English)."""
    if not i18n.is_rtl():
        return
    for child in list(widget.winfo_children()):
        apply(child)
    _mirror_grid(widget)
    if isinstance(widget, ttk.Treeview):
        _mirror_tree(widget)
