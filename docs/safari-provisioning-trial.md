# One Safari provisioning trial before native sessions

## November 28, 2026 Run 113 and the cleanup-control correction

[Run 113](https://github.com/panelreply-business/panelreply-demo/actions/runs/46184574972) admitted the transition from `7d497820` to `4281ee4`, but its native harness recorded 96 passes and one failure among 97 controls. The new synthetic Python-child byte-cap control passed its 257-byte limit assertions and then reported cleanup UNCONFIRMED. Its log included a subprocess-still-running ResourceWarning. That control supplied a 0.05-second TERM wait and a 0.5-second KILL/reap wait. The evidence does not identify whether the terminal cleanup failure was a timeout or an OSError, or establish a kernel cause.

Preflight preparation was skipped after the harness failure. Its upload found no file. The provisioning helper ran only PRECHECK, with installerAttempts 0 and installer NOT_RUN. Both required product reports remained BLOCKED with three NOT_RUN records each. No native session started and no installed runtime identity was observed. Both archives and all 221 source-manifest entries were verified against published head `4281ee4df413ab27ab4e47705a4e1f2cc5bb674d`. The saved verification receipt has SHA-256 `db9862398318e1578dd3edf5d955c06551e05e80b6d5e39cc95ae6cbcc5cdc30`. This failure remains part of the history.

The correction keeps the real byte-cap control's 1-second capture limit, 257-byte cap and every capture, reaping and descriptor assertion. It now uses the actual installer's existing cleanup constants, 5 seconds for TERM and 1 second for KILL/reaping. Deterministic doubles separately verify custom short-bound forwarding, expected TERM timeout escalation, successful reaping and terminal timeout/OSError handling without depending on wall-clock scheduling.

The capture helper adds only fixed cleanup stage/class metadata. Expected TERM-wait timeout escalation is separate from terminal cleanup failure. The failing API stage and TIMEOUT/OS_ERROR category appear in the real control's assertion message if it fails again. The original capture reason and all signal, wait, deadline and success decisions remain unchanged. This is a harness-contract correction and evidence improvement, not a proven production cleanup repair.

Final source and preflight-file observations are now independent. An unavailable observation remains null. A missing preflight file cannot relabel a successful source comparison as mutation. Confirmed provisioning still requires both observations to be exactly true.

After verifying zero installer attempts in Run 113, this changed-source trial renews only the next own-PR8 transition from published `4281ee4`, attempt 1. It does not rerun Run 113 or authorize a repeated attempt. Native acceptance remains pending.

## Trial scope

This candidate changes the order for one admitted CI run. It prepares the exact offered Safari update on a fresh hosted worker before this job starts any native Safari session. Confirmed provisioning permits the same six required product methods once. Any unconfirmed outcome leaves all six NOT_RUN and fails the required gate. The installer contributes zero product credit.

The existing platform policy does not pin Safari 26.6. This is still a one-shot trial, not a durable provisioning policy. A later source-reviewed change would be needed after native acceptance. Later branch updates and reruns do not automatically repeat this installation.

## Evidence behind the order

[Run 111](https://github.com/panelreply-business/panelreply-demo/actions/runs/46176746812) attempted the exact offered label after the baseline sessions. The command reached 600 seconds with zero captured stdout and stderr. Its outcome remains UNKNOWN. Reaping the owned process did not establish cancellation or rollback.

[Run 112](https://github.com/panelreply-business/panelreply-demo/actions/runs/46180584874) preserved four PASS and two ERROR on stock Safari 26.6. Its ordinary-user PTY inventory completed with 495 stdout bytes, no stderr, first output at 17.021 milliseconds and total duration 8.649261 seconds. That validates this transport for a read-only inventory command on the actual Mac. It does not establish installer behavior or prove the earlier timeout was caused by buffering or an open application.

The fresh-worker order avoids opening Safari through our native harness before the attempt. It does not establish that no Safari process exists on the hosted image. A bounded process-name snapshot reports only exact name counts, not executable identity, persistence or a blocker. The helper performs no separate app-quit, app-kill or prompt action. The updater itself can report application-quit phases.

[Apple's Safari 27.2 release notes](https://developer.apple.com/documentation/safari-release-notes/safari-27_2-release-notes) list its October 26, 2026 release and availability for macOS Sequoia. This supports choosing the offered stable runtime. It does not establish a fix for the observed native file-access failure.

## Exact admission and evidence order

Only the next own-repository PR 8 synchronize event from `4281ee4df413ab27ab4e47705a4e1f2cc5bb674d`, on attempt 1, can enter the trial. Admission also requires the open, unmerged `feature/interactive-dual-product-site` pull request into `main`, matching own-repository identities, matching event head/after SHA, the PR merge ref and the hosted Intel macOS environment. The registered workflow already accepts this event. No new dispatch route, token permission or main-branch change is needed.

1. Read clean source, fixture, installed app/driver/host identity and ordinary update inventory. No native session starts.
2. Persist and upload the preflight JSON. Require the upload's successful outcome, artifact ID and SHA-256 digest before installation.
3. Recheck the preflight, current source, fixture, base installation and remaining job budget. Persist an attempted/unknown checkpoint before calling the installer.
4. Attempt the one fixed installation command. Persist its bounded transport and completion observations.
5. Read the runtime and fixture after the attempt, including after timeout when those observations remain available. Recheck source and preflight bytes.
6. Permit the existing runner only after confirmed completion and two matching target installation observations. Revalidate the receipt and current identity, then compare another fresh installation observation before WebDriver startup.

Source binding uses the shared source-manifest implementation and its digest. It does not assume a fixed number of files. The tested PR merge SHA is recorded separately from the event head SHA.

The exact initial installation is Safari 26.6, build 20624.4.5.18.1, on Intel macOS 15.7.9, build 24G830, with the observed app, Info.plist and safaridriver hashes. The host-readable fixture remains 26,973 bytes with SHA-256 `2244272b8541f205097364a2b5f4bddbe508da36a21ae0888e96a7d46085dc18` and unchanged metadata. Inventory must offer exactly the observed Safari candidate `Safari27.2SequoiaAuto-27.2`, title Safari, version 27.2, recommended YES, action NOT_REPORTED. NOT_REPORTED leaves the action requirement unknown.

## One fixed command and bounded observations

```text
/usr/bin/sudo -n -- /usr/sbin/softwareupdate --install Safari27.2SequoiaAuto-27.2
```

The command uses the standard hosted macOS privilege chosen before the attempt. There is no privilege retry. Stdout alone receives a PTY. Stdin stays DEVNULL, stderr stays a separate pipe, shell execution stays disabled and the child starts a new session without input forwarding or controlling-terminal setup.

| Operation | Bound |
| --- | --- |
| Inventory | Existing 30-second command and 64 KiB capture |
| Process names | 2 seconds, 64 KiB, 2,048 physical lines |
| Installer | One attempt, 600 seconds, 256 KiB combined retained output |
| Installer cleanup | TERM up to 5 seconds, then KILL and up to 1 second to reap the owned process |
| Phase parsing | 2,048 lines, 2,048 bytes per line |
| Each runtime observation | Three read-only commands, each with the existing 20-second bound, plus local plist and file hashing |
| Workflow | Existing 25-minute job, 4-minute preflight step and 16-minute provisioning step |

The install cannot begin after 300 seconds from the early job marker. The marker precedes checkout and dependencies. The installer deadline and step budget reserve time for receipt persistence and the unchanged runner. They do not extend any product-method timeout.

The process-line cap increases from 512 to 2,048 after Run 112 exceeded the earlier limit. Byte and time limits stay unchanged. Captured LF-line/fragment count survives rejection. Rejected process output keeps name counts unknown.

Capture retains byte counts, first-byte timing, EOF mechanism, exit/cleanup state and fixed output classifications. No raw output, process arguments, log messages or private paths enter the diagnostic artifact. The helper never selects all updates, downloads an OS, changes catalogs or preferences, restarts the worker, alters TCC/security, or applies a fallback.

## Completion, unknown outcomes and original accounting

The historical strict completion parser remains unchanged. Native admission requires exit zero, complete capture, closed descriptors, reaped owned process, no forced stop, exact target completion and command completion, plus matching stable Safari/safaridriver 27.2 identities. OS version/build/architecture, source and fixture must remain unchanged.

Separate phase counts preserve recognized app-quit, download, install, completion or error statements even when overall completion is unknown. The last recognized phase is recorded per stream. No chronological order across stdout and stderr is claimed. Partial, unknown or unrecognized output cannot authorize native tests. A hard interruption may leave only the attempted/unknown checkpoint, without later output or runtime observations.

A timeout, forced cleanup, failed write, missing receipt, unknown output or changed identity blocks native startup. Observing Safari 27.2 after an unknown installer result cannot satisfy admission. Cancellation, update-service termination, rollback and absence of a pending restart remain unestablished.

The existing runner emits its original six method records and exit decision. An unconfirmed trial records six NOT_RUN, contributes no passes and fails the required gate. A confirmed trial executes the original methods once with unchanged assertions and accounting. Product failures remain failures. Its fresh native identity must match the receipt before WebDriver startup.

The separate three-mode probe, strict-file comparison, piped inventory attachment and PTY inventory are suppressed for the admitted trial after provisioning. The original method-level observations stay intact. Historical Run 111 helpers, installer admission and Run 112 evidence remain unchanged. Trial preflight/result artifacts start with `diagnostic-`, remain outside `release-*` aggregation and receive zero product credit. Only the original six required method outcomes enter product accounting.

## Why no alternate JavaScript read route is added

The existing selected native File failed both arrayBuffer and FileReader reads. Run 112 also retained an owned-fixture `file-read-data` denial for `com.apple.WebKit.Networking`; incomplete log coverage remains visible. No native File.stream or object-URL fetch success has been observed in the current evidence.

At upstream WebKit revision `862e1827a0d4bac1c761e9d44abd96fc11062f8f`, [Blob](https://github.com/WebKit/WebKit/blob/862e1827a0d4bac1c761e9d44abd96fc11062f8f/Source/WebCore/fileapi/Blob.cpp) and [FileReaderLoader](https://github.com/WebKit/WebKit/blob/862e1827a0d4bac1c761e9d44abd96fc11062f8f/Source/WebCore/fileapi/FileReaderLoader.cpp) route these reads through blob loading. [BlobRegistryImpl](https://github.com/WebKit/WebKit/blob/862e1827a0d4bac1c761e9d44abd96fc11062f8f/Source/WebCore/platform/network/BlobRegistryImpl.cpp), [NetworkDataTaskBlob](https://github.com/WebKit/WebKit/blob/862e1827a0d4bac1c761e9d44abd96fc11062f8f/Source/WebKit/NetworkProcess/NetworkDataTaskBlob.cpp) and [BlobResourceHandleBase](https://github.com/WebKit/WebKit/blob/862e1827a0d4bac1c761e9d44abd96fc11062f8f/Source/WebCore/platform/network/BlobResourceHandleBase.cpp) show shared underlying file references and file-access preparation. This is source-based evidence against treating another JavaScript entry point as an independent file grant. It does not identify Safari 26.6's shipped revision or rule out every frontend/lifetime defect. Product File handling remains unchanged.

## Primary sources and limits

- [Apple command-line administration, printed page 50](https://www.apple.com/server/docs/Command_Line_v10.4_2nd_Ed.pdf) documents installation by the exact listed update label. This historical guide does not guarantee a current output grammar or restart behavior.
- [GitHub hosted-runner privileges](https://docs.github.com/en/actions/reference/runners/github-hosted-runners#administrative-privileges) documents passwordless sudo on hosted macOS. The [versioned sudo manual](https://github.com/sudo-project/sudo/blob/SUDO_1_9_13p2/docs/sudo.man.in) supports noninteractive mode and the limits of signal forwarding.
- [GitHub PR events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request), [context fields](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#github-context) and the [Octokit synchronize schema](https://github.com/octokit/webhooks/blob/main/payload-schemas/api.github.com/pull_request/synchronize.schema.json) support the event/merge/head/attempt checks.
- [Python subprocess](https://docs.python.org/3.12/library/subprocess.html), [Apple openpty](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/openpty.3.html) and [Apple setsid](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/setsid.2.html) support the descriptor/session boundaries. Run 112 supplies actual Mac read-only transport evidence.
- [Macjutsu/super issue 279](https://github.com/Macjutsu/super/issues/279) contains a first-hand February 2025 updater log with app-quit, download and installation phases. It ends in an installation error. Those strings support bounded phase recognition, not installation success or a current output guarantee.

Local harness controls exercise admission, command arguments, transport bounds, persistence failure, runtime/source/fixture drift and original-case accounting with synthetic children or doubles. They execute no Apple installer or native Safari session. Native provisioning and the six required product outcomes remain pending the admitted CI run.
