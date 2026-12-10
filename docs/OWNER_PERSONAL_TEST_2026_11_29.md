# Dom's personal PanelReply test

Prepared November 29, 2026, America/Detroit.

## Current result and access

Dom requested repair of the remaining failures and personal testing. The next missing input is his testing device: iPhone, Windows computer, Mac, or more than one device.

Published development source: `65bac51775815c4327afc98887ceed9a2059511f`. The recovered checkout at `/workspace/scratch/ccb4c54d2efe/panelreply-current` also preserves local Run 121 documentation commit `94cd3f75957e98b689738a28fb8338263a17c737`, with identical executable source. Node 24.22.3 is available through `CODEX_PRIMARY_RUNTIME_NODE` in this session. Recheck those paths and runtime in future environments.

Both fixed product entrypoints initialized separate synthetic directories and owners, started, and returned healthy product identities. This was temporary local verification. The cloud browser could not reach the local listener. Its subsequent error-page observation was rejected by browser URL policy. No alternate browser surface or public tunnel was attempted. The temporary server session was stopped. No working personal test link has been delivered.

Both Render services remain owner-suspended, with automatic deployment and previews off. They track `main` and contain historical demos. Resuming them would not expose these separate programs. A phone-accessible hosted test needs an access and storage setup under the existing deployment approval boundary. Do not present localhost addresses as links that work on another device.

## Focused verification

This command ran once on the unchanged current executable source with Node 24.22.3:

```bash
node --test tests/product-config.test.cjs tests/product-boundaries.test.cjs tests/panel-api.test.cjs tests/panel-xlsx.test.cjs tests/callback-tasks-api.test.cjs
```

Result: 205 PASS, zero FAIL, zero skipped, exit 0. Node reported 4,752.028632 ms. Scope: configuration, product separation, panel API/XLSX and callback scheduling API. These checks do not verify native Safari, actual Excel, physical devices, OCR quality or hosting, and add no new distinct-case credit.

[Execution log](evidence/owner-preflight-2026-11-29.log), SHA-256 `041e38d3c9e5ed00cb35df457531ca46865cbc4f80b7fa05465395b32d4e60c8`.

[Run 121](https://github.com/panelreply-business/panelreply-demo/actions/runs/46206833660) still has 39 successful jobs and two failed jobs. Native Safari fails two spreadsheet journeys. The aggregate gate fails because that Safari requirement remains unresolved. The selected native File rejects `arrayBuffer()` with `NotReadableError` before the application upload request. Independent source reviews found no demonstrated repair in application upload handling or the harness. The app already reports the unreadable file and permits reselection.

This is an automated native Safari failure. It does not establish that normal manual selection on Dom's Safari or iPhone will fail. A manual owner upload can help distinguish those paths. It is not a repair of the automated failure. No product code, test, workflow, assertion, timeout, gate or notification changed in this session.

## Spreadsheet test

Use the synthetic [complete.png](../tests/fixtures/panels/complete.png). Accepted images are PNG or JPEG, up to 2 MB each.

1. Sign in to the spreadsheet program. Create and save `Dom test 1`.
2. Choose the sample through the file picker. Select `Save image`. Confirm `Source image saved` and open the stored image.
3. If local extraction is available, select `Extract text`, then `Add candidates to parts`. Record an unavailable or failed extraction as observed.
4. Compare PN `DEMO-1001`, MAN `SAMPLE COMPONENTS` and DES `SYNTHETIC LABEL ALPHA` with the sample.
5. Change quantity to 2, correct a field, mark the row reviewed, and save.
6. Reload, sign out, sign back in, and reopen. Confirm the correction, quantity and image remain.
7. Export CSV and XLSX. Open both and compare the saved fields. Check a separate manual PN `00123` in XLSX for leading zeroes.
8. Make an unsaved edit, choose another project, select `Keep editing`, and confirm the draft remains.

For Safari, record the actual device, OS, browser version, selected file, displayed result, and whether the image survives reload. Cloud Chromium cannot verify physical iPhone Safari behavior.

## Callback test

1. Sign in to the callback program and open `Customer preview`.
2. Enter: `My name is Jamie Stone. My phone is 586-555-0101. I need an EV charger installed. ZIP 48315. Call me Monday after 4 pm. I need the work done Friday.`
3. Check each field. The callback window and requested work date must stay separate.
4. Save the request, then select `View saved request`.
5. Schedule a callback in `America/Detroit` and check its date/time in the queue.
6. Reschedule it, record a `No answer` test outcome, and create a follow-up.
7. Reload and sign in again. Confirm the request, schedule and history remain.

Normal startup covers intake, record keeping and scheduling. Live AI, calls, texts, emails and calendar booking remain inactive. Use synthetic details.

## Report a problem

Record the program, step, expected result, actual result, screenshot and device/browser. Send those details in the project conversation.

## Continuation

Confirm the owner's testing device and prepare its supported access path. Keep the existing Render services suspended. Continue evidence-supported Safari remediation on the existing development branch, preserving the December 7 priority and December 20/31 targets. Personal testing does not approve customer use or release. Preserve this documentation with the Run 121 checkpoint for the next justified source publication instead of triggering CI against unchanged source solely for another report.
