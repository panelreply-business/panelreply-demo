# Run 119 development checkpoint — November 28, 2026

## Completed result

[Run 119](https://github.com/panelreply-business/panelreply-demo/actions/runs/46200721216), attempt 1, completed with 39 successful jobs and two failed jobs. The final API update is 23:27:37 UTC / 6:27:37 PM America/Detroit. Installed Safari and the aggregate gate failed. Apple Silicon and all selected browser jobs passed.

The two failed jobs share the current Safari spreadsheet blocker. Four original native Safari journeys passed and two upload journeys retained ERROR after the selected File could not be read. The aggregate's only unresolved automated requirement is `spreadsheet-program-darwin-x86_64-safari`. The workflow's existing gate rejects that incomplete requirement. Neither the gate nor the original errors have been weakened or relabelled. The failed-test emails remain unresolved.

The isolated loopback repair is now verified on the Mac runner: all 40 controls passed, including the original two that failed in Run 118. This is a harness repair. It does not resolve the two original product upload errors. Both products remain NO-GO.

## Published and tested source

The user-approved development push published [4d8aadb806789444bd11ef961b5bc9ed29ef576a](https://github.com/panelreply-business/panelreply-demo/commit/4d8aadb806789444bd11ef961b5bc9ed29ef576a) to `feature/interactive-dual-product-site`. The push used expected old head `489d4611ec8a3d2e16fabe40fac2d2f68ab85f5c` without force. Fresh reads verified the branch, draft/open PR8, exact full tree and single parent. Main remained `c6152b38ae2e3a824e6a81199aa0d757d47a19ae`.

| Binding | Verified value |
|---|---|
| Published head | `4d8aadb806789444bd11ef961b5bc9ed29ef576a` |
| Actual tested merge | `659f5049b72412b0cc56072b959354581142c3a8` |
| Full Git tree | `fb21a0fe336f9136a0400126ca37ceeddea039f7` |
| Executable manifest | `f213a6ec7970d83fe1e5b098867056fc055ac84ea793e412994d74b086aec31f` |
| Executable paths | 230 |

The actual merge parents are the published development head and unchanged main. Every audited manifest entry matches the published Git bytes. Original product methods, assertions, application/authentication code, workflow and accounting remained byte-identical to Run 118. The four executable changes were the isolated transport server, its controls, the selected-login observer and its controls. The other 226 executable paths were unchanged.

The 35-file publication included source, design, completed Run 118 evidence and review. Its full tree exactly matched reviewed local commit `55bccc0b9227d760691f546b0b9652d439fdb46e`. [Publication receipt](evidence/followup-publication-receipt-2026-11-28.json) and [file manifest](evidence/followup-publication-manifest-2026-11-28.json).

## Accounting

The final inventory contains 53 artifacts, 36 release archives, 47 reports and 29 platform keys. Independent and root recounts agree.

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
| Duplicate observations excluded | 7,153 |

| Product scope | PASS | ERROR |
|---|---:|---:|
| Callback | 14,164 | 0 |
| Spreadsheet | 15,933 | 2 |
| Shared, counted once | 2,342 | 0 |

Requirements comprise 55 automated PASS, one automated FAIL and seven manual NOT_TESTED. The numeric execution target is reached, while the required platform and release conditions remain incomplete. The active target remains 10,000. Full-goal achievement remains false, and the early 20,000 target is not activated.

The current Apple Silicon artifact restores 122 existing WebKit execution identities absent from Run 118: 83 callback, 12 spreadsheet and 27 shared. It adds no distinct cases. Seven existing rows changed their observed status: six native Safari methods and the formerly failing selected Firefox spreadsheet case. Historical missing reports, NOT_RUN outcomes, the cancelled job and the Firefox FAIL remain preserved in the Run 118 checkpoint.

The root recount's first read-only attempt grouped raw `node` and `browser` requirement kinds as if their stored kind were already `automated`. The corrected summary normalizes non-manual kinds. No source, product outcome or CI run changed. [Audit-reader correction](evidence/run119-root-recount-initial-reader-assumption.json).

Sources: [final API inventory](evidence/run119-final-api-metadata.json), [independent recount](evidence/run119-completed-independent-verification.json) and [root recount](evidence/run119-root-aggregate-recount.json).

## Installed Safari and loopback repair

The actual Mac process passed all 119 required harness controls in 9.659 seconds. The isolated process passed all 40 controls in 0.775 seconds. Each expected source-defined control ID appears once. There were no FAIL or ERROR control outcomes. The original 15 transport controls, 19 trace controls and six lifecycle additions all passed. The two Run 118 transport failures did not recur on the repaired source.

The original native product result remains four PASS and two ERROR. Callback passed all three methods. Spreadsheet passed one and retained two upload errors. Each failed upload made the original single `File.arrayBuffer` call and received `NotReadableError`, code zero, before the application request. There are no native infrastructure errors in this run.

The installation remained Safari 26.6, build `20624.4.5.18.1`, on Intel macOS 15.7.9 / `24G830`. Update and provisioning steps were skipped. All three username observations are complete, with matching 30-character serialized payload/property lengths and 129 DOM events per observation. The native log observations retain no events and remain `UNSUPPORTED_EVENT_SCHEMA`. They establish no new consume-message, denial, grant or absence conclusion.

The isolated transport/trace step ran after its control-outcome gate. Its API step conclusion is success through `continue-on-error`, while its actual process exit is one and its result remains INCONCLUSIVE. ArrayBuffer was rejected. Raw File declared 26,973 bytes and delivered zero fixture bytes. Multipart declared zero and delivered zero. The preserved result includes `SERVER_STATE_UNCONFIRMED`. Final sink and session cleanup report CLOSED. This does not turn the transport observation into product acceptance.

The trace is UNAVAILABLE with `LOG_ASSOCIATION_MISSING`. The log directory changed from absent to one new regular candidate. The owned service's expected installed-path/port/`--diagnose` arguments and live PID were observed before and after the existing `lsof` command. That command completed with exit zero, 123 stdout bytes, no stderr, confirmed command-process reaping and closed capture pipes.

The parser passed its framing, PID, field and descriptor checks, but found no writable regular-file/exact-candidate-path combination that yielded a match. The specific type, access or path subfilter remains unobserved because raw output was discarded. The diagnostic read no log contents. Record framing and own-session correlation remain UNESTABLISHED. Selection-command conclusion remains null. All six owned metadata descriptors received one close attempt and report CLOSED. This early unavailable branch records no service-exit observation, so it does not separately establish service-process reaping.

Sources: [native verification](evidence/run119-safari-verification.json), [independent native review](evidence/run119-safari-focused-independent-review.json) and [reviewed loopback repair](safari-loopback-lifecycle.md).

## Selected Mac login timing

The selected Intel Mac Firefox spreadsheet suite passed all 12 original methods. It retained 13 complete observations and 299 events. All 52 cached snapshots report CAPTURED. The selected WebKit callback suite passed all 18 original methods, with 18 complete observations, 414 events and 72 CAPTURED snapshots.

CAPTURED means the copied cache fields passed the observer's type, range and schema checks. It does not mean every timing field is available. The snapshots retain unavailable values such as `-1`. All original observation, event and request bounds remain intact. No browser request, action, wait, assertion or retry was added.

For the first Firefox login that failed in Run 118, the current Python POST route-return-to-headers interval was 337.221 ms and the original URL assertion call took 854.726 ms. Across all 13 observations, those intervals were 217.491–337.221 ms and 323.534–854.726 ms respectively. The separately measured browser-cache request-start-to-response-start intervals were 216.114–327.966 ms. These are intervals on separate clocks. They do not identify server admission, password work or the cause of Run 118's delay. The finished-cache SDK fallback cannot independently prove first-byte timing.

The current passes do not establish a production login repair. Keep the earlier intermittent failure open until evidence explains it. Sources: [Firefox verification](evidence/run119-spreadsheet-manual-firefox-verification.json), [WebKit callback verification](evidence/run119-callback-webkit-verification.json) and [timing design](selected-login-resource-timing.md).

## Apple Silicon

All ten expected reports are present and match the original case catalogs and order. Node contributes 7,041 product PASS and 112 harness PASS. Chromium, Firefox and WebKit each pass the original 92 portable, 18 callback and 12 spreadsheet methods. The artifact therefore contains 7,407 product PASS and 112 excluded harness PASS.

The three current WebKit reports restore their 122 platform executions. The 20 log-only WebKit successes from Run 118 still receive no retroactive credit. The current passing run does not explain or repair the earlier stall. A separate bounded stage observer passed source review and local controls after Run 119. It is not part of the source tested by Run 119. [Apple Silicon verification](evidence/run119-apple-silicon-verification.json).

## Windows and OCR

Windows passed all 15 original component cases. Build, binary, source, rejection identities and cleanup remain verified. The SQLite observer followed those 15 cases, 19 output controls and preserved component upload. It collected all eight scenarios and 72 phases, with 80 journal records, 128 token observations, all 16 children closed, both output descriptors closed and fixture removal.

SQLite retains 20 strict owner rejection observations and 18 accepted inspections. These are repeated inspection observations, not distinct product tests. Adapter acceptance remains NOT_ESTABLISHED, with zero product credit. The elevated-token/default-owner finding remains separate from standard-user acceptance and the unmeasured SQLite boundary. No owner/DACL policy was loosened and no Windows application integration was enabled. [Component verification](evidence/run119-windows-independent-verification.json) and [SQLite verification](evidence/run119-windows-sqlite-independent-verification.json).

Both OCR hosts passed all 17 supervisor controls using the kernel child list. Ubuntu 26 passed the original six native cases and retained 15 strict ABSENT / ENOENT observations. Ubuntu 24 remains BLOCKED with zero native cases, normal readiness exit one, no signal, `worker_startup_cause_unconfirmed` and `confirmedExternalBlocker=false`. No probe, wait, retry, privilege or fallback was added. [OCR verification](evidence/run119-ocr-independent-verification.json).

## Reviewed diagnostic followup

Two reviewed source changes follow the completed Run 119 result. Their combined executable manifest is `776f3aa5e1f1132acbb7de03fafb2a396978bb392f7afc730fff22698b9383f6` across 232 paths. Five existing executable paths change and two helpers/control files are added. The other 225 existing executable paths remain unchanged. Original product method bodies, assertions, deadlines, application code and release accounting remain preserved.

The Safari association observer adds 12 bounded filter counts from the existing captured response. Full scans and validated prefixes remain distinct. The original parser decisions, rejection reasons, exception identity and log-read admission gate remain unchanged. No new command, File consumer, capture, wait or raw path/descriptor/device/inode export is added. The one local combined run passed all 46 controls in 0.379 seconds, comprising all original 40 and six new metadata controls. Root and independent reviews accepted the source and saved log. [Design](safari-log-association-counters.md) and [verification](evidence/safari-association-counter-verification-2026-11-28.json).

The ARM observer records fixed Python stage boundaries only for opted-in actual Darwin/arm64, bundled WebKit and the original portable suite. It covers result boundaries for the original 92 methods and lifecycle boundaries for the 42 Intake methods. A separate optional preparation step creates the private directory and publishes a fixed ownership flag. Admission and upload require that step's actual success plus the flag. The main product step never writes the output command file. The original browser actions, call arguments, method bodies, five-second default page timeout and cleanup join, 35-minute job limit, report construction and aggregate selection remain unchanged. A terminal describes record completion before close. A separate fixed log records close outcomes. Cooperative file operations do not establish a hard I/O deadline. The one local run passed all 31 controls in 0.212 seconds. [Design](arm-webkit-stage-observation.md) and [verification](evidence/arm-stage-observer-verification-2026-11-28.json).

After integration, one local run of the existing required Safari harness passed all 119 controls in 4.849 seconds. This resolves the local regression risk from Safari's shared `EvidenceResult` dependency. The accepted executable source remained unchanged through that run. The 46- and 31-control suites were not repeated. The first audit reader counted only the 57 methods declared in the entry file and omitted the 62 methods from five imported test classes. A follow-up reader then encountered non-class imports. The corrected read-only audit matches all 119 source-defined saved PASS IDs exactly once. The actual test process exited zero on its sole execution. Both reader assumptions remain recorded. [Saved log](evidence/run119-combined-safari-controls119-2026-11-28.log), [verification](evidence/run119-combined-safari-controls119-verification.json) and [initial audit receipt](evidence/run119-combined-safari-controls119-initial-reader-assumption.json).

These Linux control results add no product credit or hosted Safari/ARM acceptance. Neither observer establishes a repair of the original upload errors, prior Firefox delay or Run 118 stall. Publish the reviewed changed source under the existing development authorization and inspect its actual CI evidence. Keep these later changes separate from the source and outcomes of Run 119.

## Continuation

Prioritize the two original Safari upload errors because they account for both currently failed CI jobs. Investigate the unobserved association subfilter using only bounded metadata from the existing capture. Preserve the file-read admission gate and avoid additional native consumers, queries, retries or permission changes unless separately justified and reviewed within the existing scope.

Keep the Apple Silicon stage candidate separate from completed Run 119 evidence. Any next source requires preservation review, focused controls and actual changed-source CI. Original product methods, assertions, timeouts, gates, notifications and accounting remain in force. No observer or repeated execution earns new product-case credit.

December 7 remains the remediation priority. Keep PR8 draft, main unchanged and the previously observed Render services owner-suspended. The existing daily continuation schedule remains unchanged. No merge, deployment, service resume, provider activation, spending, customer-data access or external contact is included. Both products remain NO-GO.
