"""Synthetic provider choice and calendar-file booking; no external calendar writes."""
import datetime
import unittest
from playwright.sync_api import expect
from product_browser_test import SelectedProductHarness
from workspace_browser_test import PrivateWorkspaceBrowserTests, ROOT

class CalendarBrowserTests(SelectedProductHarness, PrivateWorkspaceBrowserTests):
    product_id = "callback"
    product_label = "PanelReply Callback"
    server_entry = "callback-server.cjs"
    home_path = "/"

    def test_choose_calendar_and_export_without_claiming_confirmation(self):
        self.login()
        self.page.locator("#nav-profile").click()
        self.page.locator("#calendar-link").click()
        expect(self.page).to_have_title("Calendar booking · PanelReply Callback")
        expect(self.page.locator("#calendar-provider")).to_be_enabled()
        self.assertEqual(self.page.locator("#calendar-provider option").count(), 3)
        self.page.locator("#calendar-provider").select_option("google")
        expect(self.page.locator("#calendar-capability")).to_contain_text("needs operator setup")
        expect(self.page.locator("#calendar-connect")).to_be_disabled()
        self.page.locator("#calendar-provider").select_option("ics")
        self.page.locator("#rule-timeZone").fill("UTC")
        self.page.locator("#rule-minNoticeMinutes").fill("0")
        for box in self.page.locator("#calendar-days input").all():
            box.check()
        with self.page.expect_response(lambda r: r.url == self.origin + "/api/calendar/settings") as saved:
            self.page.get_by_role("button", name="Save calendar settings", exact=True).click()
        self.assertEqual(saved.value.status, 200, saved.value.text())
        expect(self.page.locator("#calendar-status")).to_contain_text("Calendar file export selected")
        self.page.locator("#booking-title").fill("Synthetic electrical service visit")
        day = (datetime.datetime.now(datetime.timezone.utc).date() + datetime.timedelta(days=1)).isoformat()
        self.page.locator("#booking-date").fill(day)
        self.page.locator("#booking-times").click()
        expect(self.page.locator("#booking-zone")).to_contain_text("has not been checked")
        self.page.locator("#booking-slot").select_option(index=1)
        self.page.locator("#booking-submit").click()
        expect(self.page.locator("#booking-status")).to_contain_text("Calendar file prepared")
        expect(self.page.locator("#booking-list")).to_contain_text("not confirmed")
        with self.page.expect_download() as pending:
            self.page.get_by_role("link", name="Download calendar file").click()
        download = pending.value
        with open(download.path(), "r", encoding="utf-8") as file:
            content = file.read()
        self.assertIn("STATUS:TENTATIVE", content)
        self.assertIn("Synthetic electrical service visit", content)
        self.page.reload()
        expect(self.page.locator("#booking-list")).to_contain_text("Synthetic electrical service visit")
        for width in [320, 768, 1440]:
            self.page.set_viewport_size({"width": width, "height": 1000})
            self.assert_no_overflow()
        self.page.evaluate("window.scrollTo(0, 0)")
        self.page.screenshot(path=str(ROOT / "calendar-booking-preview.png"), full_page=True)
        self.assertEqual(self.page_errors, [])

    def tearDown(self):
        try:
            self.page.evaluate("window.scrollTo(0, 0)")
            self.page.screenshot(path=str(ROOT / "calendar-booking-preview.png"), full_page=True)
        finally:
            super().tearDown()

if __name__ == "__main__":
    suite = unittest.TestSuite([CalendarBrowserTests("test_choose_calendar_and_export_without_claiming_confirmation")])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
