"""Synthetic Callback credential and chat-label acceptance. No live services."""
import datetime
import json
import subprocess
import unittest
from pathlib import Path
from playwright.sync_api import expect
from product_browser_test import SelectedProductHarness
from workspace_browser_test import PrivateWorkspaceBrowserTests, ROOT

class CredentialBrowserTests(SelectedProductHarness, PrivateWorkspaceBrowserTests):
    product_id = "callback"
    product_label = "PanelReply Callback"
    server_entry = "callback-server.cjs"
    home_path = "/"

    def test_enabled_answers_and_manually_reviewed_credentials(self):
        self.login()
        self.page.locator("#nav-profile").click()
        self.page.locator("#fact-services").fill("Test 1")
        expect(self.page.locator("#fact-badge-services")).to_have_text("Not enabled in chat")
        self.page.locator("#approve-services").check()
        expect(self.page.locator("#fact-badge-services")).to_have_text("Enabled in chat")
        self.page.get_by_role("button", name="Save business profile", exact=True).click()
        expect(self.page.locator("#profile-status")).to_contain_text("Business profile saved")
        self.page.reload()
        self.page.locator("#nav-profile").click()
        expect(self.page.locator("#fact-badge-services")).to_have_text("Enabled in chat")
        for width in [320, 768, 1440]:
            self.page.set_viewport_size({"width": width, "height": 1000})
            self.assert_no_overflow()
        self.page.locator("#credentials-link").click()
        expect(self.page).to_have_title("License and insurance · PanelReply Callback")
        for key, value in {
            "holder": "Example Electric", "number": "FIXTURE-L-123", "issuer": "Fixture licensing board",
            "jurisdiction": "Fixture state", "scope": "Electrical contracting", "expiresOn": "2099-01-01"
        }.items():
            self.page.locator("#license-" + key).fill(value)
        self.page.locator("#license-evidence").set_input_files({
            "name": "fixture.pdf", "mimeType": "application/pdf",
            "buffer": b"%PDF-1.7\nSynthetic evidence only\n%%EOF"
        })
        self.page.get_by_role("button", name="Submit for manual review", exact=True).first.click()
        expect(self.page.locator("#license-submission-status")).to_contain_text("Pending manual review")
        expect(self.page.locator("#credential-summary")).to_contain_text("Pending manual review")
        today = datetime.datetime.now(datetime.timezone.utc).date()
        decision = {
            "decision": "verified", "reviewer": "Synthetic reviewer", "checkedOn": today.isoformat(),
            "recheckOn": (today + datetime.timedelta(days=30)).isoformat(),
            "source": "Synthetic issuing authority checked directly", "publicSourceUrl": "https://example.test/license",
            "note": "Synthetic named holder and work scope confirmed.", "holderMatched": True, "scopeConfirmed": True
        }
        result = subprocess.run(
            ["node", "scripts/review-credentials.cjs", "review", "--data-dir", str(self.data_dir),
             "--username", self.username, "--kind", "license", "--version", "1"],
            cwd=ROOT, input=json.dumps(decision), capture_output=True, text=True, timeout=15
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.page.reload()
        expect(self.page.locator("#credential-summary")).to_contain_text("Electrical license · Checked by PanelReply")
        expect(self.page.locator("#credential-summary")).to_contain_text("Insurance · Not submitted")
        self.page.locator("#credential-summary summary").first.click()
        expect(self.page.locator("#credential-summary")).to_contain_text("FIXTURE-L-123")
        expect(self.page.locator("#credential-summary")).to_contain_text("Checked on: " + today.isoformat())
        for width in [320, 768, 1440]:
            self.page.set_viewport_size({"width": width, "height": 1000})
            self.assert_no_overflow()
        self.page.evaluate("window.scrollTo(0, 0)")
        self.page.screenshot(path=str(ROOT / "credential-review-preview.png"), full_page=True)
        self.page.goto(self.origin + "/preview")
        expect(self.page.locator("#credential-summary")).to_contain_text("Electrical license · Checked by PanelReply")
        self.assertEqual(self.page_errors, [])

if __name__ == "__main__":
    suite = unittest.TestSuite([CredentialBrowserTests("test_enabled_answers_and_manually_reviewed_credentials")])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
