"""Arabic / English support: every user-facing message must have a translation."""
import csv, os, re, tempfile, unittest
from modules.customs import i18n, logic as L, reports
from modules.customs.i18n import tr

HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "modules", "customs")


def error_messages():
    """Every literal message passed to CustomsError(...) / PermissionDenied(...) in the source."""
    out = []
    for fn in ("logic.py", "service.py", "port_link.py"):
        with open(os.path.join(HERE, fn), encoding="utf-8") as handle:
            src = handle.read()
        for is_f, text in re.findall(r'(?:CustomsError|PermissionDenied|PortLinkError)\((f?)"([^"]+)"', src):
            out.append(re.sub(r"\{[^}]*\}", "X", text) if is_f else text)
    return out


class I18nTests(unittest.TestCase):
    def setUp(self):
        i18n.set_lang("en")

    def tearDown(self):
        i18n.set_lang("en")

    def test_english_is_unchanged(self):
        self.assertEqual(tr("Container not found"), "Container not found")
        self.assertEqual(tr("Value {v}", v=5), "Value 5")

    def test_every_error_message_has_arabic(self):
        msgs = error_messages()
        self.assertGreaterEqual(len(msgs), 15)           # the scan really found the messages
        i18n.set_lang("ar")
        missing = [m for m in msgs if tr(m) == m]
        self.assertEqual(missing, [], f"no Arabic translation for: {missing}")

    def test_pattern_messages_keep_their_values(self):
        i18n.set_lang("ar")
        self.assertIn("CNT-9", tr("Container CNT-9 already exists"))
        self.assertIn("ضابط", tr("Your role (officer) cannot do this action"))

    def test_domain_words_have_arabic(self):
        i18n.set_lang("ar")
        words = list(L.DUTY) + list(L.INSPECTION_FEE) + ["pending", "cleared", "hold", "rejected", "manager", "officer"]
        words += ["Prohibited goods", "Documents do not match", "Seal is broken",
                  "Weight difference over tolerance", "Hazard labels missing"]
        self.assertEqual([w for w in words if tr(w) == w], [])

    def test_invoice_page_direction(self):
        c = L.Container("CNT-1", "MV A", "normal", "food", 1000, 100, 100, 0)
        inv = {"number": "INV-1", "created_at": "2026-01-01", "issued_by": "manager",
               "duty": 50, "insp": 200, "store": 0, "vat": 28, "total": 278}
        en = reports.invoice_html(inv, c)
        self.assertNotIn('dir="rtl"', en)
        self.assertIn("Customs Invoice", en)
        i18n.set_lang("ar")
        ar = reports.invoice_html(inv, c)
        self.assertIn('dir="rtl"', ar)
        self.assertIn("فاتورة جمركية", ar)
        self.assertIn("278.00", ar)

    def test_csv_header_in_arabic(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.csv")
            i18n.set_lang("ar")
            reports.write_csv(p, [{"id": "C1", "status": "cleared"}], ["id", "status"])
            with open(p, encoding="utf-8-sig") as f:
                rows = list(csv.reader(f))
        self.assertEqual(rows[0], ["الرقم", "الحالة"])
        self.assertEqual(rows[1], ["C1", "cleared"])        # data values stay as stored

    def test_language_is_remembered(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "lang.txt")
            i18n.set_lang("ar"); i18n.save(p)
            i18n.set_lang("en"); i18n.load(p)
            self.assertEqual(i18n.get_lang(), "ar")
            self.assertTrue(i18n.is_rtl())

    def test_audit_details_translate(self):
        i18n.set_lang("ar")
        out = i18n.tr_detail("CNT-1 -> hold (Seal is broken)")
        self.assertIn("معلّقة", out)
        self.assertIn("الختم مكسور", out)


if __name__ == "__main__":
    unittest.main()
