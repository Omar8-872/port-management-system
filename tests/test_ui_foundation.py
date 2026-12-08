"""Part 1 tests: theme palettes, icons, i18n engine, Tk hooks (theme/translate/RTL)."""
from __future__ import annotations

import os
import tempfile
import tkinter as tk
import unittest
from tkinter import ttk

os.environ.setdefault("PORT_SETTINGS_FILE", os.path.join(tempfile.gettempdir(), "port_ui_test.json"))

from ui import assets, hooks, i18n, icons, settings, theme  # noqa: E402


def make_root():
    try:
        root = tk.Tk()
    except tk.TclError:
        raise unittest.SkipTest("no display available")
    return root


class ThemeTests(unittest.TestCase):
    def test_palettes_have_same_tokens(self):
        self.assertEqual(set(theme.LIGHT), set(theme.DARK))

    def test_legacy_map_points_to_existing_tokens(self):
        for legacy, token in theme.LEGACY.items():
            self.assertIn(token, theme.LIGHT, legacy)

    def test_all_colors_are_valid_hex(self):
        for name, pal in theme.PALETTES.items():
            for token, value in pal.items():
                self.assertRegex(value, r"^#[0-9a-f]{6}$", f"{name}:{token}")

    def test_recolor_follows_mode(self):
        theme.set_mode("light")
        self.assertEqual(theme.recolor("#ffffff"), theme.LIGHT["surface"])
        theme.set_mode("dark")
        self.assertEqual(theme.recolor("#ffffff"), theme.DARK["surface"])
        self.assertEqual(theme.recolor("#123456"), "#123456")  # unknown untouched
        theme.set_mode("light")

    def test_dark_text_is_readable_on_dark_surface(self):
        def lum(hex_):
            r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
            f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
            return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)

        def contrast(a, b):
            la, lb = sorted((lum(a), lum(b)), reverse=True)
            return (la + 0.05) / (lb + 0.05)

        for name, pal in theme.PALETTES.items():
            for fg, bg in (("text", "bg"), ("text", "surface"), ("muted", "surface"),
                           ("on_accent", "accent"), ("danger", "danger_bg"),
                           ("notice_text", "notice_bg"), ("sel_fg", "sel_bg"),
                           ("success", "surface")):
                self.assertGreaterEqual(contrast(pal[fg], pal[bg]), 4.0, f"{name}: {fg} on {bg}")


class IconTests(unittest.TestCase):
    def test_every_icon_draws_something(self):
        for name in icons.names():
            m = icons.mask(name)
            self.assertGreater(m.getbbox()[2] - m.getbbox()[0], 10, name)

    def test_unknown_icon_raises(self):
        with self.assertRaises(KeyError):
            icons.mask("nope")

    def test_tk_image_and_cache(self):
        root = make_root()
        try:
            a = icons.get("ship", "#ffffff", 20)
            b = icons.get("ship", "#ffffff", 20)
            self.assertIs(a, b)
            self.assertEqual(a.width(), 20)
        finally:
            icons.clear_cache()
            root.destroy()


class SignOutCacheRegressionTests(unittest.TestCase):
    """After sign-out the app builds a brand-new tk.Tk; cached images must not leak."""

    def test_images_survive_a_new_root(self):
        first = make_root()
        icons.get("ship", "#ffffff", 20)
        assets.photo("logo_64.png")
        first.destroy()
        second = make_root()
        try:
            icon = icons.get("ship", "#ffffff", 20)
            logo = assets.photo("logo_64.png")
            tk.Label(second, image=icon).pack()      # would raise "pyimageN doesn't exist"
            tk.Label(second, image=logo).pack()
            second.update()
        finally:
            second.destroy()


class AssetTests(unittest.TestCase):
    def test_bundled_assets_exist(self):
        for name in ("logo.png", "logo_64.png", "logo_40.png", "app.ico", "login_hero.jpg"):
            self.assertTrue(assets.path(name).exists(), name)

    def test_logo_loads(self):
        root = make_root()
        try:
            img = assets.photo("logo_64.png")
            self.assertEqual((img.width(), img.height()), (64, 64))
        finally:
            assets.clear()
            root.destroy()


class SettingsTests(unittest.TestCase):
    def test_roundtrip(self):
        settings.set_value("theme", "dark")
        settings.set_value("lang", "ar")
        settings._state.update(theme="light", lang="en")
        loaded = settings.load()
        self.assertEqual((loaded["theme"], loaded["lang"]), ("dark", "ar"))
        settings.set_value("theme", "light")
        settings.set_value("lang", "en")

    def test_invalid_values_ignored(self):
        with open(settings._path(), "w", encoding="utf-8") as f:
            f.write('{"theme": "pink", "lang": "xx"}')
        loaded = settings.load()
        self.assertEqual((loaded["theme"], loaded["lang"]), ("light", "en"))

    def test_corrupt_file_falls_back(self):
        with open(settings._path(), "w", encoding="utf-8") as f:
            f.write("not json")
        self.assertEqual(settings.load()["lang"], "en")


class I18nTests(unittest.TestCase):
    def setUp(self):
        i18n._EXACT.clear()
        i18n._templates.clear()
        i18n._loaded = True
        i18n._EXACT.update({"Sign in": "تسجيل الدخول", "Ships": "السفن", "Status": "الحالة"})
        import re
        i18n._templates.append(
            (re.compile(r"^(?P<n>.+?) rows exported$"), "تم تصدير {n} صف")
        )
        i18n.reset_missing()

    def tearDown(self):
        i18n._loaded = False
        i18n._EXACT.clear()
        i18n._templates.clear()
        i18n.set_lang("en")

    def test_english_is_identity(self):
        i18n.set_lang("en")
        self.assertEqual(i18n.t("Sign in"), "Sign in")
        self.assertEqual(i18n.t("Hi {x}", x=3), "Hi 3")

    def test_arabic_exact_template_compound(self):
        i18n.set_lang("ar")
        self.assertEqual(i18n.t("Sign in"), "تسجيل الدخول")
        self.assertEqual(i18n.t("12 rows exported"), "تم تصدير 12 صف")
        self.assertEqual(i18n.t("Ships: Status"), "السفن: الحالة")
        self.assertEqual(i18n.t("Ships\nStatus"), "السفن\nالحالة")

    def test_unknown_is_returned_and_tracked(self):
        i18n.set_lang("ar")
        self.assertEqual(i18n.t("Totally new text"), "Totally new text")
        self.assertIn("Totally new text", i18n.missing())

    def test_non_strings_pass_through(self):
        i18n.set_lang("ar")
        self.assertEqual(i18n.t(5), 5)
        self.assertEqual(i18n.t(""), "")
        self.assertIsNone(i18n.t(None))

    def test_t_data_never_tracks(self):
        i18n.set_lang("ar")
        self.assertEqual(i18n.t_data("Ships"), "السفن")
        self.assertEqual(i18n.t_data("CMAU0001235"), "CMAU0001235")
        self.assertEqual(i18n.missing(), [])


class HookTests(unittest.TestCase):
    def setUp(self):
        self.root = make_root()
        hooks.install()
        i18n._loaded = True
        i18n._EXACT.clear()
        i18n._templates.clear()
        i18n._EXACT.update({"Save": "حفظ", "Active": "نشط"})

    def tearDown(self):
        i18n.set_lang("en")
        theme.set_mode("light")
        i18n._loaded = False
        i18n._EXACT.clear()
        self.root.destroy()

    def test_hardcoded_colour_follows_dark_theme(self):
        theme.set_mode("dark")
        label = tk.Label(self.root, text="x", bg="#ffffff", fg="#1f2937")
        self.assertEqual(label.cget("bg"), theme.DARK["surface"])
        self.assertEqual(label.cget("fg"), theme.DARK["text"])
        label.configure(bg="#eef2f7")
        self.assertEqual(label.cget("bg"), theme.DARK["bg"])

    def test_white_text_stays_white_in_dark_theme(self):
        theme.set_mode("dark")
        label = tk.Label(self.root, text="x", bg="#0b2545", fg="#ffffff")
        self.assertEqual(label.cget("fg"), "#ffffff")
        # ...while a white *background* still becomes the dark surface colour
        self.assertEqual(tk.Frame(self.root, bg="#ffffff").cget("bg"), theme.DARK["surface"])

    def test_label_and_button_translate(self):
        i18n.set_lang("ar")
        lab = ttk.Label(self.root, text="Save")
        btn = tk.Button(self.root, text="Save")
        self.assertEqual(lab.cget("text"), "حفظ")
        self.assertEqual(btn.cget("text"), "حفظ")
        lab.configure(text="Save")
        self.assertEqual(lab.cget("text"), "حفظ")

    def test_entry_text_is_not_translated(self):
        i18n.set_lang("ar")
        var = tk.StringVar(value="Save")
        entry = ttk.Entry(self.root, textvariable=var)
        self.assertEqual(entry.get(), "Save")

    def test_treeview_headings_and_cells(self):
        i18n.set_lang("ar")
        tree = ttk.Treeview(self.root, columns=("a", "b"), show="headings")
        tree.heading("a", text="Save")
        tree.insert("", "end", iid="r1", values=("IMO123", "Active"))
        self.assertEqual(tree.heading("a", "text"), "حفظ")
        self.assertEqual(tree.item("r1", "values"), ("IMO123", "نشط"))

    def test_notebook_tab_text(self):
        i18n.set_lang("ar")
        nb = ttk.Notebook(self.root)
        fr = ttk.Frame(nb)
        nb.add(fr, text="Save")
        self.assertEqual(nb.tab(fr, "text"), "حفظ")

    def test_pack_side_mirrors_in_rtl_only(self):
        a = ttk.Label(self.root, text="a")
        a.pack(side="left", padx=(1, 9))
        self.assertEqual(a.pack_info()["side"], "left")
        i18n.set_lang("ar")
        b = ttk.Label(self.root, text="b")
        b.pack(side="left", padx=(1, 9))
        self.assertEqual(b.pack_info()["side"], "right")
        self.assertEqual(tuple(int(float(str(x))) for x in b.pack_info()["padx"]), (9, 1))

    def test_grid_sticky_mirrors_in_rtl(self):
        i18n.set_lang("ar")
        w = ttk.Label(self.root, text="x")
        w.grid(row=0, column=0, sticky="w")
        self.assertEqual(w.grid_info()["sticky"], "e")

    def test_label_anchor_defaults_right_in_rtl(self):
        i18n.set_lang("ar")
        lab = ttk.Label(self.root, text="Save")
        self.assertEqual(str(lab.cget("anchor")), "e")


if __name__ == "__main__":
    unittest.main()
