# Run 120 development checkpoint — November 29, 2026 UTC

## Completed result

[Run 120](https://github.com/panelreply-business/panelreply-demo/actions/runs/46204204319), attempt 1, completed with 39 successful jobs and two failed jobs. The final API update is November 29 at 00:09:31 UTC, November 28 at 7:09:31 PM America/Detroit. Installed Safari and the aggregate gate failed. Every execution identity, observed outcome and observation count matches Run 119.

The remaining automated blocker is `spreadsheet-program-darwin-x86_64-safari`. The two original upload journeys retain ERROR after their original `File.arrayBuffer` calls reject with `NotReadableError`, code zero. Their waits end with `TimeoutException`. The existing aggregate gate carries that incomplete platform requirement. The failed-test emails remain unresolved. Both products remain NO-GO.

The new diagnostic source worked on the Mac runners. It narrowed the Safari log-association failure and recorded the full ordinary ARM WebKit stage sequence. Neither observation repairs the original uploads or explains the earlier Firefox delay or ARM stall.

## Published and tested source

The reviewed development push published [a373f22d0506262e314b7dc44a809827be982b17](https://github.com/panelreply-business/panelreply-demo/commit/a373f22d0506262e314b7dc44a809827be982b17) to `feature/interactive-dual-product-site`. All 51 file blobs and the full tree matched reviewed local commit `7124f801c0368fdf4575ac992d164ad9c206f59f`. The push used expected old head `4d8aadb806789444bd11ef961b5bc9ed29ef576a` without force. Fresh reads verified the branch, open draft PR8, sole parent and tree. Main remained `c6152b38ae2e3a824e6a81199aa0d757d47a19ae`.

| Binding | Verified value |
|---|---|
| Published head | `a373f22d0506262e314b7dc44a809827be982b17` |
| Actual tested merge | `c1cfb26b1bad4f93f5464e903f152bfcb29959d3` |
| Full Git tree | `a1650c3154c0411eca4b873778610c6dac3bdf3c` |
| Executable manifest | `776f3aa5e1f1132acbb7de03fafb2a396978bb392f7afc730fff22698b9383f6` |
| Executable paths | 232 |

Five existing executable paths changed and two were added. The other 225 existing executable paths remained unchanged. Component normalization, exact method comparisons and independent review preserve original product methods, assertions, actions, timeouts and accounting. The published changes contain diagnostic source and completed Run 119 evidence. [Publication receipt](evidence/diagnostic-followup-publication-receipt.json), [file manifest](evidence/diagnostic-followup-publication-manifest.json) and [combined review](evidence/run119-followup-combined-independent-review.json).

One initial publication-tool check expected a full commit object, while the tool returned only a SHA. It stopped before any branch update. A subsequently saved commit SHA was fetched and its tree and parent verified before the sole ref update. Preparing an unreferenced object did not trigger a second CI run.

## Accounting

Independent and root recounts agree. The inventory contains 54 artifacts, 36 release archives, 47 reports and 29 platform keys. The new ARM diagnostic is outside release aggregation.

| Measure | Verified result |
|---|---:|
| Product PASS executions | 32,439 |
| Product ERROR executions | 2 |
| Distinct product cases | 9,440 |
| Generated distinct cases | 7,467 |
| Cases not marked generated | 1,973 |
| Cases passing on every observed platform | 9,438 |
| Unresolved cases | 2 |
| Harness PASS executions excluded | 529 |
| Observations before deduplication | 40,123 |
| Unique execution rows | 32,970 |
| Duplicate observations excluded | 7,153 |

Callback has 14,164 PASS. Spreadsheet has 15,933 PASS and two ERROR. Shared scope has 2,342 PASS counted once. Requirements remain 55 automated PASS, one automated FAIL and seven manual NOT_TESTED. The numeric execution target is reached, while full-goal achievement and platform coverage remain false. The active target stays 10,000. The early 20,000 target is not activated.

Run 120 adds no execution identity, changed product outcome or new distinct case relative to Run 119. Historical failures, cancellations and missing evidence remain recorded in their original checkpoints. [Final API inventory](evidence/run120-final-api-metadata.json), [independent recount](evidence/run120-completed-independent-verification.json) and [root recount](evidence/run120-root-aggregate-recount.json).

## Installed Safari

All 119 required controls passed in 8.775 seconds. All 46 isolated controls passed in 0.588 seconds. Every expected source-defined ID appears once. The isolated set includes the original 40 controls and six association-metadata controls.

The original six product methods retain four PASS and two ERROR. Callback passes all three. Spreadsheet passes the manual correction/download method and retains the upload/recovery errors. The selected File read rejects before the application sends its upload request. Safari remains 26.6, build `20624.4.5.18.1`, on Intel macOS 15.7.9 / `24G830`. Update and provisioning steps remain skipped. Source and fixture observations are stable.

The separate transport process exits one and remains INCONCLUSIVE. Its preserved result includes `SERVER_STATE_UNCONFIRMED`. A successful optional step conclusion does not override that process exit or payload. The log trace remains UNAVAILABLE / `LOG_ASSOCIATION_MISSING`, and log contents remain unread.

The new filter metadata is OBSERVED with `scanComplete=true` and `COMPLETE_RECORD_SET`. The existing one-command capture completed with 123 stdout bytes. It contains three validated file records and zero records whose type field equals `REG`. Access counts apply only within REG records. The later access, candidate-path, device and inode stages were not reached. Their zeros are not separate findings of mismatch or absence.

This result is confined to the command's existing descriptor range 0–255. It does not identify the three records' types or names, establish a writer elsewhere, rule out descriptors outside the range, or prove logger lifetime. Record framing and own-session correlation remain UNESTABLISHED. Selection-command conclusion remains null. The early unavailable path still provides no native-service exit attestation. Capture-process reaping and metadata-descriptor cleanup are separate facts. [Native verification](evidence/run120-safari-verification.json) and [independent focused review](evidence/run120-safari-focused-independent-review.json).

## Apple Silicon and selected Mac suites

ARM produced all ten original release reports. Node contributes 7,041 product PASS and 112 excluded harness PASS. Each browser passes the original 92 portable, 18 callback and 12 spreadsheet methods. Total ARM product PASS is 7,407.

The optional stage artifact contains 1,504 lines: a header, 1,502 events and a terminal. The 113,704-byte stream binds the tested merge, tree, 232-file manifest and original 92-case order. It matches the ordinary boundary sequence, including all 42 Intake methods. The evaluated `PREPARED=1`, fixed workflow expression and preparation receipt support admission. The helper's own command-file parser observation remains NOT_OBSERVED.

The terminal describes complete records before close. A separate later receipt confirms one observer-file close and six directory closes. Neither stream completion nor close evidence creates product credit. This passing run does not establish the cause or repair of Run 118's stall. [ARM verification](evidence/run120-apple-silicon-verification.json) and [independent stage review](evidence/run120-arm-stage-independent-review.json).

The selected Intel Mac Firefox spreadsheet suite passed all 12 original methods, with 13 complete observations, 299 events and 52 CAPTURED timing snapshots. Selected WebKit callback passed all 18 methods, with 18 complete observations, 414 events and 72 CAPTURED snapshots. CAPTURED describes valid cached field copies, including retained unavailable values. Python and browser clocks remain separate. Current passes do not establish a repair of the earlier intermittent login failure. [Firefox verification](evidence/run120-spreadsheet-manual-firefox-verification.json) and [WebKit verification](evidence/run120-callback-webkit-verification.json).

## Windows and OCR

Windows passed all 15 original component cases with verified binaries, source and cleanup. SQLite completed eight scenarios and 72 phases, retaining 20 strict owner rejections and 18 accepted inspections. These are observations, not additional product cases. Adapter acceptance remains NOT_ESTABLISHED, with zero credit and no owner/DACL policy change. [Component verification](evidence/run120-windows-independent-verification.json) and [SQLite verification](evidence/run120-windows-sqlite-independent-verification.json).

Both OCR hosts passed all 17 supervisor controls using the kernel child list. Ubuntu 26 passed all six original native cases and 15 strict ABSENT / ENOENT observations. Ubuntu 24 remains BLOCKED with zero native cases, readiness exit one without a signal, an unconfirmed startup cause and `confirmedExternalBlocker=false`. [OCR verification](evidence/run120-ocr-independent-verification.json).

## Remaining work and boundaries

A separate read-only source assessment found no demonstrated application or harness repair for the upload failures. The failures predate the original-read observer, occur in the saved blank-page/always-enabled input probe and persist in the prior confirmed Safari 27.2 trial. Host readability and stable fixture metadata do not establish Safari sandbox authorization. The pinned upstream timestamp comparison does not support a subsecond-mtime repair, but that source is not mapped to the installed binary. Run 112 retains an owned-fixture `com.apple.WebKit.Networking` / `file-read-data` denial. Its exact failed grant stage remains unknown. [Source assessment](evidence/safari-repair-source-assessment-2026-11-28.json).

The current primary Safari 27.3 beta release-note review does not identify a matching documented fix. Absence from release notes does not prove a fix is absent from an implementation. No new runtime or provisioning experiment follows from that lookup. [Release-source check](evidence/safari-release-notes-source-check-2026-11-29.json).

Continue from the captured three-record/no-REG boundary and the retained native denial evidence. A further source change needs a demonstrated cause or a justified observation within the existing scope. Preserve the owned-file read gate, original methods, assertions, deadlines, platform requirements and notifications. Do not add speculative captures, File consumers, permission changes, fixture substitutions or unchanged-source reruns.

December 7 remains the remediation priority. Keep PR8 draft, main unchanged and the previously observed Render services owner-suspended. The existing daily continuation schedule remains enabled at 10 AM America/Detroit. No merge, deployment, resume, provider activation, spending, customer-data access or external contact is included. These completed-run documents can accompany the next justified source change, without a documentation-only CI rerun.
