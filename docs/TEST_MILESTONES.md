# Test milestones and counting policy

## November 28 Run 109 — OCR cleanup verified; scrolling repair and Safari inventory prepared

[Run 109](https://github.com/panelreply-business/panelreply-demo/actions/runs/46171806777) tests development head `bc666b9d38011ddb013012e30e81a7df09046e81`, merge `11795284c626bc3d1a35d72139eabd9697202bb7`, tree `fb17bc8b926fb052cce3d552aa05a98e7d247a58`, clean/stable executable manifest `5b7f60b89013669129c9bc362886a79e13f56c348a98d1340f920c8603869668`. All 212 native-report source entries match the published head. At 17:58 UTC, 37 jobs passed, installed Safari and static Intel Mac WebKit failed, and Apple Silicon remained in progress. The aggregate had not started. Do not substitute the prior Run 108 ledger for this unfinished run.

The OCR supervisor repair passes all six actual Ubuntu 26 isolation methods. Cancellation and timeout each confirm separate supervisor, Bubblewrap monitor and namespace-child identities are absent. Across the five injected methods all 15 signal-zero probes report ABSENT. Both Ubuntu hosts passed all 16 supervisor controls without the modeled-ownership option. Ubuntu 24 native readiness remains BLOCKED with zero executed cases at RTM_NEWADDR; no privileged retry occurs. [Exact-source OCR verification](evidence/run109-ocr-independent-verification.json). Windows remains 15/15 PASS with fixture cleanup and native/build identities verified. [Windows verification](evidence/run109-windows-independent-verification.json).

The Safari pair is COMPARABLE / BOTH_FAILED. Both exact false/true capabilities were returned and accepted. Strict mode scrolled 176 pixels and focused the enabled input, but both single native reads still rejected NotReadableError/code 0. Original, three-mode and paired installation identities all match. Original callback outcomes remain three PASS; spreadsheet remains one PASS and two ERROR. This does not support changing product geometry or adopting strict mode as a repair. Current logs remain UNAVAILABLE with unsupported trailing records and no in-interval matches; earlier Run 108 positive denials remain valid. [Safari verification](evidence/run109-safari-verification.json).

The static WebKit keyboard journey now captures the earlier QA-26-08 failure mechanism: pointer down reaches the sample button, the page scrolls 321 pixels before pointer up, the click lands on a section, and the handler never runs. The prepared production repair removes only the root document's global smooth-scroll declaration and refreshes its exact style CSP hash. Keyboard order, focus styling, scroll padding, conversation scrolling and every browser action/assertion remain unchanged. All 56 existing demo Node checks and build/CSP integrity checks pass. The unchanged Mac WebKit journey must verify the repair in CI. [Failure trace](evidence/run109-static-pointer-independent-verification.json) and [candidate review](evidence/static-focus-candidate-review-2026-11-28.json).

A separate read-only Safari update inventory is prepared after the original outcomes and both prior diagnostic reports persist and close. It invokes only `/usr/sbin/softwareupdate --list` as the ordinary user on the unchanged Intel macOS 15 installation. The bounded parser reports only Safari candidate fields. Missing action remains NOT_REPORTED; incomplete, unknown, timed-out or changed-identity results stay inconclusive. Its 55/55 harness checks pass. No update is selected, downloaded or installed, and no product outcome or gate is replaced. [Inventory verification](evidence/safari-update-inventory-verification-2026-11-28.json).

The approved development-branch remediation continues with December 7 priority. Both products remain NO-GO, active target 10,000, with manual/operating gates open. Main, draft PR status, service suspension, notifications, provider activation and live-data/contact boundaries remain unchanged.

## November 28 Run 108 — native file denial observed; OCR cleanup repair prepared

[Run 108](https://github.com/panelreply-business/panelreply-demo/actions/runs/46169489364) tested development head `af916ae0b30f2999e6c14f33d52689feda48bf4b` through merge `17235a3663e5e5790d91530f4c34ea7905131199`, tree `a53e5e8dcb62ceb667bfb73cfc95a320927c0e6e`, clean/stable executable manifest `8287a8e4b08e01c4a972cf4e694e2ca6f30d904bf3713d81913804dcf1ebcd63`. All 209 manifest entries match published source. The completed run has 39 successful jobs and two failures (installed Safari and the aggregate), with 50 artifacts inventoried. [Artifact verification and aggregate recount](evidence/run108-remediation-2026-11-28.json).

Windows remains 15/15 PASS. Ubuntu 26 native OCR passed all six cases in this attempt, but its runtime is unchanged from the Run 107 reaping failure. That intermittent pass does not resolve the defect. The aggregate remains 32,431 product PASS, two ERROR and 9,432 distinct cases (7,467 generated). It excludes 527 harness passes and 7,153 duplicate observations. Automated requirements remain 55 PASS / one Safari FAIL; seven manual requirements remain NOT_TESTED. Active target stays 10,000. Both products remain NO-GO.

Both original Safari uploads still reject their original File.arrayBuffer call with NotReadableError/code 0. Each original interval now retains an owned-fixture SANDBOX_FILE_READ_DENIED event. The recorded sender is kernel; the schema does not identify the exact denied process or distinguish read-data from read-metadata. Capture completes, but an unknown trailing JSON record keeps the overall observation UNAVAILABLE. The three fresh native selections on about:blank still reject, including the enabled input. No product-code or input-disabling repair is established. The next bounded check compares accepted strict-file-interactability false/true capabilities in separate uncredited native sessions, preserving every original case and its exit decision. The prepared comparison passes 48/48 Linux harness checks and independent source review. It also records allowlisted denied-process and file-operation fields for future native log events. Native capability acceptance and comparison remain unverified. [Comparison verification](evidence/safari-strict-comparison-verification-2026-11-28.json).

The OCR cleanup repair now uses one disposable subreaper for each required-mode worker. It kills only owned children, handles live descendants during startup, and waits for kernel-confirmed absence. Failed cleanup closes the service. Recognition deadlines, sandbox arguments, seccomp policy and all six native assertions remain intact. Root's integrated Node/API/HTTP gate passed 9,347 checks (9,154 product and 193 harness), with no failure, skip or source change. The 16 process controls passed with only ownership enumeration modeled on this local host. Actual native isolation remains untested here: the candidate fails before worker creation because this container omits the required child-list interface. Ordinary Ubuntu CI must establish native acceptance. [Repair and validation receipt](evidence/ocr-worker-cleanup-2026-11-28.json).

The owner's approved development-branch publication remains authorized. December 7 failure remediation takes priority. Main, the draft PR state, both owner-suspended services, provider activation, spending and live data boundaries remain unchanged.

## November 28 Run 107 — native Safari read reproduced; OCR reaping defect identified

Diagnostic source `8225d6c9b518d0a752baebcead79362a1988b188` was published to the existing development branch and draft PR8 after 40 harness checks passed. [Run 107](https://github.com/panelreply-business/panelreply-demo/actions/runs/46167231758) completed with 38 successful jobs and three failures across 41 jobs. All 50 artifacts were inventoried. Tested merge `6d7b6fd61dd8f19ba65422eb382376d5ffcc49df` has published tree `adcb2178ffd54d94c9bc4c7deef9027e79d5e0d9`, clean/stable executable manifest `91d7205d8824c26255c87ccbab4c8464f8a39babb6768fcf8b3fc3228a5128c1`. [Verified native evidence and aggregate recount](evidence/run107-remediation-2026-11-28.json).

Windows remains 15/15 PASS. The aggregate remains 32,431 product PASS, two ERROR, 9,432 distinct cases (7,467 generated), with 527 harness passes and 7,153 duplicate observations excluded. The new uncounted Safari probe contributed zero cases. Automated requirements remain 55 PASS / one Safari FAIL; seven manual requirements remain NOT_TESTED. Active target remains 10,000; no full goal or product release acceptance is established.

Both original Safari failures now capture the original native-selected File.arrayBuffer rejecting NotReadableError/code 0 once, with the original receiver and no added reads. A separate stable installed Safari session repeats that error on three fresh trusted native selections, including an enabled input on about:blank. The fixture remains 26,973 bytes with unchanged identity/hash. The failure therefore reproduces without product code or input disabling, but no native authorization cause is established. Native log observations are UNAVAILABLE (4-second command limit and unsupported event schema). A bounded log-capture correction now passes all 42 affected harness checks and source review. It uses an 8-second diagnostic-only budget, retains complete matching events from partial captures and reports fixed schema shapes while keeping unknown streams UNAVAILABLE. Original Selenium, input, assertion, security and product behavior remain unchanged. [Correction verification](evidence/safari-log-schema-correction-verification-2026-11-28.json).

The Ubuntu 26 restricted OCR host check newly fails 5/6 cases at the existing timeout absence assertion. Its killed Bubblewrap monitor is absent, while the killed namespace child remains a same-identity zombie reparented to PID1. Runtime/test/workflow OCR source was unchanged from Run 106. The runtime kills the monitor before it can reap the child. Pinned Bubblewrap also has a clone/eventfd/PDEATHSIG startup window, so a wait-only cancellation repair is insufficient. An isolated per-invocation unprivileged supervisor is being prepared to retain ownership, kill only its own unreaped children and reap before returning. Namespace/seccomp/resource limits and strict process-absence assertions remain required. Native acceptance is pending Ubuntu CI. This local host blocks Bubblewrap namespace setup and omits the owned-child proc listing, so local model/real-process controls must not be called a native isolation pass.

Active worktrees: `/workspace/scratch/295f657b2ab3/panelreply-current` for integration/checkpoints, `panelreply-safari-original-read` for bounded diagnostic capture, and `panelreply-ocr-timeout` for process supervision. Continue those candidates, review exact changes, run applicable checks, publish lease-safe updates to the same development branch, and inspect completed exact-source CI. Keep December 7 failure remediation first, both services owner-suspended, main unchanged, PR8 draft and all notifications/assertions/gates enabled.

## November 28 Run 106 — Windows failure repaired; Safari remains open

The owner explicitly approved publication. The prepared 20-file tree was published as `5de9c53ba401633e817bbfb4b67262dc0b9554e7` on `feature/interactive-dual-product-site` and draft PR8. The remote tree `e0932777874b86c0f1ff11cc504e63dd2739b9fc` exactly matches prepared local checkpoint `89fc969e9372bfd4365c3dc25f42b393f56a5f53`. Local Git lacked HTTPS credentials, so the connected GitHub API published the same tree using an expected-head-checked, non-force fast-forward update. Earlier publication blocks below are historical and superseded by the owner's approval and completed publication.

[Run 106](https://github.com/panelreply-business/panelreply-demo/actions/runs/46164757475) completed November 28 at 11:34:14 AM EST with 39 successful jobs and two failures across all 41 jobs. Tested PR merge `0a00415019b305806a136b7d5e851626e8b7ebae` has the published tree and clean, unchanged manifest `29408fc95deba13f4f56eb9871ddb4e4b317abf2b739aa983582e8aa4e2997ad`. All 50 artifacts were inventoried. Downloaded Windows, Safari, selected browser and aggregate evidence was hash-verified. The aggregate ledger was independently recounted; this was not a rebuild from every raw archive. [Verified evidence](evidence/run106-remediation-2026-11-28.json).

The Windows fixture repair passes all 15 native component cases. The previously failing unprotected directory now has an unprotected DACL; its original rejection/unchanged-state assertions and the null, empty and broad-root variants all execute and pass. Fixture cleanup succeeds. Production storage policy and substantive assertions are unchanged. These component checks receive no product portfolio credit.

The new known-project explicit-reload browser regression passes all nine Linux x86_64, Intel Mac and Apple Silicon executions across Chromium, Firefox and bundled WebKit. Five added client-state cases also pass. Installed Safari remains separate: callback 3/3 PASS, spreadsheet 1/3 PASS and two upload ERROR. The aggregate fails because the installed Safari spreadsheet requirement is unresolved. No other CI job or automated platform requirement failed. Do not claim the Safari cause has been established by later diagnostic reads.

The completed source-bound ledger records 32,431 product PASS, two ERROR and 9,432 distinct cases, including 7,467 generated cases. Callback: 14,164 PASS / 3,519 distinct. Spreadsheet: 15,925 PASS / 4,212 distinct / two ERROR. Shared: 2,342 PASS / 1,701 distinct, counted once. Exclude 527 harness passes and 7,153 duplicate observations. Automated requirements: 55 PASS, one FAIL. Seven manual requirements remain NOT_TESTED. The active target stays 10,000 and fullGoalAchieved is false. Both programs remain NO-GO for customer trial/release because their other operating, OCR and manual gates remain open.

Current continuation work adds test-harness-only observation of the original native File read, bounded native log categories and a separate uncredited selected-file timing probe. The final 40-test harness suite passes, and the exact tested file bytes were verified against this candidate. Native execution on the changed diagnostic source remains pending. Original product behavior, test assertions, security controls, notifications and six Safari outcome records are preserved. [Diagnostic scope and verification](evidence/safari-file-read-diagnostics-2026-11-28.json). Keep the December 7 failure-remediation priority and existing 10 AM America/Detroit schedule through December 20. Main remains `c6152b38ae2e3a824e6a81199aa0d757d47a19ae`, PR8 draft/unmerged, and both services owner-suspended. [Publication receipt](evidence/approved-publication-2026-11-28.json).

## November 28 publication block — local work preserved

The combined candidate remains local at `80f27786f4c23cd7b4b2f6c9d0e06f39e6f5dc50` before this checkpoint. Normal publication to the existing feature branch was rejected by automatic approval review. After read-only verification of the public repository, owner permissions, PR8, prior authorization and all 20 changed paths, one re-evaluation was also rejected. The reviewer requires direct user-authored approval for disclosure of the code, tests, documentation and synthetic evidence to this public repository. Do not retry through another tool or destination without that approval.

Remote `feature/interactive-dual-product-site` remains `ce469d35319484bad06de22c6af3c75eefc4f956`; main remains `c6152b38ae2e3a824e6a81199aa0d757d47a19ae`; PR8 remains draft and unmerged. No new CI run started. Run 105 is completed with the recorded 38 successful and three failed jobs. Both local implementation commits and all verification evidence are retained. Local working tree and final native fixture compile/run claims remain separate from Run 105.

Local verification is complete for the available bounded repair scope: 73/73 client checks, full Node/API/HTTP 9,337/9,337 (9,146 product and 191 harness) on recovery source, and independent source review. Browser execution is blocked by missing browser binaries. The Windows fixture-only patch requires native Windows CI. The final combined executable manifest is `29408fc95deba13f4f56eb9871ddb4e4b317abf2b739aa983582e8aa4e2997ad`. No new customer data, credentials, purchases, deployments or live providers were introduced. The payload scan found no credential/private-key/signed-download patterns in changed files or decoded test evidence.

Required next action: obtain direct approval to publish these changes to `panelreply-business/panelreply-demo`, branch `feature/interactive-dual-product-site`, updating draft PR8. Then refresh refs, use a fast-forward-only normal push, verify exact-source CI, and continue the documented native Safari, OCR, pending-create/upload recovery and operating work. The daily automation remains enabled at 10 AM America/Detroit through December 20. Do not claim continuous execution between scheduled runs or claim the blocked publication succeeded.

## November 28 follow-up — Windows fixture candidate queued with recovery verification

The known-project recovery repair is committed as `64761cd045854dec0e169151ffe4bac4e1e72669`. Its full local Node/API/HTTP run passed 9,337 checks (9,146 product and 191 harness), with no source change during execution. The added browser journey remains unexecuted locally because no browser binary is installed. Do not transfer the prior Run 105 ledger to this new source.

The Windows fixture-only candidate `cd376d7182302fe39578bef1fa5a366739b4881d` explicitly enables inheritance on a newly created disposable unprotected directory using its existing non-null DACL and an exact held handle. All native test cases, rejection/identity assertions and product storage policy remain unchanged. Static review and whitespace checks pass. Native compilation and all 15 component cases remain pending Windows CI; this adds no product-test credit. [Fixture evidence](evidence/windows-fixture-inheritance-2026-11-28.json).

The current combined candidate needs ordinary PR CI, including the new spreadsheet browser case and the native Windows component. Run 105 remains the latest completed portfolio ledger: 32,402 PASS, two ERROR and 9,426 distinct cases. The existing task remains enabled for November 29 at 10 AM EST. Both products remain NO-GO, and no public service or main-branch state changed.

## November 28 follow-up — Run 105 verified and known-project recovery

[Run 105](https://github.com/panelreply-business/panelreply-demo/actions/runs/46157703256) completed November 28 at 10:13:25 AM EST on head `ce469d35319484bad06de22c6af3c75eefc4f956`, PR merge `6ed5e4dccaf3426961ef00f7f68a03104514db55`, matching tree `e98f3570a6afef4e625d46326249181f3ff02d71`, manifest `2205b7778ffb02bf626706cb5f8abd51e335f64bcc50a9ebee08b047cfc1e212`. All 41 jobs and 50 artifacts were inventoried. Thirty-eight jobs succeeded and three failed. The aggregate and Windows component archives were downloaded and verified against GitHub SHA-256 digests. Recounting the published execution ledger confirmed unique case/platform keys, totals, scopes and exclusions. This is not reconstruction from every raw input archive. [Verified evidence](evidence/run105-review-2026-11-28.json).

The completed ledger records 32,402 product PASS and two ERROR across 9,426 distinct cases, including 7,467 generated cases. Callback: 14,164 PASS / 3,519 distinct. Spreadsheet: 15,896 PASS / 4,206 distinct / two ERROR. Shared: 2,342 PASS / 1,701 distinct, counted once. Exclude 527 harness passes and 7,148 duplicate observations. Fifty-five automated requirements PASS, one FAIL (installed Safari spreadsheet), and seven manual requirements remain NOT_TESTED. The active target remains 10,000 and firstGoalAchievedAt remains unset. Do not add this run to older-source totals.

The thirteen callback profile regressions appear as 52 PASS executions across four Node platforms. The new recovery candidate's five Node methods and one unexecuted browser method are not added to that completed ledger. Its local 9,146 product checks are working-tree evidence and are not additional portfolio credit. The policy JSON is unchanged. The full goal remains false while platform requirements and recorded errors remain unresolved.

Both products remain independent NO-GO for customer trial and release. Run 105 qualifies its recorded source only and does not transfer to the new recovery candidate. Keep both public services owner-suspended, PR8 draft/unmerged and main unchanged. The existing daily task remains enabled at 10 AM America/Detroit through December 20, with the next scheduled run November 29. No duplicate task, deployment, provider activation, customer contact or spending.

## November 28 — callback profile receipt/recovery candidate and Run 102 reconciliation (America/Detroit)

[Run 102](https://github.com/panelreply-business/panelreply-demo/actions/runs/45846190348) completed November 26 at 10:27:12 AM EST on head `b273a3d811707fd1a26f3f0e6f8e16546f78a9b3` through PR merge `2e1c44245b69dcf06548a391696f0654c3a56543`, tree `82c90a5c5f688de70698460399c7bc390ad4c8f7`, manifest `9d6f2f8b1e18f4f38508162b32dce6025ef43e3e25344f6ebeb4e0858b6c4e1f`. Main `c6152b38ae2e3a824e6a81199aa0d757d47a19ae`; PR8 draft/unmerged, no other open issues or reviews/comments. All 41 jobs (37 success, three failure, one cancelled) and 48 artifacts inventoried through the 100-item API pages. [Aggregate job](https://github.com/panelreply-business/panelreply-demo/actions/runs/45846190348/job/140010652484) reports clean committed evidence. Artifact 15133061090, reported ZIP SHA-256 `96b5f40c7b484ff486d98b723c72a13194fd17722b828b8324602a08a9175b63`. This is review of completed CI collector output, not independent archive reconstruction or fresh November 28 execution.

Run 102 ledger: 24,964 PASS, zero FAIL, two ERROR; 9,413 distinct cases (7,467 generated). Callback 10,722 PASS / 3,506 distinct; spreadsheet 12,031 PASS / 4,206 distinct / two ERROR; shared 2,211 PASS / 1,701 distinct, counted once. Zero product skips/blocks; exclude 415 harness passes and 7,135 duplicate observations. Required automated rows 45 PASS, one FAIL, ten NOT_TESTED; seven manual NOT_TESTED. Windows bundled Firefox passed; ARM cancelled before runner assignment. No milestone escalation; active target 10,000, achievement timestamp unset. No transfer of Run 102 passes to the changed candidate.

New callback synthetic V8 checks earn zero goal credit. Policy JSON unchanged. **Both products NO-GO for customer trial and release.** Next inspect exact new branch/PR merge and completed ordinary public CI; verify 13 new callback methods and integration gates; add actual-browser profile receipt/reload journey; reproduce permanent spreadsheet refusal recovery (validated known-project reload, unknown create frozen key retained); resolve Windows fixture, Safari upload, OCR quality, ARM and remaining manual/operating gates. Preserve failures; do not retry unchanged ARM restriction as a standalone rerun. December 20 independent readiness review, December 31 first-release target, launch order undecided. No date-driven activation. [Review record](evidence/run102-review-2026-11-28.json).

## November 26 — run 99 attempt 2 and pending-command repair candidate (America/Detroit)

[Run 99 attempt 2](https://github.com/panelreply-business/panelreply-demo/actions/runs/45421164049/attempts/2) completed November 25 at 10:18:44 AM EST. Apple Silicon [job 139298507952](https://github.com/panelreply-business/panelreply-demo/actions/runs/45421164049/job/139298507952) cancelled at 10:18:14 AM, with no assigned runner or executed steps. Do not retry the same runner restriction again without a changed prerequisite. [Aggregate job 139308590385](https://github.com/panelreply-business/panelreply-demo/actions/runs/45421164049/job/139308590385) ran the source-bound collector on Node 24.22.3. All 41 jobs and 49 artifacts inventoried via the 100-item API pages. 36 success, four failures, one cancellation. No later branch run at review. No open issues or PR reviews/comments. Main remained `c6152b38ae2e3a824e6a81199aa0d757d47a19ae`; prior branch head `1b75407e6a76a3769f6f832ca4cd33ade76db74d` differed from tested head `7497a314b6844feb51a2df44be385f26106d804b` only by eight documentation/evidence files. PR8 is draft and unmerged. Tested merge `d61371623c718e0e8118eb41be4ab48b1267a861`, tree `573ced02f53da1cabaf28d7609f4caa03cbf29b8`, manifest `38ade4d889cc405bd2248526c3bb5d915f54a3b3d70b85fed6db5ec011d40354`; CI clean committed evidence.

Historical completed aggregate on that source: 24,951 PASS, zero FAIL, three ERROR, zero SKIP/BLOCKED product entries; 9,409 distinct cases, 7,467 generated. Callback 10,721 PASS / one ERROR; spreadsheet 12,019 PASS / two ERROR; shared 2,211 PASS once. 415 harness PASS and 7,131 duplicate observations excluded. 44 automated PASS, two FAIL, ten NOT_TESTED, seven manual NOT_TESTED. The two FAIL matrix rows are Windows bundled Firefox and installed Safari spreadsheet. Attempt 2 adds no product execution. No independent archive reconstruction this review. Attempt 2 summary artifact 15036277212 SHA-256 `50105757c3789c16c1cc9918e209c876a16c95038a125f99947fbe600255f245`. OCR historical 289/310 exact, 263/263 blank fields, zero review violations; quality FAIL. Native Windows fixture 14/15, Safari callback 3/3, spreadsheet 1/3, Ubuntu 26 native deny 6/6, Ubuntu 24 blocked remain earlier-source results.

New independently reproduced client defects (isolated JavaScript functions from exact prior source with synthetic API/DOM stubs; not browser, full Node, HTTP or production evidence):
- Callback profile receipt, high impact: `workspace/app.js` blob `3d3f7a332a79f80bc70c6c9ce3ee7d4471e1cd53`, saveProfile/renderProfile accept truthy business and facts. After an edited name and approved service answer, a synthetic 200 containing old revision 5 and empty facts replaced the edits, marked the form clean and reported “Business profile saved.” No real write is established. FAIL narrow reproduction. Repair still open: validate identity, full shape, exact normalized submitted fields and fresh revision before rendering; preserve pending draft and provide explicit safe recovery after an uncertain write. Do not confuse current-value readback with writer attribution.
- Spreadsheet project create and source upload, high impact: `workspace/panels.js` blob `3048e7ce1bbdfc6bc37e1c03a7107ba88b05057e`. Both catch paths treated all 4xx as definitive. Synthetic HTTP 408/429 cleared the frozen pending command and unlocked editing before an outcome was known. Candidate excludes 408/429 from definitive refusals, consistent with callback request-save behavior. Four baseline scenarios reproduced; eight candidate isolated scenarios (create/upload × 408/429/403/500) met expected behavior, including same serialized body/key through later 403 then synthetic success, while initial definitive 403 unlocks. Receipt validator, actual persistence and browser transport were stubbed. No additional product count. Four regression methods added to the existing platform client suite; full Node/browser/integration gates NOT TESTED locally. The candidate changes executable/test source; prior totals cannot qualify it. No change to OCR, session/product binding, deletion or provider controls.
- The separate permanent-refusal recovery dead end remains open: known project/update/upload needs explicit validated reload without claiming previous outcome; unknown create identity must not be guessed and its frozen key must not be silently replaced.

Read-only Render PASS for both services owner-suspended, auto-deploy and previews off. Fresh direct GET and full local execution BLOCKED (DNS, missing worktree, Node 22.16.0 rather than 24). Source review confirms fixed entrypoints, product-specific configuration, cookie stems, capability separation, product-specific store selection and no external provider activation. Runtime isolation/recovery on the changed candidate still awaits CI. Do not count synthetic stubs or an installer as tests. No spending, deploy, main merge, customer data/contact or provider activation. Active target remains 10,000, firstGoalAchievedAt unset. Both programs NO-GO for trial/release.

Next: verify the candidate's exact branch/PR merge and completed ordinary public PR CI, including four new methods; do not transfer previous passes. Then implement the profile receipt/recovery repair on a fresh source checkout, reproduce permanent spreadsheet refusal paths and verify native Windows fixture construction, Safari original file-read exception, Firefox navigation and outstanding OCR/host/platform/operating gates. December 20 independent readiness review and December 31 first-release target unchanged; no trial activation. [Evidence](evidence/run99-attempt2-review-2026-11-26.json).

## November 25 — run 99 attempt 1 review and targeted retry (America/Detroit)

[Run 99](https://github.com/panelreply-business/panelreply-demo/actions/runs/45421164049) attempt 1 completed November 24 at 10:21:33 AM EST. Head `7497a314b6844feb51a2df44be385f26106d804b`, merge `d61371623c718e0e8118eb41be4ab48b1267a861`, tree `573ced02f53da1cabaf28d7609f4caa03cbf29b8`, manifest `38ade4d889cc405bd2248526c3bb5d915f54a3b3d70b85fed6db5ec011d40354` (same executable/test/workflow manifest as run 97, not a new source fix). CI reports clean evidence. All 41 attempt-1 jobs inventoried: 36 success, four failure, one cancelled. [Evidence and artifact hashes](evidence/run99-daily-review-2026-11-25.json). Actual summary, Windows and Safari ZIPs inspected; not a complete independent aggregate reconstruction.

Latest completed ledger: 24,951 PASS, three ERROR, zero FAIL across 9,409 distinct cases (7,467 generated). Callback 10,721 PASS/one ERROR (3,506 distinct), spreadsheet 12,019 PASS/two ERROR (4,202 distinct), shared 2,211 PASS (1,701 distinct, counted once). Exclude 415 harness passes and 7,131 duplicate observations. Automated requirements 44 PASS, two FAIL, ten NOT_TESTED; seven manual NOT_TESTED. The decrease from run 97 is mostly cancelled ARM coverage, not a source regression. Keep active target 10,000 and achievement timestamp unset; do not add the runs together.

- Callback fixed Linux/Intel Mac suites pass; installed Safari 26.6 callback 3/3 PASS. Windows Firefox static demo empty-form case ERROR at Page.goto 5s timeout before the validation assertion. Treat as a navigation failure, cause unproven.
- Spreadsheet installed Safari 1/3 PASS, two upload ERROR. In both artifact records Python reads all 26,973 fixture bytes with stable identity and hash before/after. Trusted selection/click events observed, zero policy events, later arrayBuffer and FileReader both NotReadableError, zero saved sources. Original exception not captured; no conclusion that CSP or Safari sandbox caused it. Manual export case passes.
- Native Windows component 14/15, failed WNS.root_security_rejection: the supposed unprotected fixture is actually protected with a single owner grant. Failure occurs before openPrivateDirectory, so this is a confirmed fixture precondition defect, not evidence of unsafe runtime acceptance. Null/empty rejection completed, broad root case not reached. Hardlink case passes. Next native candidate should explicitly construct and independently verify the unprotected descriptor (including the correct inheritance control) only inside disposable fixture storage, then retain all original rejection/unchanged-identity assertions. Do not weaken runtime policy; no code repair claimed.
- OCR 289/310 exact, 263/263 blanks preserved, zero review violations; accuracy FAIL. Linux full Node/API/HTTP 9,124 product passes. Portable Windows and Intel Mac 7,019 each. Native host and manual Excel/physical devices/assistive technology, representative photos, selected-host/offsite recovery and applicable actual provider gates remain open.
- Render read-only check PASS: both user-suspended, auto-deploy and PR previews off. Prior November 24 CI GET guard 2/2 PASS; today's direct GET BLOCKED (DNS).
- Fresh local execution BLOCKED: prior worktree absent, GitHub DNS unavailable, Node 22.16.0 rather than 24. At 10:03 AM EST requested one targeted public-repository ARM job rerun for the missing runner coverage; [attempt 2](https://github.com/panelreply-business/panelreply-demo/actions/runs/45421164049/attempts/2) queued at observation, not a pass. Attempt-specific artifact names preserve prior failures. Do not rerun the full matrix or count duplicate cases. Reconcile attempt 2 when terminal, then reproduce Windows fixture, Safari file-read boundary, Firefox navigation and profile/spreadsheet pending-command defects on an authorized host. No provider activation, deployment, spending, customer interaction or product code change.

Both products remain separate NO-GO for trial and release. Preserve earlier worktrees and exact source, and do not transfer earlier passes across changes. This documentation-only checkpoint deliberately skips an unrelated CI rerun while the targeted attempt is pending.

## November 24 — run 97 evidence review (America/Detroit)

[Run 97](https://github.com/panelreply-business/panelreply-demo/actions/runs/45316302295) completed November 23 at 10:17 PM EST on head `e474392e98b4990c3159afd3ec8cc485393ccab8` through PR merge `5fb22b7f0e28155dad754e52050ae00cfd342353`, tree `29026635c5f82fd7ebcc3d99d6a80c2a33ce48ce`, source manifest `38ade4d889cc405bd2248526c3bb5d915f54a3b3d70b85fed6db5ec011d40354`. The CI collector reports clean committed evidence. All 41 jobs were inspected: 38 success and three failure. The [source-bound CI log reconciliation](evidence/run97-daily-review-2026-11-24.json) preserves the aggregate and job inventory. This is review of the prior evening's completed evidence, not fresh November 24 execution or independent ZIP reconstruction.

Portfolio: 32,334 PASS, two ERROR, zero FAIL across 9,409 distinct product cases (7,467 generated). Callback 14,112 PASS / 3,506 distinct; spreadsheet 15,880 PASS / two ERROR / 4,202 distinct; shared 2,342 PASS / 1,701 distinct, counted once. Excluded 527 harness passes and 7,131 duplicate observations. Automated requirements 55 PASS / one FAIL; seven manual NOT_TESTED. Active target stays 10,000; firstGoalAchievedAt remains null.

Apple Silicon now completes portable Node 7,019 product passes and bundled Chromium/Firefox/WebKit fixed-product suites. Installed Safari 26.6 on Intel: callback 3/3 PASS, spreadsheet 1/3 PASS (two upload-related ERROR). Linux full Node/API/HTTP: 9,124 product and 191 harness PASS. Native Windows storage 14/15 FAIL scope, separate 28 and 19 harness passes. Native OCR Ubuntu 26 six PASS, Ubuntu 24 BLOCKED (RTM_NEWADDR). Frozen OCR accuracy FAIL 289/310 exact; 263/263 expected blanks preserved. Both Render services independently read as owner-suspended with auto-deploy and previews off. CI GET guards passed 2/2; direct review GET unavailable. Both products remain independent NO-GO. No code fix, deployment, customer contact, provider call or new product execution performed in this review.

Fresh execution BLOCKED: prior local worktree not present, GitHub DNS inaccessible in review sandbox, Node 22.16.0 rather than required Node 24, no fresh dispatch action available. Preserve prior worktrees; resume on authorized host. Inspect the Safari and Windows artifact bytes, identify the remaining failing native case without weakening controls, reproduce the next profile/spreadsheet pending-command defect, then test any repair on its exact source. Keep selected-host/offsite, manual device/accessibility/Excel/representative-photo and applicable provider gates open.

## November 23 — request-save recovery and native diagnostics

The next 207-file candidate has manifest `ed53015aaf8936613d1f32c1542c5820544b83f9d8b9eaeedf206cab9a59425c`, based on published `6b4964f`. Callback request receipts now bind identity, revision and normalized fields. Uncertain retries retain their command, and explicit validated reload resolves a permanent-refusal dead end without claiming the earlier write succeeded. The integrated 58-file Node/API/HTTP run passes 9,311 checks: 9,120 product and 191 excluded harness, with no failures/skips or source changes. Eleven new product IDs are added and all prior 9,109 remain. The full raw report is preserved. The two new callback browser journeys await source-bound CI. [Milestone](REQUEST_RECOVERY_NATIVE_DIAGNOSTICS_2026_11_23.md), [root evidence](evidence/request-recovery-root-integration-2026-11-24.json).

Root independently reconciles run 93 on `6b4964f`: 24,893 product PASS/zeroFAIL/twoERROR,9,391 distinct cases. It excludes 405 harness passes and 7,118 duplicate observations. Requirements remain 45 automated PASS/oneFAIL/tenNOT_TESTED plus seven manual NOT_TESTED. Actual Safari is 4 PASS/two upload ERROR, native Windows 13 PASS/twoFAIL with cleanup verified, OCR 26 fivePASS/oneFAIL and OCR 24 BLOCKED. Native diagnostic/fixture changes preserve the outstanding acceptance checks. Both independent products remain NO-GO. [Verified ledger](evidence/run93-independent-verification-2026-11-23.json).

## November 23 final run91 and native candidate accounting

Run91 records 24,852 product PASS, four FAIL and two ERROR across 9,375 distinct cases. The bucket counts are callback 10,644 PASS/three FAIL, spreadsheet 11,999 PASS/one FAIL/two ERROR and shared 2,209 PASS counted once. Exclude 402 harness passes and 7,110 duplicate observations. Required coverage is 44 automated PASS, two FAIL, ten NOT_TESTED and seven manual NOT_TESTED. Root reproduces CI's aggregate after verifying every report/source entry. [Verification](evidence/run91-independent-verification-2026-11-23.json).

The next candidate's full local run on manifest `f7b7f63a…` passes 9,290 checks: 9,109 product and 181 harness. Four new tests check denied ioctl decisions, preserved policy decisions, architecture rejection and a labelled CPython fallback model. The 65,536 request values inside one test do not become 65,536 cases. Three new sysfs cases are excluded harness checks.

Only the workflow selection changes after that full run. Final manifest `13df01f3f697ec9f586a62de9e8ca3203d4692c9f877a9c924f629f4c2195603` passes the corrected 19-case portable harness command. Keep the full run on its earlier source. Separate Safari/Windows harnesses and overlaps add no goal credit. Native Windows/OCR/Safari and the complete changed-source CI remain pending. [Integration](evidence/native-compatibility-root-integration-2026-11-23.json).

The numeric thresholds are exceeded but the complete 10,000 platform goal remains unachieved. Active target stays 10,000 and firstGoalAchievedAt remains unset. The policy and release requirements remain unchanged.

## November 23 callback receipt counting

Manifest `63d709515f0a3c44fa9b4369cbc18e772119bd9f8465ee225ef844b4e5d1f05e` verifies 9,283 distinct local cases across two recorded executions. The full run has 9,274 PASS and nine SKIP because socket testing was not enabled. The exact nine skipped IDs then pass with `WORKSPACE_HTTP_TESTS=1` on unchanged source. The union has 9,105 product passes and 178 excluded harness passes, retaining all 9,094 prior product IDs and adding 11. Original reports stay separate. Author/reviewer overlaps receive no extra credit. [Evidence](evidence/callback-receipts-root-integration-2026-11-23.json).

The new callback browser method is collected but not executed locally. Run91's failed Windows component and blocked OCR host reports remain outside product counting. Run90 is still the latest complete reconciled ledger. Keep the policy, active 10,000 goal and unset firstGoalAchievedAt unchanged until every required platform scope passes.

## November 23 native-control candidate counting

Final candidate manifest `14b0b86f595e026f78d666674a1133d7dcde072fd7a66c9784e780e0bc1740da` adds verification-tool cases only. The complete pre-output-correction run passed 9,261 cases, including 9,094 product and 167 harness cases. On the corrected source, the affected selection passes 155: 152 harness plus three existing product cases. Eleven new output-boundary cases receive zero product credit. These focused overlaps are not added to the prior full run or run90 ledger. [Source-bound records](evidence/native-host-final-focused-2026-11-23.json).

Separate Python/native-component/SQLite-observer harness checks, OCR host context, build-failure reporting and future SQLite measurements remain outside the goal. The 56 automated and seven manual requirements, active 10,000 target and unachieved complete first goal remain unchanged. Actual changed-source CI is pending.

## November 23 final run90 accounting

The verified source is `2882d4f`, tested through merge `f08bd878`, with manifest `e359d184cae83587b5a98e5362ac52b0ce2b72332c8b68fc7dcf54878c544cc4`. Root rechecks all 35 ZIPs, 37 source-bound reports and the immutable collector/policy, then reproduces CI's aggregate except generatedAt. [Final record](evidence/callback-scheduling-run90.json) and [verification](evidence/run90-independent-verification-2026-11-23.json).

- Product executions: 24,852 PASS and six ERROR.
- Distinct product cases: 9,375. Cases passing on every observed platform: 9,369.
- Callback: 10,644 PASS and three ERROR across 3,482 distinct cases.
- Spreadsheet: 11,999 PASS and three ERROR across 4,194 distinct cases.
- Shared: 2,209 PASS across 1,699 distinct cases, counted once.
- Excluded: 371 harness passes and 7,110 duplicate observations.
- Required coverage: 43 automated PASS, three FAIL, ten NOT_TESTED, and seven manual NOT_TESTED.

The numeric thresholds are exceeded, but the complete 10,000 goal is not achieved. Active target stays 10,000 and firstGoalAchievedAt remains unset. Do not activate the conditional 20,000 goal, convert reruns into new cases, or use measurements/native component checks as product credit. Later source changes need separate evidence.

## Latest reconciled progress — November 23, 2026

Run88 on source `1322d063` records 24,829 product case/platform passes and five native Safari errors across 9,367 distinct cases. It excludes 371 harness checks and 7,102 duplicate observations. All 37 source-bound reports reconcile with the CI aggregate. [Final run88 record](evidence/callback-scheduling-run88.json).

The callback bucket has 10,645 PASS/two ERROR, the spreadsheet bucket 11,975 PASS/three ERROR, and the shared bucket 2,209 PASS counted once. Forty-four automated requirements pass, two fail, ten ARM requirements remain untested, and all seven manual gates remain untested. The complete first goal remains unachieved, `firstGoalAchievedAt` remains unset and the active target remains 10,000. These counts do not transfer to later changed source.

This implementation checkpoint supersedes the planning-only record in commit `d5d270f8dd7866c905076d25dfac9efbc7de471d`. That commit and its unimplemented status remain in history. Runtime separation is implemented and has committed integration evidence in run76. Each program still needs its own release decision.

Owner requirements, November 20, 2026:

1. Reach at least 10,000 meaningful passing tests across the documented platform matrix.
2. If that complete goal is verified before December 31, raise the target once to 20,000 under the same rules.
3. Run the daily checklist through December 20, then review readiness for real-world testing.
4. Release the callback and spreadsheet programs independently. A future merger is optional and requires a later decision.

The active target starts at 10,000. The machine-readable policy is [test-milestones.json](test-milestones.json). It records the America/Detroit cutoff, required platform coverage and the 20,000 target. Do not silently reinterpret the requirement as 10,000 tests per program or repeatedly double beyond 20,000.

## Verified progress — November 20, 2026

[Run76](https://github.com/panelreply-business/panelreply-demo/actions/runs/44788287151) records 24,372 product case/platform passes across 9,114 distinct cases. The distinct total includes 7,467 generated input/state cases. The count excludes 237 evidence-harness passes and 7,017 duplicate observations. All 30 automated platform requirements pass. [Source-bound evidence](evidence/independent-products-verification.json) preserves per-product totals, actual platform versions, hashes and artifact digests.

The numeric execution count exceeds both thresholds. Seven required platform scopes remain NOT TESTED, so the complete goal has not been achieved. The policy remains at 10,000, with `firstGoalAchievedAt` unset. This is not a claim of 10,000 distinct cases or coverage of every required platform. The one-time increase to 20,000 follows verification of the complete first goal before the deadline.

## What counts

The milestone unit is one completed product case / platform configuration execution on the current tested source. Platform configuration includes the OS, runtime or browser engine/channel and device profile. A justified platform repetition is recorded separately from a distinct scenario.

Report all of these numbers:

- Distinct product cases.
- Generated/model-based cases and other cases.
- Passing product case/platform executions.
- Callback-specific, spreadsheet-specific and shared coverage.
- Duplicate observations excluded.
- Failed, cancelled, skipped, blocked and unexecuted work.
- Evidence-harness checks, excluded from the product milestone.

An identical case/platform rerun never adds another pass. Shared tests count once in portfolio totals. An assertion, loop iteration, request response, benchmark measurement, suite container or duplicate standalone evaluation is not an additional product case. An unresolved same-source failure cannot disappear because a later report repeats the same case successfully.

Generated cases must test a meaningful input domain, state transition, boundary or failure interaction against an independent expected result. Reject duplicate semantic inputs where the suite generates a catalog. Generic malformed types must not be multiplied across unrelated prior states solely to increase the count.

## Source and result integrity

The Node and browser reporters record the checked-out commit, Git tree, actual source/fixture hashes, working-tree state, OS, runtime/browser versions and per-case outcome. They check for source changes during execution. Aggregation rejects mixed sources, malformed reports and contradictory platform metadata.

Local runs against edited files can guide development. Complete milestone acceptance requires committed, stable-source evidence. Documentation-only updates may point to an identical tested executable tree, but the relationship must be verified and stated.

The reports distinguish reaching the numeric threshold from completing required platform coverage. Neither establishes release readiness by itself.

## Platform interpretation

| Evidence | What it establishes | What remains separate |
| --- | --- | --- |
| Linux Node/API/SQLite suite | Executed server and contract behavior on that Linux runtime | Hosted operation and other server OS support |
| Portable Node contracts on Windows/macOS/Linux | Those modules' behavior on the measured OS/runtime | Private Windows/macOS server support |
| Bundled Chromium/Firefox/WebKit | The measured browser build on the reported OS | Branded Safari or a physical phone |
| Chrome/Edge channel runs | The named installed channel and recorded version | Other channels or untested private hosted workflows |
| Phone/tablet emulation | Configured touch, viewport, device scale and browser user agent | Physical camera, keyboard, file picker or mobile OS behavior |
| Python ZIP/XML or openpyxl readback | Exact file structure/types/values within that reader's executed scope | Actual Microsoft Excel or universal spreadsheet compatibility |

The initial automated matrix includes three OS families, three browser engines, explicit Chrome/Edge channels on Windows/Linux and separate phone/tablet emulation. Actual Safari, physical iPhone/iPad/Android and private product journeys on untested client OSes remain NOT TESTED until evidence exists. Do not claim “all platforms passed” from Linux browser engines or viewport resizing.

The fixed CI runners are Ubuntu 24.04 x86_64, Windows Server 2022 x86_64 and macOS 15 Intel. The macOS 14 label was replaced after checking the [official runner inventory](https://github.com/actions/runner-images/blob/main/README.md) and [retirement announcement](https://github.com/actions/runner-images/issues/13518). The initial macOS 15 ARM64 jobs in runs73/74 remained queued without an assigned runner. Their cause is unconfirmed and they provide no pass evidence. The follow-up uses the ordinary `macos-15-intel` standard public-repository runner listed in [GitHub's runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), without using a paid larger runner. Apple silicon macOS remains an explicit unverified requirement; Intel results cannot close it. Actual OS and architecture remain part of every evidence report.

## Independent release gates

Callback release acceptance includes intake quality, consent/safety behavior, approved actual-model evaluation when AI is part of that release, data integrity, access controls and operating recovery. Its selected entrypoint must not expose or start the spreadsheet/OCR program.

Spreadsheet release acceptance includes exact saved data and exports, image handling, OCR quality/review behavior, required native isolation, representative images, data integrity, access controls and operating recovery. Its selected entrypoint must not expose or activate the callback/AI program.

Each program has its own evidence and launch decision. A spreadsheet OCR failure does not automatically block a callback-only release once isolation is verified, and a callback provider gap does not automatically block a spreadsheet-only release. Shared security/recovery failures still affect every dependent program.

## Working checkpoints

| Date | Callback program | Spreadsheet program | Shared work |
| --- | --- | --- | --- |
| November 27 | Separate entrypoint, data and workflow evidence | Separate entrypoint, data and export evidence | Deduplicated baseline and daily evidence records |
| December 6 | Verify independent start/stop and saved inbox data | Verify independent start/stop and saved projects | Full changed-source CI and separate recovery/rollback plans |
| December 13 | Close synthetic intake, consent and failure defects | Measure OCR failure corpus and required isolation | Platform progress, host/access/support and pricing decisions |
| December 20 | Separate decision and bounded real-world test plan | Separate decision and bounded real-world test plan | Record prerequisites, success criteria and remaining approvals |
| December 21–30 | Authorized evaluation and defect correction | Authorized photos, export and operating evaluation | Verify each final candidate and its own release decision |
| December 31 | First release target, if selected and accepted | Separate launch date if not selected first | No automatic deployment or forced combined release |

Each release also needs its own operating owner, support process, rollback evidence and pricing/legal decisions. Shared implementation does not force combined billing, simultaneous release or data migration. The existing suspended public services remain unchanged.

## Raising the target

Record the qualifying source, completed evidence, America/Detroit achievement date and coverage decision. If the complete first goal is verified before 00:00 on December 31, 2026, set the target to 20,000 once. The automated counter only reports eligibility and never edits the milestone policy or grants deployment permission.

The existing recurring audit carries this rule. The daily schedule ends after the December 20 check. The rule also remains in this repository for later authorized real-world testing and release review.
