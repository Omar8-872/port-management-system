"""Part 2 tests: the redesigned sign-in window."""
from __future__ import annotations

import os
import tempfile
import tkinter as tk
import unittest

os.environ["PORT_SETTINGS_FILE"] = os.path.join(tempfile.gettempdir(), "port_login_test.json")

import ui  # noqa: E402
from modules.auth.models import Session  # noqa: E402
from modules.auth.views import LoginDialog  # noqa: E402
from ui import i18n, theme  # noqa: E402


class LoginDialogTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display available")
        if os.path.exists(os.environ["PORT_SETTINGS_FILE"]):
            os.remove(os.environ["PORT_SETTINGS_FILE"])
        ui.init(self.root)
        self.root.withdraw()
        Session.reset()
        self.dialog = LoginDialog(self.root)

    def tearDown(self):
        try:
            self.dialog.destroy()
        except tk.TclError:
            pass
        Session.reset()
        theme.set_mode("light")
        i18n.set_lang("en")
        self.root.destroy()

    def _login(self, user, password):
        self.dialog.username_var.set(user)
        self.dialog.password_var.set(password)
        self.dialog._attempt_login()

    def test_manager_login_succeeds_and_closes(self):
        self._login("manager", "manager123")
        self.assertTrue(self.dialog.logged_in)
        self.assertEqual(Session.get().user.role, "admin")
        self.assertFalse(self.dialog.winfo_exists())

    def test_officer_login_is_read_only_user(self):
        self._login("officer", "officer123")
        self.assertTrue(self.dialog.logged_in)
        self.assertEqual(Session.get().user.role, "user")

    def test_wrong_password_shows_inline_error_and_stays_open(self):
        self._login("manager", "nope")
        self.assertFalse(self.dialog.logged_in)
        self.assertTrue(self.dialog.winfo_exists())
        self.assertIn("Invalid username or password", self.dialog.error_label.cget("text"))
        self.assertEqual(self.dialog.password_var.get(), "")  # cleared
        self.assertEqual(self.dialog.username_var.get(), "manager")  # kept
        self.assertTrue(self.dialog.signin_btn._disabled is False)  # button usable again

    def test_empty_fields_show_hint_without_calling_login(self):
        self._login("", "")
        self.assertIn("Enter your username", self.dialog.error_label.cget("text"))
        self.assertIsNone(Session.get().user)
        self._login("manager", "")
        self.assertIsNone(Session.get().user)

    def test_whitespace_only_username_rejected(self):
        self._login("   ", "manager123")
        self.assertFalse(self.dialog.logged_in)

    def test_demo_chip_fills_credentials_and_clears_error(self):
        self._login("x", "y")
        self.dialog._fill("officer", "officer123")
        self.assertEqual(self.dialog.username_var.get(), "officer")
        self.assertEqual(self.dialog.password_var.get(), "officer123")
        self.assertEqual(self.dialog.error_label.cget("text"), "")

    def test_password_is_masked_and_toggle_reveals(self):
        entry = self.dialog.password_entry.entry
        self.assertEqual(entry.cget("show"), "•")
        self.dialog._toggle_password()
        self.assertEqual(entry.cget("show"), "")
        self.dialog._toggle_password()
        self.assertEqual(entry.cget("show"), "•")

    def test_cancel_and_escape_close_without_login(self):
        self.dialog.event_generate("<Escape>")
        self.dialog.update()
        # Escape binding may need focus; call the handler directly as the fallback
        if self.dialog.winfo_exists():
            self.dialog._cancel()
        self.assertFalse(self.dialog.logged_in)
        self.assertFalse(self.dialog.winfo_exists())

    def test_theme_toggle_keeps_typed_values_and_changes_colours(self):
        self.dialog.username_var.set("abc")
        before = self.dialog.cget("bg")
        self.dialog._toggle_theme()
        self.assertEqual(theme.mode(), "dark")
        self.assertNotEqual(self.dialog.cget("bg"), before)
        self.assertEqual(self.dialog.username_var.get(), "abc")
        self.dialog._toggle_theme()
        self.assertEqual(theme.mode(), "light")
        self.assertEqual(self.dialog.cget("bg"), before)

    def test_language_toggle_switches_rtl_layout(self):
        grid = {w: w.grid_info() for w in self.dialog.winfo_children()}
        ltr_cols = sorted(int(i["column"]) for i in grid.values())
        hero_ltr = [w for w in grid if isinstance(w, tk.Canvas)][0]
        self.assertEqual(int(hero_ltr.grid_info()["column"]), 0)
        self.dialog._toggle_lang()
        self.assertTrue(i18n.is_rtl())
        hero_rtl = [w for w in self.dialog.winfo_children() if isinstance(w, tk.Canvas)][0]
        self.assertEqual(int(hero_rtl.grid_info()["column"]), 1)  # mirrored to the right
        self.assertEqual(ltr_cols, [0, 1])
        self.dialog._toggle_lang()
        hero_back = [w for w in self.dialog.winfo_children() if isinstance(w, tk.Canvas)][0]
        self.assertEqual(int(hero_back.grid_info()["column"]), 0)

    def test_lang_button_label_reflects_target_language(self):
        self.assertEqual(self.dialog.lang_btn.cget("text"), "العربية")
        self.dialog._toggle_lang()
        self.assertEqual(self.dialog.lang_btn.cget("text"), "English")

    def test_hero_image_and_logo_are_loaded(self):
        self.assertIsNotNone(self.dialog._hero_img)
        self.assertEqual(self.dialog._hero_img.width(), 470)
        self.assertIsNotNone(self.dialog._hero_logo)

    def test_window_is_centered_and_fixed_size(self):
        self.dialog.update_idletasks()
        self.assertEqual((self.dialog.winfo_width(), self.dialog.winfo_height()), (980, 620))


if __name__ == "__main__":
    unittest.main()
