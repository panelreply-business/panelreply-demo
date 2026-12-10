"""One-shot runtime admission and original-case accounting using doubles only."""

import contextlib
import copy
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
import types
import unittest
from unittest.mock import Mock, patch

import safari_provisioning as provision
from safari_update_experiment_test import SOURCE, SUCCESS_OUTPUT, baseline_reports, ci_env, ci_event, identity


FIXTURE = {"bytes": 26973, "sha256": provision.historic.FIXTURE_SHA256,
           "metadata": {"device": "1", "inode": "2", "bytes": 26973}}


def prepared_inventory():
    return copy.deepcopy(baseline_reports()["spreadsheet-manual-safari"]["uncountedDiagnostics"]["nativeSafariUpdateInventory"])


def environment(directory):
    path = directory / "event.json"
    event = ci_event()
    event["before"] = provision.PRIOR_HEAD
    path.write_text(json.dumps(event))
    return {**ci_env(path), provision.REQUIRED_ENV: "true", "GITHUB_RUN_ID": "12345",
            "PANELREPLY_SAFARI_PROVISIONING_START": str(int(time.time())),
            "PANELREPLY_PROVISIONING_ARTIFACT_ID": "125",
            "PANELREPLY_PROVISIONING_ARTIFACT_DIGEST": "e" * 64,
            "PANELREPLY_PROVISIONING_UPLOAD_OUTCOME": "success"}


def completed_capture():
    return {"status": "COMPLETED", "argv": list(provision.historic.INSTALL_ARGV), "returnCode": 0,
        "captureComplete": True, "stdoutBytes": len(SUCCESS_OUTPUT), "stderrBytes": 0,
        "stdoutTransport": "PTY", "stdin": "DEVNULL", "stderrTransport": "PIPE",
        "cleanup": "OWNED_PROCESS_REAPED", "descriptors": "CLOSED", "forcedStop": False}


def completed_install():
    completion, output_evidence = provision.observe_output(SUCCESS_OUTPUT, b"", True)
    return {**completed_capture(), "installationOutcome": "COMMAND_REPORTED_SUCCESS",
            "outputObservation": completion, "provisioningOutputObservation": output_evidence,
            "cancellationEstablished": False, "rollbackEstablished": False}


@contextlib.contextmanager
def harness(directory, *, source=None):
    env = environment(directory)
    with contextlib.ExitStack() as stack:
        stack.enter_context(patch.dict(os.environ, env, clear=True))
        stack.enter_context(patch.object(provision.sys, "platform", "darwin"))
        stack.enter_context(patch.object(provision.os, "geteuid", return_value=501))
        stack.enter_context(patch.object(provision.runner, "source_evidence", return_value=copy.deepcopy(SOURCE if source is None else source)))
        stack.enter_context(patch.object(provision.historic, "_fixture", return_value=copy.deepcopy(FIXTURE)))
        inventory = stack.enter_context(patch.object(provision.inventory, "observe_safari_update_inventory", return_value=prepared_inventory()))
        processes = stack.enter_context(patch.object(provision.transport, "observe_processes", return_value={"status": "OBSERVED", "reportedNameMatches": {"SAFARI_NAME": 0}}))
        yield env, inventory, processes


class SafariProvisioningTests(unittest.TestCase):
    def test_admission_is_one_exact_own_pr_transition_on_hosted_intel_attempt_one(self):
        with TemporaryDirectory() as folder, harness(Path(folder)) as (env, _, _):
            self.assertEqual(provision._admission(env)["before"], provision.PRIOR_HEAD)
            for key, value in ((provision.REQUIRED_ENV, "false"), ("GITHUB_RUN_ATTEMPT", "2"),
                    ("RUNNER_ARCH", "ARM64"), ("RUNNER_ENVIRONMENT", "self-hosted"),
                    ("GITHUB_EVENT_NAME", "workflow_dispatch"), ("GITHUB_REF", "refs/heads/main")):
                with self.subTest(key=key), self.assertRaises(provision.ProvisioningStopped):
                    provision._admission({**env, key: value})
            event_path = Path(env["GITHUB_EVENT_PATH"])
            original = json.loads(event_path.read_text())
            for changed in ("before", "after", "repository", "fork", "merged"):
                event = copy.deepcopy(original)
                if changed in {"before", "after"}:
                    event[changed] = "f" * 40
                elif changed == "repository":
                    event["repository"]["full_name"] = "someone/else"
                elif changed == "fork":
                    event["pull_request"]["head"]["repo"]["full_name"] = "someone/fork"
                else:
                    event["pull_request"]["merged"] = True
                event_path.write_text(json.dumps(event))
                with self.subTest(changed=changed), self.assertRaises(provision.ProvisioningStopped):
                    provision._admission(env)

    def test_prepare_creates_absent_output_and_never_starts_native_or_installer(self):
        with TemporaryDirectory() as folder, harness(Path(folder)) as (_, inventory, processes), \
                patch.object(provision.runner.NativeSafari, "start") as native, patch.object(provision, "run_installer") as installer:
            output = Path(folder) / "absent" / "diagnostic"
            result = provision.prepare(output)
            self.assertEqual(result["status"], "PREPARED")
            self.assertEqual(json.loads((output / provision.PREPARE_NAME).read_text()), result)
            self.assertEqual(result["nativeSessionsStarted"], 0)
            self.assertEqual(result["installerInvocations"], 0)
            inventory.assert_called_once()
            processes.assert_called_once()
            native.assert_not_called()
            installer.assert_not_called()

    def test_dirty_source_and_changed_offer_fail_preparation_without_installation(self):
        for changed in ("dirty", "offer", "restart", "base"):
            with self.subTest(changed=changed), TemporaryDirectory() as folder, harness(Path(folder)) as (_, inventory, _):
                if changed == "dirty":
                    provision.runner.source_evidence.return_value["dirty"] = True
                elif changed in {"offer", "restart"}:
                    candidate = inventory.return_value["inventory"]["candidates"][0]
                    candidate["identifier" if changed == "offer" else "actionRequirement"] = "different" if changed == "offer" else "RESTART_REPORTED"
                else:
                    inventory.return_value["installation"]["after"]["host"]["osBuild"] = "24G999"
                result = provision.prepare(Path(folder) / "diagnostic")
                self.assertEqual(result["status"], "INCONCLUSIVE")
                self.assertEqual(result["installerInvocations"], 0)
                if changed == "dirty":
                    inventory.assert_not_called()

    def test_installer_uses_one_fixed_pty_command_and_original_completion_grammar(self):
        with patch.object(provision.transport, "_capture", return_value=(completed_capture(), SUCCESS_OUTPUT, b"")) as capture:
            result = provision.run_installer()
        capture.assert_called_once_with(provision.historic.INSTALL_ARGV, 600, stdout_pty=True,
                                       max_bytes=256 * 1024, term_seconds=5, kill_seconds=1)
        self.assertEqual(result["installationOutcome"], "COMMAND_REPORTED_SUCCESS")
        self.assertEqual(result["outputObservation"], provision.historic._install_output(SUCCESS_OUTPUT, b""))
        self.assertFalse(result["cancellationEstablished"])
        self.assertFalse(result["rollbackEstablished"])
        for record, stdout, stderr in (({**completed_capture(), "captureComplete": False}, SUCCESS_OUTPUT, b""),
                (completed_capture(), b"Waiting for user to quit any relevant apps\n" + SUCCESS_OUTPUT, b""),
                (completed_capture(), SUCCESS_OUTPUT, b"SECRET_UNKNOWN\n"),
                ({**completed_capture(), "descriptors": "UNCONFIRMED"}, SUCCESS_OUTPUT, b"")):
            with patch.object(provision.transport, "_capture", return_value=(record, stdout, stderr)):
                self.assertEqual(provision.run_installer()["installationOutcome"], "UNKNOWN")

    def test_partial_phase_counts_preserve_per_stream_evidence_without_raw_text_or_completion(self):
        stdout = (b"Attempting to quit apps: (\n\"SECRET_APP\"\n)\nWaiting for user to quit any relevant apps\n"
                  b"Successfully quit all apps\nDownloaded Safari\nInstalling Safari\nSECRET_PARTIAL")
        result = provision.phase_observation(stdout, b"Error installing updates.\n", False)
        self.assertEqual(result["status"], "INCOMPLETE")
        for key in ("ATTEMPTING_APP_QUIT", "WAITING_FOR_APP_QUIT", "APPS_QUIT_REPORTED", "TARGET_DOWNLOAD_REPORTED", "INSTALLING_TARGET", "INSTALL_ERROR_REPORTED"):
            self.assertEqual(result["counts"][key], 1)
        self.assertEqual(result["lastRecognizedPhaseByStream"], {"stdout": "INSTALLING_TARGET", "stderr": "INSTALL_ERROR_REPORTED"})
        self.assertFalse(result["crossStreamOrderEstablished"])
        self.assertFalse(result["completionAdmission"])
        self.assertEqual(result["incompleteLines"], 1)
        self.assertNotIn("SECRET", json.dumps(result))
        bounded = provision.phase_observation(b"\xff\n" + b"x\n" * 3000, b"", True)
        self.assertEqual(bounded["linesInspected"], provision.historic.MAX_OUTPUT_LINES)
        self.assertEqual(bounded["status"], "INCOMPLETE")

    @unittest.skipUnless(hasattr(os, "openpty"), "PTY support is required")
    def test_explicit_transport_cap_preserves_bytes_bound_and_owned_child_cleanup(self):
        command, stdout, stderr = provision.transport._capture(
            [sys.executable, "-c", "import os,time; os.write(1,b'x'*4096); time.sleep(5)"],
            1, stdout_pty=True, max_bytes=257,
            term_seconds=provision.TERM_SECONDS, kill_seconds=provision.KILL_SECONDS)
        cleanup_observation = {key: command.get(key) for key in
            ("cleanup", "cleanupEscalation", "cleanupFailure", "descriptors", "stopAction")}
        self.assertEqual(command["status"], "INCONCLUSIVE")
        self.assertEqual(command["reason"], "COMMAND_BYTE_LIMIT")
        self.assertEqual(len(stdout) + len(stderr), 257)
        self.assertTrue(command["byteLimitExceeded"])
        self.assertFalse(command["captureComplete"])
        self.assertEqual(command["cleanup"], "OWNED_PROCESS_REAPED", cleanup_observation)
        self.assertEqual(command["descriptors"], "CLOSED", cleanup_observation)

    def test_missing_upload_changed_fixture_or_expired_budget_prevents_installer(self):
        for changed in ("preflight", "upload", "fixture", "budget", "identity"):
            with self.subTest(changed=changed), TemporaryDirectory() as folder, harness(Path(folder)):
                output = Path(folder) / "diagnostic"
                self.assertEqual(provision.prepare(output)["status"], "PREPARED")
                if changed == "preflight":
                    (output / provision.PREPARE_NAME).unlink()
                elif changed == "upload":
                    os.environ["PANELREPLY_PROVISIONING_ARTIFACT_DIGEST"] = ""
                elif changed == "fixture":
                    provision.historic._fixture.return_value["metadata"]["inode"] = "3"
                elif changed == "budget":
                    os.environ["PANELREPLY_SAFARI_PROVISIONING_START"] = str(int(time.time()) - 500)
                before = identity(updated=changed == "identity")
                installer = Mock(return_value=completed_install())
                with patch.object(provision, "_identity", return_value=before):
                    result = provision.install(output, installer=installer)
                self.assertEqual(result["status"], "INCONCLUSIVE")
                self.assertEqual(result["installerAttempts"], 0)
                self.assertFalse(result["nativeMethodsAuthorized"])
                if changed == "preflight":
                    self.assertTrue(result["sourceUnchanged"])
                    self.assertIsNone(result["preflightFileUnchanged"])
                installer.assert_not_called()

    def test_confirmed_install_binds_source_fixture_host_upload_and_two_target_observations(self):
        with TemporaryDirectory() as folder, harness(Path(folder)):
            output = Path(folder) / "diagnostic"
            provision.prepare(output)

            def installer():
                saved = json.loads((output / provision.RESULT_NAME).read_text())
                self.assertEqual(saved["phase"], "INSTALL_ATTEMPT_STARTED")
                self.assertEqual(saved["installer"]["status"], "EXECUTION_UNCONFIRMED")
                self.assertFalse(saved["nativeMethodsAuthorized"])
                return completed_install()

            with patch.object(provision, "_identity", side_effect=[identity(), identity(updated=True), identity(updated=True), identity(updated=True)]):
                result = provision.install(output, installer=installer)
                allowed = provision.validate_for_native(output / provision.RESULT_NAME, SOURCE)
            self.assertEqual(result["status"], "CONFIRMED")
            self.assertTrue(result["nativeMethodsAuthorized"])
            self.assertEqual(allowed["status"], "CONFIRMED")
            self.assertEqual(allowed["expectedInstallation"], identity(updated=True))
            self.assertEqual(result["fixtureBefore"], result["fixtureAfter"])
            self.assertTrue(result["sourceUnchanged"])
            self.assertTrue(result["preflightFileUnchanged"])

    def test_unknown_install_observes_later_runtime_but_never_authorizes_native_tests(self):
        for failure in ("timeout", "observer"):
            with self.subTest(failure=failure), TemporaryDirectory() as folder, harness(Path(folder)):
                output = Path(folder) / "diagnostic"
                provision.prepare(output)
                installer = Mock(return_value={**completed_install(), "status": "INCONCLUSIVE", "reason": "COMMAND_TIME_LIMIT",
                    "captureComplete": False, "returnCode": None, "forcedStop": True, "installationOutcome": "UNKNOWN"})
                if failure == "observer":
                    installer.side_effect = OSError("SECRET_EXCEPTION")
                with patch.object(provision, "_identity", side_effect=[identity(), identity(updated=True)]) as observed:
                    result = provision.install(output, installer=installer)
                self.assertEqual(result["status"], "INCONCLUSIVE")
                self.assertFalse(result["nativeMethodsAuthorized"])
                self.assertEqual(result["installationAfter"]["identity"], identity(updated=True))
                self.assertEqual(observed.call_count, 2)
                with patch.object(provision, "_identity", return_value=identity(updated=True)) as current:
                    denied = provision.validate_for_native(output / provision.RESULT_NAME, SOURCE)
                self.assertEqual(denied["status"], "UNCONFIRMED")
                current.assert_not_called()
                self.assertNotIn("SECRET", json.dumps(result))

    def test_runtime_os_or_fixture_change_after_completion_remains_unconfirmed(self):
        for changed in ("os", "unstable", "fixture", "source-observation", "preflight-observation"):
            with self.subTest(changed=changed), TemporaryDirectory() as folder, harness(Path(folder)):
                output = Path(folder) / "diagnostic"
                provision.prepare(output)
                after, confirmed = identity(updated=True), identity(updated=True)
                if changed == "os":
                    after["host"]["osBuild"] = "24G999"
                elif changed == "unstable":
                    confirmed["browser"]["executableSha256"] = "9" * 64

                def installer():
                    if changed == "fixture":
                        provision.historic._fixture.return_value["metadata"]["inode"] = "9"
                    elif changed == "source-observation":
                        provision.runner.source_evidence.side_effect = OSError("SECRET_SOURCE")
                    elif changed == "preflight-observation":
                        (output / provision.PREPARE_NAME).unlink()
                    return completed_install()

                with patch.object(provision, "_identity", side_effect=[identity(), after, confirmed]):
                    result = provision.install(output, installer=installer)
                self.assertEqual(result["status"], "INCONCLUSIVE")
                self.assertFalse(result["nativeMethodsAuthorized"])
                if changed == "source-observation":
                    self.assertIsNone(result["sourceUnchanged"])
                    self.assertTrue(result["preflightFileUnchanged"])
                elif changed == "preflight-observation":
                    self.assertTrue(result["sourceUnchanged"])
                    self.assertIsNone(result["preflightFileUnchanged"])
                self.assertNotIn("SECRET", json.dumps(result))

    def test_repeated_install_refuses_to_erase_or_repeat_the_previous_attempt(self):
        with TemporaryDirectory() as folder, harness(Path(folder)):
            output = Path(folder) / "diagnostic"
            output.mkdir()
            old = b'{"status":"INCONCLUSIVE","phase":"INSTALL_ATTEMPT_STARTED"}\n'
            (output / provision.RESULT_NAME).write_bytes(old)
            installer = Mock()
            result = provision.install(output, installer=installer)
            self.assertEqual(result["reason"], "ATTEMPT_ALREADY_RECORDED")
            self.assertEqual((output / provision.RESULT_NAME).read_bytes(), old)
            installer.assert_not_called()

    def test_failed_checkpoint_or_final_write_never_authorizes_native_startup(self):
        for failed_write in (1, 2, 3):
            with self.subTest(failed_write=failed_write), TemporaryDirectory() as folder, harness(Path(folder)):
                output = Path(folder) / "diagnostic"
                provision.prepare(output)
                write_json = provision.historic._write_json
                writes = []

                def write(path, value):
                    writes.append(value["phase"])
                    if len(writes) == failed_write:
                        raise OSError("SECRET_WRITE_ERROR")
                    write_json(path, value)

                installer = Mock(return_value=completed_install())
                with patch.object(provision.historic, "_write_json", side_effect=write), \
                        patch.object(provision, "_identity", side_effect=[identity(), identity(updated=True), identity(updated=True)]):
                    if failed_write == 3:
                        with self.assertRaises(OSError):
                            provision.install(output, installer=installer)
                    else:
                        self.assertEqual(provision.install(output, installer=installer)["status"], "INCONCLUSIVE")
                self.assertEqual(installer.call_count, 0 if failed_write == 1 else 1)
                persisted = json.loads((output / provision.RESULT_NAME).read_text())
                self.assertEqual(persisted["status"], "INCONCLUSIVE")
                self.assertFalse(persisted["nativeMethodsAuthorized"])
                self.assertNotIn("SECRET", json.dumps(persisted))
                with patch.object(provision, "_identity", return_value=identity(updated=True)) as current:
                    denied = provision.validate_for_native(output / provision.RESULT_NAME, SOURCE)
                self.assertEqual(denied["status"], "UNCONFIRMED")
                current.assert_not_called()

    def test_native_admission_rechecks_command_source_upload_and_fixture_receipt_binding(self):
        with TemporaryDirectory() as folder, harness(Path(folder)):
            output = Path(folder) / "diagnostic"
            provision.prepare(output)
            with patch.object(provision, "_identity", side_effect=[identity(), identity(updated=True), identity(updated=True)]):
                original = provision.install(output, installer=completed_install)
            self.assertEqual(original["status"], "CONFIRMED")
            for changed in ("command", "capture", "outcome", "source", "upload", "fixture", "runtime"):
                value = copy.deepcopy(original)
                if changed == "command":
                    value["installer"]["argv"].append("--restart")
                elif changed == "capture":
                    value["installer"]["stdoutTransport"] = "PIPE"
                elif changed == "outcome":
                    value["installer"]["installationOutcome"] = "UNKNOWN"
                elif changed == "source":
                    value["source"]["sourceTreeSha256"] = "9" * 64
                elif changed == "upload":
                    value["preflightUpload"]["artifactSha256"] = "9" * 64
                elif changed == "fixture":
                    value["fixtureAfter"]["metadata"]["inode"] = "99"
                else:
                    value["installationConfirmed"]["browser"]["executableSha256"] = "9" * 64
                provision.historic._write_json(output / provision.RESULT_NAME, value)
                with self.subTest(changed=changed), patch.object(provision, "_identity", return_value=identity(updated=True)):
                    denied = provision.validate_for_native(output / provision.RESULT_NAME, SOURCE)
                self.assertEqual(denied["status"], "UNCONFIRMED")

    def test_unconfirmed_receipt_emits_original_six_not_run_without_native_start(self):
        runner = provision.runner
        with TemporaryDirectory() as folder, patch.dict(os.environ, {provision.REQUIRED_ENV: "true"}), \
                patch.object(provision, "validate_for_native", return_value={"status": "UNCONFIRMED", "reason": "INSTALL_OUTCOME_UNCONFIRMED"}), \
                patch.object(runner.NativeSafari, "start") as start, patch.object(runner.NativeSafari, "close"), \
                patch.object(runner, "source_evidence", return_value=SOURCE), patch.object(runner, "command", return_value="synthetic"), \
                patch.object(runner.unittest.TextTestRunner, "run") as execute, \
                patch.object(runner, "attach_uncounted_file_probe") as probes, \
                patch("sys.argv", ["runner", "--output-dir", folder, "--provisioning-receipt", str(Path(folder) / "unknown.json")]), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runner.main(), 1)
            for suite, tests in runner.collect().items():
                report = json.loads((Path(folder) / (suite + ".json")).read_text())
                self.assertEqual(report["status"], "BLOCKED")
                self.assertEqual([test["id"] for test in report["tests"]], [test.id() for test in tests])
                self.assertEqual([test["status"] for test in report["tests"]], ["NOT_RUN"] * 3)
                self.assertEqual(report["runtimeProvisioning"]["status"], "UNCONFIRMED")
            start.assert_not_called()
            execute.assert_not_called()
            probes.assert_not_called()

    def test_confirmed_runner_executes_original_methods_once_and_preserves_product_failures(self):
        runner = provision.runner
        native = runner.NativeSafari()
        native.evidence.update({"state": "OBSERVED", "stable": True, "session": {"browserVersion": "27.2"},
                               "before": identity(updated=True), "after": identity(updated=True), "sessionSha256": "e" * 64})
        results = []
        for index, tests in enumerate(runner.collect().values()):
            records = {test.id(): {**runner.missing_record(test), "status": "ERROR" if index == 1 and i == 0 else "PASS"}
                       for i, test in enumerate(tests)}
            results.append(types.SimpleNamespace(records=records, infrastructure_errors=[]))
        with TemporaryDirectory() as folder, patch.dict(os.environ, {provision.REQUIRED_ENV: "true"}), \
                patch.object(provision, "validate_for_native", return_value={"status": "CONFIRMED", "expectedInstallation": identity(updated=True)}), \
                patch.object(runner, "NativeSafari", return_value=native), patch.object(native, "start") as start, \
                patch.object(native, "finish_observation"), patch.object(native, "close"), \
                patch.object(runner, "source_evidence", return_value=SOURCE), patch.object(runner, "command", return_value="synthetic"), \
                patch.object(runner.unittest.TextTestRunner, "run", side_effect=results) as execute, \
                patch.object(runner, "attach_uncounted_file_probe") as probes, \
                patch("sys.argv", ["runner", "--output-dir", folder, "--provisioning-receipt", "confirmed.json"]), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runner.main(), 1)
            start.assert_called_once()
            self.assertEqual(execute.call_count, 2)
            self.assertEqual([len(call.args[0]._tests) for call in execute.call_args_list], [3, 3])
            self.assertEqual(native.expected_installation, identity(updated=True))
            sheet = json.loads((Path(folder) / 'spreadsheet-manual-safari.json').read_text())
            self.assertEqual([test["status"] for test in sheet["tests"]], ["ERROR", "PASS", "PASS"])
            probes.assert_not_called()

    def test_fresh_native_identity_drift_is_rejected_before_webdriver_startup(self):
        native = provision.runner.NativeSafari()
        native.expected_installation = identity(updated=True)
        with patch.object(provision.runner, "installation_evidence", return_value=identity()), \
                patch.object(provision.runner.importlib.metadata, "version") as version:
            with self.assertRaises(provision.runner.SafariUnavailable):
                native.start()
            version.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
