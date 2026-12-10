# Run 153 checkpoint — December 10, 2026 America/Detroit

## December 10, 2026 America/Detroit — Run 153 and narrow-screen reflow candidate

[Run 153](https://github.com/panelreply-business/panelreply-demo/actions/runs/48457722822), completed December 9 local time, tested development head `ce584d91e2c709d3860b07ba46784aa774e4ddd4`, actual merge `27e6c590de6e6bf7f20f24a599f90615696bb0dc`, matching tree `22fc34a87adff86fc5be2fde6a3ea5998258d110`, executable manifest `2a0d30f95ff55a25941fbc8865872dc75454a22a0ffdeec543dd12543e9d9465`. All 41 jobs enumerated: 37 success and four failure. Downloaded aggregate recount: 32,673 product PASS, two FAIL, two ERROR; 9,571 distinct product cases including 7,467 generated; 529 harness PASS and 7,188 duplicate observations excluded. Callback 14,197 PASS/two FAIL; spreadsheet 15,933 PASS/two ERROR; shared 2,543 PASS counted once. Automated gates 51 PASS, five FAIL; seven manual NOT_TESTED. ARM succeeded. Main scheduled Run 154 succeeded separately. Numeric target 10,000 reached; full goal false; 20,000 not activated.

Selected Ubuntu spreadsheet Chromium, Firefox and bundled WebKit now pass. Native Safari retains two original upload errors. Callback Firefox and WebKit still fail the 320px large-text form test (document/body 325 vs maximum 321). Failure geometry identifies overflowing navigation text and statistic cards. Source-derived reduced Chromium 144 fixture at 30px root font demonstrated internal overflow at 320/360/380px. Two columns for callback navigation and statistics at the existing <=380px breakpoint eliminated internal overflow in all three reduced runs. This does not reproduce the exact full-page failure or establish a verified repair. Exact candidate CI required. No assertions, timeouts, control IDs or gates changed. Reduced checks add no product credit.

Render confirms callback owner service live on `ce584d91`, spreadsheet on older `e5b0d586`, with separate disks and auto-deploy disabled. Historical services remain suspended. No hosted login/password reset or workflow verification in this session. Both products NO_GO for customer release. Full local regression blocked by missing checkout, DNS restrictions and Node 22 instead of 24. Native Safari, physical devices, actual Excel, selected-host OCR and recovery remain open. No deployment, password changes, main merge or provider activation performed here. [Detailed checkpoint and next actions](RUN153_CHECKPOINT_2026_12_10.md).


## Evidence

- Source-bound aggregate artifact ID 16360717588, verified-release-test-summary-attempt-1. Downloaded ZIP SHA-256 `85407cf344882c3a981449f1cff28ccfe1f8b1aa74f89d903f8d946beb063b6d`. Aggregate generated 2026-12-10T02:48:16.485Z (December 9 9:48 PM EST), policy SHA-256 `1d44f761935bdd80d8fe1dde99add06e8e4e7d39912ce72d8f70fd65c2783216`.
- Independently counted 33,206 unique ID/platform rows, sum 40,394 observations, 47 report entries. 32,677 product rows and 529 harness rows. Distinct product IDs 9,571, of which 9,568 pass everywhere observed and 3 have unresolved outcomes.
- [Firefox callback](https://github.com/panelreply-business/panelreply-demo/actions/runs/48457722822/job/148849961518), [WebKit callback](https://github.com/panelreply-business/panelreply-demo/actions/runs/48457722822/job/148849961331), [native Safari](https://github.com/panelreply-business/panelreply-demo/actions/runs/48457722822/job/148849961163), [aggregate gate](https://github.com/panelreply-business/panelreply-demo/actions/runs/48457722822/job/148855539879) are the four failed jobs. Five automated gate failures: client-linux-firefox, client-linux-webkit, callback-program-linux-firefox, callback-program-linux-webkit, spreadsheet-program-darwin-x86_64-safari. No gate changes.
- [ARM](https://github.com/panelreply-business/panelreply-demo/actions/runs/48457722822/job/148849961016) succeeded, including 18 callback and 12 spreadsheet journeys in its WebKit segment.
- [Spreadsheet Chromium](https://github.com/panelreply-business/panelreply-demo/actions/runs/48457722822/job/148849961468), [Firefox](https://github.com/panelreply-business/panelreply-demo/actions/runs/48457722822/job/148849961487), [WebKit](https://github.com/panelreply-business/panelreply-demo/actions/runs/48457722822/job/148849961408) all successful; original two native Safari methods still error.
- Main [Run 154](https://github.com/panelreply-business/panelreply-demo/actions/runs/48574567888) completed success on unchanged main; separate from the PR gate.

## Reduced navigation/statistics geometry

This reduced fixture used the current CSS grid track count, padding, label text, font sizes and flex/grid rules, without the rest of the application. Chromium 144.0.7559.96, Debian 13, 30px root font. Browser document and body width already equaled viewport in both variants; this is not reproduction of the exact full-page Firefox/WebKit failure.

| viewport | original navigation client / scroll | candidate | original Contacted card client / scroll | candidate |
|---|---:|---:|---:|---:|
| 320 | 294 / 305 | 294 / 294 | 69 / 99 | 143 / 143 |
| 360 | 334 / 340 | 334 / 334 | 79 / 99 | 163 / 163 |
| 380 | 354 / 357 | 354 / 354 | 84 / 99 | 173 / 173 |

All eight buttons/links and four stats labels were retained. Source candidate changes only callback grid columns at max-width 380; desktop and spreadsheet remain unchanged. The existing test geometry and failure remain in place. Next: inspect fresh CI against the candidate; if original test still fails, use unchanged failure geometry to isolate remaining source, not a blanket overflow hide.

## Deployment and operating boundaries

No hosting state changes performed in this run. Both legacy services remain suspended in Render, both owner services remain unsuspended. Callback packaging was separately published and deployed by another session; password reset state is not verified. Do not claim owner credentials changed, native OCR isolation accepted on Render, or hosted acceptance. Do not redeploy before matching regressions or merge main. Continue original Safari investigation only on demonstrated evidence; preserve the original native test methods, security gates and notification behavior. No customer release or provider activation. No new credit from repeated cases or reduced fixture. Fresh complete local verification unavailable (checkout missing, DNS blocked, Node22 instead of 24). December 20 and December 31 remain review/target dates, not automatic release permissions.
