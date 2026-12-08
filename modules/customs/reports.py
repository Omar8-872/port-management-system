"""Exports: CSV reports and a printable HTML invoice (open in a browser, then Print > Save as PDF)."""
import csv
import os
import sys
from html import escape
from modules.customs.i18n import tr, col_title, is_rtl

COLS_C = ["id", "ship", "type", "cat", "value", "declared", "actual", "days", "status"]
COLS_I = ["number", "container_id", "duty", "insp", "store", "vat", "total", "issued_by", "created_at"]


def write_csv(path, rows, columns):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:   # utf-8-sig: opens cleanly in Excel (Arabic too)
        w = csv.writer(f)
        w.writerow([col_title(c) for c in columns])
        w.writerows([[r.get(c, "") for c in columns] for r in rows])
    return len(rows)


def invoice_html(inv, c):
    rtl = is_rtl()
    rows = [(tr("Customs duty"), inv["duty"]), (tr("Inspection fee"), inv["insp"]), (tr("Storage"), inv["store"]), (tr("VAT"), inv["vat"])]
    body = "".join(f"<tr><td>{escape(n)}</td><td class='n'>{v:,.2f}</td></tr>" for n, v in rows)
    return f"""<!doctype html><html{' dir="rtl" lang="ar"' if rtl else ''}><head><meta charset="utf-8"><title>{escape(inv['number'])}</title>
<style>body{{font-family:Segoe UI,Tahoma,Arial,sans-serif;max-width:640px;margin:40px auto;color:#111827}}
h1{{color:#2563eb;margin:0}}table{{width:100%;border-collapse:collapse;margin-top:16px}}
td{{padding:10px;border-bottom:1px solid #e4e8ee}}.n{{text-align:{'left' if rtl else 'right'}}}.t td{{font-weight:700;background:#e8f0fe;color:#2563eb}}
.m{{color:#6b7280;font-size:14px}}</style></head><body>
<h1>{tr("Customs Invoice")}</h1><p class="m">{escape(inv['number'])} &middot; {escape(inv['created_at'])} &middot; {escape(tr("issued by {x}", x=str(inv['issued_by'])))}</p>
<p><b>{tr("Container:")}</b> {escape(c.id)} &middot; {escape(c.ship)} &middot; {escape(tr(c.type))} &middot; {escape(tr(c.cat))}</p>
<table>{body}<tr class="t"><td>{tr("Total (EGP)")}</td><td class="n">{inv['total']:,.2f}</td></tr></table></body></html>"""


# --------------------------------------------------------------------------- #
# PDF invoice (reportlab). Arabic needs a font with Arabic letters plus the optional
# arabic-reshaper / python-bidi packages; without them the PDF is written in English.
# --------------------------------------------------------------------------- #
_FONT_CANDIDATES = (
    r"C:\Windows\Fonts\tahoma.ttf", r"C:\Windows\Fonts\arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/Library/Fonts/Arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
)
_BOLD_CANDIDATES = (
    r"C:\Windows\Fonts\tahomabd.ttf", r"C:\Windows\Fonts\arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)


def _register_fonts():
    """Return (regular, bold) font names; falls back to built-in Helvetica."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    def first(paths, name):
        for path in paths:
            if os.path.exists(path):
                try:
                    pdfmetrics.registerFont(TTFont(name, path))
                    return name
                except Exception:
                    continue
        return None

    regular = first(_FONT_CANDIDATES, "PortFont")
    bold = first(_BOLD_CANDIDATES, "PortFontBold") or regular
    return regular, bold


def _shaper():
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
    except ImportError:
        return None
    return lambda text: get_display(arabic_reshaper.reshape(text))


def invoice_pdf(inv, c, path):
    """Write the invoice as a one-page A4 PDF at ``path``."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    regular, bold = _register_fonts()
    shape = _shaper()
    arabic = is_rtl() and regular is not None and shape is not None

    def t(text, **kw):  # translated + shaped when Arabic works, plain English otherwise
        if not arabic:
            return text.format(**kw) if kw else text
        return shape(tr(text, **kw))

    f_regular, f_bold = (regular or "Helvetica"), (bold or "Helvetica-Bold")
    width, height = A4
    margin = 50
    pdf = canvas.Canvas(path, pagesize=A4)
    pdf.setTitle(inv["number"])

    def put(x_left, x_right, y, text, font, size, color=(0.07, 0.09, 0.15)):
        pdf.setFont(font, size)
        pdf.setFillColorRGB(*color)
        if arabic:
            pdf.drawRightString(x_right, y, text)
        else:
            pdf.drawString(x_left, y, text)

    def amount(x_left, x_right, y, value, font, size, color=(0.07, 0.09, 0.15)):
        pdf.setFont(font, size)
        pdf.setFillColorRGB(*color)
        text = f"{value:,.2f}"
        if arabic:
            pdf.drawString(x_left, y, text)
        else:
            pdf.drawRightString(x_right, y, text)

    left, right = margin, width - margin
    y = height - 70
    put(left, right, y, t("Customs Invoice"), f_bold, 22, (0.15, 0.39, 0.92))
    y -= 24
    put(left, right, y, f"{inv['number']}   {inv['created_at']}", f_regular, 10, (0.42, 0.45, 0.5))
    y -= 14
    put(left, right, y, t("issued by {x}", x=str(inv["issued_by"])), f_regular, 10, (0.42, 0.45, 0.5))
    y -= 30
    info = f"{c.id}  \u00b7  {c.ship}  \u00b7  {t(c.type)}  \u00b7  {t(c.cat)}" if arabic else \
        f"{c.id}  -  {c.ship}  -  {c.type}  -  {c.cat}"
    put(left, right, y, t("Container:") + " " + info, f_regular, 11)
    y -= 26
    rows = [("Customs duty", inv["duty"]), ("Inspection fee", inv["insp"]),
            ("Storage", inv["store"]), ("VAT", inv["vat"])]
    for name, value in rows:
        pdf.setStrokeColorRGB(0.89, 0.91, 0.93)
        pdf.line(left, y - 6, right, y - 6)
        put(left, right, y, t(name), f_regular, 12)
        amount(left, right, y, value, f_regular, 12)
        y -= 26
    pdf.setFillColorRGB(0.91, 0.94, 0.996)
    pdf.rect(left, y - 8, right - left, 26, stroke=0, fill=1)
    put(left + 8, right - 8, y, t("Total (EGP)"), f_bold, 12, (0.15, 0.39, 0.92))
    amount(left + 8, right - 8, y, inv["total"], f_bold, 12, (0.15, 0.39, 0.92))
    pdf.showPage()
    pdf.save()
    return path
