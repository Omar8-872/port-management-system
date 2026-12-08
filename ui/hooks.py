"""Global Tk hooks: theme-recolouring, translation and RTL mirroring.

Installing the hooks once lets the existing views (which hard-code English text,
hex colours and left-to-right layout) follow the active theme/language without
rewriting every widget call.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from . import i18n, icons, theme

_installed = False

_TEXT_WIDGETS = {
    "Label", "Button", "Checkbutton", "Radiobutton", "Labelframe", "LabelFrame",
    "Menubutton", "TLabel", "TButton", "TCheckbutton", "TRadiobutton",
    "TLabelframe", "TMenubutton",
}
_SWAP_ANCHOR = {
    "w": "e", "e": "w", "nw": "ne", "ne": "nw", "sw": "se", "se": "sw",
}
_SWAP_SIDE = {"left": "right", "right": "left"}

# English button label -> icon name (looked up before translation).
BUTTON_ICONS = {
    "Add ship": "plus", "Add container": "plus", "Add location": "plus",
    "Create note": "plus", "Edit": "edit", "Change status": "edit",
    "Delete": "trash", "Refresh": "refresh", "Clear": "close", "Cancel": "close",
    "Apply": "check", "Complete delivery": "check", "Save": "save",
    "Issue invoice": "save", "Decommission": "alert", "Reset demo data": "database",
    "Assign": "link", "Unassign selected": "close", "Transfer selected": "ship",
    "Export summary CSV": "download", "Inspect selected": "search",
    "Allocate container": "package", "Move": "chevron_right",
    "Release from storage": "logout", "Confirm inspection": "check",
    "Create location": "plus",
}
_BUTTON_COLORS = {"Accent.TButton": "on_accent", "Danger.TButton": "danger",
                  "Ghost.TButton": "muted"}


def _add_button_icon(opts: dict) -> None:
    name = BUTTON_ICONS.get(str(opts.get("text", "")))
    if not name or "image" in opts:
        return
    color = theme.c(_BUTTON_COLORS.get(str(opts.get("style", "")), "text"))
    rtl = i18n.is_rtl()
    normal = icons.get(name, color, 14, gap=6, gap_left=rtl)
    if normal is None:  # Pillow not installed
        return
    disabled = icons.get(name, theme.c("faint"), 14, gap=6, gap_left=rtl)
    opts["image"] = (str(normal), "disabled", str(disabled))
    opts["compound"] = "right" if rtl else "left"


def swap_sticky(value: str) -> str:
    return "".join({"w": "e", "e": "w"}.get(ch, ch) for ch in value)


def _swap_pad(value):
    if isinstance(value, (tuple, list)) and len(value) == 2:
        return (value[1], value[0])
    if isinstance(value, str) and " " in value:
        parts = value.split()
        if len(parts) == 2:
            return f"{parts[1]} {parts[0]}"
    return value


def _widget_class(widget) -> str:
    try:
        return widget.winfo_class()
    except Exception:  # pragma: no cover - widget not created yet
        return type(widget).__name__


def _prepare_options(widget_class: str, opts: dict, creating: bool) -> None:
    theme.recolor_kwargs(opts)
    if "text" in opts and widget_class in _TEXT_WIDGETS:
        opts["text"] = i18n.t(opts["text"])
    if i18n.is_rtl():
        if "anchor" in opts and widget_class in _TEXT_WIDGETS:
            opts["anchor"] = _SWAP_ANCHOR.get(opts["anchor"], opts["anchor"])
        if "justify" in opts:
            opts["justify"] = {"left": "right", "right": "left"}.get(
                opts["justify"], opts["justify"]
            )
        if creating:
            if widget_class == "TLabel" and "anchor" not in opts:
                opts["anchor"] = "e"
            if widget_class in ("TEntry", "TCombobox", "Entry") and "justify" not in opts:
                opts["justify"] = "right"
            if widget_class in ("TLabel", "Label") and "justify" not in opts and opts.get("wraplength"):
                opts["justify"] = "right"


def install() -> None:
    global _installed
    if _installed:
        return
    _installed = True

    # ---- widget creation -------------------------------------------------
    orig_widget_init = tk.Widget.__init__

    def widget_init(self, master, widgetName, cnf={}, kw={}, extra=()):
        cnf = dict(cnf) if cnf else {}
        kw = dict(kw) if kw else {}
        if widgetName.startswith("ttk::"):
            cls = {
                "label": "TLabel", "button": "TButton", "entry": "TEntry",
                "combobox": "TCombobox", "checkbutton": "TCheckbutton",
                "radiobutton": "TRadiobutton", "labelframe": "TLabelframe",
                "frame": "TFrame", "notebook": "TNotebook",
            }.get(widgetName[5:], "T" + widgetName[5:])
        else:
            cls = widgetName.capitalize()
        if widgetName == "ttk::button":
            _add_button_icon(kw)
        _prepare_options(cls, cnf, True)
        _prepare_options(cls, kw, True)
        orig_widget_init(self, master, widgetName, cnf, kw, extra)

    tk.Widget.__init__ = widget_init

    # ---- configure -------------------------------------------------------
    orig_configure = tk.Misc._configure

    def configure(self, cmd, cnf, kw):
        if cmd == "configure":
            cls = _widget_class(self)
            if isinstance(cnf, dict):
                cnf = dict(cnf)
                _prepare_options(cls, cnf, False)
            if kw:
                kw = dict(kw)
                _prepare_options(cls, kw, False)
        return orig_configure(self, cmd, cnf, kw)

    tk.Misc._configure = configure

    # ---- window titles / dialogs -----------------------------------------
    orig_title = tk.Wm.wm_title

    def wm_title(self, string=None):
        if string is not None:
            string = i18n.t(string)
        return orig_title(self, string)

    tk.Wm.wm_title = wm_title
    tk.Wm.title = wm_title

    for name in ("showinfo", "showwarning", "showerror", "askyesno",
                 "askokcancel", "askretrycancel", "askyesnocancel", "askquestion"):
        original = getattr(messagebox, name)

        def make(orig):
            def wrapper(title=None, message=None, **options):
                return orig(i18n.t(title), i18n.t(message), **options)
            wrapper.__wrapped__ = orig
            return wrapper

        setattr(messagebox, name, make(original))

    # ---- notebook & tree ---------------------------------------------------
    orig_nb_add = ttk.Notebook.add

    def nb_add(self, child, **kw):
        if "text" in kw:
            kw["text"] = i18n.t(kw["text"])
        return orig_nb_add(self, child, **kw)

    ttk.Notebook.add = nb_add

    orig_heading = ttk.Treeview.heading

    def heading(self, column, option=None, **kw):
        if "text" in kw:
            kw["text"] = i18n.t(kw["text"])
        if i18n.is_rtl() and "anchor" in kw:
            kw["anchor"] = _SWAP_ANCHOR.get(kw["anchor"], kw["anchor"])
        return orig_heading(self, column, option, **kw)

    ttk.Treeview.heading = heading

    orig_column = ttk.Treeview.column

    def column(self, column, option=None, **kw):
        if i18n.is_rtl() and "anchor" in kw:
            kw["anchor"] = _SWAP_ANCHOR.get(kw["anchor"], kw["anchor"])
        return orig_column(self, column, option, **kw)

    ttk.Treeview.column = column

    def tr_values(values):
        out = []
        for v in values:
            out.append(i18n.t_data(v) if isinstance(v, str) else v)
        return tuple(out)

    orig_insert = ttk.Treeview.insert

    def insert(self, parent, index, iid=None, **kw):
        if "values" in kw and isinstance(kw["values"], (tuple, list)):
            kw["values"] = tr_values(kw["values"])
        if "text" in kw and isinstance(kw["text"], str):
            kw["text"] = i18n.t_data(kw["text"])
        return orig_insert(self, parent, index, iid, **kw)

    ttk.Treeview.insert = insert

    orig_tag_configure = ttk.Treeview.tag_configure

    def tag_configure(self, tagname, option=None, **kw):
        theme.recolor_kwargs(kw)
        return orig_tag_configure(self, tagname, option, **kw)

    ttk.Treeview.tag_configure = tag_configure

    # ---- geometry mirroring (call-time; grid columns are flipped post-hoc) --
    orig_pack = tk.Pack.pack_configure

    def pack_configure(self, cnf={}, **kw):
        if i18n.is_rtl():
            cnf = dict(cnf) if cnf else {}
            for opts in (cnf, kw):
                if "side" in opts:
                    opts["side"] = _SWAP_SIDE.get(opts["side"], opts["side"])
                if "anchor" in opts:
                    opts["anchor"] = _SWAP_ANCHOR.get(opts["anchor"], opts["anchor"])
                if "padx" in opts:
                    opts["padx"] = _swap_pad(opts["padx"])
        return orig_pack(self, cnf, **kw)

    tk.Pack.pack_configure = pack_configure
    tk.Pack.pack = pack_configure

    orig_grid = tk.Grid.grid_configure

    def grid_configure(self, cnf={}, **kw):
        if i18n.is_rtl():
            cnf = dict(cnf) if cnf else {}
            for opts in (cnf, kw):
                if "sticky" in opts:
                    opts["sticky"] = swap_sticky(opts["sticky"])
                if "padx" in opts:
                    opts["padx"] = _swap_pad(opts["padx"])
        return orig_grid(self, cnf, **kw)

    tk.Grid.grid_configure = grid_configure
    tk.Grid.grid = grid_configure
