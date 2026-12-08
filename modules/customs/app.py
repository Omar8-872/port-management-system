"""PortCargo - Customs Module (Tkinter GUI).  Run from the project root:  python run_customs.py
Demo accounts: officer / officer123   |   manager / manager123
Languages: English and Arabic (right-to-left). The button in the corner switches and remembers the choice."""
import os, tempfile, webbrowser
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from modules.customs import logic as L, i18n
from modules.customs.i18n import tr, tr_detail, is_rtl
from modules.customs.logic import CustomsError, weight_ok, calc_fees
from modules.customs.service import CustomsService
from modules.customs.database import Database, seed_demo

PR, BG, SF, SF2, BD, TX, MUT = "#2563eb", "#eef2f7", "#ffffff", "#f1f5f9", "#dbe2ec", "#0f172a", "#64748b"
NV, NV2, SEL = "#0b2545", "#17467f", "#dbeafe"   # navy header / hover / row selection
OK, WA, BA = "#15803d", "#b45309", "#b91c1c"
SC = {"cleared": OK, "hold": WA, "rejected": BA, "pending": MUT}
FONT = ("Segoe UI", 10)
HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
LANG_FILE = os.path.join(HERE, "language.txt")
DB_FILE = os.path.join(HERE, "customs.db")
money = lambda n: f"{n:,.2f} {tr('EGP')}"
F = lambda size, bold=False: ("Segoe UI", size, "bold") if bold else ("Segoe UI", size)


def bars(cv, items, colors):
    cv.delete("all")
    w, h = int(cv["width"]), int(cv["height"])
    if not items:
        cv.create_text(w / 2, h / 2, text=tr("No data yet"), fill=MUT)
        return
    trip = [(lab, v, colors[i % len(colors)]) for i, (lab, v) in enumerate(items)]
    if is_rtl():
        trip.reverse()                      # first bar on the right
    mx, n = max(v for _, v, _ in trip) or 1, len(trip)
    bw = (w - 20) / n
    for i, (lab, v, col) in enumerate(trip):
        x0, x1 = 10 + i * bw + 8, 10 + (i + 1) * bw - 8
        y1 = h - 26
        y0 = y1 - (h - 60) * v / mx
        cv.create_rectangle(x0, y0, x1, y1, fill=col, width=0)
        cv.create_text((x0 + x1) / 2, y0 - 9, text=f"{v:,.0f}", fill=TX, font=F(8))
        cv.create_text((x0 + x1) / 2, h - 12, text=lab, fill=MUT, font=F(8))


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        i18n.load(LANG_FILE)
        self.geometry("1100x700")
        self.minsize(960, 620)
        self.configure(bg=BG)
        self.title(tr("PortCargo - Customs Module"))
        self.imgs = {}
        for key, fn in (("hero", "hero.png"), ("logo", "logo_40.png"), ("logo_big", "logo_128.png")):
            try:
                self.imgs[key] = tk.PhotoImage(file=os.path.join(ASSETS, fn))
            except Exception:       # images are decoration only: the app works without them
                self.imgs[key] = None
        try:
            self.iconphoto(True, self.imgs["logo_big"])
        except Exception:
            pass
        db = Database(DB_FILE)
        seed_demo(db)
        self.svc, self.user = CustomsService(db), None
        self._styles()
        self.show_login()

    # ---------- helpers (direction + language)
    @property
    def anc(self):          # "start" side of the text
        return "e" if is_rtl() else "w"

    @property
    def opp(self):          # "end" side
        return "w" if is_rtl() else "e"

    @property
    def jus(self):
        return "right" if is_rtl() else "left"

    def sd(self, side):
        """Mirror a pack side in right-to-left mode."""
        return {"left": "right", "right": "left"}[side] if is_rtl() else side

    def slabel(self, status):
        return tr(status) if is_rtl() else status.upper()

    def lang_button(self, parent):
        return ttk.Button(parent, text="English" if is_rtl() else "العربية", command=self.toggle_lang)

    def toggle_lang(self):
        i18n.set_lang("en" if is_rtl() else "ar")
        i18n.save(LANG_FILE)
        self.title(tr("PortCargo - Customs Module"))
        if self.user:
            cur = self.cur_tab()
            self.build_main()
            if cur in self.tabs:
                self.nb.select(self.tabs[cur])
        else:
            keep = self.u.get()
            self.show_login()
            self.u.set(keep)

    def cur_tab(self):
        try:
            sel = str(self.nb.select())
            for k, f in self.tabs.items():
                if str(f) == sel:
                    return k
        except Exception:
            pass
        return None

    def _styles(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", font=FONT, background=BG, foreground=TX)
        s.configure("TFrame", background=BG)
        s.configure("Card.TFrame", background=SF, relief="solid", borderwidth=1, bordercolor=BD)
        s.configure("TLabel", background=SF, foreground=TX, font=FONT)
        s.configure("TCheckbutton", background=SF, font=FONT)
        s.configure("TEntry", fieldbackground=SF, bordercolor=BD, lightcolor=BD, darkcolor=BD, padding=6)
        s.map("TEntry", bordercolor=[("focus", PR)], lightcolor=[("focus", PR)], darkcolor=[("focus", PR)])
        s.configure("TCombobox", fieldbackground=SF, bordercolor=BD, padding=5)
        s.configure("TButton", padding=(12, 6), background=SF, bordercolor=BD, focuscolor=SF)
        s.map("TButton", background=[("active", SF2)])
        s.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(0, 0, 0, 0))
        s.configure("TNotebook.Tab", padding=(20, 9), font=F(10, True), background="#dfe6f0", foreground=MUT, borderwidth=0)
        s.map("TNotebook.Tab", background=[("selected", SF), ("active", SF2)], foreground=[("selected", PR), ("active", TX)])
        s.configure("Accent.TButton", background=PR, foreground="white", font=F(10, True), padding=9, bordercolor=PR, focuscolor=PR)
        s.map("Accent.TButton", background=[("active", "#1d4ed8"), ("pressed", "#1e40af")], foreground=[("active", "white")])
        s.configure("Treeview", rowheight=30, font=FONT, background=SF, fieldbackground=SF, bordercolor=BD, borderwidth=0)
        s.map("Treeview", background=[("selected", SEL)], foreground=[("selected", TX)])
        s.configure("Treeview.Heading", font=F(9, True), background=SF2, foreground=MUT, relief="flat", padding=(8, 7))
        s.map("Treeview.Heading", background=[("active", BD)])

    def run(self, fn, *a):
        """Run a service call; show business errors in a dialog (translated) instead of crashing."""
        try:
            return fn(*a)
        except CustomsError as e:
            messagebox.showwarning(tr("Customs"), tr(str(e)), parent=self)
            return None

    def card(self, parent, **kw):
        return ttk.Frame(parent, style="Card.TFrame", padding=kw.pop("padding", 16), **kw)

    def tree(self, parent, cols, widths, height=10):
        keys = [c for c, _ in cols]
        t = ttk.Treeview(parent, columns=keys, show="headings", height=height)
        for (c, title), w in zip(cols, widths):
            t.heading(c, text=tr(title), anchor=self.anc)
            t.column(c, width=w, anchor=self.anc)
        if is_rtl():
            t.configure(displaycolumns=keys[::-1])      # first column on the right
        for st, col in SC.items():
            t.tag_configure(st, foreground=col)
        return t

    def combo_map(self, keys):
        """Display labels for a list of internal keys, plus the label -> key lookup."""
        labels = [tr(k) for k in keys]
        return labels, dict(zip(labels, keys))

    # ---------- login
    def show_login(self):
        for w in self.winfo_children():
            w.destroy()
        wrap = tk.Frame(self, bg=BG)
        wrap.pack(fill="both", expand=True)
        left = tk.Frame(wrap, bg=NV, width=440)
        left.pack(side=self.sd("left"), fill="y")
        left.pack_propagate(False)
        tk.Label(left, text=tr("PortCargo"), bg=NV, fg="white", font=F(26, True)).pack(anchor=self.anc, padx=36, pady=(40, 2))
        tk.Label(left, text=tr("Port & container management\nCustoms clearance module"), bg=NV, fg="#9db4d6",
                 justify=self.jus, font=F(11)).pack(anchor=self.anc, padx=36)
        if self.imgs.get("hero"):
            tk.Label(left, image=self.imgs["hero"], bg=NV, bd=0).pack(side="bottom")
        right = tk.Frame(wrap, bg=BG)
        right.pack(side=self.sd("left"), fill="both", expand=True)
        if is_rtl():
            self.lang_button(right).place(relx=0, x=16, y=14, anchor="nw")
        else:
            self.lang_button(right).place(relx=1.0, x=-16, y=14, anchor="ne")
        box = self.card(right, padding=34)
        box.place(relx=.5, rely=.5, anchor="center")
        if self.imgs.get("logo"):
            tk.Label(box, image=self.imgs["logo"], bg=SF).pack(anchor=self.anc)
        tk.Label(box, text=tr("Welcome back"), bg=SF, fg=TX, font=F(20, True)).pack(anchor=self.anc, pady=(8, 0))
        tk.Label(box, text=tr("Sign in to the Customs module"), bg=SF, fg=MUT).pack(anchor=self.anc, pady=(0, 18))
        self.u, self.p = tk.StringVar(value="officer"), tk.StringVar()
        ttk.Label(box, text=tr("Username")).pack(anchor=self.anc)
        ttk.Entry(box, textvariable=self.u, width=32, justify=self.jus).pack(pady=(2, 10))
        ttk.Label(box, text=tr("Password")).pack(anchor=self.anc)
        e = ttk.Entry(box, textvariable=self.p, show="*", width=32, justify=self.jus)
        e.pack(pady=(2, 18))
        e.focus_set()
        ttk.Button(box, text=tr("Sign in"), style="Accent.TButton", command=self.do_login).pack(fill="x")
        tk.Label(box, text=tr("Demo: officer/officer123 · manager/manager123"), bg=SF, fg=MUT, font=F(8)).pack(pady=(12, 0))
        self.bind("<Return>", lambda ev: self.do_login())

    def do_login(self):
        u = self.run(self.svc.login, self.u.get(), self.p.get())
        if u:
            self.user = u
            self.unbind("<Return>")
            self.build_main()

    # ---------- main window
    def build_main(self):
        for w in self.winfo_children():
            w.destroy()
        head = tk.Frame(self, bg=NV)
        head.pack(fill="x")
        if self.imgs.get("logo"):
            tk.Label(head, image=self.imgs["logo"], bg=NV).pack(side=self.sd("left"), padx=(16, 8), pady=8)
        tk.Label(head, text=tr("PortCargo"), bg=NV, fg="white", font=F(15, True)).pack(side=self.sd("left"), pady=10)
        tk.Label(head, text="  |  " + tr("Customs"), bg=NV, fg="#9db4d6", font=F(12)).pack(side=self.sd("left"))
        ttk.Button(head, text=tr("Sign out"), command=self.logout).pack(side=self.sd("right"), padx=(16, 6))
        self.lang_button(head).pack(side=self.sd("right"), padx=6)
        tk.Label(head, text=f"{self.user.username}  ·  {tr(self.user.role)}", bg=NV, fg="#cfe0f7", font=F(10)).pack(side=self.sd("right"), padx=8)
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=16, pady=14)
        self.tabs = {}
        defs = [("Dashboard", self.t_dashboard), ("Containers", self.t_containers), ("Inspection", self.t_inspection), ("Audit log", self.t_audit)] + \
               ([("Settings", self.t_settings)] if self.user.role == "manager" else [])
        if is_rtl():
            defs.reverse()          # first tab on the right
        for name, builder in defs:
            f = ttk.Frame(self.nb, padding=10)
            self.nb.add(f, text=tr(name))
            self.tabs[name] = f
            builder(f)
        self.nb.select(self.tabs["Dashboard"])
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self.refresh_all())
        self.refresh_all()

    def logout(self):
        self.svc.db.log(self.user.username, "LOGOUT")
        self.user = None
        self.show_login()

    def refresh_all(self):
        self.r_dashboard(); self.r_containers(); self.r_inspection(); self.r_audit()

    # ---------- dashboard
    def t_dashboard(self, f):
        self.kv = {}
        row = ttk.Frame(f)
        row.pack(fill="x")
        kpis = [("total", "Containers", TX), ("cleared", "Cleared", OK), ("hold", "On hold", WA), ("rejected", "Rejected", BA), ("revenue", "Invoice revenue", PR)]
        for i, (k, t, col) in enumerate(kpis):
            c = self.card(row, padding=12)
            colpos = len(kpis) - 1 - i if is_rtl() else i
            c.grid(row=0, column=colpos, sticky="ew", padx=5)
            row.columnconfigure(colpos, weight=1)
            tk.Frame(c, bg=col if col != TX else NV2, height=3).pack(fill="x", pady=(0, 8))
            v = tk.StringVar()
            tk.Label(c, textvariable=v, bg=SF, fg=col, font=F(18, True)).pack(anchor=self.anc)
            tk.Label(c, text=tr(t), bg=SF, fg=MUT).pack(anchor=self.anc)
            self.kv[k] = v
        mid = ttk.Frame(f)
        mid.pack(fill="both", expand=True, pady=10)
        mid.columnconfigure((0, 1), weight=1)
        a, b = self.card(mid), self.card(mid)
        a.grid(row=0, column=1 if is_rtl() else 0, sticky="nsew", padx=5)
        b.grid(row=0, column=0 if is_rtl() else 1, sticky="nsew", padx=5)
        ttk.Label(a, text=tr("Containers by status"), font=F(11, True)).pack(anchor=self.anc)
        self.cv1 = tk.Canvas(a, width=440, height=210, bg=SF, highlightthickness=0)
        self.cv1.pack()
        ttk.Label(b, text=tr("Invoice totals (EGP)"), font=F(11, True)).pack(anchor=self.anc)
        self.cv2 = tk.Canvas(b, width=440, height=210, bg=SF, highlightthickness=0)
        self.cv2.pack()
        al = self.card(f)
        al.pack(fill="x", padx=5)
        ttk.Label(al, text=tr("Storage alerts"), font=F(11, True)).pack(anchor=self.anc)
        self.alerts = tk.Label(al, bg=SF, fg=WA, justify=self.jus, anchor=self.anc)
        self.alerts.pack(fill="x")
        ttk.Button(f, text=tr("Refresh"), command=self.refresh_all).pack(anchor=self.opp, pady=6)

    def r_dashboard(self):
        d = self.svc.dashboard()
        c = d["counts"]
        for k, v in (("total", d["total"]), ("cleared", c["cleared"]), ("hold", c["hold"]), ("rejected", c["rejected"]), ("revenue", money(d["revenue"]))):
            self.kv[k].set(str(v))
        bars(self.cv1, [(tr(k), c[k]) for k in ("pending", "cleared", "hold", "rejected")], [MUT, OK, WA, BA])
        bars(self.cv2, [(i.replace("CNT-", "#"), t) for i, t in d["invoices"]], [PR])
        self.alerts.config(text=(tr("Over the storage limit ({n} days): ", n=L.CFG["storage_limit"]) + ", ".join(d["overdue"])) if d["overdue"] else tr("No containers over the storage limit."))

    # ---------- containers
    def t_containers(self, f):
        bar = ttk.Frame(f)
        bar.pack(fill="x", pady=(0, 8))
        self.q, self.sf = tk.StringVar(), tk.StringVar(value="all")
        ttk.Entry(bar, textvariable=self.q, width=28, justify=self.jus).pack(side=self.sd("left"))
        self.q.trace_add("write", lambda *a: self.r_containers())
        keys = ["all", "pending", "cleared", "hold", "rejected"]
        labels, rev = self.combo_map(keys)
        self.sf_lab = tk.StringVar(value=tr("all"))
        cb = ttk.Combobox(bar, textvariable=self.sf_lab, values=labels, state="readonly", width=12)
        cb.pack(side=self.sd("left"), padx=8)

        def pick(e):
            self.sf.set(rev.get(self.sf_lab.get(), "all"))
            self.r_containers()
        cb.bind("<<ComboboxSelected>>", pick)
        mgr = self.user.role == "manager"
        ttk.Button(bar, text=tr("Inspect selected"), style="Accent.TButton", command=self.go_inspect).pack(side=self.sd("right"))
        ttk.Button(bar, text=tr("Export CSV"), command=self.export_c).pack(side=self.sd("right"), padx=6)
        if mgr:
            ttk.Button(bar, text=tr("Edit"), command=lambda: self.dialog(True)).pack(side=self.sd("right"))
            ttk.Button(bar, text=tr("+ Add container"), command=lambda: self.dialog(False)).pack(side=self.sd("right"), padx=6)
        cols = [("id", "ID"), ("ship", "Vessel"), ("type", "Type"), ("cat", "Category"), ("value", "Value"), ("days", "Days"), ("status", "Status")]
        self.ct = self.tree(f, cols, (90, 150, 90, 110, 120, 60, 110), 18)
        self.ct.pack(fill="both", expand=True)
        self.ct.bind("<Double-1>", lambda e: self.go_inspect())

    def r_containers(self):
        self.ct.delete(*self.ct.get_children())
        for c, s in self.svc.search(self.q.get(), self.sf.get()):
            self.ct.insert("", "end", iid=c.id, tags=(s,), values=(c.id, c.ship, tr(c.type), tr(c.cat), money(c.value), c.days, self.slabel(s) + (" ⚠" if L.overdue(c) and s in ("pending", "hold") else "")))

    def selected(self):
        s = self.ct.selection()
        if not s:
            messagebox.showinfo(tr("Customs"), tr("Select a container first."), parent=self)
        return s[0] if s else None

    def go_inspect(self):
        cid = self.selected()
        if cid:
            self.cid.set(cid)
            self.nb.select(self.tabs["Inspection"])
            self.r_inspection(True)

    def export_c(self):
        p = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")], initialfile="containers.csv")
        if p:
            n = self.run(self.svc.export_containers, self.user, p)
            if n is not None:
                messagebox.showinfo(tr("Export"), tr("{n} rows exported.", n=n), parent=self)

    def dialog(self, edit):
        cid = self.selected() if edit else None
        if edit and not cid:
            return
        cur = self.svc.get(cid)[0] if edit else None
        d = tk.Toplevel(self)
        d.title(tr("Edit container") if edit else tr("Add container"))
        d.configure(bg=SF)
        d.transient(self)
        d.grab_set()
        fields = [("id", "Container ID"), ("ship", "Vessel"), ("type", "Type"), ("cat", "Category"), ("value", "Goods value (EGP)"), ("declared", "Declared weight (kg)"), ("actual", "Actual weight (kg)"), ("days", "Days in port")]
        vs = {k: tk.StringVar(value=str(getattr(cur, k)) if cur else "") for k, _ in fields}
        lab_col, fld_col = (1, 0) if is_rtl() else (0, 1)
        for i, (k, t) in enumerate(fields):
            tk.Label(d, text=tr(t), bg=SF).grid(row=i, column=lab_col, sticky=self.anc, padx=14, pady=5)
            if k in ("type", "cat"):
                keys = list(L.INSPECTION_FEE if k == "type" else L.DUTY)
                labels, rev = self.combo_map(keys)
                lv = tk.StringVar(value=tr(vs[k].get()) if vs[k].get() else "")
                w = ttk.Combobox(d, textvariable=lv, values=labels, state="readonly", width=22)
                w.bind("<<ComboboxSelected>>", lambda e, k=k, lv=lv, rev=rev: vs[k].set(rev.get(lv.get(), "")))
            else:
                w = ttk.Entry(d, textvariable=vs[k], width=25, justify=self.jus, state="disabled" if (edit and k == "id") else "normal")
            w.grid(row=i, column=fld_col, padx=14, pady=5)

        def save():
            data = {k: v.get() for k, v in vs.items()}
            if edit:
                data["id"] = cid
            if self.run(self.svc.update_container if edit else self.svc.add_container, self.user, data):
                d.destroy()
                self.refresh_all()
        ttk.Button(d, text=tr("Save"), style="Accent.TButton", command=save).grid(row=len(fields), column=0, columnspan=2, sticky="ew", padx=14, pady=14)

    # ---------- inspection & invoice
    def t_inspection(self, f):
        f.columnconfigure((0, 1), weight=1, uniform="x")
        f.rowconfigure(0, weight=1)
        L_, R_ = self.card(f), self.card(f)
        L_.grid(row=0, column=1 if is_rtl() else 0, sticky="nsew", padx=5)
        R_.grid(row=0, column=0 if is_rtl() else 1, sticky="nsew", padx=5)
        ttk.Label(L_, text=tr("Inspection"), font=F(12, True)).pack(anchor=self.anc)
        self.cid = tk.StringVar()
        self.combo = ttk.Combobox(L_, textvariable=self.cid, state="readonly")
        self.combo.pack(fill="x", pady=8)
        self.combo.bind("<<ComboboxSelected>>", lambda e: self.r_inspection(True))
        self.info = ttk.Label(L_, foreground=MUT, justify=self.jus)
        self.info.pack(anchor=self.anc, pady=4)
        self.fl = {k: tk.BooleanVar(value=v) for k, v in (("docs", True), ("seal", True), ("label", True), ("prohibited", False))}
        for k, t in (("docs", "Documents match"), ("seal", "Seal intact"), ("label", "Hazard labels present (hazard containers)"), ("prohibited", "Prohibited goods found")):
            ttk.Checkbutton(L_, text=tr(t), variable=self.fl[k]).pack(anchor=self.anc, pady=3)
        ttk.Button(L_, text=tr("Record inspection result"), style="Accent.TButton", command=self.do_inspect).pack(fill="x", pady=10)
        self.st = tk.Label(L_, bg=SF, font=F(11, True), justify=self.jus, wraplength=400, anchor=self.anc)
        self.st.pack(anchor=self.anc)
        ttk.Label(R_, text=tr("Fees & invoice"), font=F(12, True)).pack(anchor=self.anc)
        self.ft = ttk.Treeview(R_, columns=("n", "a"), show="headings", height=5)
        self.ft.heading("n", text=tr("Item"), anchor=self.anc)
        self.ft.heading("a", text=tr("Amount"), anchor=self.opp)
        self.ft.column("n", width=220, anchor=self.anc)
        self.ft.column("a", width=150, anchor=self.opp)
        if is_rtl():
            self.ft.configure(displaycolumns=("a", "n"))
        self.ft.pack(fill="x", pady=8)
        ttk.Button(R_, text=tr("Issue invoice"), style="Accent.TButton", command=self.do_invoice).pack(fill="x")
        self.iv = tk.Label(R_, bg="#e8f0fe", fg=PR, justify=self.jus, anchor=self.anc, padx=10, pady=8, font=F(10, True))
        self.iv.pack(fill="x", pady=10)
        ttk.Button(R_, text=tr("Open printable invoice (save as PDF from browser)"), command=self.open_invoice).pack(fill="x")
        ttk.Button(R_, text=tr("Invoice PDF"), command=self.save_invoice_pdf).pack(fill="x", pady=(6, 0))

    def r_inspection(self, reload_flags=False):
        ids = [c.id for c, _ in self.svc.search()]
        self.combo["values"] = ids
        if not self.cid.get() and ids:
            self.cid.set(ids[0]); reload_flags = True
        if not self.cid.get():
            return
        c, status = self.svc.get(self.cid.get())
        last = self.svc.db.last_inspection(c.id)
        if reload_flags:
            k = last["checks"] if last else L.Checks()
            for n in self.fl:
                self.fl[n].set(getattr(k, n))
        ok = tr("OK") if weight_ok(c) else tr("MISMATCH")
        self.info.config(text=f"{c.ship} · {tr(c.type)} · {tr(c.cat)}\n"
                              + tr("Value {v} · {d} days in port", v=money(c.value), d=c.days) + "\n"
                              + tr("Weight {d} declared / {a} actual kg", d=f"{c.declared:g}", a=f"{c.actual:g}") + f"  [{ok}]")
        reasons = "\n".join(tr(x) for x in last["reasons"].split("; ")) if last and last["reasons"] else ""
        self.st.config(text=self.slabel(status) + (f"\n{reasons}" if reasons else ""), fg=SC[status])
        f = calc_fees(c)
        self.ft.delete(*self.ft.get_children())
        for n, k in ((tr("Customs duty ({p})", p=f"{L.DUTY[c.cat]:.0%}"), "duty"), (tr("Inspection fee"), "insp"), (tr("Storage"), "store"),
                     (tr("VAT ({p})", p=f"{L.CFG['vat']:.0%}"), "vat"), (tr("TOTAL"), "total")):
            self.ft.insert("", "end", values=(n, money(f[k])))
        inv = self.svc.db.get_invoice(c.id)
        self.iv.config(text=f"{inv['number']}  |  {money(inv['total'])}" if inv else "")

    def do_inspect(self):
        k = L.Checks(**{n: v.get() for n, v in self.fl.items()})
        if self.run(self.svc.inspect, self.user, self.cid.get(), k):
            self.refresh_all()

    def do_invoice(self):
        if self.run(self.svc.issue_invoice, self.user, self.cid.get()):
            self.refresh_all()

    def save_invoice_pdf(self):
        from tkinter import filedialog
        path = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
                                            initialfile=f"{self.cid.get()}_invoice.pdf")
        if path:
            self.run(self.svc.export_invoice_pdf, self.user, self.cid.get(), path)

    def open_invoice(self):
        html = self.run(self.svc.invoice_html, self.cid.get())
        if html:
            p = os.path.join(tempfile.gettempdir(), f"{self.cid.get()}_invoice.html")
            open(p, "w", encoding="utf-8").write(html)
            webbrowser.open("file://" + p)

    # ---------- audit log
    def t_audit(self, f):
        ttk.Button(f, text=tr("Refresh"), command=self.r_audit).pack(anchor=self.opp, pady=(0, 6))
        keys = ["ts", "u", "a", "d"]
        self.at = ttk.Treeview(f, columns=keys, show="headings", height=22)
        for c, t, w in (("ts", "Time", 150), ("u", "User", 100), ("a", "Action", 140), ("d", "Details", 560)):
            self.at.heading(c, text=tr(t), anchor=self.anc)
            self.at.column(c, width=w, anchor=self.anc)
        if is_rtl():
            self.at.configure(displaycolumns=keys[::-1])
        self.at.pack(fill="both", expand=True)

    def r_audit(self):
        self.at.delete(*self.at.get_children())
        for r in self.svc.db.audit():
            self.at.insert("", "end", values=(r["ts"], r["username"], tr(r["action"]), tr_detail(r["details"])))

    # ---------- settings (manager)
    def t_settings(self, f):
        c = self.card(f)
        c.pack(fill="x")
        s = self.svc.get_settings()
        self.sv = {}
        r = 0

        def add(group, key, label, val):
            nonlocal r
            slot = r % 3
            lab_c, ent_c = ((2 - slot) * 2 + 1, (2 - slot) * 2) if is_rtl() else (slot * 2, slot * 2 + 1)
            tk.Label(c, text=label, bg=SF).grid(row=r // 3, column=lab_c, sticky=self.anc, padx=10, pady=6)
            v = tk.StringVar(value=val)
            ttk.Entry(c, textvariable=v, width=10, justify=self.jus).grid(row=r // 3, column=ent_c, padx=6)
            self.sv[(group, key)] = v
            r += 1
        for k, v in s["duty"].items(): add("duty", k, tr("Duty {k} %", k=tr(k)), f"{v*100:g}")
        for k, v in s["inspection_fee"].items(): add("inspection_fee", k, tr("Inspection {k} EGP", k=tr(k)), f"{v:g}")
        for k, lab, pct in (("free_days", "Free storage days", 0), ("day_fee", "Storage fee / day", 0), ("vat", "VAT %", 1), ("tolerance", "Weight tolerance %", 1), ("storage_limit", "Storage alert after (days)", 0)):
            add("cfg", k, tr(lab), f"{s['cfg'][k]*100:g}" if pct else f"{s['cfg'][k]:g}")
        ttk.Button(f, text=tr("Save settings"), style="Accent.TButton", command=self.save_settings).pack(anchor=self.anc, pady=12)

    def save_settings(self):
        new = {"duty": {}, "inspection_fee": {}, "cfg": {}}
        try:
            for (g, k), v in self.sv.items():
                x = float(v.get())
                new[g][k] = x / 100 if g == "duty" or k in ("vat", "tolerance") else x
        except ValueError:
            return messagebox.showwarning(tr("Settings"), tr("Please enter numbers only."), parent=self)
        if not self.run(self.svc.update_settings, self.user, new):
            return
        messagebox.showinfo(tr("Settings"), tr("Saved."), parent=self)
        self.refresh_all()


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
