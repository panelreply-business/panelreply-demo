"""Transport and evidence-isolation controls. No Apple command is executed."""

import contextlib
import copy
import errno
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

import safari_pty_inventory as observer
from safari_update_experiment_test import SOURCE, baseline_reports, ci_env, identity, write_baseline


LIST_OUTPUT = (b"Software Update Tool\n\nFinding available software\n"
    b"Software Update found the following new or updated software:\n"
    b"* Label: Safari27.2SequoiaAuto-27.2\n"
    b"\tTitle: Safari, Version: 27.2, Size: 229969KiB, Recommended: YES,\n")
PARSED = observer.inventory._parse_inventory(LIST_OUTPUT, b"")


def completed_command(argv, *, stdout_pty=False):
    return {"status": "COMPLETED", "argv": list(argv), "captureComplete": True, "returnCode": 0,
            "cleanup": "OWNED_PROCESS_REAPED", "stdoutTransport": "PTY" if stdout_pty else "PIPE"}


def capture_cleanup_double(*, waits, poll=None, poll_error=None, terminate_error=None, kill_error=None):
    """Reach the actual cleanup branch after a byte overflow without a process."""
    child = Mock()
    child.poll.return_value = poll
    child.poll.side_effect = poll_error
    child.terminate.side_effect = terminate_error
    child.kill.side_effect = kill_error
    child.wait.side_effect = waits
    selector = Mock()
    selector.get_map.return_value = {123: object()}
    selector.select.return_value = [(SimpleNamespace(fd=123, data=0), 1)]
    with patch.object(observer.subprocess, "Popen", return_value=child), \
            patch.object(observer.selectors, "DefaultSelector", return_value=contextlib.nullcontext(selector)), \
            patch.object(observer.os, "read", return_value=b"x" * 258):
        record, stdout, stderr = observer._capture(["synthetic-cleanup-control"], 1,
            max_bytes=257, term_seconds=0.037, kill_seconds=0.061)
    return record, stdout, stderr, child


class SafariPtyInventoryTests(unittest.TestCase):
    def test_custom_cleanup_bounds_forward_in_order_and_term_timeout_only_records_escalation(self):
        timeout = subprocess.TimeoutExpired(["SECRET_COMMAND"], 0.037, output=b"SECRET_OUTPUT")
        cases = [
            (None, [0], [call.poll(), call.terminate(), call.wait(timeout=0.037)], None),
            (None, [timeout, 0], [call.poll(), call.terminate(), call.wait(timeout=0.037),
                call.kill(), call.wait(timeout=0.061)], {"stage": "TERM_WAIT", "class": "TIMEOUT"}),
            (0, [0], [call.poll(), call.wait(timeout=0.061)], None),
        ]
        for poll, waits, expected_calls, escalation in cases:
            with self.subTest(poll=poll, escalated=escalation is not None):
                record, stdout, stderr, child = capture_cleanup_double(waits=waits, poll=poll)
                self.assertEqual([item for item in child.mock_calls if item[0] in {"poll", "terminate", "wait", "kill"}], expected_calls)
                self.assertEqual(record["status"], "INCONCLUSIVE")
                self.assertEqual(record["reason"], "COMMAND_BYTE_LIMIT")
                self.assertEqual(len(stdout) + len(stderr), 257)
                self.assertFalse(record["captureComplete"])
                self.assertEqual(record["cleanup"], "OWNED_PROCESS_REAPED")
                self.assertEqual(record["cleanupEscalation"], escalation)
                self.assertIsNone(record["cleanupFailure"])
                self.assertEqual(record["descriptors"], "CLOSED")
                child.stdout.close.assert_called_once_with()
                child.stderr.close.assert_called_once_with()
                self.assertNotIn("SECRET", json.dumps(record))

    def test_cleanup_failure_retains_fixed_stage_class_and_primary_capture_reason(self):
        timeout = subprocess.TimeoutExpired(["SECRET_COMMAND"], 0.037, output=b"SECRET_OUTPUT")
        final_timeout = subprocess.TimeoutExpired(["SECRET_COMMAND"], 0.061, stderr=b"SECRET_STDERR")
        error = OSError("SECRET_ERROR_PATH")
        before_kill = [call.poll(), call.terminate(), call.wait(timeout=0.037)]
        after_kill = before_kill + [call.kill()]
        cases = [
            ({"waits": [], "poll_error": error}, "POLL", "OS_ERROR", [call.poll()], False),
            ({"waits": [], "terminate_error": error}, "TERM", "OS_ERROR", [call.poll(), call.terminate()], False),
            ({"waits": [error]}, "TERM_WAIT", "OS_ERROR", before_kill, False),
            ({"waits": [timeout], "kill_error": error}, "KILL", "OS_ERROR", after_kill, True),
            ({"waits": [timeout, final_timeout]}, "KILL_WAIT", "TIMEOUT", after_kill + [call.wait(timeout=0.061)], True),
            ({"waits": [timeout, error]}, "KILL_WAIT", "OS_ERROR", after_kill + [call.wait(timeout=0.061)], True),
            ({"waits": [final_timeout], "poll": 0}, "REAP_EXITED", "TIMEOUT", [call.poll(), call.wait(timeout=0.061)], False),
            ({"waits": [error], "poll": 0}, "REAP_EXITED", "OS_ERROR", [call.poll(), call.wait(timeout=0.061)], False),
        ]
        for kwargs, stage, category, expected_calls, escalated in cases:
            with self.subTest(stage=stage, category=category):
                record, stdout, stderr, child = capture_cleanup_double(**kwargs)
                self.assertEqual([item for item in child.mock_calls if item[0] in {"poll", "terminate", "wait", "kill"}], expected_calls)
                self.assertEqual(record["status"], "INCONCLUSIVE")
                self.assertEqual(record["reason"], "COMMAND_BYTE_LIMIT")
                self.assertEqual(len(stdout) + len(stderr), 257)
                self.assertFalse(record["captureComplete"])
                self.assertEqual(record["cleanup"], "UNCONFIRMED")
                self.assertEqual(record["cleanupFailure"], {"stage": stage, "class": category})
                self.assertEqual(record["cleanupEscalation"], {"stage": "TERM_WAIT", "class": "TIMEOUT"} if escalated else None)
                self.assertEqual(record["descriptors"], "CLOSED")
                child.stdout.close.assert_called_once_with()
                child.stderr.close.assert_called_once_with()
                self.assertNotIn("SECRET", json.dumps(record))

    def test_real_pty_child_has_closed_input_separate_stderr_and_no_controlling_terminal(self):
        code = """import json, os
try:
    terminal = os.open('/dev/tty', os.O_RDONLY)
except OSError:
    controlling = False
else:
    controlling = True
    os.close(terminal)
print(json.dumps({'inputEof': os.read(0, 1) == b'', 'stdinTty': os.isatty(0),
    'stdoutTty': os.isatty(1), 'stderrTty': os.isatty(2), 'controlling': controlling}))
os.write(1, b'final-stdout')
os.write(2, b'final-stderr\\n')
"""
        record, stdout, stderr = observer._capture([sys.executable, "-c", code], 2, stdout_pty=True)
        self.assertEqual(record["status"], "COMPLETED")
        self.assertEqual(record["cleanup"], "OWNED_PROCESS_REAPED")
        self.assertEqual(record["descriptors"], "CLOSED")
        self.assertEqual(json.loads(stdout.splitlines()[0]), {"inputEof": True, "stdinTty": False,
            "stdoutTty": True, "stderrTty": False, "controlling": False})
        self.assertTrue(stdout.endswith(b"final-stdout"))
        self.assertEqual(stderr, b"final-stderr\n")
        self.assertIn(record["stdoutEnd"], {"LINUX_PTY_EIO", "EMPTY_READ"})
        self.assertEqual(record["stderrEnd"], "EMPTY_READ")
        self.assertIsNotNone(record["stdoutFirstByteMs"])
        self.assertLessEqual(record["stdoutFirstByteMs"], record["elapsedMs"])

    def test_silence_and_closed_streams_still_have_a_child_exit_deadline(self):
        for code in ("import time; time.sleep(5)", "import os,time; os.close(1); os.close(2); time.sleep(5)"):
            with self.subTest(code=code):
                started = time.monotonic()
                record, _, _ = observer._capture([sys.executable, "-c", code], 0.15, stdout_pty=True)
                self.assertEqual(record["reason"], "COMMAND_TIME_LIMIT")
                self.assertFalse(record["captureComplete"])
                self.assertTrue(record["forcedStop"])
                self.assertEqual(record["cleanup"], "OWNED_PROCESS_REAPED")
                self.assertEqual(record["descriptors"], "CLOSED")
                self.assertLess(time.monotonic() - started, 3)

    def test_combined_output_limit_drains_both_streams_but_never_reports_complete(self):
        for code in ("import os; os.write(1,b'a'*40000); os.write(2,b'b'*40000)",
                     "import os; os.write(2,b'b'*80000)"):
            with self.subTest(code=code):
                record, stdout, stderr = observer._capture([sys.executable, "-c", code], 2, stdout_pty=True)
                self.assertEqual(record["reason"], "COMMAND_BYTE_LIMIT")
                if "write(1" in code:
                    self.assertGreater(len(stdout), 0)
                self.assertGreater(len(stderr), 0)
                self.assertEqual(len(stdout) + len(stderr), observer.MAX_BYTES)
                self.assertTrue(record["byteLimitExceeded"])
                self.assertFalse(record["captureComplete"])
                self.assertEqual(record["cleanup"], "OWNED_PROCESS_REAPED")
                self.assertEqual(record["descriptors"], "CLOSED")

    def test_linux_master_eio_is_the_only_error_treated_as_terminal_end(self):
        eio, bad = OSError(errno.EIO, "SECRET"), OSError(errno.EBADF, "SECRET")
        self.assertTrue(observer._eof(7, 7, eio, "linux"))
        for fd, master, error, platform in ((8, 7, eio, "linux"), (7, None, eio, "linux"),
                (7, 7, eio, "darwin"), (7, 7, bad, "linux")):
            self.assertFalse(observer._eof(fd, master, error, platform))
        real_openpty, real_read = os.openpty, os.read
        owned = []

        def openpty():
            pair = real_openpty()
            owned.append(pair)
            return pair

        def mac_eof(fd, count):
            try:
                return real_read(fd, count)
            except OSError as error:
                if owned and fd == owned[-1][0] and error.errno == errno.EIO:
                    return b""
                raise

        with patch.object(observer.os, "openpty", side_effect=openpty), patch.object(observer.os, "read", side_effect=mac_eof), \
                patch.object(observer.sys, "platform", "darwin"):
            result, stdout, _ = observer._capture([sys.executable, "-c", "print('tail',end='')"], 2, stdout_pty=True)
        self.assertEqual(result["status"], "COMPLETED")
        self.assertEqual(result["stdoutEnd"], "EMPTY_READ")
        self.assertEqual(stdout, b"tail")

    def test_startup_and_selector_failures_close_allocated_pty_and_reap_started_child(self):
        real_openpty, real_popen = os.openpty, subprocess.Popen
        for stage in ("start", "register", "read", "darwin-eio", "stderr-eio"):
            owned, children = [], []

            def openpty():
                pair = real_openpty()
                owned.append(pair)
                return pair

            def popen(*args, **kwargs):
                self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
                self.assertEqual(kwargs["stderr"], subprocess.PIPE)
                self.assertTrue(kwargs["start_new_session"])
                self.assertTrue(kwargs["close_fds"])
                self.assertFalse(kwargs["shell"])
                if stage == "start":
                    raise PermissionError("SECRET_PATH")
                child = real_popen(*args, **kwargs)
                children.append(child)
                return child

            real_selector, real_read = observer.selectors.DefaultSelector, os.read

            def selector():
                value = real_selector()
                if stage == "register":
                    value.register = Mock(side_effect=OSError("SECRET_PATH"))
                return value

            def read(fd, count):
                if stage in {"read", "darwin-eio"} and owned and fd == owned[-1][0]:
                    raise OSError(errno.EBADF if stage == "read" else errno.EIO, "SECRET_PATH")
                if stage == "stderr-eio" and children and fd == children[-1].stderr.fileno():
                    raise OSError(errno.EIO, "SECRET_PATH")
                return real_read(fd, count)

            with self.subTest(stage=stage), patch.object(observer.os, "openpty", side_effect=openpty), \
                    patch.object(observer.subprocess, "Popen", side_effect=popen), \
                    patch.object(observer.selectors, "DefaultSelector", side_effect=selector), \
                    patch.object(observer.os, "read", side_effect=read), \
                    patch.object(observer.sys, "platform", "darwin" if stage == "darwin-eio" else sys.platform):
                record, _, _ = observer._capture([sys.executable, "-c", "import sys,time; print('ready',flush=True); print('err',file=sys.stderr,flush=True); time.sleep(5)"],
                                                 0.5, stdout_pty=True)
            self.assertEqual(record["status"], "INCONCLUSIVE")
            self.assertEqual(record["reason"], "COMMAND_NOT_ACCESSIBLE" if stage == "start" else "COMMAND_IO_ERROR")
            self.assertEqual(record["descriptors"], "CLOSED")
            self.assertNotIn("SECRET", json.dumps(record))
            for pair in owned:
                for fd in pair:
                    with self.assertRaises(OSError):
                        os.fstat(fd)
            for child in children:
                self.assertIsNotNone(child.poll())
                self.assertTrue(child.stderr.closed)

    def test_forced_kill_and_cleanup_failure_remain_inconclusive(self):
        code = "import signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); print('ready',flush=True); time.sleep(5)"
        with patch.object(observer, "TERM_SECONDS", 0.05):
            record, stdout, _ = observer._capture([sys.executable, "-c", code], 0.3, stdout_pty=True)
        self.assertIn(b"ready", stdout)
        self.assertEqual(record["stopAction"], "KILL")
        self.assertEqual(record["cleanup"], "OWNED_PROCESS_REAPED")
        self.assertEqual(record["status"], "INCONCLUSIVE")
        real_popen = subprocess.Popen

        def popen(*args, **kwargs):
            child = real_popen(*args, **kwargs)
            wait, calls = child.wait, []

            def cleanup_error(*args, **kwargs):
                code = wait(*args, **kwargs)
                calls.append(True)
                if len(calls) > 1:
                    raise OSError("SECRET_CLEANUP")
                return code
            child.wait = cleanup_error
            return child

        with patch.object(observer.subprocess, "Popen", side_effect=popen):
            record, _, _ = observer._capture([sys.executable, "-c", "print('done')"], 2, stdout_pty=True)
        self.assertEqual(record["reason"], "COMMAND_CLEANUP_UNCONFIRMED")
        self.assertEqual(record["cleanup"], "UNCONFIRMED")
        self.assertEqual(record["descriptors"], "CLOSED")
        self.assertEqual(record["status"], "INCONCLUSIVE")

        def close_error_popen(*args, **kwargs):
            child = real_popen(*args, **kwargs)
            original_pipe = child.stderr
            wrapped = Mock(wraps=original_pipe)

            def close():
                original_pipe.close()
                raise OSError("SECRET_CLOSE")
            wrapped.close.side_effect = close
            child.stderr = wrapped
            return child

        with patch.object(observer.subprocess, "Popen", side_effect=close_error_popen):
            record, _, _ = observer._capture([sys.executable, "-c", "print('done')"], 2, stdout_pty=True)
        self.assertEqual(record["reason"], "COMMAND_CLEANUP_UNCONFIRMED")
        self.assertEqual(record["descriptors"], "UNCONFIRMED")
        self.assertEqual(record["status"], "INCONCLUSIVE")

    def test_process_names_are_exact_unattested_counts_with_physical_line_bounds(self):
        raw = b"Safari\n Safari\nsafaridriver\nsoftwareupdate\nsoftwareupdated\n(Safari)\n/SECRET/Safari\nSECRET_ARGUMENT\n"
        observed = observer._process_counts(raw, b"")
        self.assertEqual(observed["reportedNameMatches"], {"SAFARI_NAME": 2, "SAFARIDRIVER_NAME": 1,
            "SOFTWAREUPDATE_NAME": 1, "SOFTWAREUPDATED_NAME": 1})
        self.assertEqual(observed["unmatchedNameLines"], 3)
        self.assertFalse(observed["binaryIdentityEstablished"])
        self.assertFalse(observed["persistenceEstablished"])
        self.assertFalse(observed["installerBlockerEstablished"])
        self.assertNotIn("SECRET", json.dumps(observed))
        for stdout, stderr in ((b"\n" * 2049, b""), (b"other\n" * 2049, b""), (b"Safari", b""),
                (b"\xff\n", b""), (b"bad\0name\n", b""), (b"x" * 2049 + b"\n", b""), (raw, b"SECRET")):
            with self.subTest(bytes=len(stdout)), self.assertRaises(observer.ObservationStopped):
                observer._process_counts(stdout, stderr)

    def test_process_captured_line_count_survives_rejection_and_keeps_name_counts_unknown(self):
        self.assertEqual(observer.MAX_PROCESS_LINES, 2048)
        self.assertEqual((observer.MAX_BYTES, observer.PROCESS_SECONDS), (65536, 2))
        boundary = b"other\n" * 2047 + b"Safari\n"
        with patch.object(observer, "_capture", return_value=(completed_command(observer.PROCESS_ARGV), boundary, b"")) as capture:
            accepted = observer.observe_processes()
        capture.assert_called_once_with(observer.PROCESS_ARGV, 2)
        self.assertEqual(accepted["status"], "OBSERVED")
        self.assertEqual((accepted["capturedPhysicalLines"], accepted["physicalLines"]), (2048, 2048))
        self.assertEqual(accepted["reportedNameMatches"]["SAFARI_NAME"], 1)
        self.assertEqual(accepted["unmatchedNameLines"], 2047)

        overflow_prefix = (b"SECRET\n" * 9363)[:65536]
        cases = [
            (boundary + b"Safari\n", b"", 2049, None, "PROCESS_LINE_LIMIT"),
            (b"\n" * 2049, b"", 2049, None, "PROCESS_LINE_LIMIT"),
            (b"Safari\n\xff\n", b"", 2, None, "PROCESS_OUTPUT_UNCONFIRMED"),
            (b"Safari\nSECRET", b"", 2, None, "PROCESS_OUTPUT_UNCONFIRMED"),
            (b"Safari\n", b"SECRET", 1, None, "PROCESS_OUTPUT_UNCONFIRMED"),
            (overflow_prefix, b"", 9363, "COMMAND_BYTE_LIMIT", "PROCESS_COMMAND_UNCONFIRMED"),
            (b"Safari\nSECRET", b"", 2, "COMMAND_TIME_LIMIT", "PROCESS_COMMAND_UNCONFIRMED"),
            (b"", b"", 0, "COMMAND_NOT_ACCESSIBLE", "PROCESS_COMMAND_UNCONFIRMED"),
        ]
        for stdout, stderr, lines, command_reason, reason in cases:
            command = completed_command(observer.PROCESS_ARGV)
            if command_reason:
                command.update({"status": "INCONCLUSIVE", "captureComplete": False, "reason": command_reason})
            with self.subTest(lines=lines, command=command_reason, reason=reason), \
                    patch.object(observer, "_capture", return_value=(command, stdout, stderr)) as capture:
                result = observer.observe_processes()
            capture.assert_called_once_with(observer.PROCESS_ARGV, 2)
            self.assertEqual(result["status"], "INCONCLUSIVE")
            self.assertEqual(result["reason"], reason)
            self.assertEqual(result["capturedPhysicalLines"], lines)
            self.assertIsNone(result["reportedNameMatches"])
            self.assertNotIn("SECRET", json.dumps(result))

    def test_commands_are_read_only_fixed_once_and_unknown_inventory_text_is_not_exported(self):
        def capture(argv, seconds, **kwargs):
            self.assertIn(tuple(argv), (observer.PROCESS_ARGV, observer.INVENTORY_ARGV))
            if tuple(argv) == observer.PROCESS_ARGV:
                self.assertEqual((seconds, kwargs), (2, {}))
                return completed_command(argv), b"Safari\n", b""
            self.assertEqual((seconds, kwargs), (30, {"stdout_pty": True}))
            return completed_command(argv, stdout_pty=True), LIST_OUTPUT.replace(b"\n", b"\r\n"), b""

        with patch.object(observer, "_capture", side_effect=capture) as command:
            processes = observer.observe_processes()
            observed, parsed = observer.observe_inventory()
        self.assertEqual(command.call_count, 2)
        self.assertEqual(processes["status"], "OBSERVED")
        self.assertEqual(observed["status"], "OBSERVED")
        self.assertEqual(parsed, PARSED)
        self.assertNotIn("identifier", json.dumps(observed))
        with patch.object(observer, "_capture", return_value=(completed_command(observer.INVENTORY_ARGV),
                LIST_OUTPUT + b"SECRET_TOKEN=/private/path\n", b"")):
            unknown, parsed = observer.observe_inventory()
        self.assertEqual(unknown["status"], "INCONCLUSIVE")
        self.assertEqual(unknown["reason"], "UNSUPPORTED_OUTPUT_SCHEMA")
        self.assertIsNone(parsed)
        self.assertNotIn("SECRET", json.dumps(unknown))

    def run_observation(self, directory, *, change=None, write_error=False):
        baseline, output = Path(directory) / "baseline", Path(directory) / "diagnostic"
        reports = baseline_reports()
        piped = reports["spreadsheet-manual-safari"]["uncountedDiagnostics"]["nativeSafariUpdateInventory"]
        piped["inventory"] = copy.deepcopy(PARSED)
        piped["command"].update({"stdoutBytes": len(LIST_OUTPUT), "stderrBytes": 0})
        if change == "cleanup":
            reports["spreadsheet-manual-safari"]["uncountedDiagnostics"]["nativeFileReadProbe"]["session"]["cleanup"]["status"] = "UNAVAILABLE"
        original = write_baseline(baseline, reports)
        env = {**ci_env(Path(directory) / "unused-event"), "PANELREPLY_PRIOR_UPDATE_STEP": "skipped"}
        if change == "upload":
            env["PANELREPLY_BASELINE_ARTIFACT_DIGEST"] = ""
        if change == "installer":
            env["PANELREPLY_PRIOR_UPDATE_STEP"] = "failure"
        expected = observer.inventory.safe_installation_identity(identity())
        after = copy.deepcopy(expected)
        if change == "identity":
            after["browser"]["executableSha256"] = "f" * 64
        initial_source, later_source = copy.deepcopy(SOURCE), copy.deepcopy(SOURCE)
        if change == "initial-source":
            initial_source["dirty"] = True
        if change == "initial-status":
            initial_source["workingTreeStatus"] = ["?? synthetic"]
        if change == "source":
            later_source["dirty"] = True
        process_result = {"status": "OBSERVED", "reportedNameMatches": {"SAFARI_NAME": 1}}
        pty_result = {"status": "OBSERVED", "inventory": observer._inventory_counts(PARSED)}
        if change == "capture":
            pty_result = {"status": "INCONCLUSIVE", "command": {"reason": "COMMAND_TIME_LIMIT"}}
        phases, real_write = [], observer._write_json

        def write(path, result):
            phases.append(copy.deepcopy(result))
            return real_write(path, result)

        write_failure = patch.object(observer.os, "replace", side_effect=PermissionError("SECRET_WRITE")) \
            if write_error else contextlib.nullcontext()
        with patch.dict(os.environ, env, clear=True), patch.object(observer.sys, "platform", "darwin"), \
                patch.object(observer.os, "geteuid", return_value=501), \
                patch.object(observer.runner, "source_evidence", side_effect=[initial_source, later_source]), \
                patch.object(observer.runner, "installation_evidence", side_effect=[expected, after]) as identities, \
                patch.object(observer, "observe_processes", return_value=process_result) as processes, \
                patch.object(observer, "observe_inventory", return_value=(pty_result, PARSED)) as pty, \
                patch.object(observer, "_write_json", side_effect=write), \
                write_failure:
            if write_error:
                with self.assertRaises(PermissionError):
                    observer.execute_observation(baseline, output)
                result = None
            else:
                result = observer.execute_observation(baseline, output)
        for name, raw in original.items():
            self.assertEqual((baseline / name).read_bytes(), raw)
        if result is not None:
            self.assertEqual(json.loads((output / observer.RESULT_NAME).read_text()), result)
            self.assertNotIn("SECRET", json.dumps(result))
            self.assertEqual(result["productTestCredit"], 0)
            self.assertFalse(result["countedAsProductEvidence"])
            self.assertFalse(result["comparison"]["causalIsolation"])
        return result, phases, processes, pty, identities

    def test_completed_observation_preserves_baseline_bytes_and_existing_piped_inventory(self):
        with TemporaryDirectory() as directory:
            result, phases, processes, pty, identities = self.run_observation(directory)
        self.assertEqual(result["status"], "OBSERVED")
        self.assertTrue(result["sourceUnchanged"])
        self.assertTrue(result["baselineFilesUnchanged"])
        self.assertTrue(result["installation"]["stable"])
        self.assertTrue(result["comparison"]["inventoryEqual"])
        self.assertEqual((processes.call_count, pty.call_count, identities.call_count), (1, 1, 2))
        self.assertEqual(phases[0]["processSnapshot"]["status"], "EXECUTION_UNCONFIRMED")
        self.assertEqual(phases[1]["ptyInventory"]["status"], "EXECUTION_UNCONFIRMED")

    def test_missing_uploads_prior_install_and_unclosed_sessions_prevent_commands(self):
        for change in ("upload", "installer", "cleanup", "initial-source", "initial-status"):
            with self.subTest(change=change), TemporaryDirectory() as directory:
                result, _, processes, pty, _ = self.run_observation(directory, change=change)
                self.assertEqual(result["status"], "INCONCLUSIVE")
                processes.assert_not_called()
                pty.assert_not_called()

    def test_capture_failure_and_identity_or_source_changes_preserve_unknown_and_release_bytes(self):
        for change in ("capture", "identity", "source"):
            with self.subTest(change=change), TemporaryDirectory() as directory:
                result, _, _, pty, identities = self.run_observation(directory, change=change)
                self.assertEqual(result["status"], "INCONCLUSIVE")
                self.assertEqual(result["comparison"]["status"], "INCONCLUSIVE")
                self.assertEqual((pty.call_count, identities.call_count), (1, 2))

    def test_atomic_write_failure_never_changes_baseline_or_starts_read_only_commands(self):
        with TemporaryDirectory() as directory:
            _, _, processes, pty, _ = self.run_observation(directory, write_error=True)
            self.assertEqual(list((Path(directory) / "diagnostic").iterdir()), [])
        processes.assert_not_called()
        pty.assert_not_called()

    def test_separate_artifact_format_cannot_add_product_credit(self):
        script = """const {validateReport} = require('./scripts/aggregate-test-evidence.cjs');
try { validateReport({format:'panelreply-safari-pty-inventory-v1', status:'OBSERVED',
  productTestCredit:0, countedAsProductEvidence:false}); process.exit(2); }
catch (error) { if (error.code !== 'UNKNOWN_FORMAT') throw error; }
"""
        result = subprocess.run(["node", "-e", script], cwd=observer.runner.ROOT,
                                capture_output=True, timeout=10, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
