# ARM WebKit stage observation

## Status

This is a reviewed diagnostic candidate based on `4d8aadb806789444bd11ef961b5bc9ed29ef576a`. Root and independent source review preceded the single local control run. All 31 synthetic controls passed. Native ARM observation remains pending. This result adds no product credit.

Run 118's ARM WebKit portable suite stopped producing complete method lines after intake method 9 of 42. The job later reached its 35-minute cancellation boundary. Its last complete line was `test_callback_status_is_a_sample_label_and_does_not_book ... ok` at 22:32:12.724685 UTC. Cancellation appeared at 22:59:48.929802 UTC. No saved stack identified the blocked call. The verified ARM receipt has SHA-256 `7090ba9d62166187dedb2a5fad2b29c645e666ce286b113e9403f7e16a8c939b`.

The existing runner writes a release report only after the suite returns. All three WebKit reports were missing. The 20 log-only `ok` lines receive no product credit. This candidate observes the unresolved boundary. It does not repair the product or explain the earlier stall. A later completed run cannot establish that earlier cause.

## Scope and preserved behavior

Observation requires an exact opt-in, confirmed optional preparation, actual Darwin/arm64, bundled WebKit and the `portable` suite. Preparation is confirmed only when that step's actual outcome is success and its fixed ownership output is true. The existing source observation must be clean and contain a bounded manifest whose canonical SHA-256 matches its declared hash. The existing case list must contain the 92 methods in the four known portable classes and their original order.

Inactive observer admission opens no file, creates no directory and emits no observer log. The flags are step-local to the ARM browser step. Chromium, Firefox, Intel macOS, Linux, Windows, callback and spreadsheet invocations remain inactive. A separate optional ARM-only preparation step may create the fresh empty diagnostic directory before the browser loop. It has no browser or provenance command.

The original 92 portable, 18 callback and 12 selected spreadsheet methods and assertions remain unchanged. Intake keeps its 5,000 ms page timeout and five-second cleanup join. Every other timeout remains unchanged, including the workflow's 35-minute limit. No browser call, wait, retry, clock read, timer, signal handler or replacement browser object is added.

The result recorder's schema, severity rules, counts and original report-write expression remain unchanged. No diagnostic field is added to a release report. Historical reports are not edited. Observation adds Python and filesystem overhead, so this document does not promise identical measured durations or timing behavior.

## Hooks

`EvidenceResult.startTest`, `outcome` and `stopTest` record entry and return or raise around their existing bodies. They receive only a case ordinal from the already-collected list. No result status, diagnostic text or arbitrary test attribute is exported.

The runner records boundaries around its existing suite execution, source-after call and final report write. It uses an outer `try/finally` that includes observer initialization and always attempts owned-descriptor cleanup when Python unwinds.

Only the Intake class receives detailed lifecycle boundaries.

- Whole class setup, Playwright start and browser launch.
- Whole instance setup and its existing context creation, route registration, page creation, timeout setting, two event-handler registrations and navigation.
- One `_callTestMethod` override that delegates exactly once to `super()._callTestMethod(method)`.
- Whole instance teardown and its existing context close.
- Whole class teardown and each existing browser close, Playwright stop, server shutdown, server close, thread join and temporary-directory cleanup.

All original receivers, arguments, assignments and operation order remain in place. A source comparison removes only the approved observation contexts and initialization/finalization syntax, then compares the original AST. Every original `test_*` body is also compared byte-for-byte.

The scoped superclass delegation retains CPython's existing handling of a non-`None` method return. It does not rebind test methods or replace `TestCase.run`. An added Python frame can change a warning's reported source location. The control checks the warning category, message and count, not an unchanged stack location.

## Meaning of a boundary record

Records identify the Python boundary at which an observer call completed. `ENTER` precedes the existing statement or block. `RETURN` and `RAISE` follow its return or exception.

An unmatched `ENTER` is not proof that the lower browser call entered or deadlocked. The process could have been interrupted between the marker and that call. Observation I/O could also have failed. A missing exit therefore means that completion was not observed in the retained prefix.

CPython 3.12.10 calls the method's teardown and registered cleanups before `addSuccess`. The last printed Run 118 case had already completed its own context-close success path before its `ok`. Its pending instance close cannot explain the subsequent gap. The next sorted method's entry remains unproven. CPython also flushes a method-start prefix without a newline, so an absent next complete log line does not prove that the next case never started.

## Metadata and limits

The header contains fixed format/platform/engine/suite labels, the existing source commit/tree/manifest hashes, the hash of the existing ordered case list and case count 92. Source paths and per-file hashes are validated in memory and are not written to the diagnostic stream.

An event contains only `v`, `seq`, `case`, `class`, `stage` and `edge`.

- Version is 1.
- Sequence is 1 through 2,048.
- Case is 1 through 92, or 0 for an unbound result or runner/class boundary.
- Class is 1 through 4, or 0 outside an identified class.
- Stage is a fixed source-defined ASCII label of at most 32 bytes.
- Edge is `ENTER`, `RETURN` or `RAISE`.

No arguments, field values, URLs, paths, credentials, tokens, browser objects, DOM text, request data, response data, environment values, exception names, exception messages or stack traces are exported. The case ordinal maps to the source-bound list. No additional clock or duration is collected.

| Resource | Bound |
|---|---:|
| Events | 2,048 |
| Event line including newline | 128 bytes |
| Header including newline | 512 bytes |
| Terminal including newline | 256 bytes |
| Entire diagnostic file | 262,144 bytes |
| Separate close-observation log line | 1,024 bytes |
| Accepted manifest entries | 1,024 |
| Each manifest path | 256 ASCII bytes |
| Canonical manifest bytes | 262,144 bytes |
| Parent path | 4,096 UTF-8 bytes and 32 components |
| Simultaneously owned descriptors | At most 4 during optional preparation, 3 in the observer |
| Diagnostic file descriptors | 1 |
| GitHub output-file descriptors | 1 |
| Ownership append attempts | 1 fixed payload |
| Close attempts per owned descriptor | 1 |

Preparation's four-descriptor peak consists of the temp directory, fresh diagnostic directory, checked GitHub command directory and output file. The latter two close immediately after the single ownership-append attempt. Preparation never creates the metadata file. The observer retains three descriptors for the temp directory, prepared directory and its exclusively created metadata file. Directory traversal temporarily uses two directory descriptors and closes each prior one once. A close error retains uncertainty and is never retried.

The ordinary path with one result update per case contains at most 1,502 events. At the conservative line limits, it occupies at most `512 + 1502 × 128 + 256 = 193,024` bytes. Additional error or subtest callbacks remain subject to the independent event and total-byte caps.

Limits apply before writes. Terminal space is reserved while the writer is healthy. A limit disables further observation without stopping or repeating the original operation. A partial write or write exception breaks the stream and prevents a later terminal from being appended to an uncertain fragment.

## Directory and file ownership

Preparation and observation traverse the exact `RUNNER_TEMP` components through no-follow directory-relative opens. They reject empty, relative, dot and parent components. The final temp directory must belong to the current UID and must not be writable by its group or others.

Only the optional preparation step exclusively creates `panelreply-arm-stage-diagnostic` with mode 0700. It refuses a pre-existing directory and never removes or overwrites it. It rechecks its named and held parent/directory identities and permissions after the ownership append and before close. Preparation success requires those identities and all owned closes to be confirmed.

The observer requires the successful prep flag, opens the prepared directory without following symlinks, and verifies its current UID, private mode and named/held identity. It then exclusively creates `stages.ndjson` with mode 0600. A pre-existing metadata file is not read, removed or overwritten. File identity, type, UID, mode, empty initial size and single link are checked against the held descriptor. No inode value is transferred between processes, so the document does not claim an independently attested cross-process inode chain. The handoff is the successful fresh-directory preparation and the observer's fresh no-follow checks of that private named directory.

Before the terminal, the writer rechecks that the fixed parent path and named diagnostic directory/file still match the held identities and that the acknowledged byte count matches the held size. A mismatch remains `UNCONFIRMED`. No replacement content is read.

Writes go directly to the owned descriptor. There is no Python text buffer, `fsync`, retry loop, writer thread or alternative raw output stream. These filesystem operations have finite counts and byte bounds. They do not have an interruption guarantee if the filesystem itself blocks.

## Record completion is separate from close

The terminal contains record completeness, a fixed reason, event count and confirmed bytes before the terminal. It is written before close and never claims that any descriptor closed. `records: COMPLETE` means the attempted diagnostic stream remained complete through its terminal write. It can accompany a failed product case, a class setup failure or unexecuted methods. It never means that all 92 methods or every planned stage ran. The original product report remains the outcome authority.

After cleanup attempts, each process emits at most one fixed `PANELREPLY_ARM_STAGE_CLOSE=` JSON line with purpose `prepare` or `observe`. It reports applicable file/directory closes, close-attempt counts, named identity observed before close, whether a terminal write completed, confirmed bytes and fixed failure reasons. Preparation has no record terminal or metadata file. Its fixed line additionally reports the separate command-file append and close observations.

The output file is removed from the ownership table before the close syscall. The close is attempted once. `CONFIRMED` means that close returned. `UNCONFIRMED` means the outcome could not be established. No reopen, retry or deletion attempts to turn that into confirmation. A missing final line means close evidence is unavailable.

Ordinary observer failures do not replace original returns or exceptions. Observation contexts return false from exception handling. Original `KeyboardInterrupt` and `SystemExit` continue to propagate. If Python does not unwind after a forced process termination, the prefix may lack both the terminal and close line.

## Optional preparation and artifact upload

The diagnostic upload must not select a pre-existing directory that preparation refused. A separate optional step exclusively creates the private directory and attempts one fixed append to that step's existing GitHub output file:

```text
panelreply_arm_stage_owned=true
```

The payload has only the fixed key/value and separating newlines. It carries no path, source data, header claim or product result. The original browser step and main observer never write `GITHUB_OUTPUT`.

The append target must be the existing `_runner_file_commands/set_output_<GUID>` file directly below the checked runner temp directory. Its directory and file are opened without following symlinks. The file must be a regular, singly linked file owned by the current UID, not writable by group/others, with at most 64 KiB of existing content. Named and held identities must match. Preparation never reads that content, creates the command file, truncates it or replaces it. The output descriptor uses append mode and nonblocking open, with both named and held file-type checks, to avoid waiting on a substituted special file.

The prep step has `continue-on-error: true`. Its process exits zero only after fresh directory creation, final identity confirmation, a fully acknowledged append and confirmed closes. An uncertain append, close or final identity returns failure, even if some or all flag text reached the command file. There is no retry or retraction.

The original ARM browser step retains its default condition, commands and loop. Its new prepared flag is 1 only when `steps.arm-stage-prep.outcome == 'success'` and `steps.arm-stage-prep.outputs.panelreply_arm_stage_owned == 'true'`. The later optional diagnostic upload uses the same two conditions with `always()`. It follows both original uploads, uses `diagnostic-*`, and remains outside aggregate `release-*` selection. No release report or product case is credited from it.

The ownership flag alone attests only that preparation reached fresh directory creation and attempted publication of that fixed fact. It does not attest command-file close, full-suite execution, a metadata header, diagnostic completeness or product acceptance. The actual successful prep outcome supplies the additional confirmed-close and final-identity requirement.

Write acceptance, acknowledged byte count, one-attempt output close and later runner parsing are separate observations. The final line retains `runnerOutputParse: NOT_OBSERVED`. The following limits are intentional.

- Pre-write rejection makes no append attempt and does not establish the flag.
- A partial or failed append does not establish write acceptance. It does not prove the runner will ignore the prefix. For example, a missing final newline can leave the complete value present.
- A completed append followed by an uncertain close can leave the flag present. Preparation returns failure, so the actual-outcome gate disables observation and upload. The flag is not retracted or written again.
- The runner's output-file parser can reject malformed partial text and mark the prep command result failed. That error belongs to the optional prep step. It is not a command-file write in the original browser step.

The observed runner merges command-file errors into the step result before applying `continue-on-error`. It retains the failure as the step's `outcome` while changing its conclusion to success. The default next-step condition is `success()`, and a continued prep failure does not change the successful job state. The original browser step therefore continues under its original condition after ordinary prep failure. A cancelled job or an earlier required-step failure retains its existing behavior.

The upload and observer use `outcome`, not the possibly successful post-`continue-on-error` conclusion. An output-parser error therefore cannot silently enable them. Preparation has completed before the browser loop starts. If the later browser step is cancelled, the already-successful prep outcome and flag remain available to the separate always-run upload while the runner itself remains available. A hard runner failure can still prevent collection.

## Source preservation and local verification

The candidate adds a helper and a control file. It changes only the existing result-recorder boundaries, Intake lifecycle and the ARM workflow's diagnostic wiring. Application files, the three other portable test files, callback/spreadsheet files, policy and aggregate code remain byte-identical to the base. Native Safari imports the shared `EvidenceResult`; a focused inactive-path control covers its original `SafariResult` subclass without filesystem I/O. Its existing 119 controls and native source files remain unchanged. The isolated candidate did not run that harness. After integration with the Safari association observer, root ran it once to check the shared dependency. All 119 controls passed in 4.849 seconds. [Separate combined verification](evidence/run119-combined-safari-controls119-verification.json).

The saved static comparison records hashes, whole-module AST equality after stripping only approved instrumentation, exact original test-body equality and the unchanged 92/18/12 selections. All 746 other base files match their original Git blobs. The existing runner data construction and report-write expression remain exact after that normalization. Removing only the two optional workflow steps and two browser-step environment values restores whole-workflow equality.

Focused controls cover scope rejection, source/manifest admission, exclusive ownership, symlinks and replacements, fixed field domains, byte/event limits, interrupted writes, original return and exception identity, cancellation, result callbacks, the original clock-call count, setup failure, class cleanup order, superclass warning handling and the separate ownership append/close states. These use synthetic objects and owned temporary files. They do not launch a browser or server.

The first and only isolated-candidate run on 28 November 2026 passed all 31 controls in 0.212 seconds with exit 0. It ran on Python 3.12.14, Linux 6.18.57, x86_64. All six reviewed file hashes remained unchanged during execution. Later document edits record these results and distinguish the separate post-integration 119-control run. The 31-control suite was not repeated. Product methods, browsers, servers and CI were not run during either local verification.

The [first full log](evidence/arm-stage-observer-controls31-2026-11-28.log) has SHA-256 `30f626511b23d04dd32372cb539e6d432202287efe9d444fff0883cb0b0ab611`. The [execution receipt](evidence/arm-stage-observer-execution.json) retains the command, complete merged output hash, runtime, exit and source hashes before and after. The [source-preservation receipt](evidence/arm-stage-observer-source-preservation.json), [root source review](evidence/arm-stage-observer-root-source-review.json) and [independent source review](evidence/arm-stage-observer-independent-source-review.json) retain the pre-execution checks.

These local controls establish the reviewed observer behavior on synthetic inputs. They do not establish collection on the hosted ARM worker or identify the Run 118 stall's cause.

## Primary sources

- [CPython v3.12.10 case.py](https://github.com/python/cpython/blob/v3.12.10/Lib/unittest/case.py), dispatch helpers and `TestCase.run`, including its setup/method/teardown/cleanup/result order. Fetched source SHA-256 `45bac6d80a4fc3a0dea8340a80681e30b263f017b4a5002cb8f489a632e0f987`.
- [CPython v3.12.10 runner.py](https://github.com/python/cpython/blob/v3.12.10/Lib/unittest/runner.py), `TextTestResult.startTest` and status output. Fetched source SHA-256 `76d9beb9c21d0d367a1b040a921ad43f90b7971fcc8cacfccd6f9760bedf1ce2`.
- [Actions runner v2.338.2 ActionRunner.cs](https://github.com/actions/runner/blob/v2.338.2/src/Runner.Worker/ActionRunner.cs), lines 275–283. `ProcessFiles` runs in `finally` after the handler. Fetched source SHA-256 `c31156e4c36b8d83ea6dba73eeb0129831d4679db5ef5080beaf29902aeb8381`.
- [Actions runner v2.338.2 FileCommandManager.cs](https://github.com/actions/runner/blob/v2.338.2/src/Runner.Worker/FileCommandManager.cs), command-file initialization, processing and `SetOutputFileCommand`. Fetched source SHA-256 `268729f04fda88a340eaf39e17bfaa2cf2d5ccd1ca8bfd7ea3b59161cedfda14`.
- [Actions runner v2.338.2 StepsRunner.cs](https://github.com/actions/runner/blob/v2.338.2/src/Runner.Worker/StepsRunner.cs), command-result merging, continue-on-error and job-result update. Fetched source SHA-256 `7f89529ca548e704db0e6dc97df1a2d291c0db85ad18701d17db59330861ca6c`.
- [Actions runner v2.338.2 ExecutionContext.cs](https://github.com/actions/runner/blob/v2.338.2/src/Runner.Worker/ExecutionContext.cs), `ApplyContinueOnError` and `UpdateGlobalStepsContext`. Fetched source SHA-256 `d2e079200bf885ec1153a38e65c4eb9186f0348f74a01cc582b208ef992e3f14`.
- [Actions runner v2.338.2 SuccessFunction.cs](https://github.com/actions/runner/blob/v2.338.2/src/Runner.Worker/Expressions/SuccessFunction.cs) and [PipelineTemplateConverter.cs](https://github.com/actions/runner/blob/v2.338.2/src/Sdk/DTPipelines/Pipelines/ObjectTemplating/PipelineTemplateConverter.cs), default success condition and job-status evaluation. Fetched source SHA-256 values are `2b077962f9ce83225a264225d78d5e58bbad329660ee4f70de1b8577794aa44a` and `3388e7b92c8604657649c7f511d845fa22991f3178f8d6c343f0a6a19484a6c9`.

These sources establish framework and runner behavior. They do not establish the lower cause of the Run 118 stall.
