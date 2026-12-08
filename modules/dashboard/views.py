from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ui import i18n, theme

from .stats import collect

CARDS = (
    ("ships", "Ships"), ("containers", "Containers"), ("stored", "Containers in storage"),
    ("free", "Available slots"), ("revenue", "Invoiced (EGP)"), ("overdue", "Overdue"),
)
ROW = 30
LABEL_W = 130
VALUE_W = 60


class DashboardView(ttk.Frame):
    """Landing page: figures, two bar charts and the things needing attention."""

    def __init__(self, master: tk.Misc, overview_service, storage_service, customs_service) -> None:
        super().__init__(master, padding=0)
        self._services = (overview_service, storage_service, customs_service)
        self.data = None
        self._values: dict[str, tk.StringVar] = {}

        cards = ttk.Frame(self)
        cards.pack(fill="x", pady=(0, 10))
        for index, (key, caption) in enumerate(CARDS):
            cards.columnconfigure(index, weight=1, uniform="metric")
            card = ttk.Frame(cards, style="Card.TFrame", relief="solid", borderwidth=1,
                             padding=(14, 10))
            card.grid(row=0, column=index, sticky="nsew", padx=(0 if index == 0 else 8, 0))
            ttk.Label(card, text=caption, style="MetricTitle.TLabel").pack(anchor="w")
            self._values[key] = tk.StringVar(value="0")
            ttk.Label(card, textvariable=self._values[key],
                      style="MetricValue.TLabel").pack(anchor="w")

        charts = ttk.Frame(self)
        charts.pack(fill="x", pady=(0, 10))
        charts.columnconfigure(0, weight=1, uniform="chart")
        charts.columnconfigure(1, weight=1, uniform="chart")
        self.status_chart = self._chart(charts, 0, "Containers by status")
        self.storage_chart = self._chart(charts, 1, "Storage occupancy")

        box = ttk.LabelFrame(self, text="Needs attention", padding=10)
        box.pack(fill="both", expand=True)
        self.alerts = tk.Listbox(box, activestyle="none", relief="flat", highlightthickness=0,
                                 justify="left")  # mirrored by ui.hooks in Arabic
        self.alerts.pack(fill="both", expand=True)
        self.refresh()

    def _chart(self, parent: ttk.Frame, column: int, title: str) -> tk.Canvas:
        box = ttk.LabelFrame(parent, text=title, padding=10)
        box.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 8, 0))
        canvas = tk.Canvas(box, height=6 * ROW, highlightthickness=0, bg=theme.c("bg"))
        canvas.pack(fill="both", expand=True)
        canvas.bind("<Configure>", lambda _event: self._draw())
        return canvas

    def refresh(self) -> None:
        self.data = collect(*self._services)
        for key, value in self.data.cards.items():
            self._values[key].set(f"{value:,.2f}" if key == "revenue" else str(value))
        self.alerts.delete(0, "end")
        for text in self.data.alerts or ["Nothing needs attention."]:
            self.alerts.insert("end", i18n.t(text))
        self._draw()

    def _draw(self) -> None:
        if self.data is None:
            return
        top = max((count for _, count in self.data.statuses), default=0) or 1
        self._bars(self.status_chart,
                   [(i18n.t(name), count / top, str(count)) for name, count in self.data.statuses])
        self._bars(self.storage_chart,
                   [(name, used / capacity if capacity else 0, f"{used}/{capacity}")
                    for name, used, capacity in self.data.storage])

    def _bars(self, canvas: tk.Canvas, rows: list) -> None:
        """Horizontal bars; mirrored for right-to-left."""
        canvas.delete("all")
        width = max(canvas.winfo_width(), 320)
        track = width - LABEL_W - VALUE_W
        rtl = i18n.is_rtl()

        def x(position: float) -> float:
            return width - position if rtl else position

        for index, (label, share, value) in enumerate(rows):
            middle = index * ROW + ROW / 2
            canvas.create_text(x(0), middle, text=label, anchor="e" if rtl else "w",
                               fill=theme.c("text"), font=theme.font(9))
            canvas.create_rectangle(x(LABEL_W), middle - 7, x(LABEL_W + track), middle + 7,
                                    fill=theme.c("btn"), width=0)
            share = min(max(share, 0), 1)
            if share:
                canvas.create_rectangle(x(LABEL_W), middle - 7, x(LABEL_W + track * share),
                                        middle + 7, fill=theme.c("accent"), width=0)
            canvas.create_text(x(width), middle, text=value, anchor="w" if rtl else "e",
                               fill=theme.c("muted"), font=theme.font(9, True))
