"""Pure output grammar and receipt controls. No installer or browser runs."""

import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import types
import unittest
from unittest.mock import Mock, patch

import safari_provisioning as provision
import safari_provisioning_output as output
from safari_provisioning_test import completed_capture, harness
from safari_update_experiment_test import SOURCE, SUCCESS_OUTPUT, identity


HEADER = b"Software Update Tool\n\nFinding available software\n"
SOURCED_BLOCK = (b"Attempting to quit apps: (\n"
    b'    "com.apple.Safari.SafariQuickLookPreview",\n'
    b'    "com.apple.Safari"\n)\n'
    b"Waiting for user to quit any relevant apps\nSuccessfully quit all apps\n")
TAIL = b"\nDownloading Safari\nDownloaded Safari\nInstalling Safari\nDone with Safari\nDone.\n"
# The block is sourced. The success tail is a harness fixture, not Run 114.
SUCCESS_WITH_BLOCK = HEADER + SOURCED_BLOCK + TAIL
PRIMARY_ERROR_EXCERPT = HEADER + SOURCED_BLOCK + b"\nDownloaded Safari\nInstalling Safari\n\nDone.\n\nError installing updates.\n"


def observed_command(stdout=SUCCESS_WITH_BLOCK, stderr=b"", *, complete=True):
    capture = {**completed_capture(), "stdoutBytes": len(stdout), "stderrBytes": len(stderr), "captureComplete": complete}
    with patch.object(provision.transport, "_capture", return_value=(capture, stdout, stderr)):
        return provision.run_installer()


class SafariProvisioningOutputTests(unittest.TestCase):
    def test_plain_completion_keeps_historical_result_and_exact_stream_hashes(self):
        completion, evidence = output.observe_output(SUCCESS_OUTPUT, b"", True)
        self.assertEqual(completion, provision.historic._install_output(SUCCESS_OUTPUT, b""))
        self.assertEqual(evidence["status"], "RECOGNIZED_COMPLETION")
        self.assertEqual(evidence["appQuitBlocks"], 0)
        self.assertEqual(evidence["removedPhysicalLines"], [])
        self.assertEqual(evidence["streams"]["stdout"]["sha256"], hashlib.sha256(SUCCESS_OUTPUT).hexdigest())
        self.assertEqual(evidence["streams"]["stderr"]["sha256"], hashlib.sha256(b"").hexdigest())
        self.assertEqual(evidence["streams"]["stdout"]["hashScope"], "COMPLETE_CAPTURE")
        self.assertTrue(output.completion_evidence_matches(observed_command(SUCCESS_OUTPUT)))

    def test_exact_contiguous_block_preserves_physical_sequence_and_untouched_stderr(self):
        original_parser = provision.historic._install_output
        for ending in (b"\n", b"\r\n", b"\r"):
            raw = SUCCESS_WITH_BLOCK.replace(b"\n", ending)
            stderr = b"\t \n"
            with self.subTest(ending=ending), patch.object(provision.historic, "_install_output", wraps=original_parser) as parser:
                completion, evidence = output.observe_output(raw, stderr, True)
            self.assertEqual(completion["status"], "RECOGNIZED_COMPLETION")
            self.assertEqual(evidence["status"], "RECOGNIZED_COMPLETION")
            self.assertEqual(evidence["appQuitBlocks"], 1)
            self.assertEqual(evidence["removedPhysicalLines"], [4, 5, 6, 7, 8, 9])
            sequence = evidence["streams"]["stdout"]["sequence"]
            self.assertEqual([item["line"] for item in sequence], list(range(1, 16)))
            self.assertEqual([item["variant"] for item in sequence[3:9]], list(output.BLOCK_VARIANTS))
            self.assertEqual(sequence[-1], {"line": 15, "variant": "COMMAND_DONE"})
            self.assertEqual(evidence["streams"]["stdout"]["sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(evidence["streams"]["stderr"]["sequence"], [{"line": 1, "variant": "EMPTY"}])
            parser.assert_called_once_with(HEADER + TAIL, stderr)
            self.assertTrue(evidence["reportedQuitDoesNotEstablishProcessAbsence"])
            self.assertTrue(output.completion_evidence_matches(observed_command(raw, stderr)))

    def test_full_original_bounds_are_checked_before_block_removal_or_delegation(self):
        physical_overflow = b"\n" * (output.historic.MAX_OUTPUT_LINES - 15 + 1) + SUCCESS_WITH_BLOCK
        cases = [
            (b"\xff\n" + SUCCESS_WITH_BLOCK, b""),
            (b"\x00\n" + SUCCESS_WITH_BLOCK, b""),
            (b"\v\n" + SUCCESS_WITH_BLOCK, b""),
            (b"\f\n" + SUCCESS_WITH_BLOCK, b""),
            (SUCCESS_WITH_BLOCK, b"\x01"),
            (physical_overflow, b""),
            (SUCCESS_WITH_BLOCK.replace(b'    "com.apple.Safari"', b" " * 2049 + b'"com.apple.Safari"'), b""),
            (("\u00a0" * 1025).encode() + b"\n" + SUCCESS_WITH_BLOCK, b""),
            (b" " * (output.historic.MAX_OUTPUT_BYTES + 1), b""),
            (SUCCESS_WITH_BLOCK.rstrip(b"\n"), b""),
        ]
        for stdout, stderr in cases:
            with self.subTest(stdout=len(stdout), stderr=len(stderr)), patch.object(provision.historic, "_install_output") as parser:
                completion, evidence = output.observe_output(stdout, stderr, True)
            self.assertEqual(completion["status"], "INCONCLUSIVE")
            self.assertEqual(evidence["status"], "INCONCLUSIVE")
            self.assertFalse(evidence["historicalParserDelegated"])
            parser.assert_not_called()
        self.assertGreater(len(physical_overflow.split(b"\n")) - 1, output.historic.MAX_OUTPUT_LINES)
        self.assertLessEqual(len(physical_overflow.replace(SOURCED_BLOCK, b"").split(b"\n")) - 1, output.historic.MAX_OUTPUT_LINES)

    def test_malformed_duplicate_foreign_reordered_and_fragment_blocks_remain_unknown(self):
        variants = [
            SOURCED_BLOCK.replace(b'QuickLookPreview",', b'QuickLookPreview"'),
            SOURCED_BLOCK.replace(b'"com.apple.Safari"', b'"com.apple.Safari",'),
            SOURCED_BLOCK.replace(b'"com.apple.Safari"', b'"com.apple.Safari.SafariQuickLookPreview"'),
            SOURCED_BLOCK.replace(b'"com.apple.Safari"', b'"com.apple.Terminal"'),
            SOURCED_BLOCK.replace(b'    "com.apple.Safari.SafariQuickLookPreview",\n    "com.apple.Safari"',
                b'    "com.apple.Safari",\n    "com.apple.Safari.SafariQuickLookPreview"'),
            SOURCED_BLOCK.replace(b"\n)\n", b"\n\n)\n"),
            SOURCED_BLOCK.replace(b"\n)\n", b"\n"),
            SOURCED_BLOCK.replace(b"Waiting for user to quit any relevant apps\nSuccessfully quit all apps\n",
                b"Successfully quit all apps\nWaiting for user to quit any relevant apps\n"),
            SOURCED_BLOCK.replace(b"Successfully quit all apps\n", b""),
            SOURCED_BLOCK.replace(b"Attempting to quit apps: (\n", b""),
            SOURCED_BLOCK + SOURCED_BLOCK,
            SOURCED_BLOCK.replace(b'    "com.apple.Safari"', b'    "SECRET_FOREIGN_ID"'),
        ]
        for block in variants:
            with self.subTest(blockBytes=len(block)):
                command = observed_command(HEADER + block + TAIL)
                self.assertEqual(command["installationOutcome"], "UNKNOWN")
                self.assertFalse(output.completion_evidence_matches(command))
                self.assertNotIn("SECRET", json.dumps(command))

    def test_block_after_any_update_activity_and_post_completion_extras_fail(self):
        for earlier in (b"Downloading Safari", b"Downloaded Safari", b"Installing Safari", b"Downloading: 0.00%",
                        b"Downloaded: 100%", b"Installing: 1%", b"Done with Safari", b"Done."):
            with self.subTest(earlier=earlier):
                command = observed_command(HEADER + earlier + b"\n" + SOURCED_BLOCK + TAIL)
                self.assertEqual(command["installationOutcome"], "UNKNOWN")
                self.assertEqual(command["provisioningOutputObservation"]["reason"], "APP_QUIT_BLOCK_MISPLACED")
        for extra in (SOURCED_BLOCK, b"Software Update Tool\n", b"Done with Safari\n", b"Done.\n", b"SECRET_TRAILING\n"):
            with self.subTest(extraBytes=len(extra)):
                command = observed_command(SUCCESS_WITH_BLOCK + extra)
                self.assertEqual(command["installationOutcome"], "UNKNOWN")
                self.assertNotIn("SECRET", json.dumps(command))

    def test_primary_error_excerpt_unknown_restart_stderr_and_nonhistorical_separators_fail(self):
        cases = [(PRIMARY_ERROR_EXCERPT, b""), (SUCCESS_WITH_BLOCK + b"Error installing updates.\n", b""),
            (SUCCESS_WITH_BLOCK, b"Error installing updates.\n"),
            (SUCCESS_WITH_BLOCK.replace(b"Installing Safari\n", b"Restart required\nInstalling Safari\n"), b""),
            (HEADER + SOURCED_BLOCK + b"SECRET_UNKNOWN=/private/path\n" + TAIL, b""),
            (SUCCESS_WITH_BLOCK.replace(b"Finding available software\n", "Finding available software\u2028".encode()), b"")]
        for stdout, stderr in cases:
            with self.subTest(stdout=len(stdout), stderr=len(stderr)):
                command = observed_command(stdout, stderr)
                self.assertEqual(command["installationOutcome"], "UNKNOWN")
                self.assertFalse(output.completion_evidence_matches(command))
                self.assertNotIn("SECRET", json.dumps(command))
        command = observed_command(HEADER + SOURCED_BLOCK + b"SECRET_UNKNOWN\n" + TAIL)
        self.assertIn({"line": 10, "variant": "UNKNOWN"}, command["provisioningOutputObservation"]["streams"]["stdout"]["sequence"])

    def test_partial_capture_keeps_prefix_hash_scope_and_cannot_authorize_installation(self):
        command = observed_command(complete=False)
        self.assertEqual(command["installationOutcome"], "UNKNOWN")
        self.assertEqual(command["provisioningOutputObservation"]["status"], "INCONCLUSIVE")
        self.assertEqual(command["provisioningOutputObservation"]["reason"], "CAPTURE_INCOMPLETE")
        for stream in command["provisioningOutputObservation"]["streams"].values():
            self.assertEqual(stream["hashScope"], "CAPTURED_PREFIX")
        self.assertFalse(output.completion_evidence_matches(command))

    def test_complete_block_receipt_runs_original_six_once_and_rejects_changed_evidence(self):
        command = observed_command()
        self.assertEqual(command["installationOutcome"], "COMMAND_REPORTED_SUCCESS")
        with TemporaryDirectory() as folder, harness(Path(folder)):
            directory = Path(folder) / "diagnostic"
            provision.prepare(directory)
            installer = Mock(return_value=command)
            with patch.object(provision, "_identity", side_effect=[identity(), identity(updated=True), identity(updated=True)]):
                receipt = provision.install(directory, installer=installer)
            installer.assert_called_once_with()
            self.assertEqual(receipt["status"], "CONFIRMED")
            receipt_path = directory / provision.RESULT_NAME
            runner = provision.runner
            native = runner.NativeSafari()
            native.evidence.update({"state": "OBSERVED", "stable": True, "before": identity(updated=True),
                "after": identity(updated=True), "session": {"browserVersion": "27.2"}, "sessionSha256": "e" * 64})
            results = [types.SimpleNamespace(records={case.id(): {**runner.missing_record(case), "status": "PASS"} for case in cases},
                infrastructure_errors=[]) for cases in runner.collect().values()]
            with patch.object(provision, "_identity", return_value=identity(updated=True)), \
                    patch.object(runner, "NativeSafari", return_value=native), patch.object(native, "start") as start, \
                    patch.object(native, "finish_observation"), patch.object(native, "close"), patch.object(runner, "command", return_value="synthetic"), \
                    patch.object(runner.unittest.TextTestRunner, "run", side_effect=results) as execute, \
                    patch.object(runner, "attach_uncounted_file_probe") as probe, \
                    patch("sys.argv", ["runner", "--output-dir", str(Path(folder) / "product"), "--provisioning-receipt", str(receipt_path)]), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(runner.main(), 0)
            start.assert_called_once_with()
            self.assertEqual(execute.call_count, 2)
            self.assertEqual(sum(len(call.args[0]._tests) for call in execute.call_args_list), 6)
            probe.assert_not_called()
            for changed in ("missing", "unknown", "index", "scope", "block", "completion"):
                value = copy.deepcopy(receipt)
                record = value["installer"]
                evidence = record["provisioningOutputObservation"]
                if changed == "missing":
                    del record["provisioningOutputObservation"]
                elif changed == "unknown":
                    evidence["streams"]["stdout"]["sequence"][4]["variant"] = "UNKNOWN"
                elif changed == "index":
                    evidence["streams"]["stdout"]["sequence"][4]["line"] = 99
                elif changed == "scope":
                    evidence["streams"]["stdout"]["hashScope"] = "CAPTURED_PREFIX"
                elif changed == "block":
                    evidence["removedPhysicalLines"] = []
                else:
                    evidence["streams"]["stdout"]["sequence"][-1]["variant"] = "FINDING_UPDATES"
                provision.historic._write_json(receipt_path, value)
                with self.subTest(changed=changed), patch.object(provision, "_identity", return_value=identity(updated=True)) as current:
                    rejected = provision.validate_for_native(receipt_path, SOURCE)
                self.assertEqual(rejected["status"], "UNCONFIRMED")
                current.assert_not_called()
