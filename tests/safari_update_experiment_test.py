"""Installer admission, bounds and evidence isolation with no native execution.

Only tiny local Python children exercise process limits. Installer calls,
native identities and the six-method runner are replaced with test doubles.
"""

import contextlib
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import Mock, patch

import safari_update_experiment as experiment


SOURCE = {"sourceCommit": "a" * 40, "gitTreeHash": "b" * 40, "sourceTreeSha256": "c" * 64,
          "sourceManifest": [{"path": "tests/synthetic.py", "sha256": "d" * 64}],
          "dirty": False, "workingTreeStatus": []}
SUCCESS_OUTPUT = (b"Software Update Tool\n\nFinding available software\nDownloading Safari\n"
                  b"Downloading: 100.00%\nDownloaded Safari\nInstalling Safari\n"
                  b"Done with Safari\nDone.\n")


def identity(*, updated=False):
    version, build = ("27.2", "21627.2.1") if updated else (experiment.BASE_VERSION, experiment.BASE_BUILD)
    return {"host": dict(experiment.BASE_HOST),
            "browser": {"bundleIdentifier": "com.apple.Safari", "version": version, "build": build,
                        "infoPlistSha256": "d" * 64 if updated else experiment.BASE_HASHES["plist"],
                        "executableSha256": "e" * 64 if updated else experiment.BASE_HASHES["executable"]},
            "driver": {"version": "Included with Safari " + version + " (" + build + ")",
                       "sha256": "f" * 64 if updated else experiment.BASE_HASHES["driver"]}}


def native_identity(*, updated=False):
    value = identity(updated=updated)
    return {"state": "OBSERVED", "stable": True, "before": copy.deepcopy(value), "after": copy.deepcopy(value),
            "session": {"browserVersion": value["browser"]["version"]}, "sessionSha256": "e" * 64}


def baseline_reports():
    original = native_identity()
    zero_credit = {"status": "OBSERVED", "productTestCredit": 0, "countedAsProductEvidence": False}
    probe = {**zero_credit, "nativeIdentity": copy.deepcopy(original), "session": {"cleanup": {"status": "CLOSED"}},
             "modes": [{"cleanup": {"status": "REMOVED"}} for _ in range(3)]}
    strict = {**zero_credit, "comparison": {"status": "COMPARABLE", "outcome": "BOTH_FAILED",
              "sameNativeIdentity": True, "separateNativeSessions": True, "strictInteractionObserved": True},
              "sessions": [{"nativeIdentity": copy.deepcopy(original), "session": {"cleanup": {"status": "CLOSED"}},
                            "input": {"cleanup": {"status": "REMOVED"}},
                            "capability": {"status": "ACCEPTED", "requestConfirmed": True, "requested": value,
                                           "returned": value, "returnedType": "BOOLEAN"}}
                           for value in (False, True)]}
    offered = {"identifier": experiment.TARGET_LABEL, "title": "Safari", "version": "27.2",
               "recommended": "YES", "actionRequirement": "NOT_REPORTED"}
    inventory = {**zero_credit, "command": {"argv": ["/usr/sbin/softwareupdate", "--list"],
                 "status": "COMPLETED", "returnCode": 0, "captureComplete": True, "cleanup": "REAPED"},
                 "inventory": {"status": "PARSED", "candidates": [offered]},
                 "installation": {"before": identity(), "after": identity(), "stable": True, "matchesOriginal": True}}
    reports = {}
    for suite, tests in experiment.runner.collect().items():
        statuses = ["PASS"] * 3 if suite == "callback-safari" else ["ERROR", "ERROR", "PASS"]
        reports[suite] = {"format": "panelreply-platform-evidence-v1", **copy.deepcopy(SOURCE),
            "sourceChangedDuringRun": False, "sourceTreeSha256After": SOURCE["sourceTreeSha256"],
            "platform": {"nativeSafari": copy.deepcopy(original)}, "infrastructureErrors": [],
            "tests": [{"id": test.id(), "status": status} for test, status in zip(tests, statuses)],
            "status": "PASS" if suite == "callback-safari" else "FAIL",
            "totals": {status: statuses.count(status) for status in ("PASS", "FAIL", "ERROR", "NOT_RUN")}}
    reports["spreadsheet-manual-safari"]["uncountedDiagnostics"] = {
        "nativeFileReadProbe": probe, "nativeStrictFileComparison": strict, "nativeSafariUpdateInventory": inventory}
    return reports


def write_baseline(directory, reports=None):
    directory.mkdir()
    for suite, report in (reports or baseline_reports()).items():
        (directory / (suite + ".json")).write_text(json.dumps(report) + "\n")
    return {path.name: path.read_bytes() for path in directory.iterdir()}


def ci_event():
    return {"action": "synchronize", "number": 8, "before": experiment.CI_PRIOR_HEAD, "after": "d" * 40,
            "repository": {"full_name": experiment.CI_REPOSITORY},
            "pull_request": {"state": "open", "merged": False,
                "head": {"ref": experiment.CI_HEAD_REF, "sha": "d" * 40, "repo": {"full_name": experiment.CI_REPOSITORY}},
                "base": {"ref": "main", "repo": {"full_name": experiment.CI_REPOSITORY}}}}


def ci_env(event_path):
    return {"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "pull_request", "RUNNER_ENVIRONMENT": "github-hosted",
            "RUNNER_OS": "macOS", "RUNNER_ARCH": "X64", "GITHUB_REPOSITORY": experiment.CI_REPOSITORY,
            "GITHUB_REF": "refs/pull/8/merge", "GITHUB_RUN_ATTEMPT": "1", "GITHUB_SHA": SOURCE["sourceCommit"],
            "GITHUB_EVENT_PATH": str(event_path), "PANELREPLY_SAFARI_UPDATE_OPT_IN": experiment.TARGET_LABEL,
            "PANELREPLY_SAFARI_JOB_START": str(int(time.time())),
            "PANELREPLY_BASELINE_ARTIFACT_ID": "123", "PANELREPLY_BASELINE_ARTIFACT_DIGEST": "a" * 64,
            "PANELREPLY_BASELINE_UPLOAD_OUTCOME": "success", "PANELREPLY_BASELINE_PREVIEWS_ARTIFACT_ID": "124",
            "PANELREPLY_BASELINE_PREVIEWS_ARTIFACT_DIGEST": "b" * 64, "PANELREPLY_BASELINE_PREVIEWS_UPLOAD_OUTCOME": "success"}


def completed_command(argv=experiment.INSTALL_ARGV):
    return {"status": "COMPLETED", "argv": list(argv), "returnCode": 0, "captureComplete": True,
            "cleanup": "OWNED_PROCESS_REAPED", "forcedStop": False,
            "cancellationEstablished": False, "rollbackEstablished": False}


def completed_install():
    return {**completed_command(), "outputObservation": experiment._install_output(SUCCESS_OUTPUT, b""),
            "installationOutcome": "COMMAND_REPORTED_SUCCESS"}


class SafariUpdateExperimentTests(unittest.TestCase):
    def test_admission_requires_exact_next_own_repository_pr_and_uploaded_artifacts(self):
        with TemporaryDirectory() as directory:
            event_path = Path(directory) / "event.json"
            event_path.write_text(json.dumps(ci_event()))
            env = ci_env(event_path)
            with patch.object(experiment.sys, "platform", "darwin"), patch.object(experiment.os, "geteuid", return_value=501):
                result = experiment._ci_receipts(env)
                self.assertEqual(result["admission"]["before"], experiment.CI_PRIOR_HEAD)
                self.assertEqual(result["admission"]["after"], "d" * 40)
                self.assertEqual(result["baseline"]["artifactId"], "123")
                for key, value in (("GITHUB_EVENT_NAME", "workflow_dispatch"), ("GITHUB_RUN_ATTEMPT", "2"),
                        ("GITHUB_REF", "refs/heads/main"), ("RUNNER_ENVIRONMENT", "self-hosted"),
                        ("PANELREPLY_BASELINE_UPLOAD_OUTCOME", "failure"), ("PANELREPLY_BASELINE_ARTIFACT_DIGEST", ""),
                        ("PANELREPLY_BASELINE_PREVIEWS_ARTIFACT_ID", ""), ("PANELREPLY_SAFARI_UPDATE_OPT_IN", "")):
                    with self.subTest(environment=key), self.assertRaises(experiment.ExperimentStopped):
                        experiment._ci_receipts({**env, key: value})
                variants = []
                for key, value in (("before", "f" * 40), ("after", "e" * 40), ("number", 9), ("action", "reopened")):
                    value_event = ci_event()
                    value_event[key] = value
                    variants.append(value_event)
                for part in ("repository", "head", "base"):
                    value_event = ci_event()
                    repo = value_event["repository"] if part == "repository" else value_event["pull_request"][part]["repo"]
                    repo["full_name"] = "someone/fork"
                    variants.append(value_event)
                for key, value in (("state", "closed"), ("merged", True)):
                    value_event = ci_event()
                    value_event["pull_request"][key] = value
                    variants.append(value_event)
                for value_event in variants:
                    event_path.write_text(json.dumps(value_event))
                    with self.subTest(event=value_event), self.assertRaises(experiment.ExperimentStopped):
                        experiment._ci_receipts(env)
                event_path.write_bytes(b" " * (experiment.MAX_EVENT_BYTES + 1))
                with self.assertRaisesRegex(experiment.ExperimentStopped, "EVENT_UNCONFIRMED"):
                    experiment._ci_receipts(env)

    def test_baseline_requires_complete_original_outcomes_offer_cleanup_and_native_identity(self):
        with TemporaryDirectory() as directory:
            baseline = Path(directory) / "baseline"
            write_baseline(baseline)
            self.assertEqual(experiment._baseline(baseline, SOURCE)[2], identity())
            for changed in ("status", "source", "cleanup", "capability", "offer", "inventory", "native"):
                reports = baseline_reports()
                sheet = reports["spreadsheet-manual-safari"]
                prior = sheet["uncountedDiagnostics"]
                if changed == "status":
                    sheet["tests"][0]["status"] = "PASS"
                elif changed == "source":
                    sheet["sourceTreeSha256After"] = "f" * 64
                elif changed == "cleanup":
                    prior["nativeFileReadProbe"]["session"]["cleanup"]["status"] = "UNAVAILABLE"
                elif changed == "capability":
                    prior["nativeStrictFileComparison"]["sessions"][1]["capability"]["returned"] = "true"
                elif changed == "offer":
                    prior["nativeSafariUpdateInventory"]["inventory"]["candidates"][0]["actionRequirement"] = "RESTART_REPORTED"
                elif changed == "inventory":
                    prior["nativeSafariUpdateInventory"]["command"]["captureComplete"] = False
                else:
                    sheet["platform"]["nativeSafari"]["after"]["driver"]["sha256"] = "f" * 64
                for suite, report in reports.items():
                    (baseline / (suite + ".json")).write_text(json.dumps(report))
                with self.subTest(changed=changed), self.assertRaises(experiment.ExperimentStopped):
                    experiment._baseline(baseline, SOURCE)

    def test_install_output_requires_ordered_terminal_completion_and_keeps_unknown_action_unknown(self):
        observed = experiment._install_output(SUCCESS_OUTPUT, b"")
        self.assertEqual(observed["status"], "RECOGNIZED_COMPLETION")
        self.assertEqual(observed["restartObservation"], "NOT_INDICATED_IN_CAPTURED_OUTPUT")
        invalid = [b"Done.\nDone with Safari\n", SUCCESS_OUTPUT + b"Installing: 1%\n", SUCCESS_OUTPUT + b"Done.\n",
                   b"Done with Safari\nDone with Safari\nDone.\n", SUCCESS_OUTPUT.rstrip(),
                   SUCCESS_OUTPUT + b"Please restart.\n", SUCCESS_OUTPUT + b"SECRET_UNKNOWN_PATH\n",
                   b"Installing Safari\n", b"\xff\n", b"\0\n",
                   b"x" * (experiment.MAX_LINE_BYTES + 1) + b"\n",
                   b"\n" * (experiment.MAX_OUTPUT_LINES + 1)]
        for output in invalid:
            with self.subTest(output=output[:50]):
                result = experiment._install_output(output, b"")
                self.assertEqual(result["status"], "INCONCLUSIVE")
                self.assertNotIn("SECRET_", json.dumps(result))
        self.assertEqual(experiment._install_output(SUCCESS_OUTPUT, b"SECRET_STDERR")["status"], "INCONCLUSIVE")

    def test_installer_uses_one_fixed_noninteractive_safari_label_and_never_retries_uncertainty(self):
        self.assertEqual(experiment.INSTALL_ARGV, ("/usr/bin/sudo", "-n", "--", "/usr/sbin/softwareupdate",
                                                "--install", "Safari27.2SequoiaAuto-27.2"))
        for failure in (None, "exit", "timeout", "capture", "cleanup", "unknown", "restart"):
            command = completed_command()
            data = SUCCESS_OUTPUT
            if failure == "exit":
                command["returnCode"] = 1
            elif failure == "timeout":
                command.update({"status": "INCONCLUSIVE", "forcedStop": True, "reason": "COMMAND_TIME_LIMIT"})
            elif failure == "capture":
                command.update({"status": "INCONCLUSIVE", "captureComplete": False})
            elif failure == "cleanup":
                command.update({"status": "INCONCLUSIVE", "cleanup": "UNCONFIRMED"})
            elif failure == "unknown":
                data += b"Unknown output\n"
            elif failure == "restart":
                data += b"You must restart your computer.\n"
            with patch.object(experiment, "_capture", return_value=(command, data, b"")) as capture:
                result = experiment.run_install()
            capture.assert_called_once_with(experiment.INSTALL_ARGV, 600)
            self.assertEqual(result["installationOutcome"], "UNKNOWN" if failure else "COMMAND_REPORTED_SUCCESS")
            self.assertFalse(result["cancellationEstablished"])
            self.assertFalse(result["rollbackEstablished"])

    def test_command_capture_bounds_bytes_and_time_reaps_only_owned_process_and_closes_stdin(self):
        real_popen = subprocess.Popen
        with patch.object(experiment.subprocess, "Popen", wraps=real_popen) as launch:
            result, stdout, stderr = experiment._capture((sys.executable, "-c",
                "import sys; assert sys.stdin.read() == ''; print('complete')"), 3)
        self.assertEqual((result["status"], stdout, stderr), ("COMPLETED", b"complete\n", b""))
        self.assertFalse(launch.call_args.kwargs["shell"])
        self.assertEqual(launch.call_args.kwargs["stdin"], subprocess.DEVNULL)
        with patch.object(experiment, "MAX_OUTPUT_BYTES", 128):
            result, stdout, stderr = experiment._capture((sys.executable, "-c", "print('x' * 1024)"), 3)
        self.assertEqual(result["reason"], "COMMAND_BYTE_LIMIT")
        self.assertLessEqual(len(stdout) + len(stderr), 128)
        started = time.monotonic()
        result, _, _ = experiment._capture((sys.executable, "-c", "import time; time.sleep(2)"), 0.05)
        self.assertLess(time.monotonic() - started, 2)
        self.assertEqual(result["reason"], "COMMAND_TIME_LIMIT")
        self.assertEqual(result["cleanup"], "OWNED_PROCESS_REAPED")
        self.assertFalse(result["cancellationEstablished"])

    def test_job_budget_retains_original_job_cap_and_stops_before_install_if_baseline_took_too_long(self):
        with patch.object(experiment.time, "time", return_value=2_000_000_000):
            self.assertEqual(experiment._install_budget({"PANELREPLY_SAFARI_JOB_START": "1999999700"})["additionalReserveSeconds"], 240)
            for value in ("", "SECRET_CLOCK", "1999999699", "2000000001"):
                with self.subTest(value=value), self.assertRaises(experiment.ExperimentStopped):
                    experiment._install_budget({"PANELREPLY_SAFARI_JOB_START": value})

    @contextlib.contextmanager
    def prepared(self, root, *, installation_after=None):
        baseline, output = root / "baseline", root / "experiment"
        output.mkdir()
        frozen = write_baseline(baseline)
        event_path = root / "event.json"
        event_path.write_text(json.dumps(ci_event()))
        fixture = {"bytes": 26973, "sha256": experiment.FIXTURE_SHA256, "metadata": {"inode": 123}}
        with patch.dict(os.environ, ci_env(event_path)), patch.object(experiment.sys, "platform", "darwin"), \
                patch.object(experiment.os, "geteuid", return_value=501), \
                patch.object(experiment.runner, "source_evidence", return_value=copy.deepcopy(SOURCE)), \
                patch.object(experiment.runner, "installation_evidence", side_effect=[identity(),
                    installation_after or identity(updated=True), installation_after or identity(updated=True)]), \
                patch.object(experiment, "_fixture", return_value=fixture):
            yield baseline, output, frozen

    def test_complete_experiment_orders_saved_baseline_then_one_install_and_uncredited_observation(self):
        with TemporaryDirectory() as directory, self.prepared(Path(directory)) as (baseline, output, frozen):
            order = []
            def install():
                saved = json.loads((output / experiment.RESULT_NAME).read_text())
                self.assertEqual(saved["phase"], "INSTALL_ATTEMPT_STARTED")
                self.assertEqual(saved["installer"]["installationOutcome"], "UNKNOWN")
                self.assertEqual(saved["baselineUploads"]["baseline"]["uploadOutcome"], "success")
                self.assertEqual({name: (baseline / name).read_bytes() for name in frozen}, frozen)
                order.append("install")
                return completed_install()
            def observe(expected, source, destination):
                self.assertEqual(expected, identity(updated=True))
                self.assertEqual(source, SOURCE)
                self.assertEqual(destination, output)
                saved = json.loads((output / experiment.RESULT_NAME).read_text())
                self.assertEqual(saved["phase"], "POST_OBSERVATION_ATTEMPT_STARTED")
                self.assertEqual([item["status"] for item in saved["postObservation"]["tests"]], ["EXECUTION_UNCONFIRMED"] * 6)
                order.append("observe")
                return {"status": "OBSERVED", "productTestCredit": 0, "products": []}
            installer, observer = Mock(side_effect=install), Mock(side_effect=observe)
            result = experiment.execute_experiment(baseline, output, installer=installer, post_observer=observer)
            self.assertEqual((result["status"], order), ("OBSERVED", ["install", "observe"]))
            self.assertEqual((installer.call_count, observer.call_count), (1, 1))
            self.assertEqual(result["offeredActionRequirement"], "NOT_REPORTED")
            self.assertTrue(result["sourceUnchanged"])
            self.assertTrue(result["baselineFilesUnchanged"])
            self.assertEqual({name: (baseline / name).read_bytes() for name in frozen}, frozen)

    def test_install_uncertainty_native_drift_and_output_failure_preserve_baseline_and_stop_post_suite(self):
        for failure in ("install", "exception", "identity", "budget", "source", "checkpoint", "post"):
            with self.subTest(failure=failure), TemporaryDirectory() as directory:
                after = identity(updated=True)
                if failure == "identity":
                    after["host"]["osBuild"] = "24G930"
                with self.prepared(Path(directory), installation_after=after) as (baseline, output, frozen):
                    installer = Mock(return_value={"installationOutcome": "UNKNOWN"} if failure == "install" else completed_install())
                    if failure == "exception":
                        installer.side_effect = RuntimeError("SECRET_INSTALL_ERROR")
                    observer = Mock()
                    if failure == "post":
                        observer.side_effect = RuntimeError("SECRET_POST_ERROR")
                    with contextlib.ExitStack() as stack:
                        if failure == "budget":
                            stack.enter_context(patch.dict(os.environ, {"PANELREPLY_SAFARI_JOB_START": "1000000000"}))
                        if failure == "source":
                            stack.enter_context(patch.object(experiment.runner, "source_evidence", side_effect=[SOURCE, SOURCE,
                                                {**SOURCE, "dirty": True}, {**SOURCE, "dirty": True}]))
                        if failure == "checkpoint":
                            stack.enter_context(patch.object(experiment, "_write_json", side_effect=PermissionError("SECRET_OUTPUT")))
                            with self.assertRaises(PermissionError):
                                experiment.execute_experiment(baseline, output, installer=installer, post_observer=observer)
                        else:
                            result = experiment.execute_experiment(baseline, output, installer=installer, post_observer=observer)
                            self.assertEqual(result["status"], "INCONCLUSIVE")
                            self.assertNotIn("SECRET_", json.dumps(result))
                            if failure == "post":
                                self.assertEqual([item["status"] for item in result["postObservation"]["tests"]], ["EXECUTION_UNCONFIRMED"] * 6)
                    self.assertEqual(observer.call_count, 1 if failure == "post" else 0)
                    self.assertEqual(installer.call_count, 0 if failure in {"budget", "checkpoint"} else 1)
                    self.assertEqual({name: (baseline / name).read_bytes() for name in frozen}, frozen)

    def test_post_child_requires_expected_session_before_product_methods_and_suppresses_extra_probes(self):
        for mismatch in (False, True):
            methods = Mock(return_value=0)
            class Native:
                def __init__(self):
                    self.evidence = native_identity(updated=not mismatch)
                def start(self):
                    pass
            def original_main():
                native = experiment.runner.NativeSafari()
                native.start()
                self.assertIsNone(experiment.runner.attach_uncounted_file_probe(None, None, None, None, None))
                return methods()
            original_probe = experiment.runner.attach_uncounted_file_probe
            with patch.object(experiment.sys, "platform", "darwin"), patch.object(experiment.os, "geteuid", return_value=501), \
                    patch.object(experiment.runner, "NativeSafari", Native), patch.object(experiment.runner, "main", side_effect=original_main):
                if mismatch:
                    with self.assertRaisesRegex(experiment.ExperimentStopped, "TARGET_SESSION_UNCONFIRMED"):
                        experiment._observe_installed_target(identity(updated=True), Path("unused"))
                else:
                    self.assertEqual(experiment._observe_installed_target(identity(updated=True), Path("unused")), 0)
                self.assertIs(experiment.runner.NativeSafari, Native)
                self.assertIs(experiment.runner.attach_uncounted_file_probe, original_probe)
                self.assertEqual(methods.call_count, 0 if mismatch else 1)

    def test_post_reports_and_previews_use_separate_outputs_which_existing_aggregator_cannot_count(self):
        with TemporaryDirectory() as directory:
            output = Path(directory)
            def child(argv, seconds, *, preview_directory):
                self.assertEqual(seconds, 360)
                self.assertEqual(preview_directory, output / "previews")
                native_dir = Path(argv[argv.index("--output-dir") + 1])
                native_dir.mkdir()
                reports = baseline_reports()
                for suite, report in reports.items():
                    report["platform"]["nativeSafari"] = native_identity(updated=True)
                    report.pop("uncountedDiagnostics", None)
                    (native_dir / (suite + ".json")).write_text(json.dumps(report))
                return completed_command(argv), b"", b""
            with patch.object(experiment, "_capture", side_effect=child) as capture:
                result = experiment.run_post_observation(identity(updated=True), SOURCE, output)
            self.assertEqual(result["productTestCredit"], 0)
            self.assertEqual(sum(len(item["tests"]) for item in result["products"]), 6)
            self.assertNotIn("argv", result["command"])
            self.assertEqual(capture.call_count, 1)
            for path in output.glob("*.json"):
                report = json.loads(path.read_text())
                self.assertFalse(report["countedAsProductEvidence"])
                self.assertEqual(report["format"], "panelreply-uncredited-safari-update-observation-v1")
            script = "const x=require('./scripts/aggregate-test-evidence.cjs').readReportDirectory(process.argv[1]);process.stdout.write(JSON.stringify({reports:x.reports.length,ignored:x.ignored}));"
            checked = subprocess.run(["node", "-e", script, str(output)], cwd=experiment.runner.ROOT,
                                     text=True, capture_output=True, timeout=10, check=True)
            loaded = json.loads(checked.stdout)
            self.assertEqual(loaded["reports"], 0)
            self.assertEqual([item["reason"] for item in loaded["ignored"]], ["unrecognized-format"] * 2)
            @contextlib.contextmanager
            def failed_cleanup(**kwargs):
                with TemporaryDirectory(**kwargs) as scratch:
                    yield scratch
                raise OSError("SECRET_TEMPORARY_CLEANUP")
            with patch.object(experiment, "_capture", side_effect=child), \
                    patch.object(experiment, "TemporaryDirectory", side_effect=failed_cleanup):
                unavailable = experiment.run_post_observation(identity(updated=True), SOURCE, output)
            self.assertEqual(unavailable["status"], "INCONCLUSIVE")
            self.assertEqual(unavailable["command"]["status"], "COMPLETED")
            self.assertEqual(unavailable["productTestCredit"], 0)
            self.assertNotIn("SECRET_", json.dumps(unavailable))

    def test_interrupted_or_unconfirmed_post_run_keeps_command_record_without_claiming_cases_were_unexecuted(self):
        for failed in (True, False):
            command = completed_command()
            if failed:
                command.update({"status": "INCONCLUSIVE", "reason": "COMMAND_TIME_LIMIT", "forcedStop": True,
                                "captureComplete": False, "returnCode": None})
            with TemporaryDirectory() as directory, patch.object(experiment, "_capture", return_value=(command, b"", b"")):
                result = experiment.run_post_observation(identity(updated=True), SOURCE, Path(directory))
            self.assertEqual(result["status"], "INCONCLUSIVE")
            self.assertEqual(result["command"]["cleanup"], "OWNED_PROCESS_REAPED")
            self.assertNotIn("argv", result["command"])
            self.assertEqual([item["status"] for item in result["tests"]], ["EXECUTION_UNCONFIRMED"] * 6)
            self.assertEqual(result["products"], [])
            self.assertEqual(result["productTestCredit"], 0)

    def test_atomic_report_failure_leaves_existing_report_and_removes_temporary_file(self):
        with TemporaryDirectory() as directory:
            filename = Path(directory) / "result.json"
            filename.write_text("previous report\n")
            with patch.object(experiment.os, "replace", side_effect=PermissionError("test output failure")):
                with self.assertRaises(PermissionError):
                    experiment._write_json(filename, {"status": "INCONCLUSIVE"})
            self.assertEqual(filename.read_text(), "previous report\n")
            self.assertEqual(list(Path(directory).iterdir()), [filename])


if __name__ == "__main__":
    unittest.main(verbosity=2)
