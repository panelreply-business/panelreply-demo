"""Callback activation journey with a simulated Responses transport; zero real API calls."""
import unittest
from playwright.sync_api import expect
from product_browser_test import SelectedProductHarness
from workspace_browser_test import PrivateWorkspaceBrowserTests, ROOT


class CallbackAiBrowserTests(SelectedProductHarness, PrivateWorkspaceBrowserTests):
    product_id = "callback"
    product_label = "PanelReply Callback"
    server_entry = "tests/fixtures/callback-ai-server.cjs"
    fixture_env = {"PANELREPLY_SYNTHETIC_ASSISTANT_TEST": "1"}
    home_path = "/"

    def say(self, message):
        self.page.locator("#customer-message").fill(message)
        with self.page.expect_response(lambda r: r.url.endswith("/api/preview") and r.request.method == "POST") as waiting:
            self.page.locator("#send-message").click()
        self.assertEqual(waiting.value.status, 200)
        expect(self.page.locator("#send-message")).to_be_enabled()
        return waiting.value.json()

    def test_assisted_callback_draft_review_save_and_reload(self):
        self.login()
        self.page.goto(self.origin + "/preview")
        expect(self.page.locator("#assistant-mode-status")).to_contain_text("Provider-assisted draft")
        result = self.say("I'm Jamie Stone. I need a 200-amp panel upgrade.")
        self.assertEqual(result["assistance"]["mode"], "external-provider")
        self.say("48315. Can you do Saturday?")
        self.say("My phone is 586-555-0101")
        self.say("Actually my phone is 586-555-0102")
        expect(self.page.locator("#preview-job")).to_have_value("200-amp panel upgrade")
        expect(self.page.locator("#preview-phone")).to_have_value("+15865550102")
        expect(self.page.locator("#preview-work-date")).to_have_value("Saturday")
        expect(self.page.locator("#conversation")).to_contain_text("No appointment is booked")
        self.assertEqual(self.api("GET", "/api/leads")["leads"], [])
        self.page.locator("#preview-permission").select_option("requested_callback")
        with self.page.expect_response(lambda r: r.url.endswith("/api/leads") and r.request.method == "POST") as saved:
            self.page.locator("#save-request").click()
        self.assertEqual(saved.value.status, 201)
        lead = saved.value.json()["lead"]
        expect(self.page.locator("#save-success")).to_be_visible()
        self.page.reload()
        expect(self.page.locator("#send-message")).to_be_enabled()
        self.assertEqual(self.api("GET", "/api/leads/" + lead["id"])["lead"], lead)
        for width in [320, 768, 1440]:
            self.page.set_viewport_size({"width": width, "height": 1000})
            self.assert_no_overflow()
        self.page.screenshot(path=str(ROOT / "callback-ai-simulated-preview.png"), full_page=True)
        self.assertEqual(self.page_errors, [])

    def tearDown(self):
        try:
            self.page.screenshot(path=str(ROOT / "callback-ai-simulated-preview.png"), full_page=True)
        finally:
            super().tearDown()


if __name__ == "__main__":
    suite = unittest.TestSuite([CallbackAiBrowserTests("test_assisted_callback_draft_review_save_and_reload")])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
