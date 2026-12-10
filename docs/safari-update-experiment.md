# Safari-only update experiment

## November 28, 2026 Run 111 — completed attempt, outcome UNKNOWN

[Run 111](https://github.com/panelreply-business/panelreply-demo/actions/runs/46176746812) tested head `b7f435ed2d42b9f8349aa294c1da7e6eaf9d2380`, merge `4041b02ade8776eea2b0186514e9165ba49306b1`, tree `3cc86d65556b3e5081becb098ddf68040da4d682`, and clean/stable 215-file manifest `ffaad5834395ca64a8181f18b846ddfd5e6694ade23fa2a11de2df5ce13969e7`. It completed with 39 successful jobs and two failures: installed Safari and the aggregate gate. [Final inventory](evidence/run111-final-api-metadata.json).

The event admission matched the approved transition from `a84af17` to `b7f435ed` on own-repository PR8, attempt 1. The original JSON upload completed at 18:42:03 UTC and its screenshots at 18:42:06 UTC, before the experiment invocation. Original outcomes remained four PASS / two ERROR: callback three PASS and spreadsheet one PASS / two ERROR. Native installation and fixture identities matched the required preconditions. [Baseline verification](evidence/run111-safari-baseline-verification.json).

The one fixed `Safari27.2SequoiaAuto-27.2` installation attempt timed out at 600 seconds. Captured stdout and stderr were both zero bytes. The report records `COMMAND_TIME_LIMIT`, forced stop and owned-process reaping, with installation outcome UNKNOWN and overall status INCONCLUSIVE. Cancellation and rollback remain unestablished. No after-install runtime or fixture observation exists. The post child never launched and all six post methods remain NOT_RUN. Source and baseline files stayed unchanged. [Experiment verification](evidence/run111-safari-experiment-verification.json).

The optional step's API conclusion is success because it uses `continue-on-error`. The actual experiment exited 1. That bookkeeping supplies no evidence of installation success, Safari 27.2 execution or repaired uploads. The diagnostic JSON artifact contributes zero product credit and is excluded by the aggregate's `release-*` input filter. There is no post-observation report or diagnostic screenshot artifact.

The ledger remains 32,439 product PASS / two Safari ERROR, 9,440 distinct cases including 7,467 marked generated, with 529 harness passes and 7,153 duplicate observations excluded. Requirements remain 55 automated PASS / one FAIL / seven manual NOT_TESTED. [Aggregate recount](evidence/run111-completed-independent-verification.json). Separately, both Ubuntu hosts pass the 17 supervisor controls and the exit regression. Ubuntu 26 passes all six native isolation methods. Ubuntu 24 remains BLOCKED / zero native cases with `worker_startup_cause_unconfirmed` and `confirmedExternalBlocker=false`. [OCR verification](evidence/run111-ocr-independent-verification.json).

Both products remain NO-GO. The active target remains 10,000 and the full goal remains incomplete. Preserve the original gate, assertions, notification reporting, draft PR8, unchanged main and owner-suspended services. Existing provider, spending, live-data and customer-contact restrictions remain in force. The sections below retain the experiment design reviewed before Run 111. They do not establish a completed installation or post-update test result.

This candidate observes whether the offered Safari update changes the two native upload failures. It does not replace the required installed-Safari gate or add product-test credit.

## Admission and evidence order

The existing `demo-tests.yml` workflow runs its six original Safari methods, finalizes the reports, closes the original and diagnostic sessions, and uploads the baseline JSON and screenshots first. Both artifact uploads must return a successful outcome, an artifact ID and a SHA-256 digest. The original failed step keeps its exit status.

The experiment admits only the next own-repository PR 8 synchronize event from `a84af17af829b3f63622010ba82a0e900d11d2de`. It requires an open, unmerged pull request from `feature/interactive-dual-product-site` into `main`, matching repository identities, `after == pull_request.head.sha`, the PR merge ref and run attempt 1. Cancelled runs cannot enter the step. Missing fields, later branch updates and reruns do not match. This is an event-scoped admission, not a global replay lock.

The registered workflow already runs on pull-request synchronization. No new dispatch API, token permission, default-branch edit or workflow is needed. `workflow_dispatch` remains unchanged and does not activate the experiment.

GitHub identifies the checkout using the PR merge commit. The receipt records that source commit separately from the event's head SHA. Every baseline source-manifest entry and digest must agree with the clean checkout before the install and remain unchanged afterward.

## Exact preconditions

- Intel `macos-15-intel` hosted runner, ordinary user, macOS 15.7.9, build 24G830, architecture x86_64.
- Safari 26.6, build 20624.4.5.18.1, with the app, Info.plist and safaridriver hashes verified in Run 110.
- Original callback results are three PASS. Original spreadsheet results are two ERROR followed by one PASS.
- The original native session, three-mode probe, strict false/true comparison and inventory identify the same unchanged installation. Their cleanup must have completed. The accepted strict capabilities remain exact booleans and the comparison remains BOTH_FAILED.
- The completed ordinary-user inventory offers exactly `Safari27.2SequoiaAuto-27.2`, title Safari, version 27.2, recommended YES, action requirement NOT_REPORTED.
- The 26,973-byte fixture remains readable by the host with SHA-256 `2244272b8541f205097364a2b5f4bddbe508da36a21ae0888e96a7d46085dc18` and unchanged metadata.

NOT_REPORTED does not establish that no restart is required.

## One installer attempt

The implementation uses this fixed argument array once.

```text
/usr/bin/sudo
-n
--
/usr/sbin/softwareupdate
--install
Safari27.2SequoiaAuto-27.2
```

The standard hosted macOS sudo privilege is chosen before the attempt. There is no unprivileged attempt followed by a privilege retry. Stdin is closed and sudo is noninteractive. No shell interprets installer arguments.

The command selects one listed Safari identifier. It supplies no all-updates, OS-download, beta, restart, catalog, preference, license-override, TCC or security option. No installer runs during local harness validation.

The command has a 600-second limit and a combined 256 KiB stdout/stderr cap. The parser keeps fixed classifications and counts, never raw command output. Unknown text, incomplete capture, stderr, contradictory completion, a nonzero status or an explicit restart/session action leaves the install outcome unknown and prevents the post observation.

On timeout, the parent sends TERM to its owned command handle, waits up to five seconds, then attempts KILL with a one-second reap bound. It performs no privileged cleanup retry. Reaping sudo establishes only that the owned process ended. It does not prove that update-service work stopped or that an installation was rolled back. Every timeout or forced cleanup stops the experiment.

Before either process launches, an atomic checkpoint records the attempt and an unknown outcome. A hard interruption therefore cannot leave a claim that installation or all six methods were unexecuted. A timed-out or unconfirmed post child retains its command and cleanup record. Its cases remain EXECUTION_UNCONFIRMED unless validated result files establish their outcomes.

The existing job retains its 25-minute limit. A clock marker runs in its first step. The install cannot start after five minutes have elapsed. The 600-second install and 360-second post-observation caps leave four further minutes for identity reads, cleanup and artifact uploads. The diagnostic step also has an 18-minute cap. These limits do not change any original product-method or native-session timeout.

## Separate observation after the update

The post observation requires the installed Safari app and `/usr/bin/safaridriver` to agree on version 27.2 and its build. The OS version, OS build, architecture, source and fixture must remain unchanged. The fresh native session must identify that observed installation before the first product method starts.

The child calls the existing six product methods with the same runner and assertions. It suppresses only the separate diagnostic attachment after those methods. It does not repeat the three-mode probe, strict comparison or inventory. It uses a separate screenshot directory. A private temporary directory holds the original-format reports until validation completes.

Exported reports use `panelreply-uncredited-safari-update-observation-v1`, `productTestCredit: 0` and `countedAsProductEvidence: false`. Their artifact names begin with `diagnostic-`. The existing aggregate downloads `release-*` only. Its loader also rejects the experiment report formats if they are supplied separately. Baseline files and their uploaded artifacts retain their original bytes and results.

Successful installer output and an observed running Safari 27.2 do not prove that the system has no pending restart. This experiment records what it can observe and makes no release-gate change.

## Primary sources and limits

- [Apple Command-Line Administration, second edition, printed page 50](https://www.apple.com/server/docs/Command_Line_v10.4_2nd_Ed.pdf) documents sudo installation by the exact listed update identifier. This historical Apple guide establishes the install-by-label interface. It does not promise a current output grammar or restart behavior.
- [GitHub hosted-runner administrative privileges](https://docs.github.com/en/actions/reference/runners/github-hosted-runners#administrative-privileges) documents passwordless sudo on hosted macOS runners.
- [sudo 1.9.13p2 manual source](https://github.com/sudo-project/sudo/blob/SUDO_1_9_13p2/docs/sudo.man.in) documents noninteractive mode and signal forwarding. Catchable signals can be forwarded. Forced kill cannot establish update-service cancellation.
- [GitHub pull-request workflow events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request) documents synchronize events, the merge checkout and the separate head SHA.
- [GitHub context reference](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#github-context) documents the webhook payload and the incrementing run-attempt value.
- [Octokit synchronize-event schema](https://github.com/octokit/webhooks/blob/main/payload-schemas/api.github.com/pull_request/synchronize.schema.json) requires the action, number, before, after, pull request and repository fields.

The exact available label and pre-update identity come from the digest-verified Run 110 artifact. Local tests establish admission, command bounds and evidence isolation. They do not establish a successful native installation or repaired file access.
