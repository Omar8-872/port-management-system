"""Part 3 tests: application shell (navigation, sidebar, theme/language rebuild)."""
from __future__ import annotations

import os
import tempfile
import tkinter as tk
import unittest
from tkinter import ttk
from unittest import mock

import ui
from main import PortManagementApp
from modules.auth.models import Session
from modules.customs.views import InspectDialog
from ui import i18n, tables, theme
from ui.shell import SIDEBAR_COLLAPSED_W, SIDEBAR_W, Page, Shell


def _isolated_env(**extra):
    """Keep the tests away from the user's saved theme/language."""
    folder = tempfile.TemporaryDirectory()
    env = {"PORT_SETTINGS_FILE": os.path.join(folder.name, "settings.json"), **extra}
    return folder, mock.patch.dict(os.environ, env)


class FakeView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.refreshed = 0

    def refresh(self):
        self.refreshed += 1


class ShellTests(unittest.TestCase):
    def setUp(self):
        folder, env = _isolated_env()
        self.addCleanup(folder.cleanup)
        env.start()
        self.addCleanup(env.stop)
        try:
            self.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display available")
        self.addCleanup(self.root.destroy)
        ui.init(self.root)
        self.root.withdraw()

    def make_shell(self, **kw):
        pages = [Page(k, k.title(), "ship", FakeView) for k in ("one", "two", "three")]
        options = dict(username="manager", role_label="Admin", read_only=False,
                       on_logout=lambda: None, on_toggle_theme=lambda: None,
                       on_toggle_lang=lambda: None)
        options.update(kw)
        shell = Shell(self.root, pages, **options)
        shell.pack()
        return shell

    def view(self, shell, key):
        return shell.view(key)._view

    def active(self, shell):
        return [key for key, item in shell._nav.items() if item.active]

    def test_first_page_is_shown_and_others_are_not_built(self):
        shell = self.make_shell()
        self.assertEqual(shell.current_key, "one")
        self.assertEqual(self.active(shell), ["one"])
        self.assertIsNone(shell.view("two"))

    def test_show_switches_page_and_highlight(self):
        shell = self.make_shell()
        shell.show("two")
        self.assertEqual(shell.current_key, "two")
        self.assertEqual(self.active(shell), ["two"])
        self.assertEqual(shell.page_title.cget("text"), "Two")

    def test_page_refreshes_on_revisit_and_f5_only(self):
        shell = self.make_shell()
        self.assertEqual(self.view(shell, "one").refreshed, 0)
        shell.show("two")
        shell.show("one")
        self.assertEqual(self.view(shell, "one").refreshed, 1)
        shell.refresh_current()
        self.assertEqual(self.view(shell, "one").refreshed, 2)

    def test_show_index_ignores_out_of_range(self):
        shell = self.make_shell()
        shell.show_index(2)
        self.assertEqual(shell.current_key, "three")
        shell.show_index(7)
        shell.show_index(-1)
        self.assertEqual(shell.current_key, "three")

    def test_show_next_wraps_both_ways(self):
        shell = self.make_shell()
        shell.show_next(-1)
        self.assertEqual(shell.current_key, "three")
        shell.show_next(1)
        self.assertEqual(shell.current_key, "one")

    def test_sidebar_collapses_and_expands(self):
        shell = self.make_shell()
        shell.toggle_sidebar()
        self.assertEqual(int(shell.sidebar.cget("width")), SIDEBAR_COLLAPSED_W)
        self.assertTrue(all(item.collapsed for item in shell._nav.values()))
        shell.toggle_sidebar()
        self.assertEqual(int(shell.sidebar.cget("width")), SIDEBAR_W)
        self.assertFalse(any(item.collapsed for item in shell._nav.values()))

    def test_start_page_and_collapsed_state_are_restored(self):
        shell = self.make_shell(start_key="two", collapsed=True)
        self.assertEqual(shell.current_key, "two")
        self.assertEqual(int(shell.sidebar.cget("width")), SIDEBAR_COLLAPSED_W)

    def test_status_bar_reflects_role(self):
        shell = self.make_shell(read_only=True)
        self.assertEqual(shell.status_var.get(),
                         i18n.t("Read-only access: viewing and filtering only."))


class AppRebuildTests(unittest.TestCase):
    def setUp(self):
        folder, env = _isolated_env(PORT_ROLE="admin")
        self.addCleanup(folder.cleanup)
        env.start()
        self.addCleanup(env.stop)
        Session.reset()
        self.addCleanup(Session.reset)
        self.addCleanup(i18n.set_lang, "en")
        self.addCleanup(theme.set_mode, "light")
        try:
            self.app = PortManagementApp()
        except tk.TclError:
            raise unittest.SkipTest("no display available")
        self.addCleanup(self.app.destroy)

    def test_every_page_builds(self):
        for page in self.app.shell.pages:
            self.app.shell.show(page.key)
            self.app.update_idletasks()
            self.assertEqual(self.app.shell.current_key, page.key)

    def test_theme_toggle_keeps_page_sidebar_and_services(self):
        service = self.app.storage_service
        self.app.shell.show("customs")
        self.app.shell.toggle_sidebar()
        self.app.toggle_theme()
        self.assertEqual(theme.mode(), "dark")
        self.assertEqual(self.app.shell.current_key, "customs")
        self.assertTrue(self.app.shell.collapsed)
        self.assertIs(self.app.storage_service, service)

    def test_language_toggle_keeps_page(self):
        self.app.shell.show("reports")
        self.app.toggle_language()
        self.assertTrue(i18n.is_rtl())
        self.assertEqual(self.app.shell.current_key, "reports")
        self.app.toggle_language()
        self.assertFalse(i18n.is_rtl())

    def test_dark_mode_alternate_rows_are_not_white(self):
        self.app.toggle_theme()
        self.app.shell.show("ships")
        view = self.app.shell.view("ships")._view
        for tree in (view._ship_tree, view._container_tree, view._assignment_tree):
            self.assertEqual(str(tree.tag_configure("odd", "background")),
                             theme.DARK["surface_alt"])

    def test_typed_values_and_tab_survive_theme_and_language(self):
        self.app.shell.show("delivery")
        self.app.shell.view("delivery")._view._truck_var.set("TRK-7")
        self.app.shell.show("ships")
        view = self.app.shell.view("ships")._view
        view._notebook.select(1)
        view._search.set("CMA")
        view._type_filter.set(view._type_filter.get())
        for toggle in (self.app.toggle_theme, self.app.toggle_language):
            toggle()
            self.assertEqual(self.app.shell.current_key, "ships")
            view = self.app.shell.view("ships")._view
            self.assertEqual(view._search.get(), "CMA")
            self.assertEqual(view._notebook.index(view._notebook.select()), 1)
            delivery = self.app.shell.view("delivery")._view
            self.assertEqual(delivery._truck_var.get(), "TRK-7")

    def test_filter_keeps_working_after_switching_language(self):
        self.app.shell.show("ships")
        view = self.app.shell.view("ships")._view
        combo_values = [i18n.t(v) for v in ("All types", "20 ft Standard", "40 ft Standard", "Reefer")]
        view._type_filter.set(combo_values[3])
        view._refresh_containers()
        rows = len(view._container_tree.get_children())
        self.app.toggle_language()
        view = self.app.shell.view("ships")._view
        self.assertEqual(view._type_filter.get(), i18n.t("Reefer"))
        self.assertEqual(len(view._container_tree.get_children()), rows)

    def test_inspection_dialog_reports_what_was_ticked(self):
        dialog = InspectDialog(self.app, "CNT-101", hazardous=False)
        dialog.docs.set(True)
        dialog.confirm()
        self.assertEqual((dialog.result.docs, dialog.result.seal, dialog.result.prohibited),
                         (True, False, False))

    def test_check_and_radio_buttons_can_be_created_in_arabic(self):
        self.app.toggle_language()
        ttk.Checkbutton(self.app, text="Seal is intact")
        ttk.Radiobutton(self.app, text="Seal is intact")

    def test_dashboard_is_the_start_page(self):
        self.assertEqual(self.app.shell.current_key, "dashboard")
        view = self.app.shell.view("dashboard")._view
        self.assertTrue(view.status_chart.find_all())

    def test_sort_order_survives_refresh_and_export_matches(self):
        self.app.shell.show("ships")
        view = self.app.shell.view("ships")._view
        tree = view._container_tree
        tables.set_sort(tree, "container_id", True)
        view._refresh_containers()
        self.app.update_idletasks()
        ids = [tree.set(item, "container_id") for item in tree.get_children()]
        self.assertEqual(ids, sorted(ids, reverse=True))
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "c.csv")
            self.assertEqual(tables.export(tree, path), len(ids))

    def test_module_status_goes_to_the_single_status_bar(self):
        self.app.shell.show("storage")
        view = self.app.shell.view("storage")._view
        self.assertEqual(view._status_label.winfo_manager(), "")
        view._set_status("Boom", error=True)
        self.assertEqual(self.app.shell.status_var.get(), i18n.t("Boom"))
        self.assertEqual(str(self.app.shell.status_label.cget("fg")), theme.c("danger"))

    def test_toolbar_buttons_have_icons(self):
        self.app.shell.show("delivery")
        button = self.app.shell.view("delivery")._view._create_button
        self.assertTrue(button.cget("image"))

    def test_dark_mode_card_numbers_are_readable(self):
        self.app.toggle_theme()
        self.app.shell.show("storage")
        colour = ttk.Style(self.app).lookup("MetricValue.TLabel", "foreground")
        self.assertEqual(str(colour), theme.DARK["text_strong"])


if __name__ == "__main__":
    unittest.main()
