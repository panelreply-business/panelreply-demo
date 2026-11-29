"""Pure username observation controls. No browser, installer or HTTP server."""

import ast
import copy
import json
from pathlib import Path
import subprocess
import textwrap
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import safari_product_browser_test as product
import safari_username_observer as observer


FIXTURE = "safari-callback-1@example.test"
SECRET = "SECRET_password_cookie_token_header_path"
METHOD = "test_contact_hold_and_keyboard_dirty_edit_guard"


def state(value=FIXTURE):
    return {"activeTarget": True, "valueLength": len(value), "fixtureMatches": value == FIXTURE,
            "fixturePrefixMatches": FIXTURE.startswith(value), "selectionStart": len(value), "selectionEnd": len(value)}


def dom_result(value=FIXTURE):
    return {"status": "OBSERVED", "clock": "DOM_PERFORMANCE_RELATIVE", "cleanup": "REMOVED",
            "initial": state(""), "final": state(value), "events": [], "truncated": False, "failed": False}


class Executor:
    def __init__(self):
        self.calls = []
        self.value = ""
        self.fail_kind = None
        self.failure = RuntimeError(SECRET)
        self.drop = None
        self.fallback = False
        self.accept_without_parse = False
        self.refuse_restore = False

    def __delattr__(self, key):
        if key == "_request" and self.refuse_restore:
            raise OSError(SECRET)
        object.__delattr__(self, key)

    def _request(self, method, url, body=None):
        self.calls.append((self, method, url, body))
        if url.endswith("/clear"):
            kind = "CLEAR"
        elif url.endswith("/property/value"):
            kind = "GET_VALUE"
        elif url.endswith("/execute/sync"):
            kind = "FALLBACK"
        else:
            kind = "SEND_KEYS"
        if kind == self.fail_kind:
            raise self.failure
        if kind == "CLEAR":
            self.value = ""
            result = {"value": None}
        elif kind == "SEND_KEYS":
            if not self.accept_without_parse:
                value = json.loads(body)["text"]
                self.value = value if self.drop is None else value[:self.drop] + value[self.drop + 1:]
            result = {"value": None}
        elif kind == "GET_VALUE" and self.fallback:
            result = {"value": {"error": "unknown command", "message": SECRET}}
        else:
            result = {"value": self.value}
        self.last_response = result
        return result


class Element:
    _id = "SECRET_element_id"

    def __init__(self, driver):
        self.driver = driver
        self.enabled_calls = 0
        self.route_prefix = ""
        self.send_body = None

    def is_enabled(self):
        self.enabled_calls += 1
        return True

    def route(self, suffix):
        return "http://127.0.0.1:49123" + self.route_prefix + "/session/" + self.driver.session_id + "/element/" + self._id + suffix

    def clear(self):
        return self.driver.command_executor._request("POST", self.route("/clear"), body="{}")

    def send_keys(self, value):
        self.send_body = json.dumps({"text": value, "value": list(value)})
        return self.driver.command_executor._request("POST", self.route("/value"), body=self.send_body)

    def get_property(self, name):
        assert name == "value"
        result = self.driver.command_executor._request("GET", self.route("/property/value"))
        if isinstance(result["value"], dict):
            body = json.dumps({"script": "return arguments[0][arguments[1]]",
                "args": [{"element-6066-11e4-a52e-4f735466cecf": self._id}, "value"]})
            result = self.driver.command_executor._request("POST",
                "http://127.0.0.1:49123/session/" + self.driver.session_id + "/execute/sync", body=body)
        return result["value"]


class Driver:
    session_id = "SECRET_session_id"

    def __init__(self):
        self.command_executor = Executor()
        self.scripts = []
        self.begin_error = self.end_error = None
        self.dom_closed = False
        self.dom_override = None

    def execute_script(self, script, *args):
        self.scripts.append((script, args))
        if script == observer.DOM_BEGIN:
            if self.begin_error:
                raise self.begin_error
            return {"status": "INSTALLED"}
        assert script == observer.DOM_END
        if self.end_error:
            raise self.end_error
        self.dom_closed = True
        return self.dom_override if self.dom_override is not None else dom_result(self.command_executor.value)


def case():
    value = product.SafariCallbackBrowserTests(METHOD)
    value.username = FIXTURE
    value.driver = Driver()
    value.input_evidence = []
    value.element_calls = []
    element = Element(value.driver)

    def find(selector):
        value.element_calls.append(selector)
        return element

    value.element = find
    value.wait = SimpleNamespace(until=lambda predicate: predicate(value.driver))
    return value, element


NODE_CONTROL = r"""
const vm = require('node:vm'), assert = require('node:assert/strict');
const spec = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const results = {};
for (const mode of ['normal', 'overflow', 'callback_failure', 'remove_failure', 'delete_failure', 'collision', 'attach_failure']) {
    let value = '', badGetter = false, clock = 100, writes = 0, focusCalls = 0;
    const listeners = new Map(), document = {activeElement: null}, window = {};
    const element = {
        id: 'username', tagName: 'INPUT', type: 'text', ownerDocument: document,
        get value() { if (badGetter) throw new Error(spec.secret); return value; },
        set value(_) { writes++; throw new Error(spec.secret); },
        get selectionStart() { return value.length; }, get selectionEnd() { return value.length; },
        focus() { focusCalls++; throw new Error(spec.secret); },
        click() { throw new Error(spec.secret); },
        dispatchEvent() { throw new Error(spec.secret); },
        addEventListener(type, callback, options) {
            assert.deepEqual(JSON.parse(JSON.stringify(options)), {capture: false, passive: true});
            listeners.set(type, callback);
            if (mode === 'attach_failure' && type === 'input') throw new Error(spec.secret);
        },
        removeEventListener(type, callback, capture) {
            assert.equal(capture, false);
            assert.equal(listeners.get(type), callback);
            if (mode === 'remove_failure' && type === 'input') throw new Error(spec.secret);
            listeners.delete(type);
        }
    };
    const owner = 'a'.repeat(32), key = '__panelreplyCallbackUsernameObservation';
    if (mode === 'collision') window[key] = {unrelated: true};
    const context = {document, window, performance: {now: () => ++clock},
        arguments: [element, spec.fixture, owner]};
    const start = vm.runInNewContext('(function() {' + spec.begin + '}).apply(null, arguments)', context);
    const emit = (type, target = element) => {
        const event = {type, target, isTrusted: true, defaultPrevented: false};
        for (const name of ['key', 'code', 'data']) Object.defineProperty(event, name, {
            get() { throw new Error(spec.secret); }
        });
        event.preventDefault = () => { throw new Error(spec.secret); };
        const callback = listeners.get(type);
        if (callback) callback(event);
    };
    if (mode === 'collision' || mode === 'attach_failure') {
        assert.equal(start.status, 'UNAVAILABLE');
        assert.equal(listeners.size, 0);
        results[mode] = {status: start.status, writes, focusCalls};
        continue;
    }
    assert.equal(start.status, 'INSTALLED');
    document.activeElement = element;
    emit('focus');
    const foreign = {};
    Object.defineProperty(foreign, 'value', {get() { throw new Error(spec.secret); }});
    emit('input', foreign);
    if (mode === 'callback_failure') {
        badGetter = true;
        emit('input');
        badGetter = false;
    } else if (mode === 'overflow') {
        value = spec.secret;
        for (let index = 0; index < 200; index++) emit('input');
    } else {
        for (const char of spec.fixture) {
            emit('keydown'); emit('beforeinput');
            value += char;
            emit('input'); emit('keyup');
        }
    }
    if (mode === 'delete_failure') Object.defineProperty(window, key, {configurable: false});
    context.arguments = [owner];
    const end = vm.runInNewContext('(function() {' + spec.end + '}).apply(null, arguments)', context);
    const count = end.events.length;
    emit('input');
    assert.equal(end.events.length, count);
    assert.equal(writes, 0); assert.equal(focusCalls, 0);
    if (!['remove_failure', 'delete_failure'].includes(mode)) {
        assert.equal(end.cleanup, 'REMOVED');
        assert.equal(listeners.size, 0);
        assert.equal(Object.hasOwn(window, key), false);
    } else assert.equal(end.cleanup, 'UNCONFIRMED');
    results[mode] = end;
}
process.stdout.write(JSON.stringify(results));
"""


class SafariUsernameObserverTests(unittest.TestCase):
    def assert_private(self, record):
        encoded = json.dumps(record, allow_nan=False)
        for text in (SECRET, FIXTURE, "SECRET_element_id", "SECRET_session_id", "http://", "arguments[0]"):
            self.assertNotIn(text, encoded)
        self.assertLess(len(encoded.encode()), 65536)
        self.assertLessEqual(len(record["commands"]), observer.MAX_COMMAND_EVENTS)
        self.assertFalse(record["rawTextRecorded"])
        self.assertFalse(record["passwordObserved"])
        self.assertFalse(record["clocksShared"])
        self.assertEqual(record["productTestCredit"], 0)

    def test_original_fill_calls_and_request_arguments_are_preserved_then_detached(self):
        test, element = case()
        result = test.fill("#username", FIXTURE)
        self.assertIsNone(result)
        executor = test.driver.command_executor
        self.assertEqual(element.enabled_calls, 1)
        self.assertEqual(test.element_calls, ["#username"])
        self.assertEqual([entry[1] for entry in executor.calls], ["POST", "POST", "GET"])
        self.assertTrue(all(entry[0] is executor for entry in executor.calls))
        self.assertIs(executor.calls[1][3], element.send_body)
        self.assertNotIn("_request", vars(executor))
        self.assertTrue(test.driver.dom_closed)
        self.assertEqual([script for script, _ in test.driver.scripts], [observer.DOM_BEGIN, observer.DOM_END])
        record = test.input_evidence[0]
        self.assertEqual(record["status"], "OBSERVED")
        self.assertEqual(record["originalBodyOutcome"], "RETURNED")
        self.assertEqual(record["commandBoundaryScope"], "SERIALIZED_HTTP_REQUEST")
        self.assertEqual([(event["kind"], event["boundary"]) for event in record["commands"]],
            [(kind, boundary) for kind in ("CLEAR", "SEND_KEYS", "GET_VALUE") for boundary in ("CALL", "RETURN")])
        self.assertTrue(record["commands"][2]["textMatchesFixture"])
        self.assertTrue(record["commands"][2]["valueListMatchesFixture"])
        self.assertEqual(record["commands"][-1]["resultLength"], 30)
        self.assertTrue(record["commands"][-1]["resultMatchesFixture"])
        before = json.dumps(record)
        test.fill("#password", SECRET)
        self.assertEqual(json.dumps(record), before)
        self.assertEqual(len(test.driver.scripts), 2)
        self.assert_private(record)

    def test_observed_character_loss_keeps_original_assertion_failure(self):
        test, _ = case()
        test.driver.command_executor.drop = 1
        with self.assertRaises(AssertionError):
            test.fill("#username", FIXTURE)
        record = test.input_evidence[0]
        self.assertEqual(record["originalBodyOutcome"], "RAISED")
        self.assertEqual(record["status"], "OBSERVED")
        self.assertEqual(record["commands"][-1]["resultLength"], 29)
        self.assertFalse(record["commands"][-1]["resultMatchesFixture"])
        self.assertFalse(record["dom"]["final"]["fixtureMatches"])
        self.assert_private(record)

    def test_original_exceptions_survive_setup_callback_and_cleanup_failures(self):
        class OriginalAbort(BaseException):
            pass
        for kind in ("CLEAR", "SEND_KEYS", "GET_VALUE"):
            test, _ = case()
            original = OriginalAbort(SECRET)
            test.driver.command_executor.fail_kind = kind
            test.driver.command_executor.failure = original
            test.driver.begin_error = RuntimeError(SECRET)
            test.driver.end_error = RuntimeError(SECRET)
            with self.subTest(kind=kind), self.assertRaises(OriginalAbort) as caught:
                test.fill("#username", FIXTURE)
            self.assertIs(caught.exception, original)
            record = test.input_evidence[0]
            self.assertEqual(record["status"], "INCOMPLETE")
            self.assertEqual(record["originalBodyOutcome"], "RAISED")
            self.assertEqual(record["commands"][-1]["boundary"], "RAISED")
            self.assertNotIn("_request", vars(test.driver.command_executor))
            self.assert_private(record)
        test, _ = case()
        with patch.object(observer.UsernameObservation, "_boundary", side_effect=RuntimeError(SECRET)):
            self.assertIsNone(test.fill("#username", FIXTURE))
        self.assertEqual(test.input_evidence[0]["status"], "INCOMPLETE")
        self.assertIn("COMMAND_OBSERVER_FAILED", test.input_evidence[0]["incompleteReasons"])
        self.assert_private(test.input_evidence[0])

    def test_scope_is_one_first_fill_per_original_callback_and_never_other_fields(self):
        for product_id, method, selector, text in (
            ("spreadsheet", METHOD, "#username", FIXTURE),
            ("callback", "test_unrelated", "#username", FIXTURE),
            ("callback", METHOD, "#password", SECRET),
            ("callback", METHOD, "#username", SECRET),
        ):
            test, _ = case()
            test.product_id, test._testMethodName = product_id, method
            with self.subTest(product=product_id, method=method, selector=selector):
                test.fill(selector, text)
            self.assertEqual(test.input_evidence, [])
            self.assertEqual(test.driver.scripts, [])
        test, _ = case()
        test.fill("#username", FIXTURE)
        test.fill("#username", FIXTURE)
        self.assertEqual(len(test.input_evidence), 1)
        self.assertEqual(len(test.driver.command_executor.calls), 6)
        self.assertEqual(len(test.driver.scripts), 2)

    def test_unknown_routes_partial_observation_and_property_fallback_are_explicit(self):
        test, element = case()
        element.route_prefix = "/unsupported"
        test.fill("#username", FIXTURE)
        record = test.input_evidence[0]
        self.assertEqual(record["commands"], [])
        self.assertEqual(record["status"], "INCOMPLETE")
        self.assertIn("SERIALIZED_REQUEST_SEQUENCE_UNCONFIRMED", record["incompleteReasons"])
        test, _ = case()
        test.driver.command_executor.fallback = True
        test.fill("#username", FIXTURE)
        record = test.input_evidence[0]
        self.assertEqual(record["status"], "OBSERVED")
        self.assertEqual([event["kind"] for event in record["commands"][::2]],
                         ["CLEAR", "SEND_KEYS", "GET_VALUE", "GET_VALUE_FALLBACK"])
        self.assertIsNone(record["commands"][5]["resultMatchesFixture"])
        self.assertIsNone(record["commands"][5]["resultLength"])
        self.assertEqual(record["commands"][5]["resultObservation"], "UNOBSERVED")
        self.assertTrue(record["commands"][-1]["resultMatchesFixture"])
        self.assert_private(record)

    def test_unavailable_bodies_bounds_and_inspected_mismatches_forward_exactly(self):
        oversized = (
            json.dumps({"text": "x" * (observer.MAX_BODY_BYTES + 1)}),
            json.dumps({"text": "é" * 2100}, ensure_ascii=False),
        )
        self.assertLess(len(oversized[1]), observer.MAX_BODY_BYTES)
        self.assertGreater(len(oversized[1].encode()), observer.MAX_BODY_BYTES)
        for body in oversized:
            test, element = case()
            executor = test.driver.command_executor
            executor.accept_without_parse = True
            with observer.observe_callback_username_fill(test, "#username", FIXTURE, element):
                element.clear()
                response = executor._request("POST", element.route("/value"), body=body)
                self.assertIs(response, executor.last_response)
                element.get_property("value")
            record = test.input_evidence[0]
            self.assertIs(executor.calls[1][3], body)
            self.assertEqual(record["status"], "INCOMPLETE")
            self.assertIn("COMMAND_BODY_UNOBSERVABLE", record["incompleteReasons"])
            self.assertIsNone(record["commands"][2]["textMatchesFixture"])
            self.assertIsNone(record["commands"][2]["valueListMatchesFixture"])
            self.assertEqual(record["commands"][2]["bodyObservation"], "UNOBSERVED")
            self.assert_private(record)
        test, element = case()
        with observer.observe_callback_username_fill(test, "#username", FIXTURE, element):
            element.clear()
            element.send_keys("sfari-callback-1@example.test")
            element.get_property("value")
        record = test.input_evidence[0]
        self.assertFalse(record["commands"][2]["textMatchesFixture"])
        self.assertFalse(record["commands"][2]["valueListMatchesFixture"])
        self.assertEqual(record["commands"][2]["bodyObservation"], "INSPECTED")

    def test_failed_restore_is_inert_for_later_password_and_command_metadata_stays_bounded(self):
        test, element = case()
        executor = test.driver.command_executor
        with observer.observe_callback_username_fill(test, "#username", FIXTURE, element):
            element.clear()
            element.send_keys(FIXTURE)
            element.get_property("value")
            executor.refuse_restore = True
        record = test.input_evidence[0]
        self.assertEqual(record["status"], "INCOMPLETE")
        self.assertIn("COMMAND_CLEANUP_UNCONFIRMED", record["incompleteReasons"])
        before = json.dumps(record)
        executor._request("POST", element.route("/value"), body=json.dumps({"text": SECRET, "value": list(SECRET)}))
        self.assertEqual(json.dumps(record), before)
        self.assert_private(record)
        test, element = case()
        with observer.observe_callback_username_fill(test, "#username", FIXTURE, element):
            for _ in range(20):
                element.clear()
        self.assertEqual(len(test.driver.command_executor.calls), 20)
        self.assertEqual(len(test.input_evidence[0]["commands"]), observer.MAX_COMMAND_EVENTS)
        self.assertTrue(test.input_evidence[0]["commandEventsTruncated"])
        self.assertEqual(test.input_evidence[0]["status"], "INCOMPLETE")

    def test_relative_clocks_are_bounded_separate_and_never_a_shared_timeline(self):
        test, _ = case()
        with patch.object(observer.time, "monotonic", side_effect=[100 + index / 1000 for index in range(7)]):
            test.fill("#username", FIXTURE)
        record = test.input_evidence[0]
        self.assertEqual([event["elapsedMs"] for event in record["commands"]], [1, 2, 3, 4, 5, 6])
        self.assertEqual(record["commandClock"], "PYTHON_MONOTONIC_RELATIVE")
        self.assertEqual(record["dom"]["clock"], "DOM_PERFORMANCE_RELATIVE")
        self.assertFalse(record["clocksShared"])
        test, _ = case()
        with patch.object(observer.time, "monotonic", side_effect=[100] + [float("nan")] * 6):
            test.fill("#username", FIXTURE)
        record = test.input_evidence[0]
        self.assertEqual(record["status"], "INCOMPLETE")
        self.assertTrue(all(event["elapsedMs"] is None for event in record["commands"]))
        self.assert_private(record)

    def test_dom_scripts_are_passive_private_bounded_and_own_their_cleanup(self):
        result = subprocess.run(["node", "-e", NODE_CONTROL], input=json.dumps({
            "begin": observer.DOM_BEGIN, "end": observer.DOM_END, "fixture": FIXTURE, "secret": SECRET}),
            text=True, capture_output=True, timeout=10, check=True)
        values = json.loads(result.stdout)
        for mode, value in values.items():
            self.assertNotIn(SECRET, json.dumps(value))
            self.assertNotIn(FIXTURE, json.dumps(value))
            if mode in ("collision", "attach_failure"):
                self.assertEqual(value, {"status": "UNAVAILABLE", "writes": 0, "focusCalls": 0})
                continue
            safe = observer._dom_record(value)
            self.assertLessEqual(len(safe["events"]), observer.MAX_EVENTS)
            self.assertTrue(all(event["trusted"] for event in safe["events"]))
        self.assertEqual(len(values["normal"]["events"]), 121)
        self.assertFalse(values["normal"]["failed"])
        self.assertTrue(values["normal"]["final"]["fixtureMatches"])
        self.assertEqual(len(values["overflow"]["events"]), 160)
        self.assertTrue(values["overflow"]["truncated"])
        self.assertTrue(values["callback_failure"]["failed"])
        for mode in ("remove_failure", "delete_failure"):
            self.assertEqual(values[mode]["cleanup"], "UNCONFIRMED")
        for mutation in ("event", "value", "length", "clock", "overflow"):
            raw = copy.deepcopy(values["normal"])
            if mutation == "event":
                raw["events"][0]["event"] = SECRET
            elif mutation == "value":
                raw["events"][0]["rawValue"] = SECRET
            elif mutation == "length":
                raw["final"]["valueLength"] = 1000000
            elif mutation == "clock":
                raw["events"][0]["elapsedMs"] = float("inf")
            else:
                raw["events"] = [raw["events"][0]] * 161
            test, _ = case()
            test.driver.dom_override = raw
            test.fill("#username", FIXTURE)
            self.assertEqual(test.input_evidence[0]["status"], "INCOMPLETE")
            self.assert_private(test.input_evidence[0])

    def test_normalized_source_preserves_original_actions_wait_assertion_and_case_ids(self):
        tree = ast.parse(Path(product.__file__).read_text())
        original = ast.parse(textwrap.dedent("""
            def fill(self, selector, value):
                element = self.element(selector)
                self.wait.until(lambda _driver: element.is_enabled())
                element.clear()
                if value:
                    element.send_keys(value)
                self.assertEqual(element.get_property("value"), value)
        """)).body[0]
        actual = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == "fill")
        self.assertEqual(len(actual.body), 3)
        boundary = actual.body[2]
        self.assertIsInstance(boundary, ast.With)
        self.assertEqual(len(boundary.items), 1)
        self.assertEqual(ast.dump(boundary.items[0].context_expr),
            ast.dump(ast.parse("observe_callback_username_fill(self, selector, value, element)", mode="eval").body))
        actual.body = actual.body[:2] + boundary.body
        self.assertEqual(ast.dump(actual), ast.dump(original))
        callback = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "SafariCallbackBrowserTests")
        self.assertEqual({node.name for node in callback.body if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")},
                         observer.METHODS)


if __name__ == "__main__":
    unittest.main()
