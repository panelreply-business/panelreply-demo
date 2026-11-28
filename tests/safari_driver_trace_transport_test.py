"""Controls for trace metadata, file association and transport noninterference."""

from copy import deepcopy
import hashlib
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import safari_driver_trace as trace
import safari_file_transport_probe as probe
from safari_file_transport_test import IDENTITY, native_double, sink_double


SESSION = "LOCAL_SYNTHETIC_SESSION_TOKEN"
FIXTURE = "/owned/synthetic/PRIVATE_FIXTURE.png"
COMMAND = {"status": "COMPLETED", "returnCode": 0, "captureComplete": True,
           "cleanup": "OWNED_PROCESS_REAPED", "descriptors": "CLOSED"}


class Process:
    pid = 12345
    args = ["/usr/bin/safaridriver", "-p", "54321", "--diagnose"]
    returncode = None

    def poll(self):
        return self.returncode


def native(process):
    return SimpleNamespace(service=SimpleNamespace(process=process), driver=SimpleNamespace(session_id=SESSION),
        evidence={"sessionSha256": hashlib.sha256(SESSION.encode()).hexdigest()})


def fields(path, pid=12345, *, access=b"w", inode=None):
    info = path.stat()
    return (("p" + str(pid)).encode() + b"\x00\n" + b"f7\x00a" + access + b"\x00tREG\x00D" + hex(info.st_dev).encode()
            + b"\x00i" + str(info.st_ino if inode is None else inode).encode()
            + b"\x00n" + os.fsencode(str(path)) + b"\x00\n")


class SafariDriverTraceTests(unittest.TestCase):
    def make(self, root, capture=None):
        home = Path(root).resolve()
        (home / "Library/Logs").mkdir(parents=True, exist_ok=True)
        observation = trace.TraceMetadata(home=home, platform="darwin", enabled=True, capture=capture or Mock())
        observation.before_start()
        directory = home / "Library/Logs/com.apple.WebDriver"
        return observation, directory

    def associate(self, observation, path, process=None):
        process = process or Process()
        observation.capture = Mock(return_value=(deepcopy(COMMAND), fields(path), b""))
        observation.before_close(native(process), FIXTURE)
        return process

    def test_exact_live_pid_fd_and_new_inode_gate_a_metadata_only_read(self):
        with TemporaryDirectory() as temporary:
            observer, directory = self.make(temporary)
            directory.mkdir()
            path = directory / "unassumed-name.txt"
            body = ("[2026-11-28 22:10:20.123] AutomationProtocol: SEND " + json.dumps({"id": 7,
                "method": "Automation.setFilesForInputFileUpload", "params": {"filenames": [FIXTURE], "fileContents": ["PRIVATE_BYTES"]}})
                + "\nHTTPServer: " + json.dumps({"value": {"sessionId": SESSION}}) + "\n").encode()
            path.write_bytes(body)
            process = self.associate(observer, path)
            self.assertEqual(observer.result["association"]["status"], "PROCESS_OPEN_ASSOCIATION")
            observer.capture.assert_called_once_with(["/usr/sbin/lsof", "-nP", "-a", "-p", "12345", "-d", "0-255", "-F0pfaDint"],
                2, stdout_pty=False, max_bytes=65536)
            descriptors = (observer.parent, observer.directory)
            process.returncode = 0
            value = observer.finish(True)
            self.assertEqual(value["status"], "METADATA_OBSERVED")
            self.assertEqual(value["content"]["sha256"], hashlib.sha256(body).hexdigest())
            self.assertEqual(value["content"]["hashScope"], "COMPLETE_ASSOCIATED_FILE")
            self.assertEqual(value["ownSessionCorrelation"], "UNESTABLISHED")
            self.assertIsNone(value["selectionCommandConclusion"])
            self.assertEqual(value["structure"]["markerLineCounts"]["AUTOMATION_SEND_MARKER"], 1)
            parsed = value["structure"]["samples"][0]["jsonShape"]
            self.assertTrue(parsed["singleFixturePathLiteralMatch"])
            self.assertEqual(parsed["methodValueClass"], "DIRECT_FILE_METHOD_LITERAL")
            self.assertEqual(value["metadataDescriptors"], "CLOSED")
            for descriptor in descriptors:
                with self.assertRaises(OSError):
                    os.fstat(descriptor)
            serialized = json.dumps(value)
            for private in (str(path), FIXTURE, SESSION, "PRIVATE_BYTES", "Automation.setFilesForInputFileUpload"):
                self.assertNotIn(private, serialized)

    def test_marker_and_known_session_literal_never_establish_a_record_or_command(self):
        examples = [
            b'{"script":"AutomationProtocol: SEND {escaped script}"}\n',
            ("AutomationProtocol: SEND " + json.dumps({"method": "Automation.setFilesToSelectForFileUpload", "params": {"filenames": [FIXTURE]}}) + "\n").encode(),
            (json.dumps({"sessionId": SESSION, "PRIVATE_KEY": "PRIVATE_VALUE"}) + "\n").encode()]
        for raw in examples:
            with self.subTest(rawBytes=len(raw)):
                value = trace.observe_structure(raw, FIXTURE, SESSION)
                self.assertEqual(value["recordFraming"], "UNESTABLISHED")
                self.assertEqual(value["ownSessionCorrelation"], "UNESTABLISHED")
                self.assertIsNone(value["selectionCommandConclusion"])
                self.assertNotIn("PRIVATE_KEY", json.dumps(value))
                self.assertNotIn("PRIVATE_VALUE", json.dumps(value))
                self.assertNotIn(SESSION, json.dumps(value))

    def test_structure_preserves_crlf_fragments_and_rejects_duplicate_or_deep_json(self):
        raw = b'AutomationProtocol: SEND {"method":"one","method":"two"}\r\n' \
            + b"AutomationProtocol: RECV " + b"[" * 17 + b"0" + b"]" * 17 + b"\n" \
            + b"unknown\x00record\nfragment"
        value = trace.observe_structure(raw, FIXTURE, SESSION)
        self.assertFalse(value["finalLineTerminated"])
        self.assertEqual(value["lineEndingCounts"], {"CRLF": 1, "LF": 2, "FRAGMENT": 1})
        self.assertEqual(value["samples"][0]["jsonShape"]["status"], "DUPLICATE_JSON_KEY")
        self.assertEqual(value["samples"][1]["jsonShape"]["status"], "JSON_DEPTH_LIMIT")
        self.assertEqual(value["lineShapeCounts"]["CONTROL_PRESENT"], 1)
        self.assertIsNone(value["selectionCommandConclusion"])

    def test_structural_byte_line_time_utf8_and_sample_bounds(self):
        for raw, reason in ((b"x" * (trace.MAX_FILE_BYTES + 1), "TRACE_BYTE_LIMIT"),
                            (b"x\n" * (trace.MAX_LINES + 1), "TRACE_LINE_LIMIT"),
                            (b"x" * (trace.MAX_LINE_BYTES + 1), "TRACE_LINE_BYTE_LIMIT")):
            with self.subTest(reason=reason), self.assertRaisesRegex(trace.Unavailable, reason):
                trace.observe_structure(raw, FIXTURE, SESSION)
        with self.assertRaises(UnicodeError):
            trace.observe_structure(b"\xff\n", FIXTURE, SESSION)
        with self.assertRaisesRegex(trace.Unavailable, "TRACE_PARSE_TIME_LIMIT"):
            trace.observe_structure(b"x\n", FIXTURE, SESSION, clock=Mock(side_effect=[0, 3]))
        raw = b"".join(b"x" * number + b" AutomationProtocol: SEND {}\n" for number in range(1, 30))
        value = trace.observe_structure(raw, FIXTURE, SESSION)
        self.assertEqual(len(value["samples"]), 24)
        self.assertTrue(value["samplesTruncated"])

    def test_preexisting_symlink_hardlink_or_foreign_objects_are_not_content_candidates(self):
        for variant in ("preexisting", "symlink", "hardlink", "foreign"):
            with self.subTest(variant=variant), TemporaryDirectory() as temporary:
                observer, directory = self.make(temporary)
                if variant == "preexisting":
                    observer.finish(False)
                    directory.mkdir()
                    path = directory / "old.txt"
                    path.write_text("PRIVATE_CONTENT")
                    observer, directory = self.make(temporary)
                else:
                    directory.mkdir()
                    path = directory / "candidate.txt"
                    other = Path(temporary) / "outside.txt"
                    other.write_text("PRIVATE_CONTENT")
                    if variant == "symlink": path.symlink_to(other)
                    elif variant == "hardlink": os.link(other, path)
                    else: path.write_text("PRIVATE_CONTENT")
                with patch.object(trace, "_safe_regular", return_value=False) if variant == "foreign" else patch.object(trace, "_safe_regular", wraps=trace._safe_regular):
                    observer.before_close(native(Process()), FIXTURE)
                self.assertEqual(observer.finish(True)["content"]["status"], "NOT_READ")
                observer.capture.assert_not_called()

    def test_lsof_pid_identity_format_and_ambiguity_are_required(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary).resolve() / "log.txt"
            path.write_text("LOCAL")
            candidates = {path.name: trace._metadata(path.stat())}
            valid = fields(path)
            self.assertEqual(trace.parse_association(valid, 12345, path.parent, candidates)[0], path.name)
            invalid = [fields(path, pid=12346), fields(path, access=b"r"), fields(path, inode=path.stat().st_ino + 1),
                valid.replace(b"\x00D", b"\x00X"), valid.replace(b"\x00i", b"\x00D0x1\x00i"),
                valid.replace(b"f7\x00aw", b"aw\x00f7"),
                valid[:-1], valid + valid.split(b"\x00\n", 1)[1]]
            for raw in invalid:
                with self.subTest(rawBytes=len(raw)), self.assertRaises(trace.Unavailable):
                    trace.parse_association(raw, 12345, path.parent, candidates)

    def test_missing_diagnose_liveness_or_session_identity_does_not_query_or_read(self):
        for variant in ("diagnose", "exited", "session"):
            with self.subTest(variant=variant), TemporaryDirectory() as temporary:
                observer, directory = self.make(temporary)
                directory.mkdir(); (directory / "log.txt").write_text("PRIVATE")
                process = Process()
                value = native(process)
                if variant == "diagnose": process.args = process.args[:-1]
                if variant == "exited": process.returncode = 0
                if variant == "session": value.evidence["sessionSha256"] = "f" * 64
                observer.before_close(value, FIXTURE)
                result = observer.finish(True)
                observer.capture.assert_not_called()
                self.assertEqual(result["status"], "UNAVAILABLE")
                self.assertEqual(result["content"]["status"], "NOT_READ")

    def test_incomplete_lsof_and_unknown_stderr_never_authorize_content(self):
        for variant in ("timeout", "cleanup", "stderr", "exception"):
            with self.subTest(variant=variant), TemporaryDirectory() as temporary:
                observer, directory = self.make(temporary)
                directory.mkdir(); path = directory / "log.txt"; path.write_text("PRIVATE")
                command = deepcopy(COMMAND)
                if variant == "timeout": command["status"] = "INCONCLUSIVE"
                if variant == "cleanup": command["cleanup"] = "UNCONFIRMED"
                observer.capture = Mock(return_value=(command, fields(path), b"PRIVATE_ERROR" if variant == "stderr" else b""))
                if variant == "exception": observer.capture.side_effect = OSError("PRIVATE_ERROR")
                observer.before_close(native(Process()), FIXTURE)
                result = observer.finish(True)
                self.assertEqual(result["status"], "UNAVAILABLE")
                self.assertEqual(result["content"]["status"], "NOT_READ")
                self.assertNotIn("PRIVATE", json.dumps(result))

    def test_unconfirmed_native_close_prevents_log_open(self):
        with TemporaryDirectory() as temporary:
            observer, directory = self.make(temporary)
            directory.mkdir(); path = directory / "log.txt"; path.write_text("PRIVATE")
            self.associate(observer, path)
            with patch.object(trace.os, "open", wraps=os.open) as opening:
                value = observer.finish(False)
            opening.assert_not_called()
            self.assertEqual(value["reason"], "OWNED_SERVICE_CLOSE_UNCONFIRMED")
            self.assertEqual(value["metadataDescriptors"], "CLOSED")

    def test_replaced_symlinked_or_over_limit_associated_file_is_not_read(self):
        for variant in ("replace", "symlink", "size"):
            with self.subTest(variant=variant), TemporaryDirectory() as temporary:
                observer, directory = self.make(temporary)
                directory.mkdir(); path = directory / "log.txt"; path.write_text("PRIVATE")
                process = self.associate(observer, path)
                other = Path(temporary) / "other.txt"; other.write_text("FOREIGN")
                if variant == "replace": os.replace(other, path)
                if variant == "symlink": path.unlink(); path.symlink_to(other)
                if variant == "size": path.write_bytes(b"x" * (trace.MAX_FILE_BYTES + 1))
                process.returncode = 0
                with patch.object(trace.os, "read", wraps=os.read) as reading:
                    value = observer.finish(True)
                reading.assert_not_called()
                self.assertEqual(value["status"], "UNAVAILABLE")
                self.assertEqual(value["metadataDescriptors"], "CLOSED")
                self.assertNotIn("FOREIGN", json.dumps(value))

    def test_log_growth_and_directory_entry_limits_stay_inconclusive(self):
        with TemporaryDirectory() as temporary:
            observer, directory = self.make(temporary)
            directory.mkdir(); path = directory / "log.txt"; path.write_text("FIRST\n")
            process = self.associate(observer, path); process.returncode = 0
            read = os.read
            changed = False
            def changing(fd, size):
                nonlocal changed
                value = read(fd, size)
                if not changed:
                    with path.open("ab") as target: target.write(b"SECOND\n")
                    changed = True
                return value
            with patch.object(trace.os, "read", side_effect=changing): value = observer.finish(True)
            self.assertEqual(value["reason"], "LOG_CHANGED_DURING_READ")
            self.assertNotIn("sha256", value["content"])
        with TemporaryDirectory() as temporary:
            observer, directory = self.make(temporary)
            observer.finish(False); directory.mkdir()
            for number in range(65): (directory / str(number)).write_text("")
            observer, _directory = self.make(temporary)
            value = observer.finish(False)
            self.assertEqual(value["reason"], "DIRECTORY_ENTRY_LIMIT")
            self.assertEqual(value["metadataDescriptors"], "CLOSED")

    def test_disabled_observation_does_not_touch_home_or_spawn_a_process(self):
        observer = trace.TraceMetadata(home="/unused", platform="darwin", enabled=False, capture=Mock())
        with patch.object(trace, "_open_parent") as opening:
            observer.before_start(); observer.before_close(None, FIXTURE); value = observer.finish(False)
        opening.assert_not_called(); observer.capture.assert_not_called()
        self.assertEqual(value["status"], "DISABLED")

    def test_disappearing_snapshot_entry_is_unavailable_not_an_empty_baseline(self):
        with TemporaryDirectory() as temporary:
            home = Path(temporary).resolve()
            directory = home / "Library/Logs/com.apple.WebDriver"
            directory.mkdir(parents=True)
            (directory / "old.txt").write_text("PRIVATE")
            entry = Mock(name="entry")
            entry.name = "old.txt"
            entry.stat.side_effect = FileNotFoundError("PRIVATE_DISAPPEARING_ENTRY")
            scan = Mock()
            scan.__enter__ = Mock(return_value=iter([entry]))
            scan.__exit__ = Mock(return_value=False)
            observer = trace.TraceMetadata(home=home, platform="darwin", enabled=True, capture=Mock())
            with patch.object(trace.os, "scandir", return_value=scan):
                observer.before_start()
            observer.before_close(native(Process()), FIXTURE)
            value = observer.finish(False)
            self.assertEqual(value["status"], "UNAVAILABLE")
            self.assertNotEqual(value["before"]["status"], "DIRECTORY_ABSENT")
            self.assertEqual(value["content"]["status"], "NOT_READ")
            self.assertEqual(value["metadataDescriptors"], "CLOSED")
            observer.capture.assert_not_called()

    def test_setup_close_error_attempts_each_acquired_descriptor_without_losing_uncertainty(self):
        with TemporaryDirectory() as temporary:
            home = Path(temporary).resolve()
            (home / "Library/Logs").mkdir(parents=True)
            opening, closing = os.open, os.close
            acquired, attempted = [], []
            def tracked_open(*args, **kwargs):
                descriptor = opening(*args, **kwargs)
                acquired.append(descriptor)
                return descriptor
            def uncertain_close(descriptor):
                attempted.append(descriptor)
                closing(descriptor)
                if len(attempted) == 1:
                    raise OSError("PRIVATE_SETUP_CLOSE")
            observer = trace.TraceMetadata(home=home, platform="darwin", enabled=True)
            with patch.object(trace.os, "open", side_effect=tracked_open), patch.object(trace.os, "close", side_effect=uncertain_close):
                observer.before_start()
                result = observer.finish(False)
            self.assertEqual(len(acquired), 2)
            self.assertEqual(acquired, attempted)
            self.assertEqual(result["descriptorCounts"], {"opened": 2, "closeAttempts": 2})
            self.assertEqual(result["metadataDescriptors"], "UNCONFIRMED")
            self.assertEqual(result["status"], "UNAVAILABLE")
            self.assertNotIn("PRIVATE", json.dumps(result))

    def test_directory_replacement_after_association_prevents_content_read(self):
        with TemporaryDirectory() as temporary:
            observer, directory = self.make(temporary)
            directory.mkdir(); path = directory / "log.txt"; path.write_text("PRIVATE")
            process = self.associate(observer, path); process.returncode = 0
            directory.rename(directory.with_name("previous-directory"))
            directory.mkdir()
            with patch.object(trace.os, "read", wraps=os.read) as reading:
                result = observer.finish(True)
            reading.assert_not_called()
            self.assertEqual(result["reason"], "LOG_DIRECTORY_CHANGED_AFTER_CLOSE")
            self.assertEqual(result["metadataDescriptors"], "CLOSED")

    def test_default_native_service_logging_stays_false_and_diagnostic_opt_in_changes_only_service(self):
        class Options:
            def __init__(self):
                self.values = {"browserName": "safari", "platformName": "mac", "pageLoadStrategy": "normal"}
            def set_capability(self, key, value): self.values[key] = value
            def to_capabilities(self): return dict(self.values)
        names = ["selenium", "selenium.webdriver", "selenium.webdriver.common", "selenium.webdriver.remote",
            "selenium.webdriver.safari", "selenium.webdriver.support", "selenium.webdriver.common.action_chains",
            "selenium.webdriver.common.keys", "selenium.webdriver.remote.client_config", "selenium.webdriver.remote.file_detector",
            "selenium.webdriver.remote.remote_connection", "selenium.webdriver.safari.service", "selenium.webdriver.support.ui"]
        modules = {name: ModuleType(name) for name in names}
        for module in modules.values(): module.__path__ = []
        modules["selenium"].webdriver = modules["selenium.webdriver"]
        modules["selenium.webdriver"].SafariOptions = Options
        modules["selenium.webdriver.common.action_chains"].ActionChains = object
        modules["selenium.webdriver.common.keys"].Keys = object
        modules["selenium.webdriver.remote.file_detector"].UselessFileDetector = object
        modules["selenium.webdriver.support.ui"].WebDriverWait = object
        modules["selenium.webdriver.remote.client_config"].ClientConfig = Mock()
        modules["selenium.webdriver.remote.remote_connection"].RemoteConnection = Mock()
        service = Mock(path="/usr/bin/safaridriver", service_url="http://localhost:54321")
        service_factory = Mock(return_value=service)
        modules["selenium.webdriver.safari.service"].Service = service_factory
        driver = Mock(session_id=SESSION, capabilities={"browserName": "Safari", "browserVersion": "26.6", "platformName": "macOS"})
        modules["selenium.webdriver"].Remote = Mock(return_value=driver)
        logger = logging.getLogger("selenium")
        logger_state = (logger.level, list(logger.handlers), logger.propagate)
        capabilities = []
        with patch.dict(sys.modules, modules), patch.dict(os.environ, {"SE_DEBUG": ""}), \
                patch.object(probe.runner, "installation_evidence", return_value=deepcopy(IDENTITY)), \
                patch.object(probe.runner.importlib.metadata, "version", return_value="4.54.0"):
            for value, expected in ((probe.runner.NativeSafari(), False), (probe.diagnostic_native(), True)):
                value.start()
                self.assertIs(value.enable_diagnostic_logging, expected)
                self.assertEqual(service_factory.call_args.kwargs, {"executable_path": "/usr/bin/safaridriver",
                    "enable_logging": expected, "log_output": subprocess.DEVNULL})
                capabilities.append(value.evidence["requestedCapabilities"])
                driver.set_page_load_timeout.assert_called_with(20)
                driver.set_script_timeout.assert_called_with(10)
                driver.set_window_rect.assert_called_with(width=1440, height=1000)
        self.assertEqual(capabilities[0], capabilities[1])
        self.assertEqual((logger.level, list(logger.handlers), logger.propagate), logger_state)
        for invalid in (None, 1, "true", [], {}):
            with self.subTest(invalid=type(invalid).__name__), self.assertRaises(ValueError):
                probe.runner.NativeSafari(enable_diagnostic_logging=invalid)

    def test_generic_debug_environment_stops_before_native_or_sink_construction(self):
        factory, sink, observer = Mock(), Mock(), Mock()
        with patch.dict(os.environ, {"SE_DEBUG": "1"}):
            result = probe.observe_transports(IDENTITY, Mock(), factory, sink, observer)
        factory.assert_not_called(); sink.assert_not_called(); observer.assert_not_called()
        self.assertEqual(result["reason"], "CLIENT_DEBUG_ENV_PRESENT")
        self.assertEqual(result["session"]["start"], "NOT_RUN")

    def test_read_and_descriptor_close_errors_keep_failure_fixed_and_cleanup_explicit(self):
        for stage in ("read", "close"):
            with self.subTest(stage=stage), TemporaryDirectory() as temporary:
                observer, directory = self.make(temporary)
                directory.mkdir(); path = directory / "log.txt"; path.write_text("LOCAL\n")
                process = self.associate(observer, path); process.returncode = 0
                if stage == "read":
                    with patch.object(trace.os, "read", side_effect=OSError("PRIVATE_READ_ERROR")):
                        result = observer.finish(True)
                    self.assertEqual(result["metadataDescriptors"], "CLOSED")
                else:
                    close = os.close
                    first = True
                    def uncertain_close(descriptor):
                        nonlocal first
                        close(descriptor)
                        if first:
                            first = False
                            raise OSError("PRIVATE_CLOSE_ERROR")
                    with patch.object(trace.os, "close", side_effect=uncertain_close):
                        result = observer.finish(True)
                    self.assertEqual(result["metadataDescriptors"], "UNCONFIRMED")
                self.assertEqual(result["status"], "UNAVAILABLE")
                self.assertNotIn("PRIVATE", json.dumps(result))

    def test_trace_errors_leave_three_modes_close_calls_and_transport_outcome_unchanged(self):
        baseline_native, baseline_sink = native_double(), sink_double()
        baseline = probe.observe_transports(IDENTITY, Mock(), lambda: baseline_native, lambda *_: baseline_sink,
            trace_factory=lambda: trace.TraceMetadata(enabled=False))
        baseline.pop("driverTrace")
        for stage in ("construct", "before_start", "before_close", "finish"):
            with self.subTest(stage=stage):
                value, sink, observer = native_double(), sink_double(), Mock()
                if stage == "construct": factory = Mock(side_effect=RuntimeError("PRIVATE_ERROR"))
                else:
                    getattr(observer, stage).side_effect = RuntimeError("PRIVATE_ERROR")
                    observer.finish.return_value = {"status": "UNAVAILABLE"}
                    factory = lambda: observer
                result = probe.observe_transports(IDENTITY, Mock(), lambda: value, lambda *_: sink, trace_factory=factory)
                metadata = result.pop("driverTrace")
                self.assertEqual(result, baseline)
                self.assertEqual(metadata["status"], "UNAVAILABLE")
                self.assertNotIn("PRIVATE_ERROR", json.dumps(metadata))
                self.assertEqual(value.driver.find_element.return_value.send_keys.call_count, 3)
                self.assertEqual(value.driver.execute_async_script.call_count, 3)
                value.start.assert_called_once(); value.close.assert_called_once(); sink.close.assert_called_once()
                if stage != "construct": observer.finish.assert_called_once()


class SafariAssociationCounterTests(unittest.TestCase):
    directory = Path("/owned/PRIVATE_DIRECTORY")
    name = "PRIVATE_TRACE_NAME.txt"
    metadata = {"device": 0xDEADBEEF, "inode": 9876543210}

    def record(self, descriptor=7, *, kind=b"REG", access=b"w", name=True, device=None, inode=None):
        values = [b"f" + str(descriptor).encode()]
        if access is not None:
            values.append(b"a" + access)
        if kind is not None:
            values.append(b"t" + kind)
        values.append(b"D" + (hex(self.metadata["device"]).encode() if device is None else device))
        values.append(b"i" + (str(self.metadata["inode"]).encode() if inode is None else inode))
        if name is not None:
            values.append(b"n" + (os.fsencode(str(self.directory / self.name)) if name is True else name))
        return b"\x00".join(values) + b"\x00\n"

    def parse(self, raw, collector):
        return trace.parse_association(raw, 12345, self.directory, {self.name: self.metadata}, collector=collector)

    def assert_private(self, value):
        serialized = json.dumps(value)
        for private in ("PRIVATE", str(self.directory), self.name, hex(self.metadata["device"]),
                        str(self.metadata["inode"]), "raw", "sha256"):
            self.assertNotIn(private, serialized)
        self.assertEqual(set(value), {"filterCounts"})

    def test_filter_funnel_preserves_missing_unique_and_ambiguous_decisions(self):
        prefix = b"p12345\x00\n" + b"".join((
            self.record(0, kind=b"CHR"), self.record(1, access=b"r"),
            self.record(2, access=None), self.record(3, access=b"PRIVATE_ACCESS"),
            self.record(4, name=b"/PRIVATE_OTHER_NAME"), self.record(5, access=b"u", name=None)))
        expected = dict.fromkeys(trace.ASSOCIATION_COUNTER_KEYS, 0)
        expected.update({"fileRecords": 6, "regularRecords": 5, "accessWriteOnly": 1,
            "accessReadWrite": 1, "accessReadOnly": 1, "accessMissingOrOther": 2, "writableRegularRecords": 2})
        for matches, reason in ((0, "LOG_ASSOCIATION_MISSING"), (1, None), (2, "LOG_ASSOCIATION_AMBIGUOUS")):
            with self.subTest(matches=matches):
                collector = {}
                raw = prefix + self.record() * matches
                if reason is None:
                    result = self.parse(raw, collector)
                    self.assertEqual(result[0], self.name)
                    self.assertIs(result[1], self.metadata)
                else:
                    with self.assertRaises(trace.Unavailable) as raised:
                        self.parse(raw, collector)
                    self.assertEqual(raised.exception.args, (reason,))
                counts = dict(expected)
                for key in ("fileRecords", "regularRecords", "accessWriteOnly", "writableRegularRecords",
                            "candidatePathMatches", "identitySyntaxValid", "deviceMatches", "inodeMatches", "identityMatches"):
                    counts[key] += matches
                self.assertEqual(collector["filterCounts"], {"status": "OBSERVED", "scanComplete": True,
                    "scope": "COMPLETE_RECORD_SET", "counts": counts})
                self.assert_private(collector)

    def test_identity_rejection_retains_only_an_incomplete_validated_prefix(self):
        for device, inode, reason, syntax, device_matches, inode_matches in (
                (b"0x1", None, "LSOF_IDENTITY_MISMATCH", 1, 0, 1),
                (None, b"1", "LSOF_IDENTITY_MISMATCH", 1, 1, 0),
                (b"0x1", b"1", "LSOF_IDENTITY_MISMATCH", 1, 0, 0),
                (b"PRIVATE_DEVICE", None, "LSOF_IDENTITY_UNCONFIRMED", 0, 0, 0),
                (None, b"PRIVATE_INODE", "LSOF_IDENTITY_UNCONFIRMED", 0, 0, 0)):
            with self.subTest(reason=reason, syntax=syntax, deviceMatch=device_matches, inodeMatch=inode_matches):
                collector = {}
                raw = b"p12345\x00\n" + self.record(device=device, inode=inode) + self.record(8)
                with self.assertRaises(trace.Unavailable) as raised:
                    self.parse(raw, collector)
                self.assertEqual(raised.exception.args, (reason,))
                observation = collector["filterCounts"]
                self.assertEqual((observation["status"], observation["scanComplete"], observation["scope"]),
                    ("INCOMPLETE", False, "VALIDATED_PREFIX"))
                self.assertEqual(observation["counts"], {"fileRecords": 1, "regularRecords": 1,
                    "accessWriteOnly": 1, "accessReadWrite": 0, "accessReadOnly": 0, "accessMissingOrOther": 0,
                    "writableRegularRecords": 1, "candidatePathMatches": 1, "identitySyntaxValid": syntax,
                    "deviceMatches": device_matches, "inodeMatches": inode_matches, "identityMatches": 0})
                self.assert_private(collector)

    def test_schema_byte_record_and_descriptor_rejections_do_not_claim_a_complete_scan(self):
        one = self.record()
        invalid = [
            (b"", "LSOF_FORMAT_UNCONFIRMED", 0),
            (b"p12345\x00\n" + one[:-1], "LSOF_FORMAT_UNCONFIRMED", 0),
            (b"x" * (trace.LSOF_BYTES - 1) + b"\x00\n", "LSOF_FORMAT_UNCONFIRMED", 0),
            (b"p12346\x00\n" + one, "LSOF_PID_UNCONFIRMED", 0),
            (b"p12345\x00\n" + one.replace(b"f7\x00aw", b"aw\x00f7"), "LSOF_FILE_SET_UNCONFIRMED", 0),
            (b"p12345\x00\n" + one + b"f8\x00XPRIVATE\x00\n", "LSOF_FIELD_UNCONFIRMED", 1),
            (b"p12345\x00\n" + one + b"f8\x00aw\x00ar\x00\n", "LSOF_FIELD_UNCONFIRMED", 1),
            (b"p12345\x00\n" + one + self.record(256), "LSOF_DESCRIPTOR_UNCONFIRMED", 1),
            (b"p12345\x00\n" + b"f0\x00\n" * 257, "LSOF_RECORD_LIMIT", 0)]
        for raw, reason, records in invalid:
            with self.subTest(reason=reason, bytes=len(raw), records=records):
                collector = {}
                with self.assertRaises(trace.Unavailable) as raised:
                    self.parse(raw, collector)
                self.assertEqual(raised.exception.args, (reason,))
                observation = collector["filterCounts"]
                self.assertEqual((observation["status"], observation["scanComplete"], observation["scope"]),
                    ("INCOMPLETE", False, "VALIDATED_PREFIX"))
                self.assertEqual(observation["counts"]["fileRecords"], records)
                self.assertTrue(all(type(value) is int and 0 <= value <= 256 for value in observation["counts"].values()))
                self.assert_private(collector)
        collector = {}
        with self.assertRaisesRegex(trace.Unavailable, "^LOG_ASSOCIATION_MISSING$"):
            self.parse(b"p12345\x00\n" + b"".join(b"f" + str(index).encode() + b"\x00\n" for index in range(256)), collector)
        self.assertIs(collector["filterCounts"]["scanComplete"], True)
        self.assertEqual(collector["filterCounts"]["counts"]["fileRecords"], 256)
        self.assertEqual(sum(collector["filterCounts"]["counts"].values()), 256)

    def test_counter_update_and_snapshot_faults_preserve_original_return_and_exception(self):
        class BrokenCopy(dict):
            def copy(self):
                raise OSError("PRIVATE_COUNTER_COPY")
        original_require = trace.require
        original_error = trace.Unavailable("LSOF_IDENTITY_MISMATCH")
        def require(value, reason):
            if not value and reason == "LSOF_IDENTITY_MISMATCH":
                raise original_error
            return original_require(value, reason)
        def broken_update(counts, event, fields, metadata):
            counts["PRIVATE_PARTIAL_COUNTER"] = "PRIVATE_VALUE"
            raise RuntimeError("PRIVATE_COUNTER_UPDATE")
        for stage in ("update", "snapshot"):
            for reject in (False, True):
                with self.subTest(stage=stage, reject=reject):
                    collector = {}
                    raw = b"p12345\x00\n" + self.record(inode=b"1" if reject else None)
                    replacement = broken_update if stage == "update" else lambda *_: BrokenCopy(
                        dict.fromkeys(trace.ASSOCIATION_COUNTER_KEYS, 0))
                    with patch.object(trace._AssociationCounts, "_updated", side_effect=replacement), \
                            patch.object(trace, "require", side_effect=require):
                        if reject:
                            with self.assertRaises(trace.Unavailable) as raised:
                                self.parse(raw, collector)
                            self.assertIs(raised.exception, original_error)
                        else:
                            result = self.parse(raw, collector)
                            self.assertEqual(result[0], self.name)
                            self.assertIs(result[1], self.metadata)
                    self.assertEqual(collector["filterCounts"], {"status": "UNAVAILABLE", "scanComplete": False,
                        "scope": "UNAVAILABLE", "counts": None, "reason": "COUNTER_OBSERVER_FAILED"})
                    self.assert_private(collector)

    def test_invalid_counter_state_and_unaccepted_collectors_never_export_values_or_completeness(self):
        class HostileCollector(dict):
            def __setitem__(self, key, value):
                raise AssertionError("PRIVATE_COLLECTOR_HOOK_MUST_NOT_RUN")
        raw = b"p12345\x00\n" + self.record()
        for collector in (None, [], HostileCollector()):
            with self.subTest(collector=type(collector).__name__):
                result = self.parse(raw, collector)
                self.assertEqual(result[0], self.name)
                self.assertIs(result[1], self.metadata)
                if isinstance(collector, dict):
                    self.assertEqual(collector, {})
        invalid = []
        for value in (-1, 257, True, "PRIVATE_VALUE"):
            counts = dict.fromkeys(trace.ASSOCIATION_COUNTER_KEYS, 0)
            counts["fileRecords"] = value
            invalid.append(counts)
        counts = dict.fromkeys(trace.ASSOCIATION_COUNTER_KEYS, 0)
        counts["PRIVATE_KEY"] = "PRIVATE_VALUE"
        invalid.append(counts)
        counts = dict.fromkeys(trace.ASSOCIATION_COUNTER_KEYS, 0)
        counts["regularRecords"] = 1
        invalid.append(counts)
        for counts in invalid:
            with self.subTest(variant=len(counts), valueType=type(counts["fileRecords"]).__name__):
                collector = {}
                with patch.object(trace._AssociationCounts, "_updated", return_value=counts):
                    result = self.parse(raw, collector)
                self.assertIs(result[1], self.metadata)
                self.assertEqual(collector["filterCounts"], {"status": "UNAVAILABLE", "scanComplete": False,
                    "scope": "UNAVAILABLE", "counts": None, "reason": "COUNTER_OBSERVER_FAILED"})
                self.assert_private(collector)

    def test_existing_trace_entrypoint_retains_missing_association_and_reads_no_content(self):
        with TemporaryDirectory() as temporary:
            home = Path(temporary).resolve()
            (home / "Library/Logs").mkdir(parents=True)
            capture = Mock()
            observer = trace.TraceMetadata(home=home, platform="darwin", enabled=True, capture=capture)
            observer.before_start()
            directory = home / "Library/Logs/com.apple.WebDriver"
            directory.mkdir()
            path = directory / "PRIVATE_TRACE_NAME.txt"
            path.write_text("PRIVATE_LOG_CONTENT")
            capture.return_value = (deepcopy(COMMAND), fields(path, access=b"r"), b"")
            with patch.object(trace.os, "read", wraps=os.read) as reading:
                observer.before_close(native(Process()), FIXTURE)
                result = observer.finish(True)
            reading.assert_not_called()
            capture.assert_called_once_with(["/usr/sbin/lsof", "-nP", "-a", "-p", "12345", "-d", "0-255", "-F0pfaDint"],
                2, stdout_pty=False, max_bytes=65536)
            self.assertEqual(result["status"], "UNAVAILABLE")
            self.assertEqual(result["reason"], "LOG_ASSOCIATION_MISSING")
            self.assertEqual(result["content"], {"status": "NOT_READ"})
            self.assertEqual(result["association"]["status"], "NOT_RUN")
            self.assertEqual(result["metadataDescriptors"], "CLOSED")
            self.assertEqual(result["productTestCredit"], 0)
            self.assertIs(result["countedAsProductEvidence"], False)
            self.assertEqual(result["ownSessionCorrelation"], "UNESTABLISHED")
            self.assertIsNone(result["selectionCommandConclusion"])
            observation = result["association"]["filterCounts"]
            expected = dict.fromkeys(trace.ASSOCIATION_COUNTER_KEYS, 0)
            expected.update({"fileRecords": 1, "regularRecords": 1, "accessReadOnly": 1})
            self.assertEqual(observation, {"status": "OBSERVED", "scanComplete": True,
                "scope": "COMPLETE_RECORD_SET", "counts": expected})
            self.assert_private({"filterCounts": observation})
            for private in (str(path), FIXTURE, SESSION, "PRIVATE_LOG_CONTENT"):
                self.assertNotIn(private, json.dumps(result))


if __name__ == "__main__":
    unittest.main(verbosity=2)
