# Run 121 checkpoint

Recorded November 28, 2026 America/Detroit. The API timestamps and filename use November 29 UTC.

## Published changes and tested source

Dom repeated the instruction to push the prepared development changes. The remaining reviewed Run 120 documentation and evidence were published to `feature/interactive-dual-product-site` as [65bac51775815c4327afc98887ceed9a2059511f](https://github.com/panelreply-business/panelreply-demo/commit/65bac51775815c4327afc98887ceed9a2059511f).

- Sole parent `a373f22d0506262e314b7dc44a809827be982b17`.
- Full tree `5def051d547c6a9a929840a8cc418eeab13fb902`, identical to reviewed local checkpoint `7de20398bd5a590757e8c1c39829e7b39d058d46`.
- 25 documentation files and 1,598,526 bytes published. Every blob matches its reviewed identity.
- All 232 executable, test and workflow paths remain unchanged. Their manifest is `776f3aa5e1f1132acbb7de03fafb2a396978bb392f7afc730fff22698b9383f6`.
- One nonforce update used the expected previous head. PR 8 remains open and draft. Main remains `c6152b38ae2e3a824e6a81199aa0d757d47a19ae`.

The earlier plan to defer documentation publication was an internal continuation choice, not an owner prohibition. The repeated push instruction superseded that plan. The ordinary PR workflow created Run 121. No manual rerun, workflow change, test change, gate change or notification change occurred. Initial PR metadata briefly lagged the successful ref update, then confirmed the new head. No second ref update was made.

See the [publication manifest](evidence/run120-checkpoint-publication-manifest.json), [publication receipt](evidence/run120-checkpoint-publication-receipt.json), and [independent publication review](evidence/run120-checkpoint-publication-independent-verification.json).

## Completed Run 121

[Run 121](https://github.com/panelreply-business/panelreply-demo/actions/runs/46206833660), attempt 1, completed with 39 successful jobs and two failed jobs. Its final API update was `2026-11-29T00:43:19Z`, November 28 at 7:43:19 p.m. Detroit. That is an API update timestamp, not a separate attestation of the exact completion instant.

CI tested merge `8f2de5f3d8f2c3795ee5e47963f3c4d0ae411d90`. Its parents are main `c6152b38` and development `65bac517`. Its full tree equals `5def051d`. The unchanged executable manifest binds the reports to the published bytes.

The failed jobs are Installed Safari fixed product workflows and the aggregate gate. Both retain the two original spreadsheet upload errors. The gate correctly preserves the unresolved Safari requirement.

| Measure | Run 121 |
| --- | ---: |
| Jobs | 41 |
| Successful jobs | 39 |
| Failed jobs | 2 |
| Artifacts | 54 |
| Release archives | 36 |
| Reports | 47 |
| Platform keys | 29 |
| Product PASS rows | 32,439 |
| Product ERROR rows | 2 |
| Distinct cases | 9,440 |
| Generated cases | 7,467 |
| Cases not marked generated | 1,973 |
| Cases passing on every observed platform | 9,438 |
| Unresolved cases | 2 |
| Excluded harness PASS rows | 529 |
| Observations | 40,123 |
| Unique execution rows | 32,970 |
| Duplicate observations excluded | 7,153 |

Callback has 14,164 PASS rows. Spreadsheet has 15,933 PASS rows and two ERROR rows. Shared work contributes 2,342 PASS rows, counted once. The requirement summary remains 55 automated PASS, one automated FAIL and seven manual NOT_TESTED. The unresolved automated requirement is `spreadsheet-program-darwin-x86_64-safari`.

No execution identity was added or lost, no product outcome changed, and the compared count structures match Run 120. Repeated executions do not add distinct-case credit. The active numeric target remains 10,000. Numeric execution progress does not establish the full goal or platform coverage. The early 20,000 target remains inactive. Both products remain NO_GO.

See the [completed independent recount](evidence/run121-completed-independent-verification.json) and [final API metadata](evidence/run121-final-api-metadata.json).

## Safari product results and changed optional diagnostic

The original six methods remain four PASS and two ERROR. Callback retains three PASS. Spreadsheet retains one PASS and two ERROR. The original file reads reject `NotReadableError` / code 0 before an application upload request. The original test waits end with `TimeoutException`. There is no new infrastructure error.

All 119 required controls pass in 7.842 seconds. All 46 isolated controls pass in 0.505 seconds. Their frozen source and ID review is reused because the source bytes are unchanged. These controls add no product credit.

The optional transport result differs from Run 120. Its API step lasts 129 seconds, compared with five seconds previously. The diagnostic process exits 1 and remains INCONCLUSIVE with `SESSION_OR_MODE_COMPLETION_UNCONFIRMED`, despite its optional step having API conclusion success.

- The array-buffer mode performs one file read and rejects `NotReadableError` / code 0.
- Raw-file setup is PREPARED. Its selection phase is UNAVAILABLE with `ReadTimeoutError`. Its body operation is NOT_RUN.
- All multipart stages are NOT_RUN.
- The sink records two PAGE requests and no BODY request. It retains `SERVER_TIME_LIMIT` while its final sink and owned connection are CLOSED.
- Native session cleanup is UNAVAILABLE. Sink closure does not establish browser or native-service exit.

The selection phase contains both `find_element` and `send_keys`. The retained exception does not identify which call timed out. The raw async operation was never reached. Existing lost-session handling correctly stops later modes. Cleanup evidence does not identify whether quit or service-stop raised. The 129-second duration alone does not establish a source defect or justify a timeout change.

The single existing lsof capture contains 122 bytes, three validated file records and zero exact `REG` records. Later access, path, device and inode comparisons were not reached. Their zero counters do not establish separate mismatches or absence. The observation covers only the original FD 0–255 capture. No log content is read. Framing and session correlation remain UNESTABLISHED. There is no selection-command conclusion or native-service exit attestation. Captured-command reaping remains a separate fact.

The [native receipt](evidence/run121-safari-verification.json) is frozen. Its placeholder for peer review remains historical. Acceptance is recorded separately in the [focused independent review](evidence/run121-safari-focused-independent-review.json). The [source assessment](evidence/run121-selection-timeout-source-assessment.json) establishes no repairable in-scope harness defect. The original upload errors and this optional timeout remain separate.

## Other current evidence

Apple Silicon retains all ten reports, 7,407 product PASS rows and 112 excluded Node harness PASS rows. There are no changed case outcomes or compared runtime-evidence fields. The browser loop completes from `00:32:41Z` to `00:42:54Z`; the job completes at `00:43:06Z`.

Its stage stream contains 1,502 events across 1,504 lines and 113,704 bytes. Every byte after the new source header matches Run 120. All 92 result boundaries and 42 Intake boundaries remain present. `PREPARED=1` and preparation evidence support admission. The COMPLETE terminal concerns record completeness. Later evidence separately confirms the observer-file and directory closes. Those closes do not establish browser or service-process exit. The Run 118 stall did not repeat here, but its cause remains unestablished. See the [ARM receipt](evidence/run121-apple-silicon-verification.json).

Selected Intel Firefox spreadsheet retains 12 original PASS, 13 complete observations, 299 events and 52 CAPTURED snapshots. Selected Intel WebKit callback retains 18 original PASS, 18 complete observations, 414 events and 72 snapshots. CAPTURED means valid copied schema, not availability of every timing field. Clock domains remain separate. Passing now does not establish a repair for the earlier intermittent login failure. See the [Firefox receipt](evidence/run121-spreadsheet-manual-firefox-verification.json) and [WebKit receipt](evidence/run121-callback-webkit-verification.json).

Windows retains 15 native component PASS. SQLite retains eight observed scenarios and 72 phases, including 20 strict owner rejections and 18 accepted inspections. Adapter acceptance remains NOT_ESTABLISHED and receives zero product credit. Both OCR hosts retain 17 kernel controls PASS. Ubuntu 26 retains six native PASS and 15 strict absence observations. Ubuntu 24 remains BLOCKED with zero native cases, readiness exit 1 without signal, and an unconfirmed startup cause. The external-blocker flag remains false. See the [Windows](evidence/run121-windows-independent-verification.json), [SQLite](evidence/run121-windows-sqlite-independent-verification.json), [OCR](evidence/run121-ocr-independent-verification.json), and [component comparison](evidence/run121-component-result-comparison.json) receipts. The comparison preserves an audit-only correction that initially included run-specific OCR PIDs. No test was repeated for that correction.

## Continuation

December 7 remains the priority. The failed-test emails are not resolved. The existing daily task remains enabled at 10 a.m. America/Detroit, with its owner instructions and later December 20/31 targets preserved.

The requested push is complete. This Run 121 record was prepared after that push and its CI run. Preserve this local documentation checkpoint for the next source update. That is a continuation plan, not an owner prohibition on a later explicit publication request. Do not trigger another unchanged-source run solely to obtain a different outcome or new test credit.

No source repair is demonstrated by the new timeout. Continue evidence-supported work within the retained scope. Preserve the original methods, assertions, timeouts, required platforms, gates, notifications and accounting. Keep historical failures and unknown causes visible. Main merge, deployment, service resumption, provider activation, spending, permission changes and external contact remain outside the current authorization.
