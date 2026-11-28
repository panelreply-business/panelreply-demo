"""File ownership, privacy and lifecycle controls. No browser is launched."""

import ast
from contextlib import ExitStack, contextmanager
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock
import warnings

import arm_stage_observer as observer


ROOT = Path(__file__).resolve().parent
SECRET = "credential-cookie-url-body-path-must-not-be-exported"
MANIFEST = [{"path": "tests/fixture.py", "sha256": "3" * 64}]
SOURCE = {"sourceCommit": "1" * 40, "gitTreeHash": "2" * 40,
          "sourceTreeSha256": hashlib.sha256(json.dumps(MANIFEST, separators=(",", ":")).encode()).hexdigest(),
          "sourceManifest": MANIFEST, "dirty": False, "workingTreeStatus": []}


def case_registry(replacement=None):
    cases, identifiers = [], []
    for prefix, count in observer.CLASS_LAYOUT:
        for index in range(count):
            cases.append(object())
            identifiers.append(prefix + ".test_case_" + str(index).zfill(3))
    if replacement is not None:
        cases[11] = replacement
    return cases, identifiers


@contextmanager
def scoped_environment(parent, *, opt_in="1", host="Darwin", machine="arm64", **extra):
    with ExitStack() as stack:
        env = {"PANELREPLY_ARM_STAGE_OBSERVATION": opt_in, "PANELREPLY_BROWSER": "webkit",
               "PANELREPLY_ARM_STAGE_PREPARED": "1", "RUNNER_TEMP": str(parent), **extra}
        stack.enter_context(mock.patch.dict(os.environ, env, clear=True))
        stack.enter_context(mock.patch.object(observer.platform, "system", return_value=host))
        stack.enter_context(mock.patch.object(observer.platform, "machine", return_value=machine))
        yield


def capture_path(parent):
    return Path(parent) / observer.DIRECTORY / observer.FILENAME


def output_fixture(parent):
    directory = Path(parent) / observer.OUTPUT_DIRECTORY
    directory.mkdir(mode=0o700)
    path = directory / "set_output_11111111-2222-3333-4444-555555555555"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.close(fd)
    return path


def close_record(log):
    lines = log.getvalue().splitlines()
    if len(lines) != 1 or not lines[0].startswith("PANELREPLY_ARM_STAGE_CLOSE="):
        raise AssertionError("Expected one fixed close observation")
    return json.loads(lines[0].split("=", 1)[1])


def captured_records(path):
    raw = path.read_bytes()
    if not raw.endswith(b"\n"):
        return None
    try:
        records = [json.loads(line) for line in raw.splitlines()]
    except (ValueError, UnicodeError):
        return None
    if not records or records[0].get("kind") != "header" or records[-1].get("kind") != "terminal":
        return None
    return records


def intake_lifecycle():
    """Load only the lifecycle definitions, without importing Playwright."""
    tree = ast.parse((ROOT / "intake_browser_test.py").read_text())
    original = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "IntakeBrowserTests")
    names = {"setUp", "tearDown", "tearDownClass", "_callTestMethod"}
    selected = copy.deepcopy(original)
    selected.body = [node for node in selected.body if isinstance(node, ast.FunctionDef) and node.name in names]
    namespace = {"unittest": unittest, "stage": observer.stage}
    exec(compile(ast.Module(body=[selected], type_ignores=[]), str(ROOT / "intake_browser_test.py"), "exec"), namespace)
    cls = namespace["IntakeBrowserTests"]
    cls.route = lambda self, route: None
    cls.console = lambda self, message: None
    cls.test_probe = lambda self: self.calls.append(("method",))
    return cls


def fake_browser(calls, failure=None):
    def record(name, *args, **kwargs):
        calls.append((name, args, kwargs))
        if name == failure:
            raise RuntimeError(SECRET)
    page = SimpleNamespace()
    page.set_default_timeout = lambda value: record("set_default_timeout", value)
    page.on = lambda event, callback: record("on", event, callback)
    page.goto = lambda url: (record("goto", url), SimpleNamespace(status=200))[1]
    context = SimpleNamespace()
    context.route = lambda pattern, callback: record("route", pattern, callback)
    context.new_page = lambda: (record("new_page"), page)[1]
    context.close = lambda: record("context_close")
    browser = SimpleNamespace(new_context=lambda **options: (record("new_context", **options), context)[1])
    return browser


class ArmStageObserverControls(unittest.TestCase):
    def setUp(self):
        self.assertIsNone(observer._ACTIVE)
        self.temporary = tempfile.TemporaryDirectory(prefix="panelreply-arm-stage-control-")
        self.parent = Path(self.temporary.name).resolve()
        self.prepared_directory = self.parent / observer.DIRECTORY
        self.prepared_directory.mkdir(mode=0o700)
        self.cases, self.identifiers = case_registry()
        self.log = io.StringIO()
        self.log_patch = mock.patch.object(observer.sys, "stdout", self.log)
        self.log_patch.start()

    def tearDown(self):
        observer.finish_observation()
        self.log_patch.stop()
        self.temporary.cleanup()

    def start(self, **options):
        with scoped_environment(self.parent, **options):
            observer.start_observation(SOURCE.copy(), self.cases, self.identifiers, "portable")

    def test_inactive_scope_never_opens_creates_or_logs(self):
        variants = [dict(opt_in="0"), dict(PANELREPLY_ARM_STAGE_PREPARED="0"),
                    dict(host="Linux"), dict(machine="x86_64"),
                    dict(PANELREPLY_BROWSER="firefox"), dict(PANELREPLY_BROWSER_CHANNEL="chrome"),
                    dict(PANELREPLY_CHROMIUM_EXECUTABLE=SECRET)]
        for options in variants:
            with self.subTest(options=tuple(options)):
                with mock.patch.object(observer.os, "open", side_effect=AssertionError(SECRET)), \
                        mock.patch.object(observer.os, "mkdir", side_effect=AssertionError(SECRET)):
                    self.start(**options)
                    with observer.stage("setup", object()):
                        pass
                    observer.finish_observation()
                self.assertIsNone(observer._ACTIVE)
        with scoped_environment(self.parent), mock.patch.object(observer.os, "open", side_effect=AssertionError(SECRET)):
            observer.start_observation(SOURCE.copy(), self.cases, self.identifiers, "callback")
        self.assertEqual(self.log.getvalue(), "")
        self.assertEqual(list(self.parent.iterdir()), [self.prepared_directory])
        self.assertEqual(list(self.prepared_directory.iterdir()), [])

    def test_source_registry_and_parent_rejection_have_no_filesystem_effect(self):
        samples = [({**SOURCE, "dirty": True}, self.cases, self.identifiers),
                   ({**SOURCE, "sourceTreeSha256": SECRET}, self.cases, self.identifiers),
                   ({key: value for key, value in SOURCE.items() if key != "sourceManifest"}, self.cases, self.identifiers),
                   ({**SOURCE, "sourceManifest": []}, self.cases, self.identifiers),
                   ({**SOURCE, "sourceManifest": [{"path": "../" + SECRET, "sha256": "3" * 64}]}, self.cases, self.identifiers),
                   ({**SOURCE, "sourceManifest": MANIFEST * 2}, self.cases, self.identifiers),
                   ({**SOURCE, "sourceTreeSha256": "4" * 64}, self.cases, self.identifiers),
                   (SOURCE, self.cases[:-1], self.identifiers),
                   (SOURCE, self.cases, list(reversed(self.identifiers)))]
        with scoped_environment(self.parent), mock.patch.object(observer.os, "open", side_effect=AssertionError(SECRET)):
            for source, cases, identifiers in samples:
                observer.start_observation(source, cases, identifiers, "portable")
                self.assertIsNone(observer._ACTIVE)
        for value in ["relative", str(self.parent) + "/../other", str(self.parent) + "/", "/a" * 33]:
            with scoped_environment(value), mock.patch.object(observer.os, "open", side_effect=AssertionError(SECRET)):
                observer.start_observation(SOURCE, self.cases, self.identifiers, "portable")
                self.assertIsNone(observer._ACTIVE)
        self.assertEqual(self.log.getvalue(), "")

    def test_owned_file_modes_and_records_are_separate_from_close_evidence(self):
        self.start()
        with observer.stage("suite_run"):
            with observer.stage("setup", self.cases[11]):
                pass
        observer.finish_observation()
        path = capture_path(self.parent)
        records = captured_records(path)
        self.assertIsNotNone(records)
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)
        self.assertEqual(records[0]["sourceCommit"], SOURCE["sourceCommit"])
        self.assertEqual(records[-1]["records"], "COMPLETE")
        self.assertNotIn("close", json.dumps(records[-1]).lower())
        close = close_record(self.log)
        self.assertEqual(close["fileClose"], "CONFIRMED")
        self.assertEqual(close["fileCloseAttempts"], 1)
        self.assertEqual(close["namedIdentityBeforeClose"], "CONFIRMED")
        self.assertTrue(close["terminalWritten"])
        self.assertLessEqual(len(self.log.getvalue().encode()), observer.MAX_CLOSE_LOG_BYTES)

    def test_existing_or_symlink_directory_is_not_reused_or_read(self):
        output = output_fixture(self.parent)
        self.prepared_directory.rmdir()
        elsewhere = self.parent / "elsewhere"
        elsewhere.mkdir()
        secret_file = elsewhere / observer.FILENAME
        secret_file.write_text(SECRET)
        (self.parent / observer.DIRECTORY).symlink_to(elsewhere, target_is_directory=True)
        self.start(GITHUB_OUTPUT=str(output))
        observer.finish_observation()
        self.assertEqual(secret_file.read_text(), SECRET)
        self.assertEqual(close_record(self.log)["fileClose"], "NOT_OPENED")
        self.assertNotIn(SECRET, self.log.getvalue())
        self.assertEqual(close_record(self.log)["reason"], "SETUP_ERROR")
        self.assertEqual(output.read_bytes(), b"")
        self.assertNotIn("ownershipOutputAppendAttempts", close_record(self.log))

    def test_symlink_parent_is_rejected_without_target_creation(self):
        target = self.parent / "target"
        target.mkdir()
        link = self.parent / "link"
        link.symlink_to(target, target_is_directory=True)
        with scoped_environment(link):
            observer.start_observation(SOURCE, self.cases, self.identifiers, "portable")
        observer.finish_observation()
        self.assertEqual(list(target.iterdir()), [])
        self.assertEqual(close_record(self.log)["fileClose"], "NOT_OPENED")

    def test_exclusive_file_creation_does_not_overwrite_an_interposed_entry(self):
        capture_path(self.parent).write_text(SECRET)
        self.start()
        observer.finish_observation()
        self.assertEqual(capture_path(self.parent).read_text(), SECRET)
        self.assertEqual(close_record(self.log)["fileClose"], "NOT_OPENED")
        self.assertNotIn(SECRET, self.log.getvalue())

    def test_named_directory_replacement_is_visible_without_opening_replacement_content(self):
        self.start()
        original = self.parent / observer.DIRECTORY
        moved = self.parent / "moved"
        original.rename(moved)
        original.mkdir()
        replacement = original / observer.FILENAME
        replacement.write_text(SECRET)
        observer.finish_observation()
        self.assertEqual(replacement.read_text(), SECRET)
        close = close_record(self.log)
        self.assertEqual(close["namedIdentityBeforeClose"], "UNCONFIRMED")
        self.assertEqual(close["fileClose"], "CONFIRMED")
        self.assertEqual(captured_records(moved / observer.FILENAME)[-1]["records"], "INCOMPLETE")
        self.assertNotIn(SECRET, (moved / observer.FILENAME).read_text() + self.log.getvalue())

    def test_original_return_and_exception_survive_observer_write_error(self):
        self.start()
        value = object()
        calls = []
        failure = RuntimeError(SECRET)
        with mock.patch.object(observer.os, "write", side_effect=OSError(SECRET)):
            with observer.stage("method", self.cases[11]):
                calls.append(value)
            try:
                with observer.stage("method", self.cases[11]):
                    calls.append(failure)
                    raise failure
            except RuntimeError as observed:
                self.assertIs(observed, failure)
            else:
                self.fail("Original exception was suppressed")
        observer.finish_observation()
        self.assertEqual(calls, [value, failure])
        self.assertFalse(close_record(self.log)["terminalWritten"])
        self.assertEqual(close_record(self.log)["reason"], "WRITE_ERROR")
        self.assertNotIn(SECRET, capture_path(self.parent).read_text() + self.log.getvalue())

    def test_partial_write_is_not_retried_or_followed_by_a_terminal(self):
        self.start()
        real_write = observer.os.write
        attempts = []
        def partial(fd, value):
            attempts.append(len(value))
            return real_write(fd, value[:3])
        with mock.patch.object(observer.os, "write", side_effect=partial):
            with observer.stage("method", self.cases[11]):
                pass
            with observer.stage("method", self.cases[11]):
                pass
        observer.finish_observation()
        self.assertEqual(len(attempts), 1)
        self.assertIsNone(captured_records(capture_path(self.parent)))
        self.assertFalse(close_record(self.log)["terminalWritten"])
        self.assertEqual(close_record(self.log)["fileCloseAttempts"], 1)

    def test_event_cap_preserves_original_actions_and_marks_only_diagnostic_incomplete(self):
        self.start()
        actions = []
        with mock.patch.object(observer, "MAX_EVENTS", 4):
            for number in range(5):
                with observer.stage("method", self.cases[11]):
                    actions.append(number)
        observer.finish_observation()
        records = captured_records(capture_path(self.parent))
        self.assertEqual(actions, list(range(5)))
        self.assertEqual(records[-1]["events"], 4)
        self.assertEqual(records[-1]["records"], "INCOMPLETE")
        self.assertEqual(records[-1]["reason"], "EVENT_LIMIT")

    def test_byte_cap_preserves_complete_prefix_and_bounded_terminal(self):
        with mock.patch.object(observer, "MAX_FILE_BYTES", 960):
            self.start()
            for _ in range(10):
                with observer.stage("method", self.cases[11]):
                    pass
            observer.finish_observation()
        path = capture_path(self.parent)
        self.assertLessEqual(path.stat().st_size, 960)
        records = captured_records(path)
        self.assertIsNotNone(records)
        self.assertEqual(records[-1]["records"], "INCOMPLETE")
        self.assertEqual(records[-1]["reason"], "BYTE_LIMIT")

    def test_fixed_schema_rejects_unknown_text_without_exporting_it(self):
        self.start()
        with observer.stage(SECRET, self.cases[11]):
            pass
        observer.finish_observation()
        raw = capture_path(self.parent).read_text()
        records = captured_records(capture_path(self.parent))
        self.assertNotIn(SECRET, raw + self.log.getvalue())
        self.assertEqual(records[-1]["reason"], "SCHEMA_ERROR")
        self.assertFalse(any("stage" in record for record in records))

    def test_close_failure_is_reported_once_after_terminal_without_closed_claim(self):
        self.start()
        output_fd = observer._ACTIVE.file_fd
        real_close = observer.os.close
        attempts = []
        def uncertain(fd):
            attempts.append(fd)
            real_close(fd)
            if fd == output_fd:
                raise OSError(SECRET)
        with mock.patch.object(observer.os, "close", side_effect=uncertain):
            observer.finish_observation()
            observer.finish_observation()
        self.assertEqual(attempts.count(output_fd), 1)
        terminal = captured_records(capture_path(self.parent))[-1]
        self.assertEqual(terminal["records"], "COMPLETE")
        self.assertNotIn("close", json.dumps(terminal).lower())
        self.assertEqual(close_record(self.log)["fileClose"], "UNCONFIRMED")
        self.assertEqual(close_record(self.log)["fileCloseAttempts"], 1)
        self.assertNotIn(SECRET, self.log.getvalue())

    def test_encoding_and_unexpected_observer_faults_do_not_repeat_the_body(self):
        self.start()
        calls = []
        with mock.patch.object(observer._ACTIVE, "event", side_effect=RuntimeError(SECRET)):
            with observer.stage("method", self.cases[11]):
                calls.append("once")
        observer.finish_observation()
        self.assertEqual(calls, ["once"])
        self.assertEqual(close_record(self.log)["reason"], "OBSERVATION_ERROR")
        self.assertNotIn(SECRET, capture_path(self.parent).read_text() + self.log.getvalue())

    def test_encoder_failure_preserves_body_and_emits_only_fixed_failure_category(self):
        self.start()
        calls = []
        with mock.patch.object(observer, "_json_line", side_effect=ValueError(SECRET)):
            with observer.stage("method", self.cases[11]):
                calls.append("once")
        observer.finish_observation()
        self.assertEqual(calls, ["once"])
        terminal = captured_records(capture_path(self.parent))[-1]
        self.assertEqual(terminal["records"], "INCOMPLETE")
        self.assertEqual(terminal["reason"], "ENCODING_ERROR")
        self.assertNotIn(SECRET, capture_path(self.parent).read_text() + self.log.getvalue())

    def test_parent_writable_by_others_is_rejected_before_diagnostic_creation(self):
        # This changes only this control's fresh fixture directory.
        self.parent.chmod(0o777)
        try:
            self.start()
            observer.finish_observation()
        finally:
            self.parent.chmod(0o700)
        self.assertFalse(capture_path(self.parent).exists())
        self.assertEqual(close_record(self.log)["fileClose"], "NOT_OPENED")
        self.assertEqual(close_record(self.log)["reason"], "SETUP_ERROR")

    def test_cancellation_exceptions_are_not_suppressed(self):
        self.start()
        for error in (KeyboardInterrupt(), SystemExit(9)):
            try:
                with observer.stage("method", self.cases[11]):
                    raise error
            except BaseException as observed:
                self.assertIs(observed, error)
            else:
                self.fail("Cancellation was suppressed")
        observer.finish_observation()
        records = captured_records(capture_path(self.parent))
        self.assertEqual([row["edge"] for row in records if row.get("stage") == "method"],
                         ["ENTER", "RAISE", "ENTER", "RAISE"])

    def test_intake_lifecycle_retains_existing_call_arguments_and_one_method_dispatch(self):
        cls = intake_lifecycle()
        case = cls("test_probe")
        calls = []
        case.calls = calls
        case.browser = fake_browser(calls)
        case.origin = "http://127.0.0.1:12345"
        self.cases, self.identifiers = case_registry(case)
        self.start()
        result = unittest.TestResult()
        case.run(result)
        observer.finish_observation()
        self.assertTrue(result.wasSuccessful())
        self.assertEqual([row[0] for row in calls], ["new_context", "route", "new_page", "set_default_timeout",
                                                   "on", "on", "goto", "method", "context_close"])
        self.assertEqual(calls[0][2], {"viewport": {"width": 1280, "height": 900}})
        self.assertEqual(calls[1][1], ("**/*", case.route))
        self.assertEqual(calls[3][1], (5000,))
        self.assertEqual(calls[4][1][0], "pageerror")
        self.assertEqual(calls[5][1], ("console", case.console))
        self.assertEqual(calls[6][1], (case.origin + "/",))
        records = captured_records(capture_path(self.parent))
        self.assertEqual([row["edge"] for row in records if row.get("stage") == "method"], ["ENTER", "RETURN"])

    def test_setup_failure_keeps_original_framework_skip_of_method_and_teardown(self):
        cls = intake_lifecycle()
        case = cls("test_probe")
        calls = []
        case.calls = calls
        case.browser = fake_browser(calls, failure="new_page")
        case.origin = "http://127.0.0.1:12345"
        self.cases, self.identifiers = case_registry(case)
        self.start()
        result = unittest.TestResult()
        case.run(result)
        observer.finish_observation()
        self.assertEqual(len(result.errors), 1)
        self.assertEqual([row[0] for row in calls], ["new_context", "route", "new_page"])
        records = captured_records(capture_path(self.parent))
        self.assertFalse(any(row.get("stage") in ("method", "teardown", "context_close") for row in records))
        self.assertEqual(records[-1]["records"], "COMPLETE")
        self.assertNotIn(SECRET, capture_path(self.parent).read_text() + self.log.getvalue())

    def test_method_delegation_retains_non_none_return_warning(self):
        cls = intake_lifecycle()
        case = cls("test_probe")
        self.cases, self.identifiers = case_registry(case)
        self.start()
        returned = object()
        calls = []
        def method():
            calls.append("once")
            return returned
        with warnings.catch_warnings(record=True) as recorded:
            warnings.simplefilter("always")
            value = case._callTestMethod(method)
        observer.finish_observation()
        self.assertIsNone(value)
        self.assertEqual(calls, ["once"])
        self.assertEqual(len(recorded), 1)
        self.assertIs(recorded[0].category, DeprecationWarning)
        self.assertIn("return a value that is not None", str(recorded[0].message))

    def test_class_cleanup_retains_calls_order_and_existing_join_deadline(self):
        cls = intake_lifecycle()
        calls = []
        cls.browser = SimpleNamespace(close=lambda: calls.append("browser"))
        cls.playwright = SimpleNamespace(stop=lambda: calls.append("playwright"))
        cls.server = SimpleNamespace(shutdown=lambda: calls.append("shutdown"), server_close=lambda: calls.append("server_close"))
        cls.thread = SimpleNamespace(join=lambda **kwargs: calls.append(("join", kwargs)))
        cls.directory = SimpleNamespace(cleanup=lambda: calls.append("directory"))
        self.start()
        cls.tearDownClass()
        observer.finish_observation()
        self.assertEqual(calls, ["browser", "playwright", "shutdown", "server_close", ("join", {"timeout": 5}), "directory"])
        records = captured_records(capture_path(self.parent))
        self.assertEqual([row["stage"] for row in records if row.get("edge") == "ENTER"],
                         ["class_teardown", "browser_close", "playwright_stop", "server_shutdown", "server_close", "thread_join", "directory_cleanup"])

    def test_result_callbacks_retain_records_output_and_existing_clock_calls(self):
        tree = ast.parse((ROOT / "release_platform_runner.py").read_text())
        definition = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "EvidenceResult")
        class Case(unittest.TestCase):
            def test_probe(self):
                pass
        case = Case("test_probe")
        self.cases, self.identifiers = case_registry(case)
        observations = []
        for active in (False, True):
            clock = mock.Mock(side_effect=(100.0, 100.1))
            namespace = {"unittest": unittest, "stage": observer.stage,
                         "time": SimpleNamespace(monotonic=clock),
                         "platform_key": lambda profile: "fixture-platform",
                         "product_scope": lambda test: "callback"}
            exec(compile(ast.Module(body=[copy.deepcopy(definition)], type_ignores=[]),
                         str(ROOT / "release_platform_runner.py"), "exec"), namespace)
            if active:
                self.start()
            stream = io.StringIO()
            result = namespace["EvidenceResult"](unittest.runner._WritelnDecorator(stream), True, 2)
            result.startTest(case)
            result.addSuccess(case)
            result.stopTest(case)
            if active:
                observer.finish_observation()
            observations.append((result.records, result.infrastructure_errors, result.testsRun, stream.getvalue(), clock.call_count))
        self.assertEqual(observations[0], observations[1])
        self.assertEqual(observations[0][-1], 2)
        records = captured_records(capture_path(self.parent))
        self.assertEqual([(row["stage"], row["edge"]) for row in records if "stage" in row],
                         [(name, edge) for name in ("result_start", "result_update", "result_stop")
                          for edge in ("ENTER", "RETURN")])

    def test_optional_preparation_creates_empty_owned_directory_then_appends_once(self):
        self.prepared_directory.rmdir()
        output = output_fixture(self.parent)
        real_write = observer.os.write
        appends = []
        def observed_write(fd, value):
            if value == observer.OWNERSHIP_OUTPUT:
                appends.append(value)
                self.assertTrue(self.prepared_directory.is_dir())
                self.assertEqual(list(self.prepared_directory.iterdir()), [])
            return real_write(fd, value)
        with mock.patch.object(observer.os, "write", side_effect=observed_write):
            with scoped_environment(self.parent, GITHUB_OUTPUT=str(output)):
                status = observer.prepare_directory()
        self.assertEqual(status, 0)
        self.assertEqual(appends, [observer.OWNERSHIP_OUTPUT])
        self.assertEqual(output.read_bytes(), observer.OWNERSHIP_OUTPUT)
        close = close_record(self.log)
        self.assertEqual(close["ownershipOutputWrite"], "CONFIRMED")
        self.assertEqual(close["ownershipOutputAppendAttempts"], 1)
        self.assertEqual(close["ownershipOutputClose"], "CONFIRMED")
        self.assertEqual(close["ownershipOutputCloseAttempts"], 1)
        self.assertEqual(close["runnerOutputParse"], "NOT_OBSERVED")
        self.assertEqual(close["purpose"], "prepare")
        self.assertFalse(capture_path(self.parent).exists())

    def test_optional_preparation_refuses_existing_directory_and_does_not_set_flag(self):
        output = output_fixture(self.parent)
        existing = self.prepared_directory / "existing"
        existing.write_text(SECRET)
        with scoped_environment(self.parent, GITHUB_OUTPUT=str(output)):
            status = observer.prepare_directory()
        self.assertEqual(status, 1)
        self.assertEqual(existing.read_text(), SECRET)
        self.assertEqual(output.read_bytes(), b"")
        close = close_record(self.log)
        self.assertFalse(close["freshDirectoryCreated"])
        self.assertEqual(close["ownershipOutputAppendAttempts"], 0)
        self.assertNotIn(SECRET, self.log.getvalue())

    def test_optional_preparation_is_inactive_outside_actual_opted_in_arm_host(self):
        for options in (dict(opt_in="0"), dict(host="Linux"), dict(machine="x86_64")):
            with scoped_environment(self.parent, **options), \
                    mock.patch.object(observer.os, "open", side_effect=AssertionError(SECRET)), \
                    mock.patch.object(observer.os, "mkdir", side_effect=AssertionError(SECRET)):
                self.assertEqual(observer.prepare_directory(), 1)
        self.assertEqual(self.log.getvalue(), "")
        self.assertEqual(list(self.prepared_directory.iterdir()), [])

    def test_prep_directory_replacement_after_append_prevents_success(self):
        self.prepared_directory.rmdir()
        output = output_fixture(self.parent)
        real_write = observer.os.write
        displaced = self.parent / "displaced"
        def replace_after_append(fd, value):
            count = real_write(fd, value)
            if value == observer.OWNERSHIP_OUTPUT:
                self.prepared_directory.rename(displaced)
                self.prepared_directory.mkdir(mode=0o700)
            return count
        with mock.patch.object(observer.os, "write", side_effect=replace_after_append):
            with scoped_environment(self.parent, GITHUB_OUTPUT=str(output)):
                status = observer.prepare_directory()
        self.assertEqual(status, 1)
        self.assertEqual(output.read_bytes(), observer.OWNERSHIP_OUTPUT)
        close = close_record(self.log)
        self.assertEqual(close["namedIdentityBeforeClose"], "UNCONFIRMED")
        self.assertEqual(close["ownershipOutputWrite"], "CONFIRMED")
        self.assertEqual(close["reason"], "IDENTITY_UNCONFIRMED")

    def test_main_observer_never_publishes_or_reads_command_file_data(self):
        output = output_fixture(self.parent)
        with mock.patch.object(observer._Observation, "_publish_ownership", side_effect=AssertionError(SECRET)) as publisher:
            self.start(GITHUB_OUTPUT=str(output))
            with observer.stage("method", self.cases[11]):
                pass
        observer.finish_observation()
        publisher.assert_not_called()
        self.assertEqual(output.read_bytes(), b"")
        close = close_record(self.log)
        self.assertEqual(close["purpose"], "observe")
        self.assertNotIn("ownershipOutputWrite", close)
        self.assertEqual(captured_records(capture_path(self.parent))[-1]["records"], "COMPLETE")

    def test_prep_close_error_retains_written_flag_but_returns_failure(self):
        self.prepared_directory.rmdir()
        output = output_fixture(self.parent)
        identity = (output.stat().st_dev, output.stat().st_ino)
        real_close = observer.os.close
        attempts = []
        def uncertain(fd):
            info = os.fstat(fd)
            selected = (info.st_dev, info.st_ino) == identity
            real_close(fd)
            if selected:
                attempts.append(fd)
                raise OSError(SECRET)
        with mock.patch.object(observer.os, "close", side_effect=uncertain):
            with scoped_environment(self.parent, GITHUB_OUTPUT=str(output)):
                status = observer.prepare_directory()
        self.assertEqual(status, 1)
        self.assertEqual(len(attempts), 1)
        self.assertEqual(output.read_bytes(), observer.OWNERSHIP_OUTPUT)
        close = close_record(self.log)
        self.assertEqual(close["ownershipOutputWrite"], "CONFIRMED")
        self.assertEqual(close["ownershipOutputClose"], "UNCONFIRMED")
        self.assertEqual(close["ownershipOutputCloseAttempts"], 1)
        self.assertNotIn(SECRET, self.log.getvalue())

    def test_partial_output_append_retains_unknown_runner_parse_without_retry(self):
        self.prepared_directory.rmdir()
        output = output_fixture(self.parent)
        real_write = observer.os.write
        attempts = []
        def partial(fd, value):
            if value == observer.OWNERSHIP_OUTPUT:
                attempts.append(value)
                return real_write(fd, value[:-1])
            return real_write(fd, value)
        with mock.patch.object(observer.os, "write", side_effect=partial):
            with scoped_environment(self.parent, GITHUB_OUTPUT=str(output)):
                status = observer.prepare_directory()
        self.assertEqual(status, 1)
        self.assertEqual(len(attempts), 1)
        self.assertEqual(output.read_bytes(), observer.OWNERSHIP_OUTPUT[:-1])
        self.assertTrue(output.read_bytes().endswith(b"=true"))
        close = close_record(self.log)
        self.assertEqual(close["ownershipOutputWrite"], "UNCONFIRMED")
        self.assertEqual(close["ownershipOutputReason"], "OUTPUT_PARTIAL_WRITE")
        self.assertEqual(close["ownershipOutputClose"], "CONFIRMED")
        self.assertEqual(close["runnerOutputParse"], "NOT_OBSERVED")

    def test_unrelated_output_path_is_not_opened_or_modified(self):
        self.prepared_directory.rmdir()
        output = self.parent / "unrelated"
        output.write_text(SECRET)
        with scoped_environment(self.parent, GITHUB_OUTPUT=str(output)):
            status = observer.prepare_directory()
        self.assertEqual(status, 1)
        self.assertEqual(output.read_text(), SECRET)
        close = close_record(self.log)
        self.assertEqual(close["ownershipOutputWrite"], "NOT_ATTEMPTED")
        self.assertEqual(close["ownershipOutputAppendAttempts"], 0)
        self.assertEqual(close["ownershipOutputClose"], "NOT_OPENED")
        self.assertEqual(close["ownershipOutputReason"], "OUTPUT_PATH_UNCONFIRMED")
        self.assertNotIn(SECRET, self.log.getvalue())

    def test_native_safari_result_dependency_remains_inactive_without_filesystem_io(self):
        platform_tree = ast.parse((ROOT / "release_platform_runner.py").read_text())
        safari_tree = ast.parse((ROOT / "release_safari_runner.py").read_text())
        base = next(node for node in platform_tree.body if isinstance(node, ast.ClassDef) and node.name == "EvidenceResult")
        native = next(node for node in safari_tree.body if isinstance(node, ast.ClassDef) and node.name == "SafariResult")
        clock = mock.Mock(side_effect=(100.0, 100.1))
        namespace = {"unittest": unittest, "stage": observer.stage,
                     "time": SimpleNamespace(monotonic=clock),
                     "platform_key": lambda *args: "darwin/x86_64/webkit/safari/desktop",
                     "product_scope": lambda test: "spreadsheet"}
        exec(compile(ast.Module(body=[copy.deepcopy(base), copy.deepcopy(native)], type_ignores=[]),
                     str(ROOT / "release_safari_runner.py"), "exec"), namespace)
        class Case(unittest.TestCase):
            product_id = "spreadsheet"
            native = SimpleNamespace(evidence={"sessionSha256": "5" * 64})
            def test_probe(self):
                pass
        case = Case("test_probe")
        stream = io.StringIO()
        result = namespace["SafariResult"](unittest.runner._WritelnDecorator(stream), True, 2)
        with mock.patch.object(observer.os, "open", side_effect=AssertionError(SECRET)), \
                mock.patch.object(observer.os, "mkdir", side_effect=AssertionError(SECRET)), \
                mock.patch.object(observer.os, "write", side_effect=AssertionError(SECRET)):
            result.startTest(case)
            result.addSuccess(case)
            result.stopTest(case)
        record = result.records[case.id()]
        self.assertEqual(record["status"], "PASS")
        self.assertEqual(record["platformKey"], "darwin/x86_64/webkit/safari/desktop")
        self.assertEqual(record["nativeSessionSha256"], "5" * 64)
        self.assertEqual(record["downloadEvidence"], [])
        self.assertEqual(record["diagnosticEvidence"], [])
        self.assertEqual(clock.call_count, 2)
        self.assertIsNone(observer._ACTIVE)
        self.assertEqual(self.log.getvalue(), "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
