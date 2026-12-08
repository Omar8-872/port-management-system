"""Arabic dictionary tests."""
from __future__ import annotations

import os
import re
import tempfile
import unittest

os.environ.setdefault("PORT_SETTINGS_FILE", os.path.join(tempfile.gettempdir(), "port_ar_test.json"))

from ui import i18n  # noqa: E402
from ui.ar_strings import AR  # noqa: E402


class ArabicTests(unittest.TestCase):
    def setUp(self):
        i18n._EXACT.clear()
        i18n._templates.clear()
        i18n._loaded = False
        i18n.set_lang("ar")

    def tearDown(self):
        i18n.set_lang("en")

    def test_placeholders_match(self):
        for key, value in AR.items():
            self.assertEqual(set(re.findall(r"{(\w+)}", key)), set(re.findall(r"{(\w+)}", value)), key)

    def test_messages_with_variables_are_translated(self):
        for text in ("Ship 'IMO1' is full (3/3).", "Container CMAU0001234 allocated to DRY-01.",
                     "Inspection result: hold\nSeal is broken",
                     "Invoice INV-01001 issued\nTotal: 5.00 EGP"):
            out = i18n.t(text)
            self.assertRegex(out, "[\u0600-\u06ff]", text)
        self.assertNotIn("Seal", i18n.t("Inspection result: hold\nSeal is broken"))


if __name__ == "__main__":
    unittest.main()
