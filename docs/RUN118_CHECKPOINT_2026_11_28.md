# Run 118 development checkpoint — November 28, 2026

## Completed result

Run 118 completed at 23:00:13 UTC / 6:00:13 PM America/Detroit with 37 successful jobs, three failed jobs and one cancelled job. Installed Safari, the selected Intel Mac Firefox spreadsheet job and the aggregate gate failed. Apple Silicon was cancelled near its unchanged 35-minute job limit. Both products remain NO-GO. The failed-test emails remain unresolved.

[Run 118](https://github.com/panelreply-business/panelreply-demo/actions/runs/46196504724), attempt 1, began at 22:24:33 UTC. Its development head is `489d4611ec8a3d2e16fabe40fac2d2f68ab85f5c` on `feature/interactive-dual-product-site`. PR8 remains a draft. Main remains `c6152b38ae2e3a824e6a81199aa0d757d47a19ae`.

| Source binding | Verified value |
|---|---|
| Published development head | `489d4611ec8a3d2e16fabe40fac2d2f68ab85f5c` |
| Actual tested merge | `6f534abde2198ed3d974bc2e0a41cc34841fc47c` |
| Tested Git tree | `4e2c428c6e71afbdb64e8c8bcf6c02bf9216710a` |
| Executable manifest | `5c15a45c50890f50818080a87cf14f4e5868c8b8ef9c5ea64b8e7ce972355dea` |
| Manifest entries | 230 |

Independent readers compared all 230 manifest paths with the published Git objects. The observed native, selected-browser, Windows and OCR reports retain this source. The merge parents are the unchanged main head and the published development head. These bindings establish which source ran. They do not establish product acceptance.

The final inventory contains 51 artifacts, 36 release archives, 44 reports and 28 platform keys. Independent and root recounts agree on the following ledger totals.

| Measure | Verified result |
|---|---:|
| Product PASS rows | 32,312 |
| Product FAIL rows | 1 |
| Product NOT_RUN rows | 6 |
| Distinct product cases | 9,440 |
| Generated distinct cases | 7,467 |
| Distinct cases not marked generated | 1,973 |
| Cases passing on every observed platform | 9,433 |
| Cases with any passing observation | 9,434 |
| Unresolved cases | 7 |
| Harness PASS rows excluded | 529 |
| Observations before deduplication | 40,001 |
| Duplicate observations excluded | 7,153 |

| Product scope | PASS | FAIL | NOT_RUN |
|---|---:|---:|---:|
| Callback | 14,078 | 0 | 3 |
| Spreadsheet | 15,919 | 1 | 3 |
| Shared, counted once | 2,315 | 0 | 0 |

The 32,319 product ledger rows include six methods that did not execute. The 63 requirements comprise 49 automated PASS, two automated FAIL, two automated BLOCKED, three automated NOT_TESTED and seven manual NOT_TESTED. The active goal remains 10,000 meaningful cases with required platform evidence. Full-goal achievement remains false.

Apple Silicon's absent WebKit reports account for 122 missing current execution rows: 83 callback, 12 spreadsheet and 27 shared. They receive no status or credit. The root reader compared exact prior/current ledger keys and retained the original Safari NOT_RUN rows and Firefox FAIL. The independent verifier records its initial audit-only assumption that a present Apple Silicon archive contained the full historical report catalog. It corrected that assumption using the actual seven-member archive. No CI or product test was rerun to produce this recount.

Sources: [final API inventory](evidence/run118-final-api-metadata.json), [independent completed-run verification](evidence/run118-completed-independent-verification.json) and [root recount](evidence/run118-root-aggregate-recount.json).

## Installed Safari

The installed Safari job failed before creating a browser session. The original `webdriver.Remote` NEW_SESSION operation reached the unchanged 25-second urllib3 read bound. Both product reports classify the infrastructure failure as `NATIVE_SAFARI_UNAVAILABLE`. All six original product methods remain NOT_RUN. No file selection, product upload, screenshot or session identity was observed.

The installation before and after remains Safari 26.6, build `20624.4.5.18.1`, on Intel macOS 15.7.9 / `24G830`. A stable installation is separate from successful session establishment. All installer and provisioning steps were skipped.

The required 119 harness controls passed in 9.669 seconds. The later isolated control process recorded 32 PASS, one FAIL and one ERROR in 5.006 seconds. All 19 trace controls passed. Two existing transport controls failed:

| Existing control | Preserved outcome |
|---|---|
| Empty body and duplicate rejection | The duplicate request's `getresponse` raised `ConnectionResetError`, errno 54, rather than the expected `RemoteDisconnected` |
| Partial connection and unstarted-thread cleanup | The original `CLOSED` assertion received `UNCONFIRMED` |

The optional control step's API conclusion is success because it uses `continue-on-error`. Its actual process exit is one. The downstream transport/trace step correctly remained skipped because it checks the step outcome. No transport or trace artifact was created. The screenshot step found no screenshot files. The PTY record stopped at PRECHECK with `BASELINE_UPLOAD_UNCONFIRMED` and no commands.

No trace association, record framing, session correlation, file-selection route, grant or denial can be inferred from this run. Run 117's two original upload errors remain unresolved. Run 118's unexecuted cases do not replace them with passing outcomes.

Sources: [native verification](evidence/run118-safari-verification.json) and [independent native review](evidence/run118-native-independent-verification.json).

## Selected Intel Mac browser results

The WebKit callback suite passed all 18 original methods. Its 18 complete passive observations contain 414 events. The largest Python URL-assertion call was 1,753.950 ms.

The Firefox spreadsheet-manual suite passed 11 of 12 methods. The initial login in `test_spreadsheet_data_survives_fixed_entrypoint_restart` failed the original five-second URL assertion before project creation or restart. Its expected home was not observed by that assertion. The report retains FAIL and no infrastructure errors. Thirteen complete login observations contain 298 events.

The failing observation records 4,787.344 ms between the login POST route handler returning and the response-header callback. The Python URL-assertion call lasted 5,011.251 ms. Login response headers arrived at 6,502.436 ms, the workspace response body finished at 6,706.823 ms, and the assertion raised at 6,727.360 ms. There is no workspace main-frame navigation callback in that observation.

Using assertion entry plus 5,000 ms as a nominal deadline leaves 213.673 ms at the login response headers and 9.286 ms at workspace body completion. This is explanatory arithmetic. It is not an observation of Playwright's internal timer. The later twelve successful login observations show 195.668–283.017 ms between POST route return and headers. They do not isolate why the first login was slow.

The existing metadata does not measure browser resource timing, server admission or scrypt duration. Original product methods, password settings, request count and the five-second assertion are unchanged. No production login repair is claimed.

Sources: [Firefox verification](evidence/run118-spreadsheet-manual-firefox-verification.json) and [WebKit callback verification](evidence/run118-callback-webkit-verification.json).

## Apple Silicon cancellation

The Apple Silicon job's seven completed reports contain 7,285 product PASS and 112 harness PASS. Node contributes 7,041 product cases. Chromium and Firefox each retain the original 92 portable, 18 callback and 12 spreadsheet methods. All seven reports bind to the tested merge, tree and 230-file manifest, with clean source before and after their suites.

The three WebKit reports are absent. The log contains 20 complete WebKit `ok` lines, but those lines add no product credit. The last is `test_callback_status_is_a_sample_label_and_does_not_book` at 22:32:12.724685 UTC. The next output establishing cancellation is at 22:59:48.929802 UTC, about 27 minutes 36 seconds later. No failing assertion or traceback identifies the blocked call. Both always-run artifact uploads succeeded after cancellation.

The runner processes browsers and suites sequentially. It writes a suite's JSON only after the suite and final source check return. A stall in the portable WebKit suite therefore leaves its report absent and prevents normal progression to the two selected WebKit suites. In the source, `EvidenceResult.addSuccess` prints `ok` before its in-memory PASS update, then `stopTest` records metadata. The next method in normal order is `test_conflicting_zip_codes_require_clarification`, whose fresh setup creates a context, registers routing, creates a page, sets the existing timeout and navigates. The log does not establish that this method or any of those calls began.

The existing five-second page timeout is not a whole-case watchdog. The evidence supports a bounded stage-observation proposal around existing calls. It does not yet support a production repair, a new timeout, a retry or attribution to a particular browser call. [Apple Silicon verification](evidence/run118-apple-silicon-verification.json).

## Windows component and SQLite observations

The ordinary Windows component passed its original 15 cases, comprising 13 production-binary cases and two instrumented probe cases. The exact-source build manifest, three binary/project hashes, configured toolchain, dependency checksum, 75 journal records and output digests match. Rejected-root identities remain unchanged. Empty-DACL fixture cleanup, callback-lease cleanup and fixture removal are confirmed. These component checks receive zero product credit.

The new SQLite observer began only after all five prerequisite steps succeeded and the ordinary component evidence uploaded. Its separate diagnostic artifact records all eight scenarios and 72 phases, with no infrastructure errors. Verification binds the same source and native build, the original 15 native and 19 output-control identities, all phase and summary journal records, recovery fingerprints, 128 token observations across 16 closed children, fixture removal and both final output descriptors closed. The 278,757-byte journal matches its recorded hash.

The observation retains 20 `WRONG_OWNER` inspection outcomes and 18 accepted inspections. These are repeated inspection observations, not 38 distinct files or product tests. Every rejected observation has an owner different from the Node user, matching the Node default owner, and an unprotected DACL. Accepted main-file observations concern files precreated by the component. SQLite-created journal, WAL and SHM files still reject after forced termination in those scenarios. All 16 child primary tokens were elevated and their default owner differed from their user.

Collection is complete. Adapter acceptance remains `NOT_ESTABLISHED`, `releaseCredit=false` and `productPassing=0`. The observation does not authorize a looser owner/DACL policy or Windows application integration. TokenDefaultDacl, SQLite compile options, standard-user acceptance, the full temporary-file/backup/VACUUM/checkpoint/sidecar boundary, reparse/substitution cases and persistent restore publication remain unmeasured.

Sources: [component verification](evidence/run118-windows-independent-verification.json), [SQLite verification](evidence/run118-windows-sqlite-independent-verification.json) and [reviewed observer scope](WINDOWS_SQLITE_CI_OBSERVATION_2026_11_28.md).

## OCR isolation

Both Ubuntu jobs passed all 17 supervisor controls with actual kernel child enumeration. Ubuntu 26 passed the original six native isolation checks. All 15 existing signal-zero process probes report strict ABSENT / ENOENT. The observer added no probes, waits or retries.

Ubuntu 24 remains BLOCKED with zero native isolation cases. The observer exited two without a signal, and the readiness command exited one without a signal. It retained the same 61-byte `bwrap` RTM_NEWADDR denial. Classification remains `worker_startup_cause_unconfirmed`, with `confirmedExternalBlocker=false`. There was no privileged retry or alternate execution path.

Source, dependency, original native case names, supervisor implementation and existing classifications remain bound and unchanged. These checks receive zero product credit. [OCR verification](evidence/run118-ocr-independent-verification.json).

## Reviewed followup source

The combined followup changes four executable paths out of 230. The other 226 paths, including the workflow, original product methods, application/authentication code and accounting, are byte-identical to the Run 118 development head. Its executable manifest is `f213a6ec7970d83fe1e5b098867056fc055ac84ea793e412994d74b086aec31f`. Both source candidates received independent review before integration. CI acceptance of these changes remains pending and is separate from the completed Run 118 evidence above.

The loopback repair gives the worker ownership of accepted-socket and listener close, drains only an authenticated duplicate request's already bounded declared body, and retains uncertainty after any failed close attempt. Duplicate-body rejection, original assertions, five-second request deadline, two-second join, server limit and body/request bounds remain intact. The original 15 transport methods are unchanged. One local run passed 40 controls: those 15, the 19 trace controls and six lifecycle additions. This addresses source-level socket ownership and drain risks. The exact Run 118 kernel failure mechanism and native Mac acceptance remain unproven. [Design](safari-loopback-lifecycle.md), [verification](evidence/safari-loopback-lifecycle-verification-2026-11-28.json) and [independent review](evidence/safari-loopback-lifecycle-independent-review-2026-11-28.json).

The selected-login observer copies eight allowlisted relative values from cached Playwright request timing at existing response and completion callbacks. It captures only the first login POST and workspace GET, with at most four snapshots per existing observation. It preserves missing, invalid, unavailable and ambiguous states. It performs no new browser call, request, wait, assertion or retry. The original 13 observer controls are unchanged. One local run passed 19 controls, including six additions. One saved-report compatibility comparison retained the original Firefox 11 PASS / one FAIL, normalized rows and complete aggregate exactly, with zero added product or harness credit. Cached finished timing may contain an SDK fallback and cannot by itself prove first-byte time. The browser and Python clocks are not aligned. [Design](selected-login-resource-timing.md), [verification](evidence/selected-login-resource-timing-verification-2026-11-28.json) and [independent review](evidence/selected-login-resource-timing-independent-review-2026-11-28.json).

Root verified the final four-path source set, all 230 executable hashes, preservation of the original control methods, both saved control logs and the saved-report comparison. Integration ran no extra product, native or browser tests. [Combined root review](evidence/run118-followup-combined-root-review-2026-11-28.json).

## Continuation

Publish the reviewed followup to the approved development branch and inspect its actual CI results. Keep native Safari startup/upload failure, the selected Firefox login delay and the Apple Silicon WebKit stall open until evidence establishes a repair. The bounded Apple Silicon stage-observation proposal is separate from this four-file followup and must not delay its publication.

The failed-test emails have not been cleared. December 7 remains the priority. Both products remain NO-GO. Preserve the original product tests, platform requirements and accounting. The active portfolio goal remains 10,000 meaningful cases with platform evidence. No observer, control or repeated execution earns extra product-case credit.

Continue on the approved development branch. Keep PR8 draft, main unchanged and the previously observed Render services owner-suspended. No merge, deployment, service resume, provider activation, spending, customer-data access or external contact is included. The existing daily continuation schedule remains unchanged.
