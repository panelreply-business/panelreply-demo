"""Native Safari evidence-harness checks, never product-goal executions.

No driver, browser, server, network or Safari is started. The outcome tests use
in-memory doubles and temporary reports to verify fail-closed accounting. One
metadata check reads the existing product definitions through the local Node
runtime. Keyboard doubles verify harness behavior, never native date entry.
"""

import contextlib
import errno
import hashlib
import io
import json
import copy
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import types
import unittest
from unittest.mock import Mock, patch

import release_safari_runner as runner
import safari_product_browser_test as product_harness
import safari_fixture_observer as fixture_observer
import safari_log_observer as log_observer
import safari_native_file_probe as native_file_probe
import safari_strict_file_probe as strict_file_probe
import safari_update_inventory as update_inventory
from safari_product_browser_test import select_keyboard_plan, UPLOAD_READ_DIAGNOSTIC, \
    UPLOAD_EVENT_DIAGNOSTIC_BEGIN, UPLOAD_EVENT_DIAGNOSTIC_END


SOURCE = {"sourceCommit": "a" * 40, "gitTreeHash": "b" * 40, "dirty": True,
          "workingTreeStatus": ["synthetic harness fixture"], "sourceManifest": [],
          "sourceTreeSha256": "c" * 64}

CONTROL = {"type": "datetime-local", "step": "60", "lang": "en", "direction": "ltr",
           "writingMode": "horizontal-tb", "browserLanguage": "en-US", "browserLanguages": ["en-US"],
           "format": {"locale": "en", "calendar": "gregory", "numberingSystem": "latn", "hourCycle": "h12"},
           "fieldOrder": ["month", "day", "year", "hour", "minute", "dayPeriod"]}


def date_harness(value, *, observed=None, untrusted=False, send_error=None, control=None):
    """An in-memory protocol double. It cannot establish native behavior."""
    case = runner.SafariCallbackBrowserTests("test_contact_hold_and_keyboard_dirty_edit_guard")
    case.input_evidence = []
    case.native = types.SimpleNamespace(keys=types.SimpleNamespace(ARROW_LEFT="LEFT", ARROW_RIGHT="RIGHT", TAB="TAB"))
    case.fill = Mock()
    case.wait = types.SimpleNamespace(until=lambda predicate: predicate(None))
    element = Mock()
    element.is_enabled.return_value = True
    element.get_property.return_value = ""
    element.send_keys.side_effect = send_error
    case.element = Mock(return_value=element)
    final_value = value if observed is None else observed
    events = [{"type": kind, "key": "ArrowRight", "trusted": True, "value": ""}
              for _ in range(5) for kind in ("keydown", "keyup")]
    events.extend({"type": kind, "key": None, "trusted": not untrusted, "value": final_value}
                  for kind in ("input", "change"))
    trace = {"events": events, "overflow": False, "observedValue": final_value, "activeElementId": "task-time-zone"}
    case.driver = types.SimpleNamespace(execute_script=Mock(side_effect=[copy.deepcopy(control or CONTROL), None, trace]))
    return case, element


SELECT_CONTROL = {"tag": "SELECT", "multiple": False, "disabled": False, "size": 0,
                  "value": "unreviewed", "selectedIndex": 0, "options": [
                      {"value": "unreviewed", "label": "Unreviewed", "disabled": False, "hidden": False},
                      {"value": "reviewed", "label": "Reviewed", "disabled": False, "hidden": False}]}


def select_harness(*, observed="reviewed", untrusted=False, missing_change=False,
                   send_error=None, observation_error=None, control=None, focus=None):
    """No browser is launched. Doubles validate fail-closed evidence handling."""
    case = runner.SafariSpreadsheetBrowserTests("test_manual_corrections_persist_and_native_downloads_match")
    case.input_evidence = []
    actions = [Mock(), Mock()]
    for action in actions:
        action.send_keys.return_value = action
    actions[1].perform.side_effect = send_error
    case.native = types.SimpleNamespace(keys=types.SimpleNamespace(TAB="TAB", ESCAPE="ESCAPE"),
                                        select_type=Mock(), actions_type=Mock(side_effect=actions))
    case.action_doubles = actions
    case.wait = types.SimpleNamespace(until=lambda predicate: predicate(None))
    element = Mock()
    element.is_enabled.return_value = True
    element.get_property.return_value = "unreviewed"
    case.element = Mock(return_value=element)
    events = [{"type": kind, "key": "r", "trusted": True, "value": "unreviewed"}
              for kind in ("keydown", "keyup")]
    events.extend({"type": kind, "key": None, "trusted": not untrusted, "value": "reviewed"}
                  for kind in (("input",) if missing_change else ("input", "change")))
    trace = {"events": events, "overflow": False, "observedValue": observed, "activeElementId": None}
    prepared = {"active": True, "disabled": False, "value": "unreviewed", "selectedIndex": 0,
                "events": [{"type": "keydown", "key": "Escape", "trusted": True, "value": "unreviewed"}],
                "overflow": False}
    case.driver = types.SimpleNamespace(execute_script=Mock(
        side_effect=[copy.deepcopy(control or SELECT_CONTROL), None, prepared if focus is None else focus,
                     observation_error or trace]))
    return case, element


class SafariRunnerHarnessTests(unittest.TestCase):
    def test_select_plan_handles_shared_initials_disabled_options_and_wraparound(self):
        values = [("open", "Open tasks", False), ("done", "Completed", True),
                  ("complete", "Completed tasks", False), ("cancel", "Cancelled", False)]
        control = {**SELECT_CONTROL, "value": "open", "selectedIndex": 0,
                   "options": [{"value": value, "label": label, "disabled": disabled, "hidden": False}
                               for value, label, disabled in values]}
        plan = select_keyboard_plan(control, "cancel")
        self.assertEqual((plan["character"], plan["cycles"], plan["targetIndex"]), ("c", 2, 3))
        self.assertEqual(select_keyboard_plan({**control, "value": "cancel", "selectedIndex": 3}, "complete")["cycles"], 1)
        self.assertEqual(select_keyboard_plan(control, "open")["cycles"], 0)

    def test_select_inventory_rejects_unusable_or_ambiguous_target_before_typing(self):
        invalid = [{**SELECT_CONTROL, "multiple": True}, {**SELECT_CONTROL, "disabled": True},
                   {**SELECT_CONTROL, "size": 3}, {**SELECT_CONTROL, "selectedIndex": -1},
                   {**SELECT_CONTROL, "value": "reviewed"}, {**SELECT_CONTROL, "options": []}]
        for field, value in [("disabled", True), ("hidden", True), ("label", "Ω unknown")]:
            control = copy.deepcopy(SELECT_CONTROL)
            control["options"][1][field] = value
            invalid.append(control)
        duplicate = copy.deepcopy(SELECT_CONTROL)
        duplicate["options"].append(dict(duplicate["options"][1]))
        invalid.append(duplicate)
        for control in invalid:
            case, element = select_harness(control=control)
            with self.assertRaises(AssertionError):
                case.select("#review", "reviewed")
            element.send_keys.assert_not_called()
            case.native.select_type.assert_not_called()
            case.native.actions_type.assert_not_called()
            self.assertEqual(case.input_evidence[0]["status"], "ATTEMPTED")

    def test_native_select_requires_trusted_change_and_preserves_application_rejection(self):
        for observed, expected in [("reviewed", None), ("unreviewed", "unreviewed")]:
            case, element = select_harness(observed=observed)
            case.select("#review", "reviewed", expected=expected)
            element.send_keys.assert_not_called()
            element.click.assert_called_once()
            case.action_doubles[0].send_keys.assert_called_once_with("ESCAPE")
            case.action_doubles[1].send_keys.assert_called_once_with("r", "TAB")
            self.assertEqual(case.native.actions_type.call_count, 2)
            case.native.select_type.assert_not_called()
            self.assertEqual(case.input_evidence[0]["status"], "OBSERVED")
            self.assertEqual(case.input_evidence[0]["observedValue"], observed)
        for options in [{"observed": "unreviewed"}, {"untrusted": True}, {"missing_change": True}]:
            case, element = select_harness(**options)
            with self.assertRaises(AssertionError):
                case.select("#review", "reviewed")
            element.send_keys.assert_not_called()
            case.action_doubles[1].send_keys.assert_called_once_with("r", "TAB")
            self.assertEqual(case.input_evidence[0]["status"], "ATTEMPTED")

    def test_select_transport_failure_keeps_trace_without_diagnostic_error_replacing_it(self):
        for observation_error in [None, RuntimeError("Synthetic observer failure")]:
            original = RuntimeError("Synthetic native input transport failure")
            case, element = select_harness(send_error=original, observation_error=observation_error)
            with self.assertRaisesRegex(RuntimeError, "Synthetic native input transport failure"):
                case.select("#review", "reviewed")
            element.send_keys.assert_not_called()
            case.action_doubles[1].perform.assert_called_once()
            self.assertEqual(case.input_evidence[0]["status"], "ATTEMPTED")
            if observation_error is not None:
                self.assertIn("Synthetic observer failure", case.input_evidence[0]["observationError"])
            else:
                self.assertTrue(case.input_evidence[0]["events"])

    def test_select_focus_preparation_must_preserve_enabled_target_before_selection_keys(self):
        prepared = {"active": True, "disabled": False, "value": "unreviewed", "selectedIndex": 0,
                    "events": [], "overflow": False}
        for field, value in [("active", False), ("disabled", True), ("value", "reviewed"),
                             ("selectedIndex", 1), ("overflow", True)]:
            case, element = select_harness(focus={**prepared, field: value})
            with self.assertRaises(AssertionError):
                case.select("#review", "reviewed")
            element.click.assert_called_once()
            element.send_keys.assert_not_called()
            case.action_doubles[0].send_keys.assert_called_once_with("ESCAPE")
            case.action_doubles[1].send_keys.assert_not_called()
            self.assertEqual(case.input_evidence[0]["status"], "ATTEMPTED")
            self.assertEqual(case.input_evidence[0]["focusPreparation"][field], value)

    @patch.object(product_harness, "observe_upload_logs", return_value={"status": "UNAVAILABLE"})
    def test_upload_diagnostics_retain_failure_and_original_native_actions(self, _logs):
        case = runner.SafariSpreadsheetBrowserTests("test_file_upload_source_links_and_unavailable_ocr")
        case.input_evidence = []
        element = Mock()
        element.is_enabled.return_value = True
        case.element = Mock(return_value=element)
        case.click = Mock()
        case.text_contains = Mock(side_effect=[None, RuntimeError("Synthetic upload did not save")])
        case.api = Mock()
        case.page_state = Mock(side_effect=[{"phase": "selected"}, {"phase": "failed"}])
        case.driver = types.SimpleNamespace(execute_script=Mock(side_effect=[None, {
            "events": [{"type": "click", "targetId": "upload-source", "trusted": True}], "overflow": False}]),
            execute_async_script=Mock(return_value={"format": "panelreply-after-failure-file-read-v1",
                                                   "originalExceptionCaptured": False}))
        with self.assertRaisesRegex(RuntimeError, "Synthetic upload did not save"):
            case.upload_source({"id": "synthetic-project"})
        element.send_keys.assert_called_once()
        self.assertEqual(Path(element.send_keys.call_args.args[0]), runner.ROOT / "tests/fixtures/panels/complete.png")
        case.click.assert_called_once_with("#upload-source")
        self.assertEqual(case.text_contains.call_args_list[-1].args, ("#source-status", "Source image saved"))
        case.api.assert_not_called()
        observation = case.input_evidence[0]
        self.assertEqual((observation["status"], observation["finalState"]), ("ATTEMPTED", {"phase": "failed"}))
        self.assertEqual(observation["events"][0]["trusted"], True)
        case.driver.execute_async_script.assert_called_once_with(UPLOAD_READ_DIAGNOSTIC, 2 * 1024 * 1024)
        self.assertFalse(observation["afterFailureRead"]["originalExceptionCaptured"])

    @patch.object(product_harness, "observe_upload_logs", return_value={"status": "UNAVAILABLE"})
    def test_later_upload_read_error_preserves_original_failure_and_success_never_reads_again(self, _logs):
        for succeeds in (False, True):
            case = runner.SafariSpreadsheetBrowserTests("test_file_upload_source_links_and_unavailable_ocr")
            case.input_evidence = []
            element = Mock()
            element.is_enabled.return_value = True
            case.element = Mock(return_value=element)
            case.click = Mock()
            case.text_contains = Mock(side_effect=[None, None if succeeds else RuntimeError("Original upload failure")])
            case.api = Mock(return_value={"project": {"sources": [{"id": "synthetic-source"}]}})
            case.page_state = Mock(return_value={"phase": "observed"})
            case.driver = types.SimpleNamespace(execute_script=Mock(side_effect=[None, {"events": [], "overflow": False}]),
                execute_async_script=Mock(side_effect=RuntimeError("Later read failed")))
            if succeeds:
                self.assertEqual(case.upload_source({"id": "synthetic-project"}), {"id": "synthetic-source"})
                case.driver.execute_async_script.assert_not_called()
                self.assertEqual(case.input_evidence[0]["status"], "OBSERVED")
            else:
                with self.assertRaisesRegex(RuntimeError, "Original upload failure"):
                    case.upload_source({"id": "synthetic-project"})
                self.assertEqual(case.input_evidence[0]["readDiagnosticError"], "Later read failed")
                self.assertEqual(case.input_evidence[0]["status"], "ATTEMPTED")
                case.api.assert_not_called()
            element.send_keys.assert_called_once()
            case.click.assert_called_once_with("#upload-source")

    def file_read_probe(self, mode):
        # Execute the exact diagnostic script with synthetic File APIs only.
        # No browser, native file, application request or upload is involved.
        script = r"""
            const vm = require('node:vm');
            const input = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
            const bytes = Uint8Array.from([1, 2, 3, 4]);
            const error = Object.assign(new Error('Synthetic unreadable file'), {name: 'NotReadableError', code: 0});
            let fileReads = 0, readerReads = 0, uuidCalls = 0, aborts = 0, timerMs;
            const file = {name: 'synthetic.png', type: 'image/png', size: input.mode === 'oversize' ? 2097153 : 4,
                lastModified: 1, arrayBuffer: async () => {
                    ++fileReads;
                    if (input.mode === 'error') throw error;
                    if (input.mode === 'timeout') return new Promise(() => {});
                    return bytes.buffer;
                }};
            class Reader {
                readAsArrayBuffer(selected) {
                    if (selected !== file) throw new Error('Unexpected diagnostic file');
                    ++readerReads; this.readyState = 1;
                    if (input.mode === 'timeout') return;
                    this.onprogress({loaded: 4, total: 4, lengthComputable: true});
                    if (input.mode === 'error') { this.error = error; this.onerror(); }
                    else { this.result = bytes.buffer; this.onload(); }
                    this.readyState = 2;
                }
                abort() { ++aborts; this.readyState = 2; this.onabort(); }
            }
            const context = {document: {querySelector: selector => {
                if (selector !== '#panel-image') throw new Error('Unexpected DOM query');
                return {files: input.mode === 'cleared' ? [] : [file]};
            }}, isSecureContext: true, crypto: {randomUUID: () => { ++uuidCalls; throw new Error('Must not call UUID'); }},
                FileReader: Reader, btoa: value => Buffer.from(value, 'binary').toString('base64'),
                setTimeout: (fn, ms) => { timerMs = ms; return setTimeout(fn, input.mode === 'timeout' ? 0 : ms); },
                clearTimeout, arguments: [2097152, result => {
                    setImmediate(() => process.stdout.write(JSON.stringify({result, fileReads, readerReads, uuidCalls, aborts, timerMs})));
                }]};
            if (input.mode === 'cleared') context.__panelreplyFailedFixture = file;
            vm.runInNewContext('(function(){' + input.script + '\n}).apply(null, arguments)', context, {timeout: 1000});
            if (context.__panelreplyFailedFixture) throw new Error('Diagnostic retained the fixture');
        """
        result = subprocess.run(["node", "-e", script], input=json.dumps({"script": UPLOAD_READ_DIAGNOSTIC, "mode": mode}),
                                text=True, capture_output=True, timeout=10, check=True)
        return json.loads(result.stdout)

    def test_after_failure_read_probe_records_only_counts_and_exact_native_error_fields(self):
        for mode in ("read", "error", "cleared"):
            result = self.file_read_probe(mode)
            report = result["result"]
            self.assertEqual((result["fileReads"], result["readerReads"], result["uuidCalls"]), (1, 1, 0))
            self.assertFalse(report["originalExceptionCaptured"])
            self.assertFalse(report["originalActionsRepeated"])
            self.assertEqual(report["file"]["size"], 4)
            for method in ("arrayBufferAndBase64", "fileReader"):
                observed = report["reads"][method]
                self.assertEqual(observed["status"], "ERROR" if mode == "error" else "READ")
                if mode == "error":
                    self.assertEqual(observed["error"], {"name": "NotReadableError", "code": 0,
                                                       "message": "Synthetic unreadable file"})
                else:
                    self.assertEqual(observed["bytes"], 4)
                    self.assertTrue(observed["matchesFileSize"])
                self.assertNotIn("data", observed)
                self.assertNotIn("content", observed)
            if mode != "error":
                self.assertEqual(report["reads"]["arrayBufferAndBase64"]["encodedLength"], 8)
            else:
                self.assertEqual(report["reads"]["arrayBufferAndBase64"]["stage"], "arrayBuffer")

    def test_after_failure_read_probe_bounds_size_and_time_without_upload_retries(self):
        too_large = self.file_read_probe("oversize")
        self.assertEqual(too_large["result"]["status"], "NOT_READ")
        self.assertEqual((too_large["fileReads"], too_large["readerReads"], too_large["uuidCalls"]), (0, 0, 0))
        timeout = self.file_read_probe("timeout")
        self.assertEqual((timeout["fileReads"], timeout["readerReads"], timeout["uuidCalls"], timeout["aborts"]), (1, 1, 0, 1))
        self.assertEqual(timeout["timerMs"], 4000)
        self.assertEqual({item["status"] for item in timeout["result"]["reads"].values()}, {"TIMEOUT"})

    def test_failure_snapshot_runs_before_teardown_and_never_changes_original_outcome(self):
        for diagnostic_error in [False, True]:
            order = []

            class SyntheticCase(unittest.TestCase):
                product_id = "spreadsheet"
                native = types.SimpleNamespace(evidence={"sessionSha256": "d" * 64})

                def test_failure(self):
                    order.append("method")
                    self.fail("Synthetic product assertion remains failed")

                def capture_failure_evidence(self):
                    order.append("capture")
                    if diagnostic_error:
                        raise RuntimeError("Synthetic diagnostic failure")
                    self.diagnostic_evidence = [{"kind": "failure-state", "synthetic": True}]

                def tearDown(self):
                    order.append("teardown")

            case = SyntheticCase("test_failure")
            result = runner.SafariResult(unittest.runner._WritelnDecorator(io.StringIO()), True, 0)
            case.run(result)
            self.assertEqual(order, ["method", "capture", "teardown"])
            record = result.records[case.id()]
            self.assertEqual(record["status"], "FAIL")
            self.assertIn("Synthetic product assertion remains failed", record["diagnostics"][0])
            self.assertEqual(len(result.failures), 1)
            self.assertEqual(len(result.errors), 0)
            if diagnostic_error:
                self.assertEqual(record["diagnosticCaptureErrors"], ["Synthetic diagnostic failure"])
            else:
                self.assertEqual(record["diagnosticEvidence"], [{"kind": "failure-state", "synthetic": True}])

    def test_product_title_contract_matches_existing_fixed_product_definitions(self):
        script = "const {productDefinition}=require('./workspace/products.cjs'); console.log(JSON.stringify(['callback','spreadsheet'].map(id=>productDefinition(id))))"
        result = subprocess.run(["node", "-e", script], cwd=runner.ROOT, check=True,
                                text=True, capture_output=True, timeout=10)
        definitions = {item["id"]: item for item in json.loads(result.stdout)}
        for suite in runner.SUITES.values():
            definition = definitions[suite.product_id]
            self.assertEqual(suite.product_label, definition["label"])
            self.assertEqual(suite.home_path, definition["homePath"])

    def test_segmented_keyboard_plan_preserves_midnight_noon_and_calendar_fields(self):
        for value, hour, period in [("2028-02-29T00:07", "12", "A"), ("2028-02-29T12:07", "12", "P")]:
            case, element = date_harness(value)
            case.task_time(value)
            element.clear.assert_called_once()
            element.send_keys.assert_called_once_with(*(["LEFT"] * 6), "2", "RIGHT", "29", "RIGHT", "2028",
                                                     "RIGHT", hour, "RIGHT", "7", "RIGHT", period, "TAB")
            self.assertEqual(case.input_evidence[0]["status"], "OBSERVED")
            self.assertEqual(case.input_evidence[0]["observedValue"], value)

    def test_incorrect_native_value_or_untrusted_events_preserve_failure_without_fallback(self):
        for options in [{"observed": ""}, {"observed": "2026-12-01T21:30"}, {"untrusted": True}]:
            case, element = date_harness("2026-12-01T09:30", **options)
            with self.assertRaises(AssertionError):
                case.task_time("2026-12-01T09:30")
            element.send_keys.assert_called_once()
            case.fill.assert_called_once_with("#task-time-zone", "America/Detroit")
            self.assertEqual(case.input_evidence[0]["status"], "ATTEMPTED")
            self.assertIn("observedValue", case.input_evidence[0])
            self.assertTrue(case.input_evidence[0]["events"])

    def test_keyboard_command_error_keeps_observation_and_propagates_original_failure(self):
        failure = RuntimeError("Synthetic native keyboard transport failure")
        case, element = date_harness("2026-12-01T09:30", observed="", send_error=failure)
        with self.assertRaisesRegex(RuntimeError, "Synthetic native keyboard transport failure"):
            case.task_time("2026-12-01T09:30")
        element.send_keys.assert_called_once()
        self.assertEqual(case.input_evidence[0]["observedValue"], "")
        self.assertEqual(case.input_evidence[0]["status"], "ATTEMPTED")

    def test_unsupported_language_layout_rejects_before_clearing_or_typing(self):
        unsupported = {**CONTROL, "fieldOrder": ["day", "month", "year", "hour", "minute", "dayPeriod"]}
        case, element = date_harness("2026-12-01T09:30", control=unsupported)
        with self.assertRaises(AssertionError):
            case.task_time("2026-12-01T09:30")
        element.clear.assert_not_called()
        element.send_keys.assert_not_called()
        self.assertEqual(case.input_evidence[0]["control"], unsupported)
        self.assertEqual(case.input_evidence[0]["status"], "ATTEMPTED")

    def test_native_identity_rejects_version_suffixes_and_contradictory_host_capabilities(self):
        version, build = "26.6", "20624.4.5.18.1"
        self.assertTrue(runner.driver_identity_matches(f"Included with Safari {version} ({build})", version, build))
        requested = {"browserName": "safari", "platformName": "mac",
                     "pageLoadStrategy": "normal", "browserVersion": version}
        self.assertTrue(runner.desktop_request_matches(requested, version))
        # Run85's installed macOS driver rejected this extension even as false.
        # Neither a simulator selector nor an altered desktop request is valid.
        for key, value in [("safari:useSimulator", False), ("safari:useSimulator", True),
                           ("safari:deviceType", "iPhone"), ("platformName", "ios"),
                           ("pageLoadStrategy", "none"), ("browserVersion", "26.5")]:
            self.assertFalse(runner.desktop_request_matches({**requested, key: value}, version))
        for output in [f"Included with Safari {version}.1 ({build})", f"Included with Safari {version} ({build}2)"]:
            self.assertFalse(runner.driver_identity_matches(output, version, build))
        installation = {"browser": {"version": version}, "host": {"osVersion": "15.7.9", "osBuild": "24G507"}}
        session = {"browserName": "Safari", "browserVersion": version, "platformName": "mac",
                   "safari:platformVersion": "15.7.9", "safari:platformBuildVersion": "24G507"}
        self.assertTrue(runner.session_identity_matches(session, installation, "synthetic-session"))
        for key, value in [("safari:platformVersion", "15.7.8"), ("safari:platformBuildVersion", "24G508"),
                           ("platformName", "ios"), ("safari:useSimulator", True)]:
            self.assertFalse(runner.session_identity_matches({**session, key: value}, installation, "synthetic-session"))
        del session["safari:platformVersion"]
        del session["safari:platformBuildVersion"]
        self.assertTrue(runner.session_identity_matches(session, installation, "synthetic-session"))

    def test_collection_has_exactly_six_without_runtime_or_source_calls(self):
        with TemporaryDirectory() as directory, patch.object(runner.NativeSafari, "start") as start, \
                patch.object(runner, "source_evidence") as source, \
                patch("sys.argv", ["runner", "--list", "--output-dir", directory]), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runner.main(), 0)
            report = json.loads((Path(directory) / "collected.json").read_text())
            self.assertEqual(report["status"], "COLLECTED_ONLY")
            self.assertEqual([len(ids) for ids in report["suites"].values()], [3, 3])
            self.assertEqual(len({item for ids in report["suites"].values() for item in ids}), 6)
            start.assert_not_called()
            source.assert_not_called()

    def test_driver_unavailable_is_attempted_once_and_preserves_every_not_run_method(self):
        with TemporaryDirectory() as directory, \
                patch.object(runner.NativeSafari, "start", side_effect=runner.SafariUnavailable("fixture unavailable")) as start, \
                patch.object(runner.NativeSafari, "close") as close, \
                patch.object(runner, "source_evidence", return_value=SOURCE), \
                patch.object(runner, "command", return_value="v24.22.3"), \
                patch.object(runner.unittest.TextTestRunner, "run") as run, \
                patch("sys.argv", ["runner", "--output-dir", directory]), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runner.main(), 1)
            for suite in runner.SUITES:
                report = json.loads((Path(directory) / (suite + ".json")).read_text())
                self.assertEqual(report["status"], "BLOCKED")
                self.assertEqual(report["expectedMethods"], 3)
                self.assertEqual([case["status"] for case in report["tests"]], ["NOT_RUN"] * 3)
                self.assertEqual(report["platform"]["observedBrowsers"], [])
                self.assertEqual(report["infrastructureErrors"][0]["classification"], "NATIVE_SAFARI_UNAVAILABLE")
            start.assert_called_once()
            close.assert_called_once()
            run.assert_not_called()

    def test_one_product_failure_does_not_skip_or_erase_the_other_product(self):
        native = runner.NativeSafari()
        native.evidence.update({"state": "OBSERVED", "stable": True, "session": {"browserVersion": "synthetic"},
                                "sessionSha256": "d" * 64})
        results = []
        for index, tests in enumerate(runner.collect().values()):
            records = {test.id(): {**runner.missing_record(test), "status": "FAIL" if index == 0 and number == 0 else "PASS"}
                       for number, test in enumerate(tests)}
            results.append(types.SimpleNamespace(records=records, infrastructure_errors=[]))
        with TemporaryDirectory() as directory, patch.object(runner, "NativeSafari", return_value=native), \
                patch.object(native, "start"), patch.object(native, "finish_observation"), patch.object(native, "close"), \
                patch.object(runner, "source_evidence", return_value=SOURCE), \
                patch.object(runner, "command", return_value="v24.22.3"), \
                patch.object(runner.unittest.TextTestRunner, "run", side_effect=results) as run, \
                patch("sys.argv", ["runner", "--output-dir", directory]), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runner.main(), 1)
            self.assertEqual(run.call_count, 2)
            callback = json.loads((Path(directory) / "callback-safari.json").read_text())
            spreadsheet = json.loads((Path(directory) / "spreadsheet-manual-safari.json").read_text())
            self.assertEqual(callback["status"], "FAIL")
            self.assertEqual(callback["totals"]["FAIL"], 1)
            self.assertEqual(spreadsheet["status"], "PASS")
            self.assertEqual(spreadsheet["totals"]["PASS"], 3)


class SafariFixtureObservationTests(unittest.TestCase):
    def test_host_fixture_records_identity_modes_and_hash_without_content_or_writes(self):
        with TemporaryDirectory() as directory:
            filename = Path(directory) / "owned-image.png"
            data = bytes(range(256)) + b"Owned synthetic fixture, never customer content."
            filename.write_bytes(data)
            before = fixture_observer.metadata(filename.lstat())
            with patch.object(fixture_observer.os, "open", wraps=os.open) as opened, \
                    patch.object(fixture_observer.os, "read", wraps=os.read) as read:
                result = fixture_observer.observe_fixture(filename)
            self.assertEqual(result["status"], "READ")
            self.assertEqual(result["sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(result["bytesRead"], len(data))
            self.assertTrue(result["descriptorOpened"])
            self.assertTrue(result["descriptorClosed"])
            self.assertTrue(result["stableIdentityAndMetadata"])
            self.assertEqual(result["pathBefore"], before)
            self.assertEqual(result["pathAfter"], before)
            self.assertEqual(fixture_observer.metadata(filename.lstat()), before)
            self.assertEqual(filename.read_bytes(), data)
            opened.assert_called_once()
            self.assertEqual(opened.call_args.args[1] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC), 0)
            self.assertTrue(all(0 < call.args[1] <= fixture_observer.READ_CHUNK for call in read.call_args_list))
            self.assertEqual(result["ancestors"][0]["metadata"]["mode"], oct(stat.S_IMODE(Path(directory).lstat().st_mode)))
            self.assertFalse(result["fileContentRecorded"])
            self.assertFalse(result["originalBrowserExceptionCaptured"])
            self.assertNotIn(data.decode("latin1"), json.dumps(result))

    def test_host_fixture_refuses_nonregular_empty_and_oversize_files_before_opening(self):
        with TemporaryDirectory() as directory:
            parent = Path(directory)
            empty = parent / "empty.png"
            empty.touch()
            too_large = parent / "large.png"
            too_large.write_bytes(b"x" * (fixture_observer.MAX_BYTES + 1))
            for filename, reason in [(parent, "NOT_A_REGULAR_FILE"), (empty, "FILE_SIZE_OUTSIDE_BOUND"),
                                     (too_large, "FILE_SIZE_OUTSIDE_BOUND")]:
                with patch.object(fixture_observer.os, "open") as opened:
                    result = fixture_observer.observe_fixture(filename)
                opened.assert_not_called()
                self.assertEqual(result["status"], "NOT_READ")
                self.assertEqual(result["reason"], reason)
                self.assertEqual(result["bytesRead"], 0)
                self.assertFalse(result["descriptorOpened"])
            with patch.object(fixture_observer.os, "open") as opened:
                missing = fixture_observer.observe_fixture(parent / "missing.png")
            opened.assert_not_called()
            self.assertEqual(missing["error"]["stage"], "path-metadata")
            self.assertEqual(missing["error"]["code"], "ENOENT")

    def test_host_fixture_preserves_open_read_identity_and_close_error_observations(self):
        with TemporaryDirectory() as directory:
            filename = Path(directory) / "owned.png"
            filename.write_bytes(b"owned fixture")
            with patch.object(fixture_observer.os, "open", side_effect=PermissionError(errno.EACCES, "Owned denial")):
                denied = fixture_observer.observe_fixture(filename)
            self.assertEqual((denied["status"], denied["error"]["stage"], denied["error"]["code"]), ("ERROR", "open", "EACCES"))
            self.assertFalse(denied["descriptorOpened"])
            close = os.close
            with patch.object(fixture_observer.os, "read", side_effect=OSError(errno.EIO, "Owned read failure")), \
                    patch.object(fixture_observer.os, "close", wraps=close) as closed:
                unreadable = fixture_observer.observe_fixture(filename)
            closed.assert_called_once()
            self.assertEqual((unreadable["status"], unreadable["error"]["stage"], unreadable["error"]["code"]), ("ERROR", "read", "EIO"))
            self.assertTrue(unreadable["descriptorClosed"])
            original = filename.lstat()
            changed = types.SimpleNamespace(**{key: getattr(original, key) for key in (
                "st_mode", "st_uid", "st_gid", "st_dev", "st_ino", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")})
            changed.st_size += 1
            with patch.object(fixture_observer.os, "fstat", side_effect=[original, changed]):
                moved = fixture_observer.observe_fixture(filename)
            self.assertEqual(moved["status"], "CHANGED")
            self.assertFalse(moved["stableIdentityAndMetadata"])
            self.assertNotIn("sha256", moved)
            self.assertTrue(moved["descriptorClosed"])

            def close_then_error(descriptor):
                close(descriptor)
                raise OSError(errno.EIO, "Owned uncertain close")

            with patch.object(fixture_observer.os, "close", side_effect=close_then_error) as closed:
                uncertain = fixture_observer.observe_fixture(filename)
            closed.assert_called_once()
            self.assertEqual(uncertain["status"], "ERROR")
            self.assertEqual(uncertain["closeError"]["code"], "EIO")
            self.assertFalse(uncertain["descriptorClosed"])
            self.assertEqual(filename.read_bytes(), b"owned fixture")

    def test_host_fixture_bounds_growing_file_reads_and_ancestor_inventory(self):
        with TemporaryDirectory() as directory:
            parent = Path(directory)
            for _ in range(fixture_observer.MAX_ANCESTORS + 2):
                parent /= "d"
                parent.mkdir()
            filename = parent / "owned.png"
            filename.write_bytes(b"tiny")
            requests = []

            def growing_file(_descriptor, count):
                requests.append(count)
                return b"x" * count

            with patch.object(fixture_observer.os, "read", side_effect=growing_file):
                result = fixture_observer.observe_fixture(filename)
            self.assertEqual(result["status"], "CHANGED")
            self.assertEqual(result["reason"], "READ_EXCEEDED_BYTE_BOUND")
            self.assertEqual(result["bytesRead"], fixture_observer.MAX_BYTES + 1)
            self.assertEqual(sum(requests), fixture_observer.MAX_BYTES + 1)
            self.assertTrue(all(0 < count <= fixture_observer.READ_CHUNK for count in requests))
            self.assertEqual(len(result["ancestors"]), fixture_observer.MAX_ANCESTORS)
            self.assertTrue(result["ancestorsTruncated"])
            self.assertTrue(result["descriptorClosed"])
            self.assertEqual(filename.read_bytes(), b"tiny")

    @patch.object(product_harness, "observe_upload_logs", return_value={"status": "UNAVAILABLE"})
    def test_host_diagnostic_errors_cannot_replace_original_upload_failure_or_success(self, _logs):
        for succeeds in (False, True):
            case = runner.SafariSpreadsheetBrowserTests("test_file_upload_source_links_and_unavailable_ocr")
            case.input_evidence = []
            element = Mock()
            element.is_enabled.return_value = True
            case.element = Mock(return_value=element)
            case.click = Mock()
            case.text_contains = Mock(side_effect=[None, None if succeeds else RuntimeError("Original upload assertion")])
            case.api = Mock(return_value={"project": {"sources": [{"id": "owned-source"}]}})
            case.page_state = Mock(return_value={"phase": "owned"})
            case.driver = types.SimpleNamespace(execute_script=Mock(side_effect=[None, {"events": [], "overflow": False}]),
                execute_async_script=Mock(return_value={"status": "ERROR", "originalExceptionCaptured": False}))
            with patch.object(product_harness, "observe_fixture", side_effect=RuntimeError("Owned observer failure")) as observe:
                if succeeds:
                    self.assertEqual(case.upload_source({"id": "owned-project"}), {"id": "owned-source"})
                    case.driver.execute_async_script.assert_not_called()
                else:
                    with self.assertRaisesRegex(RuntimeError, "Original upload assertion"):
                        case.upload_source({"id": "owned-project"})
                    case.api.assert_not_called()
                self.assertEqual(observe.call_count, 2)
                self.assertTrue(all(call.args == (product_harness.IMAGE,) for call in observe.call_args_list))
            element.send_keys.assert_called_once_with(str(product_harness.IMAGE))
            case.click.assert_called_once_with("#upload-source")
            self.assertEqual(case.text_contains.call_args_list[-1].args, ("#source-status", "Source image saved"))
            observation = case.input_evidence[0]
            self.assertEqual(observation["hostFixtureBeforeError"], "RuntimeError")
            self.assertEqual(observation["hostFixtureAfterError"], "RuntimeError")
            self.assertEqual(observation["status"], "OBSERVED" if succeeds else "ATTEMPTED")

    def test_upload_policy_listener_is_bounded_passive_and_omits_uris_policy_text_and_samples(self):
        script = r"""
            const vm = require('node:vm');
            const input = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
            const bindings = [], removals = [], listeners = new Map();
            function target(id) {
                return {id,
                    addEventListener(type, fn, options) { const key = id + ':' + type; listeners.set(key, fn); bindings.push({key, options}); },
                    removeEventListener(type, fn, options) { const key = id + ':' + type;
                        if (listeners.get(key) !== fn) throw new Error('Wrong observer removed');
                        listeners.delete(key); removals.push({key, options}); }};
            }
            const file = target('panel-image'), button = target('upload-source'), window = target('window');
            Object.defineProperty(file, 'value', {set() { throw new Error('No file value assignment permitted'); }});
            const context = {window, document: {querySelector(selector) {
                if (selector !== '#upload-source') throw new Error('Unexpected DOM query'); return button;
            }}, arguments: [file]};
            vm.runInNewContext('(function(){' + input.begin + '\n}).apply(null, arguments)', context, {timeout: 1000});
            for (const [key, type, target] of [['panel-image:input', 'input', file], ['panel-image:change', 'change', file], ['upload-source:click', 'click', button]])
                listeners.get(key)({type, target, isTrusted: true});
            for (let index = 0; index < 18; index++) {
                const event = {type: 'securitypolicyviolation', isTrusted: index !== 0,
                    effectiveDirective: index === 0 ? 'img-src https://SECRET_POLICY_URI' : 'img-src',
                    violatedDirective: index === 0 ? 'https://SECRET_DIRECTIVE_URI' : 'img-src',
                    disposition: index === 0 ? 'report SECRET_DISPOSITION_TEXT' : 'enforce',
                    blockedURI: 'data:image/png;base64,SECRET_FILE_BYTES', sourceFile: 'file:///private/SECRET_FILE_PATH',
                    statusCode: 200, lineNumber: 17, columnNumber: 3,
                    preventDefault() { throw new Error('No event cancellation permitted'); },
                    stopPropagation() { throw new Error('No event interference permitted'); }};
                for (const key of ['sample', 'originalPolicy']) Object.defineProperty(event, key, {get() { throw new Error('Sensitive policy field read'); }});
                listeners.get('window:securitypolicyviolation')(event);
            }
            context.arguments = [];
            const result = vm.runInNewContext('(function(){' + input.end + '\n}).apply(null, arguments)', context, {timeout: 1000});
            process.stdout.write(JSON.stringify({result, bindings, removals, listenersRemaining: listeners.size,
                probeRemoved: !Object.hasOwn(window, '__panelreplyNativeUploadProbe')}));
        """
        result = subprocess.run(["node", "-e", script], input=json.dumps({"begin": UPLOAD_EVENT_DIAGNOSTIC_BEGIN, "end": UPLOAD_EVENT_DIAGNOSTIC_END}),
                                text=True, capture_output=True, timeout=10, check=True)
        value = json.loads(result.stdout)
        report = value["result"]
        self.assertEqual([item["type"] for item in report["events"]], ["input", "change", "click"])
        self.assertTrue(all(item["trusted"] for item in report["events"]))
        self.assertEqual(len(report["policyEvents"]), 16)
        self.assertTrue(report["policyOverflow"])
        self.assertFalse(report["policyEvents"][0]["trusted"])
        self.assertEqual({item["blockedResourceKind"] for item in report["policyEvents"]}, {"data"})
        self.assertEqual({item["sourceResourceKind"] for item in report["policyEvents"]}, {"file"})
        self.assertEqual(report["policyEvents"][0]["effectiveDirective"], "UNKNOWN")
        self.assertEqual(report["policyEvents"][0]["violatedDirective"], "UNKNOWN")
        self.assertEqual(report["policyEvents"][0]["disposition"], "UNKNOWN")
        self.assertTrue(all(item["effectiveDirective"] == "img-src" and item["violatedDirective"] == "img-src"
                            and item["disposition"] == "enforce" for item in report["policyEvents"][1:]))
        policy_binding = next(item for item in value["bindings"] if item["key"] == "window:securitypolicyviolation")
        self.assertEqual(policy_binding["options"], {"capture": True, "passive": True})
        self.assertEqual(value["listenersRemaining"], 0)
        self.assertTrue(value["probeRemoved"])
        self.assertEqual(len(value["bindings"]), len(value["removals"]))
        self.assertNotIn("SECRET_FILE_BYTES", result.stdout)
        self.assertNotIn("SECRET_FILE_PATH", result.stdout)
        self.assertNotIn("SECRET_POLICY_URI", result.stdout)
        self.assertNotIn("SECRET_DIRECTIVE_URI", result.stdout)
        self.assertNotIn("SECRET_DISPOSITION_TEXT", result.stdout)
        self.assertFalse(report["policyObservation"]["originalBrowserExceptionCaptured"])


class SafariOriginalReadObservationTests(unittest.TestCase):
    def original_read_probe(self, mode):
        """Execute the observer with protocol doubles, never a browser/File substitute."""
        script = r"""
            const vm = require('node:vm');
            const input = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
            (async () => {
                const listeners = new Map(), unhandled = [];
                process.on('unhandledRejection', error => unhandled.push(error.name));
                const target = id => ({id,
                    addEventListener(type, callback) { listeners.set(id + ':' + type, callback); },
                    removeEventListener(type, callback) {
                        if (listeners.get(id + ':' + type) !== callback) throw new Error('Observer cleanup mismatch');
                        listeners.delete(id + ':' + type);
                    }});
                const element = target('panel-image'), button = target('upload-source'), window = target('window');
                const argument = {}, buffer = Uint8Array.from([11, 22, 33, 44]).buffer;
                const failure = {name: 'NotReadableError', code: 0};
                for (const key of ['message', 'stack', 'cause']) Object.defineProperty(failure, key, {
                    get() { throw new Error('SECRET_ERROR_FIELD_' + key); }});
                if (input.mode === 'unreadable-error-fields') {
                    for (const key of ['name', 'code']) Object.defineProperty(failure, key, {
                        get() { throw new Error('SECRET_UNREADABLE_ERROR_FIELD'); }});
                }
                let nativeCalls = 0, lastPromise, receiverPreserved = true, argumentsPreserved = true;
                function nativeRead(...args) {
                    nativeCalls++;
                    receiverPreserved &&= this === file;
                    argumentsPreserved &&= args.length === 2 && args[0] === argument && args[1] === 'SECRET_ARGUMENT';
                    if (input.mode === 'throw') throw failure;
                    lastPromise = ['reject', 'unreadable-error-fields', 'observer-write-error-reject'].includes(input.mode)
                        ? Promise.reject(failure) : Promise.resolve(buffer);
                    return lastPromise;
                }
                const prototype = {arrayBuffer: nativeRead};
                const file = Object.create(prototype);
                file.size = 4;
                element.files = [file];
                if (input.mode === 'own-descriptor') Object.defineProperty(file, 'arrayBuffer', {
                    value: nativeRead, writable: false, enumerable: true, configurable: true});
                if (input.mode === 'nonconfigurable') Object.defineProperty(file, 'arrayBuffer', {
                    value: nativeRead, writable: true, enumerable: false, configurable: false});
                if (input.mode === 'nonextensible') Object.preventExtensions(file);
                const before = Object.getOwnPropertyDescriptor(file, 'arrayBuffer');
                const forbidden = () => { throw new Error('No additional file/read/conversion API permitted'); };
                const context = {window, File: forbidden, Blob: forbidden, FileReader: forbidden, btoa: forbidden,
                    document: {querySelector(selector) {
                        if (selector !== '#upload-source') throw new Error('Unexpected DOM query'); return button;
                    }}, arguments: [element]};
                vm.runInNewContext('(function(){' + input.begin + '\n}).apply(null, arguments)', context, {timeout: 1000});
                for (const type of ['input', 'change']) listeners.get('panel-image:' + type)({type, target: element, isTrusted: true});
                const callsBeforeProductAction = nativeCalls;
                let exactPromise = true, exactOutcome = true;
                const wantedCalls = input.mode === 'overflow' ? 7 : input.mode === 'no-product-read' ? 0 : 1;
                for (let index = 0; index < wantedCalls; index++) {
                    let result;
                    try { result = file.arrayBuffer(argument, 'SECRET_ARGUMENT'); }
                    catch (error) { exactOutcome &&= input.mode === 'throw' && error === failure; continue; }
                    exactPromise &&= result === lastPromise;
                    if (input.mode.startsWith('observer-write-error')) {
                        const record = window.__panelreplyNativeUploadProbe.originalRead.calls[0];
                        Object.defineProperty(record, 'status', {get() { return 'PENDING'; },
                            set() { throw new Error('Synthetic diagnostic write failure'); }});
                    }
                    try { exactOutcome &&= await result === buffer; }
                    catch (error) { exactOutcome &&= ['reject', 'unreadable-error-fields', 'observer-write-error-reject'].includes(input.mode)
                        && error === failure; }
                }
                const replacement = () => 'replacement untouched';
                if (input.mode === 'replaced') file.arrayBuffer = replacement;
                if (input.mode === 'locked-wrapper') Object.defineProperty(file, 'arrayBuffer', {configurable: false});
                context.arguments = [true];
                const report = vm.runInNewContext('(function(){' + input.end + '\n}).apply(null, arguments)', context, {timeout: 1000});
                const after = Object.getOwnPropertyDescriptor(file, 'arrayBuffer');
                const descriptorRestored = before === undefined ? after === undefined :
                    ['value', 'get', 'set', 'writable', 'enumerable', 'configurable'].every(key => before[key] === after?.[key]);
                await new Promise(resolve => setImmediate(resolve));
                process.stdout.write(JSON.stringify({report, nativeCalls, callsBeforeProductAction, exactPromise, exactOutcome,
                    receiverPreserved, argumentsPreserved, descriptorRestored, replacementPreserved: file.arrayBuffer === replacement,
                    retainedSameFile: context.__panelreplyFailedFixture === file, originalPrototypeUntouched: prototype.arrayBuffer === nativeRead,
                    listenersRemaining: listeners.size, probeRemoved: !Object.hasOwn(window, '__panelreplyNativeUploadProbe'), unhandled}));
            })().catch(error => { process.stderr.write(error.stack); process.exitCode = 1; });
        """
        result = subprocess.run(["node", "-e", script], input=json.dumps({
            "begin": UPLOAD_EVENT_DIAGNOSTIC_BEGIN, "end": UPLOAD_EVENT_DIAGNOSTIC_END, "mode": mode}),
            text=True, capture_output=True, timeout=10, check=True)
        self.assertNotIn("SECRET_", result.stdout)
        value = json.loads(result.stdout)
        self.assertEqual(value["callsBeforeProductAction"], 0)
        self.assertTrue(value["exactPromise"])
        self.assertTrue(value["exactOutcome"])
        self.assertTrue(value["receiverPreserved"])
        self.assertTrue(value["argumentsPreserved"])
        self.assertTrue(value["retainedSameFile"])
        self.assertTrue(value["originalPrototypeUntouched"])
        self.assertEqual(value["listenersRemaining"], 0)
        self.assertTrue(value["probeRemoved"])
        self.assertEqual(value["unhandled"], [])
        self.assertEqual([event["type"] for event in value["report"]["events"]], ["input", "change"])
        self.assertTrue(all(event["trusted"] for event in value["report"]["events"]))
        return value

    def test_original_read_preserves_native_call_promise_value_and_exception_identity(self):
        for mode, status in [("resolve", "FULFILLED"), ("reject", "REJECTED"), ("throw", "THREW"),
                             ("unreadable-error-fields", "REJECTED")]:
            with self.subTest(mode=mode):
                value = self.original_read_probe(mode)
                report = value["report"]["originalRead"]
                self.assertEqual(value["nativeCalls"], 1)
                self.assertTrue(value["descriptorRestored"])
                self.assertEqual((report["status"], report["cleanup"]), ("INSTALLED", "RESTORED"))
                self.assertEqual(len(report["calls"]), 1)
                call = report["calls"][0]
                self.assertEqual((call["status"], call["selectedFileReceiver"], call["argumentCount"]), (status, True, 2))
                self.assertEqual(report["originalExceptionCaptured"], mode != "resolve")
                self.assertEqual(report["exceptionFields"], ["name", "code"])
                if mode == "resolve":
                    self.assertEqual((call["bytes"], call["matchesSelectedFileSize"]), (4, True))
                else:
                    self.assertEqual(call["error"], {"name": "UNKNOWN", "code": None} if mode == "unreadable-error-fields"
                                     else {"name": "NotReadableError", "code": 0})
                    self.assertNotIn("bytes", call)

    def test_original_read_observer_respects_existing_and_unreplaceable_descriptors(self):
        for mode in ["own-descriptor", "nonconfigurable", "nonextensible", "replaced", "locked-wrapper"]:
            with self.subTest(mode=mode):
                value = self.original_read_probe(mode)
                report = value["report"]["originalRead"]
                self.assertEqual(value["nativeCalls"], 1)
                if mode == "replaced":
                    self.assertTrue(value["replacementPreserved"])
                    self.assertEqual(report["cleanup"], "METHOD_CHANGED")
                elif mode == "locked-wrapper":
                    self.assertFalse(value["descriptorRestored"])
                    self.assertEqual(report["cleanup"], "UNAVAILABLE")
                else:
                    self.assertTrue(value["descriptorRestored"])
                if mode in ["nonconfigurable", "nonextensible"]:
                    self.assertEqual(report["status"], "UNAVAILABLE")
                    self.assertEqual(report["calls"], [])
                elif mode == "own-descriptor":
                    self.assertEqual(report["cleanup"], "RESTORED")

    def test_original_read_observer_bounds_records_without_starting_or_suppressing_reads(self):
        for mode, count in [("no-product-read", 0), ("overflow", 7)]:
            with self.subTest(mode=mode):
                value = self.original_read_probe(mode)
                report = value["report"]["originalRead"]
                self.assertEqual(value["nativeCalls"], count)
                self.assertTrue(value["descriptorRestored"])
                self.assertEqual(len(report["calls"]), min(count, 4))
                self.assertEqual(report["overflow"], count > 4)
                self.assertEqual(report["additionalReadsStarted"], 0)
                self.assertFalse(report["fileContentRecorded"])
                self.assertFalse(report["errorMessagesRecorded"])

    def test_diagnostic_callback_write_failure_cannot_replace_native_outcome_or_reject_child_promise(self):
        for mode in ["observer-write-error-resolve", "observer-write-error-reject"]:
            with self.subTest(mode=mode):
                value = self.original_read_probe(mode)
                self.assertEqual(value["nativeCalls"], 1)
                self.assertTrue(value["descriptorRestored"])
                self.assertEqual(value["report"]["originalRead"]["calls"][0]["status"], "PENDING")


class SafariNativeLogObservationTests(unittest.TestCase):
    started, ended = 1795878000.25, 1795878010.5
    owned_path = "/owned/SECRET_safari_FIXTURE/complete.png"

    def event(self, message, process="com.apple.WebKit.Networking", stamp="2026-11-28 15:00:05.000000+0000"):
        return {"timestamp": stamp, "processImagePath": "/System/SECRET_PROCESS_PATH/" + process,
                "eventMessage": message, "privateField": "SECRET_CREDENTIALS"}

    def observation(self, events):
        data = b"\n".join(json.dumps(event).encode() for event in events)
        with patch.object(log_observer.sys, "platform", "darwin"), \
                patch.object(log_observer, "_bounded_stdout", return_value=data) as command:
            report = log_observer.observe_upload_logs(self.owned_path, self.started, self.ended)
        self.assertNotIn("SECRET_", json.dumps(report))
        self.assertFalse(report["rawMessagesRecorded"])
        self.assertFalse(report["pathsRecorded"])
        self.assertFalse(report["credentialsRecorded"])
        return report, command

    def test_log_parser_classifies_only_supported_process_messages_and_exact_fixture_paths(self):
        denial = "Sandbox: com.apple.WebKit.WebContent(123) deny(1) file-read-data "
        events = [self.event(denial + self.owned_path, "sandboxd"),
                  self.event("Sandbox: Safari(124) System Policy: deny(1) file-read-metadata " + self.owned_path, "kernel"),
                  self.event("Could not create a sandbox extension for 'SECRET_TOKEN'", "Safari"),
                  self.event("NetworkConnectionToWebProcess::registerInternalFileBlobURL replacementPath is not allowed"),
                  self.event("registerInternalBlobURLOptionallyFileBacked: refusing to back a blob with a file path this process is not allowed, and srcURL is not registered"),
                  self.event("Received an invalid message RegisterInternalFileBlobURL from WebContent process SECRET_PID"),
                  self.event(denial + self.owned_path + ".backup", "sandboxd"),
                  self.event("Sandbox: OtherApp(123) deny(1) file-read-data " + self.owned_path, "kernel"),
                  self.event(denial + self.owned_path, "OtherApp"),
                  self.event(denial + self.owned_path, "kernel", "2026-11-28 15:00:00.100000+0000"),
                  self.event(denial + self.owned_path, "kernel", "2026-11-28 15:00:10.600000+0000")]
        report, command = self.observation(events)
        self.assertEqual(report["status"], "MATCHES")
        self.assertEqual([item["classification"] for item in report["events"]], [
            "SANDBOX_FILE_READ_DENIED", "SYSTEM_POLICY_FILE_READ_DENIED", "SANDBOX_EXTENSION_FAILURE", "WEBKIT_FILE_PATH_REJECTED",
            "WEBKIT_FILE_BACKED_BLOB_REJECTED", "WEBKIT_FILE_BLOB_REGISTRATION_REJECTED"])
        self.assertEqual([item["ownedFixtureMatch"] for item in report["events"]], [True, True, False, False, False, False])
        fields = {"classification", "process", "timestamp", "ownedFixtureMatch"}
        self.assertTrue(all(set(item) == fields | {"deniedProcess", "operation"} for item in report["events"][:2]))
        self.assertTrue(all(set(item) == fields for item in report["events"][2:]))
        self.assertEqual([(item["deniedProcess"], item["operation"]) for item in report["events"][:2]],
                         [("com.apple.WebKit.WebContent", "file-read-data"), ("Safari", "file-read-metadata")])
        args = command.call_args.args[0]
        self.assertEqual(args[:6], ["/usr/bin/log", "show", "--style", "ndjson", "--info", "--debug"])
        self.assertEqual(args[args.index("--start") + 1], "2026-11-28 15:00:00+0000")
        self.assertEqual(args[args.index("--end") + 1], "2026-11-28 15:00:11+0000")
        self.assertIn('CONTAINS[c] "registerInternalFileBlobURL"', args[-1])
        self.assertNotIn("sudo", args)
        self.assertFalse(report["eventsTruncated"])

    def test_log_parser_bounds_event_records_and_rejects_malformed_or_oversize_data(self):
        event = self.event("Could not create a sandbox extension for '<private>'", "Safari")
        report, _ = self.observation([event] * 20)
        self.assertEqual(len(report["events"]), 16)
        self.assertTrue(report["eventsTruncated"])
        for events, reason in [([event] * 129, "EVENT_COUNT_LIMIT"),
                               ([self.event("SECRET_" + "x" * log_observer.MAX_EVENT_BYTES)], "EVENT_BYTE_LIMIT"),
                               ([{"eventMessage": "SECRET_MISSING_SCHEMA"}], "UNSUPPORTED_EVENT_SCHEMA"),
                               ([self.event("SECRET_MESSAGE", stamp="SECRET_TIMESTAMP")], "UNSUPPORTED_EVENT_SCHEMA"),
                               ([[]], "UNSUPPORTED_EVENT_SCHEMA")]:
            with self.subTest(reason=reason):
                report, _ = self.observation(events)
                self.assertEqual((report["status"], report["reason"]), ("UNAVAILABLE", reason))
                self.assertEqual(len(report["events"]), 16 if reason == "EVENT_COUNT_LIMIT" else 0)
        for data in [b"SECRET_NOT_JSON", b"\xff", b"[" * 2000]:
            with self.assertRaisesRegex(log_observer.ObservationUnavailable, "UNSUPPORTED_EVENT_SCHEMA"):
                log_observer._parse_events(data, [self.owned_path], self.started, self.ended)
        report, _ = self.observation([])
        self.assertEqual((report["status"], report["events"]), ("NO_MATCH", []))
        self.assertTrue(report["captureComplete"])
        self.assertFalse(report["schemaObservation"]["incomplete"])
        self.assertEqual(report["limits"]["commandSeconds"], 8)

    def test_open_panel_consume_failure_requires_exact_message_and_webcontent_without_fixture_attribution(self):
        message = "WebPage::extendSandboxForFileFromOpenPanel(): Could not consume a sandbox extension"
        process = "com.apple.WebKit.WebContent"
        wrong_processes = ["Safari", "safaridriver", "com.apple.WebKit.Networking", "com.apple.WebKit.GPU",
                           "sandboxd", "kernel", "OtherApp"]
        near_misses = [message.replace("ForFileFromOpenPanel", "ForFilesFromOpenPanel"),
                       message.replace("Could not", "could not"),
                       "Could not consume a sandbox extension",
                       "SECRET_PREFIX " + message, message + " SECRET_SUFFIX",
                       message + " for " + self.owned_path]
        events = [self.event(message, process)] \
            + [self.event(message, other) for other in wrong_processes] \
            + [self.event(other, process) for other in near_misses]
        report, command = self.observation(events)
        self.assertEqual(report["status"], "MATCHES")
        self.assertEqual(report["events"], [{"classification": "SANDBOX_EXTENSION_CONSUME_FAILURE",
            "process": process, "timestamp": "2026-11-28T15:00:05.000000+00:00", "ownedFixtureMatch": False}])
        self.assertTrue(report["captureComplete"])
        self.assertFalse(report["eventsTruncated"])
        self.assertFalse(report["schemaObservation"]["incomplete"])
        self.assertEqual(report["schemaObservation"]["recordsScanned"], len(events))
        command.assert_called_once()
        args = command.call_args.args[0]
        self.assertEqual(args[:6], ["/usr/bin/log", "show", "--style", "ndjson", "--info", "--debug"])
        self.assertTrue(args[-1].endswith(' OR (process == "com.apple.WebKit.WebContent" AND message == "' + message + '")'))
        self.assertEqual(args[-1].count(message), 1)
        self.assertNotIn("sudo", args)
        self.assertNotIn(message, json.dumps(report))

    def test_open_panel_consume_failure_keeps_exact_interval_and_unknown_capture_inconclusive(self):
        message = "WebPage::extendSandboxForFileFromOpenPanel(): Could not consume a sandbox extension"
        process = "com.apple.WebKit.WebContent"
        stamps = ["2026-11-28 15:00:00.249999+0000", "2026-11-28 15:00:00.250000+0000",
                  "2026-11-28 15:00:10.500000+0000", "2026-11-28 15:00:10.500001+0000"]
        report, command = self.observation([self.event(message, process, stamp) for stamp in stamps])
        self.assertEqual(report["status"], "MATCHES")
        self.assertEqual([item["timestamp"] for item in report["events"]],
                         ["2026-11-28T15:00:00.250000+00:00", "2026-11-28T15:00:10.500000+00:00"])
        self.assertTrue(all(item["classification"] == "SANDBOX_EXTENSION_CONSUME_FAILURE"
                            and item["ownedFixtureMatch"] is False for item in report["events"]))
        self.assertEqual(report["schemaObservation"]["outsideIntervalRecords"], 2)
        args = command.call_args.args[0]
        self.assertEqual(args[args.index("--start") + 1], "2026-11-28 15:00:00+0000")
        self.assertEqual(args[args.index("--end") + 1], "2026-11-28 15:00:11+0000")

        event = self.event(message, process)
        report, _ = self.observation([{"SECRET_UNKNOWN_SHAPE": "SECRET_CREDENTIALS"}, event])
        self.assertEqual((report["status"], report["reason"]), ("UNAVAILABLE", "UNSUPPORTED_EVENT_SCHEMA"))
        self.assertEqual(len(report["events"]), 1)
        self.assertFalse(report["events"][0]["ownedFixtureMatch"])
        self.assertTrue(report["schemaObservation"]["incomplete"])
        data = json.dumps(event).encode()
        for partial, expected_events in [(data, 0), (data + b"\n", 1)]:
            with self.subTest(terminated=bool(expected_events)), \
                    patch.object(log_observer.sys, "platform", "darwin"), \
                    patch.object(log_observer, "_bounded_stdout", side_effect=log_observer.ObservationUnavailable("COMMAND_TIME_LIMIT", partial)):
                report = log_observer.observe_upload_logs(self.owned_path, self.started, self.ended)
            self.assertEqual((report["status"], report["reason"]), ("UNAVAILABLE", "COMMAND_TIME_LIMIT"))
            self.assertFalse(report["captureComplete"])
            self.assertEqual(len(report["events"]), expected_events)
            self.assertTrue(all(item["ownedFixtureMatch"] is False for item in report["events"]))
            self.assertNotIn("SECRET_", json.dumps(report))
            self.assertNotIn(message, json.dumps(report))

    def test_unknown_log_shapes_stay_inconclusive_and_cannot_hide_later_matching_events(self):
        events = [{"SECRET_UNKNOWN_KEY": "SECRET_VALUE"},
                  self.event("SECRET_MESSAGE", stamp="2026-11-28 15:00:05.123456789+0000"),
                  {**self.event("SECRET_MESSAGE"), "processImagePath": "kernel"},
                  {**self.event("SECRET_MESSAGE"), "processImagePath": None},
                  {**self.event("SECRET_MESSAGE"), "eventMessage": 123},
                  self.event("Could not create a sandbox extension for 'SECRET_TOKEN'", "Safari")]
        report, _ = self.observation(events)
        self.assertEqual((report["status"], report["reason"]), ("UNAVAILABLE", "UNSUPPORTED_EVENT_SCHEMA"))
        self.assertTrue(report["captureComplete"])
        self.assertEqual(len(report["events"]), 1)
        self.assertEqual(report["events"][0]["classification"], "SANDBOX_EXTENSION_FAILURE")
        schema = report["schemaObservation"]
        self.assertTrue(schema["incomplete"])
        self.assertEqual((schema["recordsScanned"], schema["eventRecords"], schema["unknownRecords"],
                          schema["objectsWithoutEventMessage"]), (6, 1, 5, 1))
        self.assertEqual(len(schema["samples"]), 4)
        self.assertTrue(schema["samplesTruncated"])
        self.assertEqual([item["reason"] for item in schema["samples"]],
            ["OBJECT_WITHOUT_EVENT_MESSAGE", "TIMESTAMP_FORMAT", "PROCESS_PATH_FORMAT", "PROCESS_PATH_TYPE"])
        self.assertEqual([item["lineIndex"] for item in schema["samples"]], [1, 2, 3, 4])
        self.assertTrue(all(set(item["fields"]) == set(log_observer.SCHEMA_FIELDS) for item in schema["samples"]))
        self.assertEqual(schema["samples"][0]["fields"]["eventMessage"], "MISSING")
        self.assertEqual(schema["samples"][1]["timestampShape"], {"separator": "SPACE", "fractionDigits": 9, "timezone": "BASIC_OFFSET"})
        self.assertEqual(schema["samples"][2]["processPathShape"], "BARE_KERNEL")
        self.assertEqual(schema["samples"][3]["fields"]["processImagePath"], "NULL")
        # A human-readable banner is not assumed harmless in an NDJSON stream.
        data = b'Filtering the log data using "SECRET_PREDICATE"\n' + json.dumps(events[-1]).encode() + b'\n'
        with patch.object(log_observer.sys, "platform", "darwin"), \
                patch.object(log_observer, "_bounded_stdout", return_value=data):
            report = log_observer.observe_upload_logs(self.owned_path, self.started, self.ended)
        self.assertEqual(report["status"], "UNAVAILABLE")
        self.assertEqual(len(report["events"]), 1)
        self.assertEqual(report["schemaObservation"]["samples"][0]["reason"], "JSON_DECODE_FAILED")
        self.assertEqual(report["schemaObservation"]["samples"][0]["jsonType"], "INVALID_JSON")
        self.assertNotIn("SECRET_", json.dumps(report))

    def test_log_timeout_keeps_only_bounded_parsed_evidence_and_never_becomes_no_match(self):
        event = self.event("Could not create a sandbox extension for 'SECRET_TOKEN'", "Safari")
        data = json.dumps(event).encode() + b'\n' + b'{"eventMessage":"SECRET_TRUNCATED'
        script = "import os,time; os.write(1," + repr(data) + "); os.write(2,b'SECRET_STDERR'); time.sleep(10)"
        with patch.object(log_observer, "COMMAND_SECONDS", 0.3):
            with self.assertRaises(log_observer.ObservationUnavailable) as captured:
                log_observer._bounded_stdout([sys.executable, "-c", script])
        self.assertEqual(captured.exception.args, ("COMMAND_TIME_LIMIT",))
        self.assertEqual(captured.exception.partial_stdout, data)
        self.assertNotIn(b"SECRET_STDERR", captured.exception.partial_stdout)
        for partial, expected_events in [(data, 1), (json.dumps(event).encode(), 0),
                                        (json.dumps(event).encode() + b"\r" + b"tail", 0), (b"", 0)]:
            with patch.object(log_observer.sys, "platform", "darwin"), \
                    patch.object(log_observer, "_bounded_stdout", side_effect=log_observer.ObservationUnavailable("COMMAND_TIME_LIMIT", partial)):
                report = log_observer.observe_upload_logs(self.owned_path, self.started, self.ended)
            self.assertEqual((report["status"], report["reason"]), ("UNAVAILABLE", "COMMAND_TIME_LIMIT"))
            self.assertFalse(report["captureComplete"])
            self.assertEqual(len(report["events"]), expected_events)
            self.assertNotIn("SECRET_", json.dumps(report))
            if partial:
                self.assertTrue(report["schemaObservation"]["incomplete"])
                self.assertEqual(report["schemaReason"], "UNSUPPORTED_EVENT_SCHEMA")
                self.assertEqual(report["schemaObservation"]["samples"][0]["reason"], "INCOMPLETE_FINAL_RECORD")
                self.assertEqual(report["schemaObservation"]["samples"][0]["jsonType"], "UNPARSED_PARTIAL")
        # A lone CR inside a terminated LF record cannot split two JSON objects
        # into independently credited events. CRLF remains a valid boundary.
        for separator, expected_events in [(b"\r", 0), (b"\r\n", 2)]:
            partial = json.dumps(event).encode() + separator + json.dumps(event).encode() + b"\n"
            with patch.object(log_observer.sys, "platform", "darwin"), \
                    patch.object(log_observer, "_bounded_stdout", side_effect=log_observer.ObservationUnavailable("COMMAND_TIME_LIMIT", partial)):
                report = log_observer.observe_upload_logs(self.owned_path, self.started, self.ended)
            self.assertEqual((report["status"], report["reason"]), ("UNAVAILABLE", "COMMAND_TIME_LIMIT"))
            self.assertEqual(len(report["events"]), expected_events)
            self.assertNotIn("SECRET_", json.dumps(report))
        with patch.object(log_observer.sys, "platform", "darwin"), \
                patch.object(log_observer, "_bounded_stdout", side_effect=log_observer.ObservationUnavailable("COMMAND_TIME_LIMIT")), \
                patch.object(log_observer, "_parse_events", side_effect=log_observer.ObservationUnavailable("SECRET_PARSE_DIAGNOSTIC")):
            report = log_observer.observe_upload_logs(self.owned_path, self.started, self.ended)
        self.assertEqual((report["status"], report["reason"], report["schemaReason"]),
                         ("UNAVAILABLE", "COMMAND_TIME_LIMIT", "OBSERVER_FAILED"))
        self.assertNotIn("SECRET_", json.dumps(report))

    def test_native_log_observer_reports_invalid_scope_host_access_and_failure_without_raw_text(self):
        with patch.object(log_observer, "_bounded_stdout") as command:
            for start, end in [(True, self.ended), (self.ended, self.started), (self.started, self.started + 61),
                               (float("nan"), self.ended), (self.started, float("inf"))]:
                self.assertEqual(log_observer.observe_upload_logs(self.owned_path, start, end)["reason"], "INVALID_INTERVAL")
            with patch.object(log_observer.sys, "platform", "linux"):
                self.assertEqual(log_observer.observe_upload_logs(self.owned_path, self.started, self.ended)["reason"], "UNSUPPORTED_HOST")
            command.assert_not_called()
        for failure, reason in [(log_observer.ObservationUnavailable("COMMAND_NOT_ACCESSIBLE"), "COMMAND_NOT_ACCESSIBLE"),
                                (log_observer.ObservationUnavailable("SECRET_UNEXPECTED_REASON"), "OBSERVER_FAILED"),
                                (RuntimeError("SECRET_LOG_OUTPUT_AND_PATH"), "OBSERVER_FAILED")]:
            with patch.object(log_observer.sys, "platform", "darwin"), \
                    patch.object(log_observer, "_bounded_stdout", side_effect=failure):
                report = log_observer.observe_upload_logs(self.owned_path, self.started, self.ended)
            self.assertEqual((report["status"], report["reason"], report["events"]), ("UNAVAILABLE", reason, []))
            self.assertNotIn("SECRET_", json.dumps(report))

    def test_log_subprocess_caps_both_pipes_and_time_and_reaps_its_child(self):
        # These short Python children test the pipe/resource boundary. They do
        # not invoke log, Safari, a server or any network operation.
        real_popen = subprocess.Popen
        children = []

        def start(*args, **kwargs):
            self.assertIs(kwargs["shell"], False)
            self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
            child = real_popen(*args, **kwargs)
            children.append(child)
            return child

        scripts = [("import os; os.write(1, b'x' * 100000)", "COMMAND_BYTE_LIMIT"),
                   ("import os; os.write(2, b'x' * 100000)", "COMMAND_BYTE_LIMIT"),
                   ("import os; os.write(1, b'x' * 600); os.write(2, b'x' * 600)", "COMMAND_BYTE_LIMIT"),
                   ("import time; time.sleep(10)", "COMMAND_TIME_LIMIT"),
                   ("import sys; sys.stderr.write('SECRET_ACCESS_ERROR'); sys.exit(1)", "COMMAND_FAILED")]
        with patch.object(log_observer.subprocess, "Popen", side_effect=start), \
                patch.object(log_observer, "MAX_OUTPUT_BYTES", 1024), \
                patch.object(log_observer, "COMMAND_SECONDS", 0.3):
            for script, reason in scripts:
                with self.subTest(reason=reason), self.assertRaisesRegex(log_observer.ObservationUnavailable, reason):
                    log_observer._bounded_stdout([sys.executable, "-c", script])
            self.assertEqual(log_observer._bounded_stdout([sys.executable, "-c",
                "import sys; sys.stdout.write('{}'); sys.stderr.write('SECRET_STDERR')"]), b"{}")
        self.assertTrue(all(child.poll() is not None and child.stdout.closed and child.stderr.closed for child in children))
        with patch.object(log_observer.subprocess, "Popen", side_effect=PermissionError("SECRET_DENIED_PATH")):
            with self.assertRaisesRegex(log_observer.ObservationUnavailable, "COMMAND_NOT_ACCESSIBLE"):
                log_observer._bounded_stdout(["/usr/bin/log", "show"])

    def test_failed_upload_log_observation_uses_original_interval_and_cannot_replace_outcome(self):
        for succeeds, log_failure in [(False, False), (False, True), (True, False)]:
            with self.subTest(succeeds=succeeds, log_failure=log_failure):
                case = runner.SafariSpreadsheetBrowserTests("test_file_upload_source_links_and_unavailable_ocr")
                case.input_evidence = []
                element = Mock()
                element.is_enabled.return_value = True
                case.element = Mock(return_value=element)
                case.click = Mock()
                original = RuntimeError("Original native upload failure")
                case.text_contains = Mock(side_effect=[None, None if succeeds else original])
                case.api = Mock(return_value={"project": {"sources": [{"id": "owned-source"}]}})
                case.page_state = Mock(return_value={"phase": "owned"})
                order = []
                case.driver = types.SimpleNamespace(execute_script=Mock(side_effect=[None, {"events": []}]),
                    execute_async_script=Mock(side_effect=lambda *_args: order.append("later-read") or {}))

                def observe(*_args):
                    order.append("logs")
                    if log_failure:
                        raise RuntimeError("SECRET_DIAGNOSTIC_OUTPUT")
                    return {"status": "NO_MATCH", "events": []}

                with patch.object(product_harness, "observe_upload_logs", side_effect=observe) as logs, \
                        patch.object(product_harness.time, "time", side_effect=[self.started, self.ended]):
                    if succeeds:
                        self.assertEqual(case.upload_source({"id": "owned-project"}), {"id": "owned-source"})
                        logs.assert_not_called()
                        self.assertEqual(order, [])
                    else:
                        with self.assertRaises(RuntimeError) as raised:
                            case.upload_source({"id": "owned-project"})
                        self.assertIs(raised.exception, original)
                        logs.assert_called_once_with(product_harness.IMAGE, self.started, self.ended)
                        self.assertEqual(order, ["logs", "later-read"])
                        case.api.assert_not_called()
                        result = case.input_evidence[0]["nativeLogObservation"]
                        self.assertEqual(result["status"], "UNAVAILABLE" if log_failure else "NO_MATCH")
                element.send_keys.assert_called_once_with(str(product_harness.IMAGE))
                case.click.assert_called_once_with("#upload-source")
                self.assertNotIn("SECRET_", json.dumps(case.input_evidence))


class SafariSeparateFileProbeTests(unittest.TestCase):
    def file_probe_scripts(self, mode, outcome="resolve"):
        script = r"""
            const vm = require('node:vm');
            const spec = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
            (async () => {
                const listeners = new Map(), output = [];
                let calls = 0, receiverPreserved = true, timer, timerMs, cleared = 0, removed = false;
                let nativeDisabled, settle;
                const buffer = new ArrayBuffer(4);
                const failure = {name:'NotReadableError',code:0};
                for (const key of ['message','stack','cause']) Object.defineProperty(failure,key,{get(){throw Error('SECRET_ERROR_'+key)}});
                const input = {disabled:false,files:[],
                    addEventListener(type,callback){listeners.set(type,callback)},
                    removeEventListener(type,callback){if(listeners.get(type)!==callback)throw Error('Wrong listener');listeners.delete(type)},
                    remove(){removed=true}};
                const file = {size:4,arrayBuffer(){
                    calls++; receiverPreserved &&= this === file; nativeDisabled=input.disabled;
                    if(spec.outcome==='throw')throw failure;
                    if(spec.outcome==='reject')return Promise.reject(failure);
                    if(spec.outcome==='timeout')return new Promise(resolve=>{settle=resolve});
                    return Promise.resolve(buffer);
                }};
                const forbidden=()=>{throw Error('No injected File/Blob, conversion or fallback permitted')};
                const window={}, context={window,location:{href:'about:blank'},ArrayBuffer,
                    File:forbidden,Blob:forbidden,FileReader:forbidden,btoa:forbidden,
                    document:{createElement(type){if(type!=='input')throw Error('Wrong element');return input},
                        body:{appendChild(value){if(value!==input)throw Error('Input replaced')}}},
                    setTimeout(callback,ms){timer=callback;timerMs=ms;return 1},clearTimeout(){cleared++},arguments:[]};
                const run = script => vm.runInNewContext('(function(){'+script+'\n}).apply(null,arguments)',context,{timeout:1000});
                const setup=run(spec.setup);
                input.files=[file];
                for(const type of ['input','change'])listeners.get(type)({type,isTrusted:true});
                if(spec.outcome==='overflow')for(let i=0;i<12;i++)listeners.get('change')({type:'change',isTrusted:false});
                context.arguments=[spec.mode,999999,value=>output.push(JSON.parse(JSON.stringify(value)))];
                run(spec.read);
                if(spec.outcome==='timeout'){timer();settle(buffer)}
                await new Promise(resolve=>setImmediate(resolve));
                context.arguments=[];
                const cleanup=run(spec.cleanup);
                process.stdout.write(JSON.stringify({setup,output,calls,receiverPreserved,nativeDisabled,timerMs,cleared,cleanup,
                    removed,listenersRemaining:listeners.size,stateRemoved:!Object.hasOwn(window,'__panelreplyNativeFileProbe'),
                    filePreserved:input.files[0]===file}));
            })().catch(error=>{process.stderr.write(error.stack);process.exitCode=1});
        """
        result = subprocess.run(["node", "-e", script], input=json.dumps({"mode": mode, "outcome": outcome,
            "setup": native_file_probe.PROBE_SETUP_SCRIPT, "read": native_file_probe.PROBE_READ_SCRIPT,
            "cleanup": native_file_probe.PROBE_CLEANUP_SCRIPT}), text=True, capture_output=True, timeout=10, check=True)
        self.assertNotIn("SECRET_", result.stdout)
        value = json.loads(result.stdout)
        self.assertEqual(value["setup"], {"status": "PREPARED", "disabled": False, "fileCount": 0})
        self.assertEqual(value["calls"], 1)
        self.assertTrue(value["receiverPreserved"])
        self.assertTrue(value["filePreserved"])
        self.assertEqual(value["timerMs"], 4000)
        self.assertEqual(len(value["output"]), 1)
        self.assertEqual(value["cleanup"], {"status": "REMOVED"})
        self.assertTrue(value["removed"])
        self.assertTrue(value["stateRemoved"])
        self.assertEqual(value["listenersRemaining"], 0)
        return value

    def test_native_file_probe_scripts_keep_one_read_and_each_disabled_timing(self):
        for mode, states in [("enabled", (False, False, False)), ("disabled-before-read", (True, True, True)),
                             ("read-start-then-disable", (False, False, True))]:
            with self.subTest(mode=mode):
                value = self.file_probe_scripts(mode)
                read = value["output"][0]["read"]
                self.assertEqual(tuple(read[key] for key in ("disabledAtStart", "disabledImmediatelyAfterCall", "disabledAfterModeAction")), states)
                self.assertEqual(value["nativeDisabled"], states[0])
                self.assertEqual((read["status"], read["calls"], read["bytesRead"], read["matchesSelectedBytes"]), ("RESOLVED", 1, 4, True))
                selection = value["output"][0]["selection"]
                self.assertEqual((selection["trustedInputEvents"], selection["trustedChangeEvents"], selection["untrustedEvents"]), (1, 1, 0))

    def test_native_file_probe_scripts_preserve_errors_bound_events_and_finish_once_after_timeout(self):
        for outcome, status in [("reject", "REJECTED"), ("throw", "THREW"), ("timeout", "TIMED_OUT"), ("overflow", "RESOLVED")]:
            with self.subTest(outcome=outcome):
                value = self.file_probe_scripts("read-start-then-disable", outcome)
                observation = value["output"][0]
                self.assertEqual(observation["read"]["status"], status)
                if outcome in ("reject", "throw"):
                    self.assertEqual(observation["read"]["error"], {"name": "NotReadableError", "code": 0})
                if outcome == "timeout":
                    self.assertEqual(observation["read"]["timeout"], {"status": "READ_TIME_LIMIT", "milliseconds": 4000})
                    self.assertIsNone(observation["read"]["bytesRead"])
                if outcome == "overflow":
                    selection = observation["selection"]
                    self.assertEqual(selection["inputEvents"] + selection["changeEvents"], 8)
                    self.assertEqual(selection["untrustedEvents"], 6)
                    self.assertTrue(selection["eventOverflow"])

    def test_separate_native_session_limits_selections_and_contains_setup_identity_cleanup_errors(self):
        sample = self.file_probe_scripts("enabled")["output"][0]
        TimeoutException = type("TimeoutException", (Exception,), {})
        InvalidSessionIdException = type("InvalidSessionIdException", (Exception,), {})
        fixture = {"status": "READ", "bytesRead": 4, "sha256": "a" * 64, "stableIdentityAndMetadata": True,
                   "path": "/SECRET_FIXTURE_PATH", "pathBefore": {"inode": 1}, "pathAfter": {"inode": 1}}
        for failure in [None, "start", "identity", "cleanup", "timeout", "session-lost"]:
            with self.subTest(failure=failure):
                elements = [Mock() for _ in native_file_probe.MODES]
                driver = types.SimpleNamespace(get=Mock(), set_script_timeout=Mock(), set_page_load_timeout=Mock(),
                    find_element=Mock(side_effect=elements),
                    execute_script=Mock(side_effect=[{"status": "PREPARED", "disabled": False, "fileCount": 0}, {"status": "REMOVED"}] * 3),
                    execute_async_script=Mock(return_value=sample))
                if failure == "timeout":
                    driver.execute_async_script.side_effect = TimeoutException("SECRET_TIMEOUT_MESSAGE")
                if failure == "session-lost":
                    driver.execute_async_script.side_effect = InvalidSessionIdException("SECRET_SESSION_MESSAGE")
                native = types.SimpleNamespace(driver=driver,
                    evidence={"state": "OBSERVED", "stable": True, "before": {"driver": {"path": "/SECRET_DRIVER_PATH"}},
                              "after": {"driver": {"path": "/SECRET_DRIVER_PATH"}}, "session": {"browserName": "Safari", "cookie": "SECRET_COOKIE"}},
                    start=Mock(side_effect=RuntimeError("SECRET_START_MESSAGE") if failure == "start" else None),
                    finish_observation=Mock(side_effect=RuntimeError("SECRET_IDENTITY_MESSAGE") if failure == "identity" else None),
                    close=Mock(side_effect=RuntimeError("SECRET_CLEANUP_MESSAGE") if failure == "cleanup" else None))
                factory = Mock(return_value=native)
                with patch.object(native_file_probe, "observe_fixture", return_value=fixture):
                    report = native_file_probe.run_native_file_probe(factory, "/owned/SECRET_FIXTURE.png")
                factory.assert_called_once_with()
                native.start.assert_called_once_with()
                native.finish_observation.assert_called_once_with()
                native.close.assert_called_once_with()
                self.assertEqual(report["productTestCredit"], 0)
                self.assertEqual([mode["mode"] for mode in report["modes"]], list(native_file_probe.MODES))
                self.assertNotIn("SECRET_", json.dumps(report))
                expected_calls = 0 if failure == "start" else 1 if failure == "session-lost" else 3
                self.assertEqual(driver.get.call_args_list, [unittest.mock.call("about:blank")] * expected_calls)
                self.assertEqual(driver.execute_async_script.call_count, expected_calls)
                for index, call in enumerate(driver.execute_async_script.call_args_list):
                    self.assertEqual(call.args, (native_file_probe.PROBE_READ_SCRIPT, native_file_probe.MODES[index], 4000))
                    elements[index].send_keys.assert_called_once_with("/owned/SECRET_FIXTURE.png")
                if failure != "start":
                    driver.set_script_timeout.assert_called_once_with(5)
                    driver.set_page_load_timeout.assert_called_once_with(5)
                if failure in ("start", "identity", "cleanup"):
                    stage = "start" if failure == "start" else failure
                    self.assertEqual(report["session"][stage]["status"], "UNAVAILABLE")
                if failure == "session-lost":
                    self.assertEqual([mode["setup"]["reason"] for mode in report["modes"][1:]], ["SESSION_UNAVAILABLE"] * 2)
                if failure == "timeout":
                    self.assertTrue(all(mode["read"]["timeout"]["status"] == "DRIVER_SCRIPT_LIMIT" for mode in report["modes"]))

    def original_run_with_probe(self, probe_result=None, probe_error=None, failed_upload=True,
                                strict_result=None, strict_error=None, strict_append_error=False, return_reports=False,
                                native_identity=None, inventory_result=None, inventory_error=None,
                                inventory_append_error=False, inventory_expected_calls=0):
        native = runner.NativeSafari()
        native.evidence.update({"state": "OBSERVED", "stable": True, "session": {"browserVersion": "synthetic"},
                                "sessionSha256": "d" * 64})
        if native_identity is not None:
            native.evidence.update({"before": copy.deepcopy(native_identity), "after": copy.deepcopy(native_identity)})
        original_identity = copy.deepcopy(native.evidence)
        original_results = []
        for index, tests in enumerate(runner.collect().values()):
            records = {}
            for number, test in enumerate(tests):
                failed = failed_upload and index == 1 and number < 2
                records[test.id()] = {**runner.missing_record(test), "status": "ERROR" if failed else "PASS",
                                     "inputEvidence": [{"kind": "source-upload", "status": "ATTEMPTED"}] if failed else []}
            original_results.append(types.SimpleNamespace(records=records, infrastructure_errors=[]))
        order, before = [], {}
        source_calls = 0

        def source():
            nonlocal source_calls
            source_calls += 1
            order.append("source-before" if source_calls == 1 else "source-after")
            return copy.deepcopy(SOURCE)

        def run_suite(_suite):
            index = len([item for item in order if item.startswith("suite-")])
            order.append("suite-" + str(index))
            return original_results[index]

        with TemporaryDirectory() as directory:
            output = Path(directory)
            before_inventory = None

            def probe(factory, filename):
                self.assertEqual(order, ["source-before", "start", "suite-0", "suite-1", "identity", "close", "source-after"])
                self.assertIs(factory, runner.NativeSafari)
                self.assertEqual(filename, product_harness.IMAGE)
                for name in runner.SUITES:
                    before[name] = (output / (name + ".json")).read_bytes()
                if probe_error:
                    raise probe_error
                return probe_result

            def strict_probe(factory, filename):
                self.assertEqual(order, ["source-before", "start", "suite-0", "suite-1", "identity", "close", "source-after"])
                self.assertIs(factory, runner.NativeSafari)
                self.assertEqual(filename, product_harness.IMAGE)
                # The prior three-mode artifact already exists before either
                # new native session can start.
                saved = json.loads((output / "spreadsheet-manual-safari.json").read_text())
                prior = saved.pop("uncountedDiagnostics")
                self.assertEqual(saved, json.loads(before["spreadsheet-manual-safari"]))
                self.assertEqual(prior["nativeFileReadProbe"], {**probe_result, "productTestCredit": 0,
                                                             "countedAsProductEvidence": False})
                if strict_error:
                    raise strict_error
                return strict_result

            def inventory(reader, expected_identity):
                nonlocal before_inventory
                self.assertEqual(order, ["source-before", "start", "suite-0", "suite-1", "identity", "close", "source-after"])
                self.assertIs(reader, runner.installation_evidence)
                self.assertEqual(expected_identity, update_inventory.safe_installation_identity(native_identity))
                before_inventory = (output / "spreadsheet-manual-safari.json").read_bytes()
                saved = json.loads(before_inventory)
                prior = saved.pop("uncountedDiagnostics")
                self.assertEqual(saved, json.loads(before["spreadsheet-manual-safari"]))
                self.assertEqual(prior, {
                    "nativeFileReadProbe": {**probe_result, "productTestCredit": 0, "countedAsProductEvidence": False},
                    "nativeStrictFileComparison": {**strict_result, "productTestCredit": 0, "countedAsProductEvidence": False}})
                if inventory_error:
                    raise inventory_error
                return inventory_result

            original_replace = runner.os.replace
            replacements = 0

            def replace(source, target):
                nonlocal replacements
                replacements += 1
                if strict_append_error and replacements == 2:
                    raise PermissionError("SECRET_STRICT_APPEND_PATH")
                if inventory_append_error and replacements == 3:
                    raise PermissionError("SECRET_INVENTORY_APPEND_PATH")
                return original_replace(source, target)

            with patch.object(runner, "NativeSafari", return_value=native), \
                    patch.object(native, "start", side_effect=lambda: order.append("start")), \
                    patch.object(native, "finish_observation", side_effect=lambda: order.append("identity")), \
                    patch.object(native, "close", side_effect=lambda: order.append("close")), \
                    patch.object(runner, "source_evidence", side_effect=source), \
                    patch.object(runner, "command", return_value="v24.22.3"), \
                    patch.object(runner.unittest.TextTestRunner, "run", side_effect=run_suite), \
                    patch.object(runner, "run_native_file_probe", side_effect=probe) as diagnostic, \
                    patch.object(runner, "run_strict_file_probe", side_effect=strict_probe), \
                    patch.object(runner, "observe_safari_update_inventory", side_effect=inventory) as inventory_observer, \
                    patch.object(runner.os, "replace", side_effect=replace), \
                    patch("sys.argv", ["runner", "--output-dir", directory]), contextlib.redirect_stdout(io.StringIO()):
                exit_code = runner.main()
            reports = {name: json.loads((output / (name + ".json")).read_text()) for name in runner.SUITES}
            self.assertEqual(exit_code, 1 if failed_upload else 0)
            self.assertEqual(diagnostic.call_count, int(failed_upload))
            self.assertEqual(inventory_observer.call_count, inventory_expected_calls)
            if inventory_append_error and before_inventory is not None:
                self.assertEqual((output / "spreadsheet-manual-safari.json").read_bytes(), before_inventory)
            self.assertEqual(native.evidence, original_identity)
            self.assertEqual(reports["callback-safari"]["status"], "PASS")
            self.assertEqual(reports["callback-safari"]["totals"]["PASS"], 3)
            self.assertEqual(reports["spreadsheet-manual-safari"]["totals"]["ERROR"], 2 if failed_upload else 0)
            self.assertEqual(reports["callback-safari"]["infrastructureErrors"], [])
            self.assertEqual(reports["spreadsheet-manual-safari"]["infrastructureErrors"], [])
            if failed_upload:
                self.assertEqual((output / "callback-safari.json").read_bytes(), before["callback-safari"])
                original = json.loads(before["spreadsheet-manual-safari"])
                augmented = dict(reports["spreadsheet-manual-safari"])
                augmented.pop("uncountedDiagnostics")
                self.assertEqual(augmented, original)
            self.assertEqual(sorted(item.name for item in output.iterdir()), ["callback-safari.json", "spreadsheet-manual-safari.json"])
            return reports if return_reports else reports["spreadsheet-manual-safari"]["uncountedDiagnostics"]["nativeFileReadProbe"]

    def test_separate_probe_and_its_errors_cannot_change_finalized_cases_provenance_or_exit(self):
        for result in [{"status": "OBSERVED", "productTestCredit": 3, "modes": [{"read": {"status": "RESOLVED"}}] * 3},
                       {"status": "PARTIAL", "session": {"cleanup": {"status": "ERROR"}}}]:
            with self.subTest(status=result["status"]):
                record = self.original_run_with_probe(probe_result=result)
                self.assertEqual(record["status"], result["status"])
                self.assertEqual(record["productTestCredit"], 0)
                self.assertFalse(record["countedAsProductEvidence"])
        record = self.original_run_with_probe(probe_error=RuntimeError("SECRET_NATIVE_SESSION_ERROR"))
        self.assertEqual((record["status"], record["reason"]), ("UNAVAILABLE", "DIAGNOSTIC_FAILED"))
        self.assertNotIn("SECRET_", json.dumps(record))
        record = self.original_run_with_probe(failed_upload=False)
        self.assertEqual((record["status"], record["reason"]), ("NOT_ATTEMPTED", "NO_FAILED_UPLOAD"))

    def test_uncounted_probe_atomic_append_failure_preserves_original_artifact(self):
        report = {"tests": [{"status": "ERROR", "inputEvidence": [{"kind": "source-upload", "status": "ATTEMPTED"}]}],
                  "status": "FAIL", "infrastructureErrors": []}
        native = types.SimpleNamespace(evidence={"state": "OBSERVED", "stable": True})
        with TemporaryDirectory() as directory:
            output = Path(directory)
            filename = output / "spreadsheet-manual-safari.json"
            original = json.dumps(report).encode()
            filename.write_bytes(original)
            captured = io.StringIO()
            with patch.object(runner, "run_native_file_probe", return_value={"status": "OBSERVED"}), \
                    patch.object(runner.os, "replace", side_effect=PermissionError("SECRET_OUTPUT_PATH")), \
                    contextlib.redirect_stdout(captured):
                runner.attach_uncounted_file_probe(output, {"spreadsheet-manual-safari": report}, native, False, [])
            self.assertEqual(filename.read_bytes(), original)
            self.assertEqual([item.name for item in output.iterdir()], [filename.name])
            self.assertIn("ARTIFACT_APPEND_FAILED", captured.getvalue())
            self.assertNotIn("SECRET_", captured.getvalue())
            self.assertNotIn("uncountedDiagnostics", report)

    def test_evidence_loader_does_not_count_file_probe_metadata_as_product_cases(self):
        script = r"""
            const fs = require('node:fs'), assert = require('node:assert/strict');
            const {validateReport} = require('./scripts/aggregate-test-evidence.cjs');
            const report = JSON.parse(fs.readFileSync('docs/evidence/run93-spreadsheet-manual-safari.json', 'utf8'));
            const before = validateReport(report, 'existing native report');
            const augmented = {...report, uncountedDiagnostics: {nativeFileReadProbe: {
                format: 'panelreply-native-file-probe-v1', status: 'OBSERVED', productTestCredit: 0,
                modes: ['enabled', 'disabled-before-read', 'read-start-then-disable'].map(mode => ({mode, read: {status: 'RESOLVED'}}))},
                nativeStrictFileComparison: {status:'OBSERVED',productTestCredit:0,
                    sessions:[false,true].map(requested=>({requested,read:{status:'RESOLVED'}}))},
                nativeSafariUpdateInventory: {status:'OBSERVED',productTestCredit:0,
                    inventory:{candidates:[{title:'Safari',version:'27.2'}]}}}};
            const after = validateReport(augmented, 'existing native report with uncounted diagnostic');
            assert.deepEqual(after.tests, before.tests);
            assert.equal(after.complete, before.complete);
            assert.equal(after.reportedSuccess, before.reportedSuccess);
            process.stdout.write(JSON.stringify({before: before.tests.length, after: after.tests.length}));
        """
        result = subprocess.run(["node", "-e", script], cwd=runner.ROOT, text=True, capture_output=True, timeout=10, check=True)
        self.assertEqual(json.loads(result.stdout), {"before": 3, "after": 3})


class SafariStrictFileProbeTests(unittest.TestCase):
    def probe_double(self, *, returned_values=(False, True), change=None):
        fixture = {"status": "READ", "bytesRead": 4, "sha256": "a" * 64, "stableIdentityAndMetadata": True,
                   "path": "/SECRET_FIXTURE_PATH", "pathBefore": {"inode": 1}, "pathAfter": {"inode": 1}}
        identity = {"browser": {"bundleIdentifier": "com.apple.Safari", "version": "26.6", "build": "20624.4.5.18.1",
                                 "infoPlistSha256": "a" * 64, "executableSha256": "b" * 64},
                    "driver": {"version": "Included with Safari 26.6 (20624.4.5.18.1)", "sha256": "c" * 64},
                    "host": {"osVersion": "15.7.9", "osBuild": "24G830", "architecture": "x86_64"}}
        before = {"status": "OBSERVED", "disabled": False, "focused": False, "belowFold": True, "inViewport": False,
                  "inputTop": 1136, "inputBottom": 1168, "inputHeight": 32, "viewportHeight": 1000, "scrollY": 0}
        focused = {**before, "focused": True, "belowFold": False, "inViewport": True,
                   "inputTop": 968, "inputBottom": 1000, "scrollY": 168}
        sample = {"selection": {"status": "OBSERVED", "fileCount": 1, "bytes": 4, "inputEvents": 1, "changeEvents": 1,
                                "trustedInputEvents": 1, "trustedChangeEvents": 1, "untrustedEvents": 0, "eventOverflow": False},
                  "read": {"status": "REJECTED", "calls": 1, "disabledAtStart": False, "disabledImmediatelyAfterCall": False,
                           "disabledAfterModeAction": False, "bytesRead": None, "matchesSelectedBytes": None,
                           "error": {"name": "NotReadableError", "code": 0}, "timeout": {"status": "NOT_OCCURRED"}}}
        natives, elements, order = [], [], []
        for index, requested in enumerate((False, True)):
            element = Mock()
            elements.append(element)
            returned = returned_values[index]
            driver = types.SimpleNamespace(capabilities={} if returned == "OMITTED" else {"strictFileInteractability": returned},
                get=Mock(), set_script_timeout=Mock(), set_page_load_timeout=Mock(), find_element=Mock(return_value=element),
                execute_script=Mock(side_effect=[{"status": "PREPARED", "disabled": False, "fileCount": 0},
                    {"status": "PREPARED"}, copy.deepcopy(before), copy.deepcopy(focused if requested else before), {"status": "REMOVED"}]),
                execute_async_script=Mock(return_value=copy.deepcopy(sample)))
            native = types.SimpleNamespace(driver=driver,
                evidence={"state": "OBSERVED", "stable": True, "before": copy.deepcopy(identity), "after": copy.deepcopy(identity),
                          "sessionSha256": str(index + 1) * 64, "session": {"browserName": "Safari", "privateField": "SECRET_SESSION"},
                          "requestedCapabilities": {"strictFileInteractability": requested}},
                start=Mock(side_effect=lambda index=index: order.append((index, "start"))),
                finish_observation=Mock(side_effect=lambda index=index: order.append((index, "identity"))),
                close=Mock(side_effect=lambda index=index: order.append((index, "close"))))
            natives.append(native)
        after = copy.deepcopy(fixture)
        if change:
            change(natives, elements, fixture, after)
        factory = Mock(side_effect=natives)
        with patch.object(strict_file_probe, "observe_fixture", side_effect=[fixture, after]):
            report = strict_file_probe.run_strict_file_probe(factory, "/owned/SECRET_FIXTURE.png")
        self.assertNotIn("SECRET_", json.dumps(report))
        self.assertEqual(report["productTestCredit"], 0)
        self.assertEqual(report["limits"]["sessions"], 2)
        self.assertEqual(report["limits"]["readsPerSession"], 1)
        return report, natives, elements, factory, order

    def test_strict_request_is_opt_in_and_does_not_change_default_desktop_capabilities(self):
        base = {"browserName": "safari", "platformName": "mac", "pageLoadStrategy": "normal", "browserVersion": "26.6"}
        self.assertIsNone(runner.NativeSafari().strict_file_interactability)
        self.assertTrue(runner.desktop_request_matches(base, "26.6"))
        for requested in (False, True):
            self.assertIs(runner.NativeSafari(strict_file_interactability=requested).strict_file_interactability, requested)
            self.assertTrue(runner.desktop_request_matches({**base, "strictFileInteractability": requested}, "26.6", requested))
            self.assertFalse(runner.desktop_request_matches({**base, "strictFileInteractability": requested}, "26.6"))
            self.assertFalse(runner.desktop_request_matches({**base, "strictFileInteractability": int(requested)}, "26.6", requested))
        for invalid in (0, 1, "true"):
            with self.assertRaises(ValueError):
                runner.NativeSafari(strict_file_interactability=invalid)

    def test_strict_layout_observes_native_focus_and_scroll_without_manufacturing_them(self):
        script = r"""
            const vm=require('node:vm'), spec=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
            let inserted=0,removed=0,top=1136;
            const forbidden=()=>{throw Error('Harness must not focus, scroll, select, or replace the file')};
            const input={disabled:false,files:[],style:{},getBoundingClientRect(){return {top,bottom:top+32,height:32}},
                focus:forbidden,scrollIntoView:forbidden,removeEventListener(){},remove(){removed++}};
            const state={input,record(){}};
            const document={activeElement:null,createElement(type){if(type!=='div')forbidden();return {style:{},remove(){removed++}}},
                body:{insertBefore(spacer,actual){if(actual!==input)forbidden();inserted++}}};
            const window={__panelreplyNativeFileProbe:state,innerHeight:1000,scrollY:0,scrollTo:forbidden};
            const context={window,document,location:{href:'about:blank'},File:forbidden,Blob:forbidden,FileReader:forbidden};
            const run=script=>vm.runInNewContext('(function(){'+script+'\n})()',context,{timeout:1000});
            const setup=run(spec.layout),before=run(spec.geometry);
            // Only this model of the native command changes focus/scroll.
            document.activeElement=input;window.scrollY=168;top=968;
            const after=run(spec.geometry),cleanup=run(spec.cleanup);
            process.stdout.write(JSON.stringify({setup,before,after,cleanup,inserted,removed,
                stateRemoved:!Object.hasOwn(window,'__panelreplyNativeFileProbe')}));
        """
        result = subprocess.run(["node", "-e", script], input=json.dumps({"layout": strict_file_probe.STRICT_LAYOUT_SCRIPT,
            "geometry": strict_file_probe.STRICT_GEOMETRY_SCRIPT, "cleanup": strict_file_probe.STRICT_CLEANUP_SCRIPT}),
            text=True, capture_output=True, timeout=10, check=True)
        value = json.loads(result.stdout)
        self.assertEqual(value["setup"]["status"], "PREPARED")
        self.assertEqual((value["before"]["belowFold"], value["before"]["focused"], value["before"]["scrollY"]), (True, False, 0))
        self.assertEqual((value["after"]["inViewport"], value["after"]["focused"], value["after"]["scrollY"]), (True, True, 168))
        self.assertEqual((value["inserted"], value["removed"], value["stateRemoved"]), (1, 2, True))
        self.assertEqual(value["cleanup"]["status"], "REMOVED")

    def test_strict_pair_uses_accepted_capabilities_separate_sessions_and_one_native_read_each(self):
        report, natives, elements, factory, order = self.probe_double()
        self.assertEqual(order, [(0, "start"), (0, "identity"), (0, "close"), (1, "start"), (1, "identity"), (1, "close")])
        self.assertEqual(factory.call_args_list, [unittest.mock.call(strict_file_interactability=False), unittest.mock.call(strict_file_interactability=True)])
        self.assertEqual((report["status"], report["comparison"]["status"], report["comparison"]["outcome"]), ("OBSERVED", "COMPARABLE", "BOTH_FAILED"))
        self.assertTrue(report["comparison"]["sameNativeIdentity"])
        self.assertTrue(report["comparison"]["separateNativeSessions"])
        self.assertTrue(report["comparison"]["strictInteractionObserved"])
        for index, native in enumerate(natives):
            native.driver.get.assert_called_once_with("about:blank")
            native.driver.set_script_timeout.assert_called_once_with(5)
            native.driver.set_page_load_timeout.assert_called_once_with(5)
            elements[index].send_keys.assert_called_once_with("/owned/SECRET_FIXTURE.png")
            native.driver.execute_async_script.assert_called_once_with(native_file_probe.PROBE_READ_SCRIPT, "enabled", 4000)
            self.assertEqual(report["sessions"][index]["capability"]["status"], "ACCEPTED")
            self.assertIs(report["sessions"][index]["capability"]["returned"], bool(index))
            self.assertEqual(report["sessions"][index]["input"]["read"]["error"], {"name": "NotReadableError", "code": 0})

    def test_unaccepted_capability_prevents_selection_and_cannot_be_inferred_from_request(self):
        for value, reason in [("OMITTED", "CAPABILITY_OMITTED"), (1, "CAPABILITY_TYPE_MISMATCH"),
                              ("SECRET_CAPABILITY_VALUE", "CAPABILITY_TYPE_MISMATCH"), (False, "CAPABILITY_VALUE_MISMATCH")]:
            with self.subTest(reason=reason):
                report, natives, elements, _, _ = self.probe_double(returned_values=(False, value))
                self.assertEqual(report["status"], "INCONCLUSIVE")
                self.assertEqual(report["sessions"][1]["capability"]["reason"], reason)
                natives[1].driver.get.assert_not_called()
                elements[1].send_keys.assert_not_called()
                natives[1].driver.execute_async_script.assert_not_called()
                natives[1].close.assert_called_once_with()
        def unsupported(natives, *_):
            error_type = type("SessionNotCreatedException", (Exception,), {})
            natives[1].start.side_effect = error_type("SECRET_UNSUPPORTED_CAPABILITY")
        report, natives, elements, _, _ = self.probe_double(change=unsupported)
        self.assertEqual(report["status"], "INCONCLUSIVE")
        self.assertEqual(report["sessions"][1]["session"]["start"]["error"]["name"], "SessionNotCreatedException")
        elements[1].send_keys.assert_not_called()

    def test_untrusted_reads_timing_identity_and_cleanup_failures_keep_comparison_inconclusive(self):
        for failure in ("untrusted", "timeout", "same-session", "identity", "cleanup", "fixture-changed", "strict-focus", "wrong-bytes"):
            with self.subTest(failure=failure):
                def change(natives, elements, before, after):
                    if failure == "untrusted":
                        natives[1].driver.execute_async_script.return_value["selection"]["untrustedEvents"] = 1
                    elif failure == "timeout":
                        error_type = type("TimeoutException", (Exception,), {})
                        natives[1].driver.execute_async_script.side_effect = error_type("SECRET_TIMEOUT")
                    elif failure == "same-session":
                        natives[1].evidence["sessionSha256"] = natives[0].evidence["sessionSha256"]
                    elif failure == "identity":
                        natives[1].evidence["after"]["browser"]["build"] = "changed"
                    elif failure == "cleanup":
                        natives[0].close.side_effect = RuntimeError("SECRET_CLEANUP")
                    elif failure == "fixture-changed":
                        after["pathAfter"] = {"inode": 2}
                    elif failure == "strict-focus":
                        values = list(natives[1].driver.execute_script.side_effect)
                        values[3]["focused"] = False
                        natives[1].driver.execute_script.side_effect = values
                    elif failure == "wrong-bytes":
                        natives[1].driver.execute_async_script.return_value["read"].update(
                            {"status": "RESOLVED", "bytesRead": 3, "matchesSelectedBytes": False, "error": None})
                report, natives, elements, factory, _ = self.probe_double(change=change)
                self.assertEqual(report["status"], "INCONCLUSIVE")
                self.assertEqual(report["comparison"]["status"], "INCONCLUSIVE")
                self.assertIsNone(report["comparison"]["outcome"])
                self.assertLessEqual(sum(native.driver.execute_async_script.call_count for native in natives), 2)
                if failure == "cleanup":
                    self.assertEqual(factory.call_count, 1)
                    natives[1].start.assert_not_called()
                    elements[1].send_keys.assert_not_called()
                if failure == "timeout":
                    self.assertEqual(report["sessions"][1]["input"]["read"]["timeout"]["status"], "DRIVER_SCRIPT_LIMIT")

    def test_strict_pair_attachment_errors_preserve_original_results_and_three_mode_metadata(self):
        prior = {"status": "OBSERVED", "session": {"cleanup": {"status": "CLOSED"}}, "nativeIdentity": {"stable": True},
                 "modes": [{"mode": mode, "read": {"status": "REJECTED"}} for mode in native_file_probe.MODES]}
        fixture = SafariSeparateFileProbeTests()
        for failure in (None, "helper", "append"):
            with self.subTest(failure=failure):
                reports = fixture.original_run_with_probe(probe_result=prior,
                    strict_result={"status": "OBSERVED", "productTestCredit": 2, "comparison": {"status": "COMPARABLE"}},
                    strict_error=RuntimeError("SECRET_STRICT_HELPER") if failure == "helper" else None,
                    strict_append_error=failure == "append", return_reports=True)
                metadata = reports["spreadsheet-manual-safari"]["uncountedDiagnostics"]
                self.assertEqual(metadata["nativeFileReadProbe"], {**prior, "productTestCredit": 0, "countedAsProductEvidence": False})
                if failure == "append":
                    self.assertNotIn("nativeStrictFileComparison", metadata)
                else:
                    observed = metadata["nativeStrictFileComparison"]
                    self.assertEqual(observed["productTestCredit"], 0)
                    self.assertFalse(observed["countedAsProductEvidence"])
                    self.assertEqual(observed["status"], "INCONCLUSIVE" if failure == "helper" else "OBSERVED")
                    self.assertNotIn("SECRET_", json.dumps(observed))


class SafariUpdateInventoryTests(unittest.TestCase):
    HEADER = b"Software Update Tool\n\nFinding available software\n"
    LIST = HEADER + b"Software Update found the following new or updated software:\n"
    SAFARI = (b"* Label: Safari27.2SequoiaAuto-27.2\n"
              b"    Title: Safari, Version: 27.2, Size: 225311KiB, Recommended: YES,\n")
    OTHER = (b"* Label: macOS Sequoia 15.8.3-24G930\n"
             b"    Title: macOS Sequoia 15.8.3, Version: 15.8.3, Size: 2000339KiB, Recommended: YES, Action: restart,\n")

    def identity(self):
        return {"browser": {"bundleIdentifier": "com.apple.Safari", "version": "26.6", "build": "20624.4.5.18.1",
                            "infoPlistSha256": "a" * 64, "executableSha256": "b" * 64, "path": "/SECRET_BROWSER_PATH"},
                "driver": {"version": "Included with Safari 26.6 (20624.4.5.18.1)", "sha256": "c" * 64, "path": "/SECRET_DRIVER_PATH"},
                "host": {"osVersion": "15.7.9", "osBuild": "24G830", "architecture": "x86_64", "private": "SECRET_HOST"}}

    def capture(self, data=None, *, stderr=b"", before=None, after=None, failure=None):
        expected = self.identity()
        before = copy.deepcopy(expected) if before is None else before
        after = copy.deepcopy(before) if after is None else after
        reader = Mock(side_effect=[before, after])
        order = []
        reader.side_effect = lambda: (order.append("identity") or (before if len(order) == 1 else after))
        if data is None:
            data = self.LIST + self.SAFARI

        def command(record):
            order.append("command")
            if failure:
                raise failure
            record.update({"status": "COMPLETED", "returnCode": 0, "captureComplete": True,
                           "stdoutBytes": len(data), "stderrBytes": len(stderr), "cleanup": "REAPED"})
            return data, stderr

        with patch.object(update_inventory.sys, "platform", "darwin"), patch.object(update_inventory.os, "geteuid", return_value=501), \
                patch.object(update_inventory, "_bounded_inventory", side_effect=command) as capture:
            result = update_inventory.observe_safari_update_inventory(reader, expected)
        self.assertNotIn("SECRET_", json.dumps(result))
        return result, reader, capture, order

    def test_inventory_parser_keeps_only_safari_fields_and_does_not_infer_missing_actions(self):
        result, reader, capture, order = self.capture(self.LIST + self.SAFARI + self.OTHER)
        self.assertEqual(order, ["identity", "command", "identity"])
        self.assertEqual((reader.call_count, capture.call_count), (2, 1))
        self.assertEqual(result["status"], "OBSERVED")
        self.assertEqual(result["inventory"], {"status": "PARSED", "records": 2, "nonSafariRecords": 1,
            "statement": "SAFARI_CANDIDATES_REPORTED", "candidates": [{"identifier": "Safari27.2SequoiaAuto-27.2",
            "title": "Safari", "version": "27.2", "recommended": "YES", "actionRequirement": "NOT_REPORTED"}]})
        self.assertTrue(result["installation"]["stable"])
        self.assertTrue(result["installation"]["matchesOriginal"])
        self.assertEqual(result["productTestCredit"], 0)
        restarted = self.SAFARI.replace(b"Recommended: YES,", b"Recommended: NO, Action: restart,")
        record = update_inventory._parse_inventory(self.LIST + restarted, b"")["candidates"][0]
        self.assertEqual((record["recommended"], record["actionRequirement"]), ("NO", "RESTART_REPORTED"))
        self.assertEqual(update_inventory._parse_inventory(self.LIST + self.OTHER, b"")["statement"], "NO_SAFARI_CANDIDATE_REPORTED")
        empty = update_inventory._parse_inventory(self.HEADER, b"No new software available.\n")
        self.assertEqual((empty["statement"], empty["candidates"]), ("CLI_REPORTED_NO_UPDATES", []))

    def test_partial_unknown_stderr_and_conflicting_inventory_never_become_empty_success(self):
        cases = [(self.HEADER, b"SECRET_ACCESS_DENIED\n"), (self.LIST + self.SAFARI, b"SECRET_UNKNOWN_DIAGNOSTIC\n"),
                 (self.LIST + self.SAFARI[:-1], b""), (self.LIST + b"* Label: Safari27.2SequoiaAuto-27.2\n", b""),
                 (self.LIST + self.SAFARI + b"No new software available.\n", b""),
                 (self.LIST + self.SAFARI + self.SAFARI, b""),
                 (self.LIST + self.SAFARI.replace(b"Recommended: YES,", b"Recommended: YES, Action: SECRET_ACTION,"), b""),
                 (self.LIST + self.SAFARI.replace(b"Safari27.2SequoiaAuto-27.2", b"/SECRET_PATH/Safari"), b""),
                 (self.LIST + self.SAFARI.replace(b"Title: Safari,", b"Title: Safari SECRET_TITLE,"), b""),
                 (self.LIST + self.SAFARI.replace(b"Version: 27.2", b"Version: SECRET_VERSION"), b""),
                 (self.HEADER + b"\xff\n", b""), (self.HEADER + b"No new software available.\r", b""),
                 (self.HEADER + b"No new software available.\nFinding available software\n", b"")]
        for stdout, stderr in cases:
            with self.subTest(size=len(stdout)):
                result, _, _, _ = self.capture(stdout, stderr=stderr)
                self.assertEqual(result["status"], "INCONCLUSIVE")
                self.assertEqual(result["inventory"], {"status": "INCONCLUSIVE", "statement": None, "candidates": []})

    def test_inventory_parser_bounds_total_lines_records_and_candidate_count(self):
        cases = [("MAX_OUTPUT_BYTES", 64, self.LIST + self.SAFARI, "COMMAND_BYTE_LIMIT"),
                 ("MAX_LINE_BYTES", 20, self.LIST + self.SAFARI, "OUTPUT_LINE_LIMIT"),
                 ("MAX_LINE_BYTES", 2048, self.LIST + self.SAFARI + b" " * 2049 + b"\n", "OUTPUT_LINE_LIMIT"),
                 ("MAX_LINES", 3, self.LIST + self.SAFARI, "OUTPUT_LINE_LIMIT"),
                 ("MAX_LINES", 128, self.LIST + self.SAFARI + b"\n" * 129, "OUTPUT_LINE_LIMIT"),
                 ("MAX_RECORDS", 1, self.LIST + self.SAFARI + self.OTHER, "OUTPUT_RECORD_LIMIT"),
                 ("MAX_SAFARI_RECORDS", 1, self.LIST + self.SAFARI + self.SAFARI.replace(b"27.2", b"27.3"), "OUTPUT_RECORD_LIMIT")]
        for key, limit, data, reason in cases:
            with self.subTest(limit=key), patch.object(update_inventory, key, limit):
                with self.assertRaisesRegex(update_inventory.InventoryUnavailable, reason):
                    update_inventory._parse_inventory(data, b"")

    def test_inventory_requires_ordinary_user_same_host_and_stable_installation(self):
        for platform, uid in (("linux", 501), ("darwin", 0)):
            with self.subTest(platform=platform, uid=uid), patch.object(update_inventory.sys, "platform", platform), \
                    patch.object(update_inventory.os, "geteuid", return_value=uid), \
                    patch.object(update_inventory, "_bounded_inventory") as command:
                reader = Mock()
                result = update_inventory.observe_safari_update_inventory(reader, self.identity())
                self.assertEqual(result["status"], "INCONCLUSIVE")
                reader.assert_not_called()
                command.assert_not_called()
        for part, key, value in (("browser", "executableSha256", "f" * 64), ("host", "osVersion", "15.8.3"),
                                 ("host", "osVersion", "26.6"), ("host", "architecture", "arm64")):
            with self.subTest(part=part, key=key):
                before = self.identity()
                before[part][key] = value
                result, _, command, _ = self.capture(before=before)
                self.assertEqual(result["status"], "INCONCLUSIVE")
                command.assert_not_called()
        for after in (None, "SECRET_IDENTITY", {**self.identity(), "host": {"osVersion": "15.8.3", "osBuild": "24G930", "architecture": "x86_64"}}):
            with self.subTest(after=type(after).__name__):
                actual = {"invalid": "SECRET_IDENTITY"} if after is None else after
                result, reader, command, _ = self.capture(after=actual)
                self.assertEqual(result["status"], "INCONCLUSIVE")
                self.assertEqual(result["inventory"]["candidates"], [])
                self.assertEqual((reader.call_count, command.call_count), (2, 1))
        for failure in (update_inventory.InventoryUnavailable("COMMAND_TIME_LIMIT"),
                        update_inventory.InventoryUnavailable("SECRET_REASON"), RuntimeError("SECRET_COMMAND_ERROR")):
            result, reader, _, _ = self.capture(failure=failure)
            self.assertEqual(result["status"], "INCONCLUSIVE")
            self.assertEqual(reader.call_count, 2)
            self.assertIsNone(result["inventory"]["statement"])

    def test_inventory_command_uses_only_readonly_argv_and_reaps_bounded_pipe_children(self):
        # Substitute short Python children at the subprocess boundary. No
        # softwareupdate, native browser, server or network operation runs.
        real_popen, children = subprocess.Popen, []
        script = ""
        cleanup_error = False

        def start(argv, **kwargs):
            self.assertEqual(argv, ["/usr/sbin/softwareupdate", "--list"])
            self.assertIs(kwargs["shell"], False)
            self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
            self.assertEqual((kwargs["env"]["LC_ALL"], kwargs["env"]["LANG"]), ("C", "C"))
            child = real_popen([sys.executable, "-c", script], **kwargs)
            if cleanup_error:
                real_wait, wait_calls = child.wait, 0
                def wait(*args, **kw):
                    nonlocal wait_calls
                    wait_calls += 1
                    if wait_calls == 2:
                        raise OSError("SECRET_CLEANUP_FAILURE")
                    return real_wait(*args, **kw)
                child.wait = wait
            children.append(child)
            return child

        scripts = [("import os; os.write(1,b'x'*100000)", "COMMAND_BYTE_LIMIT"),
                   ("import os; os.write(2,b'x'*100000)", "COMMAND_BYTE_LIMIT"),
                   ("import os; os.write(1,b'x'*600); os.write(2,b'x'*600)", "COMMAND_BYTE_LIMIT"),
                   ("import time; time.sleep(10)", "COMMAND_TIME_LIMIT"),
                   ("import sys; sys.stderr.write('SECRET_PERMISSION'); sys.exit(1)", "COMMAND_FAILED")]
        with patch.object(update_inventory.subprocess, "Popen", side_effect=start), \
                patch.object(update_inventory, "MAX_OUTPUT_BYTES", 1024), patch.object(update_inventory, "COMMAND_SECONDS", 0.3):
            for script, reason in scripts:
                with self.subTest(reason=reason):
                    record = update_inventory._command_record()
                    with self.assertRaisesRegex(update_inventory.InventoryUnavailable, reason):
                        update_inventory._bounded_inventory(record)
                    self.assertEqual((record["status"], record["cleanup"]), ("INCONCLUSIVE", "REAPED"))
                    self.assertLessEqual(record["stdoutBytes"] + record["stderrBytes"], 1024)
                    self.assertNotIn("SECRET_", json.dumps(record))
            script = "import os; os.write(1,b'listed\\n'); os.write(2,b'progress\\n')"
            record = update_inventory._command_record()
            self.assertEqual(update_inventory._bounded_inventory(record), (b"listed\n", b"progress\n"))
            self.assertEqual((record["status"], record["returnCode"], record["captureComplete"], record["cleanup"]), ("COMPLETED", 0, True, "REAPED"))
            cleanup_error = True
            record = update_inventory._command_record()
            with self.assertRaisesRegex(update_inventory.InventoryUnavailable, "COMMAND_CLEANUP_UNCONFIRMED"):
                update_inventory._bounded_inventory(record)
            self.assertEqual((record["status"], record["cleanup"]), ("INCONCLUSIVE", "UNCONFIRMED"))
        self.assertTrue(all(child.poll() is not None and child.stdout.closed and child.stderr.closed for child in children))
        for error in (PermissionError("SECRET_PATH"), FileNotFoundError("SECRET_PATH")):
            with patch.object(update_inventory.subprocess, "Popen", side_effect=error):
                record = update_inventory._command_record()
                with self.assertRaisesRegex(update_inventory.InventoryUnavailable, "COMMAND_NOT_ACCESSIBLE"):
                    update_inventory._bounded_inventory(record)
                self.assertNotIn("SECRET_", json.dumps(record))

    def prior_probes(self):
        identity = update_inventory.safe_installation_identity(self.identity())
        observed = {"state": "OBSERVED", "stable": True, "before": identity, "after": identity}
        probe = {"status": "OBSERVED", "nativeIdentity": copy.deepcopy(observed),
                 "session": {"cleanup": {"status": "CLOSED"}},
                 "modes": [{"cleanup": {"status": "REMOVED"}} for _ in range(3)]}
        strict = {"status": "OBSERVED", "comparison": {"status": "COMPARABLE"},
                  "sessions": [{"nativeIdentity": copy.deepcopy(observed), "session": {"cleanup": {"status": "CLOSED"}},
                                "input": {"cleanup": {"status": "REMOVED"}}} for _ in range(2)]}
        return probe, strict

    def test_inventory_capture_and_append_failures_preserve_six_outcomes_and_both_prior_artifacts(self):
        probe, strict = self.prior_probes()
        fixture = SafariSeparateFileProbeTests()
        for failure in (None, "helper", "append", "strict-append"):
            with self.subTest(failure=failure):
                reports = fixture.original_run_with_probe(probe_result=probe, strict_result=strict,
                    native_identity=self.identity(), inventory_result={"status": "OBSERVED", "productTestCredit": 99, "inventory": {"candidates": []}},
                    inventory_error=RuntimeError("SECRET_INVENTORY_FAILURE") if failure == "helper" else None,
                    inventory_append_error=failure == "append", strict_append_error=failure == "strict-append",
                    inventory_expected_calls=0 if failure == "strict-append" else 1, return_reports=True)
                metadata = reports["spreadsheet-manual-safari"]["uncountedDiagnostics"]
                self.assertEqual(metadata["nativeFileReadProbe"], {**probe, "productTestCredit": 0, "countedAsProductEvidence": False})
                if failure != "strict-append":
                    self.assertEqual(metadata["nativeStrictFileComparison"], {**strict, "productTestCredit": 0, "countedAsProductEvidence": False})
                if failure in ("append", "strict-append"):
                    self.assertNotIn("nativeSafariUpdateInventory", metadata)
                else:
                    inventory = metadata["nativeSafariUpdateInventory"]
                    self.assertEqual(inventory["status"], "INCONCLUSIVE" if failure == "helper" else "OBSERVED")
                    self.assertEqual(inventory["productTestCredit"], 0)
                    self.assertFalse(inventory["countedAsProductEvidence"])
                    self.assertNotIn("SECRET_", json.dumps(inventory))

    def test_inventory_waits_for_confirmed_probe_cleanup_and_matching_prior_identity(self):
        for failure in ("three-cleanup", "strict-cleanup", "input-cleanup", "identity", "comparison"):
            with self.subTest(failure=failure):
                probe, strict = self.prior_probes()
                if failure == "three-cleanup":
                    probe["modes"][0]["cleanup"]["status"] = "UNAVAILABLE"
                elif failure == "strict-cleanup":
                    strict["sessions"][0]["session"]["cleanup"]["status"] = "UNAVAILABLE"
                elif failure == "input-cleanup":
                    strict["sessions"][1]["input"]["cleanup"]["status"] = "UNAVAILABLE"
                elif failure == "identity":
                    strict["sessions"][1]["nativeIdentity"]["after"]["browser"]["executableSha256"] = "f" * 64
                else:
                    strict["comparison"]["status"] = "INCONCLUSIVE"
                reports = SafariSeparateFileProbeTests().original_run_with_probe(probe_result=probe, strict_result=strict,
                    native_identity=self.identity(), return_reports=True)
                observed = reports["spreadsheet-manual-safari"]["uncountedDiagnostics"]["nativeSafariUpdateInventory"]
                self.assertEqual(observed["status"], "NOT_ATTEMPTED")


# The opt-in installer harness uses doubles and tiny local Python children.
# It never executes sudo, softwareupdate, a browser or product methods.
from safari_update_experiment_test import SafariUpdateExperimentTests
from safari_pty_inventory_test import SafariPtyInventoryTests
from safari_provisioning_test import SafariProvisioningTests
from safari_provisioning_output_test import SafariProvisioningOutputTests
from safari_username_observer_test import SafariUsernameObserverTests


if __name__ == "__main__":
    unittest.main(verbosity=2)
