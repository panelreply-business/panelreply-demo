# Windows SQLite observation in development CI

## Scope and admission

This workflow addition invokes the existing inactive SQLite observer once after its current Windows prerequisites succeed. It changes no observer, native component, fixture, application or accounting source. The eight scenarios and 72 planned phases remain unchanged. Native execution of this integration is pending.

Admission requires a pull-request event for PR8 in `panelreply-business/panelreply-demo`, with the head repository matching the repository running the workflow. The existing pinned build, all 15 native component cases, component evidence controls, SQLite output controls and original component-artifact upload must each succeed. The original steps retain their commands, conditions and required failure behavior. Four step IDs let the new condition reference their outcomes.

The diagnostic follows the completed original artifact upload. It uses that same job's freshly built component directory. The unchanged loader binds the Node executable, native artifacts, toolchain and source manifest, then rechecks source and build identity after observation. No old build or downloaded binary replaces the current build.

The workflow creates a new output directory outside the repository without overwriting an existing directory. Only successful directory creation enables the separate diagnostic upload. The existing observer selects a fixed local volume by observed NTFS metadata and persistent ACL support, creates a new synthetic run fixture and creates each private scenario directory through the normal component. It does not assume that a particular volume letter uses NTFS.

## Evidence and outcomes

The invocation supplies only `--build-directory` and `--output`. It runs the existing combinations of SQLite-created or component-precreated main database, DELETE or WAL mode, and commit/close or owned-child forced termination. No additional SQL, retry or test method is introduced.

The report and observation journal upload as `diagnostic-windows-sqlite-observation-attempt-*`. The existing component artifact retains its original name and paths. The release aggregator still downloads only `release-*`, so these observations add no product executions or passing cases.

Only the two new diagnostic steps use `continue-on-error`. Their process failures and partial records remain visible, while the original required steps retain their outcomes. GitHub distinguishes a step's original outcome from its conclusion after this setting. An optional step's success conclusion is not proof that an observation completed. Inspect the command result, report, journal integrity and cleanup evidence.

The observer keeps `acceptance: NOT_ESTABLISHED`, `releaseCredit: false` and `productPassing: 0`. Even `OBSERVATIONS_COMPLETE` means collection completed. Strict `WRONG_OWNER` or `UNSAFE_DACL` results can remain recorded as rejections in such a report. They do not become adapter acceptance.

The new observation step has a five-minute outer limit. Its existing 180-second observation deadline, owned-child limits and cleanup rules stay unchanged. The job retains its 15-minute limit. Cancellation or an outer timeout cannot establish cleanup, and incomplete evidence remains incomplete. The original component artifact has already uploaded before this diagnostic begins.

## Remaining limits

This invocation does not add the missing TokenDefaultDacl or SQLite compile-options observations. The current token owner field does not describe the token's default DACL. The upstream Win32 VFS's treatment of `SQLITE_TMPDIR` does not establish confinement for this Node runtime's temporary files.

Temporary files, explicit checkpoint coverage, full sidecar recreation, VACUUM/backup, hostile reparse substitution, standard-user acceptance and restore publication remain open. Process termination does not establish power-loss durability. The component's 1 MiB file limit does not satisfy the application's 64 MiB recovery boundary. Neither product loads this adapter, and both products remain NO-GO.

The [frozen source follow-up](evidence/windows-sqlite-readonly-followup-2026-11-28.json) records the source locations, native prerequisite evidence and upstream references behind these limits. Its bytes and SHA-256 `c559bd025ebe45aeecf616e21f37d8d930d728042891b6ca0f332fc063944b24` are preserved.

## Verification boundary

Local verification is limited to YAML parsing, workflow preservation, admission and artifact-path checks, and source inspection of the existing CLI and scenario catalog. No native observer, build, component or harness controls run locally for this change. The first native result must bind the integrated source and same-job build, retain every planned phase and strict rejection, and verify journal and cleanup evidence. A successful CI job alone cannot supply that result.

The [static integration receipt](evidence/windows-sqlite-ci-wiring-verification-2026-11-28.json) records the reviewed source hashes, preservation checks and validation limits.

GitHub references: [step outcomes and conclusions](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#steps-context), [optional-step failure behavior and time limits](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idstepscontinue-on-error).
