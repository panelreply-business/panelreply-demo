"""Privacy and lifecycle controls for uncredited passive login observations."""

import ast
import copy
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest import mock

import selected_login_observer as observer


ORIGIN = "http://127.0.0.1:49123"
SECRET = "credential-cookie-token-header-body-path-must-not-be-exported"


class Request:
    def __init__(self, url=ORIGIN + "/api/login", method="POST"):
        self.url = url
        self.method = method

    def forbidden(self):
        raise AssertionError(SECRET)

    headers = property(forbidden)
    post_data = property(forbidden)
    post_data_json = property(forbidden)
    failure = property(forbidden)
    body = forbidden
    response = forbidden


class Response:
    def __init__(self, request, status=200):
        self.request = request
        self.status = status

    def forbidden(self):
        raise AssertionError(SECRET)

    headers = property(forbidden)
    body = forbidden
    text = forbidden
    json = forbidden


class Page:
    def __init__(self):
        self.listeners = {}
        self.main_frame = SimpleNamespace(url=ORIGIN + "/login")
        self.attach_failure = None
        self.detach_failure = None

    def on(self, event, callback):
        self.listeners.setdefault(event, []).append(callback)
        if event == self.attach_failure:
            raise RuntimeError(SECRET)

    def remove_listener(self, event, callback):
        if event == self.detach_failure:
            raise RuntimeError(SECRET)
        if callback in self.listeners.get(event, []):
            self.listeners[event].remove(callback)

    def fire(self, event, value):
        for callback in tuple(self.listeners.get(event, [])):
            callback(value)


def test_object(page=None):
    return SimpleNamespace(page=page or Page(), origin=ORIGIN,
                           product_id="spreadsheet", home_path="/panels")


def timeline(page=None, clock=None, **config):
    page = page or Page()
    record = {"kind": observer.KIND, "events": [], "incomplete": False,
              "incompleteReasons": []}
    args = {"page": page, "origin": ORIGIN, "product": "spreadsheet",
            "home": "/panels", "record": record}
    args.update(config)
    if clock is not None:
        args["clock"] = clock
    trace = observer.LoginTimeline(**args)
    trace.start()
    return trace, record, page


class SelectedLoginObserverTests(unittest.TestCase):
    def assert_private_record(self, value):
        text = json.dumps(value, allow_nan=False)
        for forbidden in (SECRET, ORIGIN, "/api/login", "/panels", "password", "csrfToken"):
            self.assertNotIn(forbidden, text)
        for row in value["events"]:
            self.assertLessEqual(set(row), {"event", "target", "elapsedMs", "status"})
            self.assertIn(row["event"], observer._EVENTS)
            self.assertGreaterEqual(row["elapsedMs"], 0)
            self.assertLessEqual(row["elapsedMs"], observer.MAX_ELAPSED_MS)
            if "target" in row:
                self.assertIn(row["target"], observer._TARGETS)
            if "status" in row:
                self.assertIs(type(row["status"]), int)
                self.assertTrue(100 <= row["status"] <= 599)
        self.assertLessEqual(set(value["incompleteReasons"]), observer._REASONS)
        self.assertLess(len(text.encode()), 6000)

    def test_native_event_order_and_body_completion_are_passive(self):
        times = iter(x / 1000 for x in range(20))
        trace, record, page = timeline(clock=lambda: next(times))
        test = test_object(page)
        test._selected_login_observer = trace
        request = Request()
        page.fire("request", request)
        actions = []
        with observer.observe_login_route(test, SimpleNamespace(request=request)):
            actions.append("original_continue")
        page.fire("response", Response(request, 200))
        page.fire("requestfinished", request)
        page.main_frame.url = ORIGIN + "/panels"
        page.fire("framenavigated", page.main_frame)
        trace.close()
        self.assertEqual(actions, ["original_continue"])
        self.assertEqual([r["event"] for r in record["events"]], [
            "observation_started", "request", "route_enter", "route_return",
            "response_headers", "request_finished", "main_frame_navigation",
            "observation_ended"])
        self.assertEqual([r["elapsedMs"] for r in record["events"]], list(range(8)))
        self.assertFalse(record["incomplete"])
        self.assertTrue(all(not callbacks for callbacks in page.listeners.values()))
        self.assert_private_record(record)

    def test_pending_login_preserves_original_assertion_and_records_unknown_stage(self):
        test = test_object()
        original = AssertionError("original URL assertion")

        @observer.observe_selected_login
        def login(test):
            request = Request()
            test.page.fire("request", request)
            with observer.observe_login_route(test, SimpleNamespace(request=request)):
                pass
            raise original

        with self.assertRaises(AssertionError) as raised:
            login(test)
        self.assertIs(raised.exception, original)
        record = test.interaction_evidence[0]
        self.assertIn("request_in_flight_at_stop", record["incompleteReasons"])
        self.assertEqual([r["event"] for r in record["events"]], [
            "observation_started", "request", "route_enter", "route_return", "observation_ended"])
        self.assertIsNone(test._selected_login_observer)
        self.assert_private_record(record)

    def test_network_failure_and_http_error_are_distinct_without_error_text(self):
        for status in (None, 503):
            with self.subTest(status=status):
                trace, record, page = timeline()
                request = Request()
                page.fire("request", request)
                if status is None:
                    page.fire("requestfailed", request)
                else:
                    page.fire("response", Response(request, status))
                    page.fire("requestfinished", request)
                trace.close()
                self.assertFalse(record["incomplete"])
                events = [r["event"] for r in record["events"]]
                self.assertEqual("request_failed" in events, status is None)
                self.assertEqual("request_finished" in events, status is not None)
                self.assert_private_record(record)

    def test_unknown_targets_and_status_values_cannot_enter_output(self):
        trace, record, page = timeline()
        for request in (Request(ORIGIN + "/api/login?" + SECRET),
                        Request("https://example.test/" + SECRET),
                        Request(ORIGIN + "/api/login", SECRET)):
            page.fire("request", request)
            page.fire("response", Response(request, SECRET))
            page.fire("requestfailed", request)
        page.fire("framenavigated", SimpleNamespace(url=SECRET))
        page.main_frame.url = ORIGIN + "/unknown/" + SECRET
        page.fire("framenavigated", page.main_frame)
        for value in (SECRET, True, 0, 600, None):
            request = Request()
            page.fire("request", request)
            page.fire("response", Response(request, value))
            page.fire("requestfinished", request)
        trace.close()
        self.assertIn("invalid_status", record["incompleteReasons"])
        self.assertIn("unobserved_main_frame_target", record["incompleteReasons"])
        self.assert_private_record(record)

    def test_attach_detach_and_late_events_cannot_replace_return_or_exception(self):
        for should_raise in (False, True):
            page = Page()
            page.attach_failure = "response"
            page.detach_failure = "request"
            test = test_object(page)
            original = AssertionError("original failure")

            @observer.observe_selected_login
            def login(test):
                if should_raise:
                    raise original
                return "original return"

            if should_raise:
                with self.assertRaises(AssertionError) as raised:
                    login(test)
                self.assertIs(raised.exception, original)
            else:
                self.assertEqual(login(test), "original return")
            record = test.interaction_evidence[0]
            self.assertIn("listener_attach_failed", record["incompleteReasons"])
            self.assertIn("listener_detach_failed", record["incompleteReasons"])
            before = json.dumps(record)
            page.fire("request", object())
            self.assertEqual(json.dumps(record), before)
            self.assertIsNone(test._selected_login_observer)
            self.assert_private_record(record)

    def test_route_exception_identity_and_single_original_dispatch_survive(self):
        trace, record, page = timeline()
        test = test_object(page)
        test._selected_login_observer = trace
        request = Request()
        page.fire("request", request)
        original = RuntimeError("original route exception")
        calls = []
        with self.assertRaises(RuntimeError) as raised:
            with observer.observe_login_route(test, SimpleNamespace(request=request)):
                calls.append("original route")
                raise original
        self.assertIs(raised.exception, original)
        self.assertEqual(calls, ["original route"])
        self.assertIn("route_raised", [r["event"] for r in record["events"]])
        trace.close()
        self.assert_private_record(record)

    def test_event_request_and_observation_limits_preserve_original_calls(self):
        trace, record, page = timeline()
        requests = [Request() for _ in range(observer.MAX_REQUESTS + 8)]
        for request in requests:
            page.fire("request", request)
        self.assertEqual(len(trace.requests), observer.MAX_REQUESTS)
        for _ in range(100):
            page.fire("request", requests[0])
        trace.close()
        self.assertEqual(len(record["events"]), observer.MAX_EVENTS)
        self.assertIn("request_limit", record["incompleteReasons"])
        self.assertIn("event_limit", record["incompleteReasons"])
        self.assert_private_record(record)

        test = test_object()
        calls = []

        @observer.observe_selected_login
        def login(test):
            calls.append("original")
            return len(calls)

        for value in range(1, 8):
            self.assertEqual(login(test), value)
        self.assertEqual(len(test.interaction_evidence), observer.MAX_OBSERVATIONS)
        self.assertIn("observation_limit", test.interaction_evidence[-1]["incompleteReasons"])
        self.assertTrue(all(not listeners for listeners in test.page.listeners.values()))
        self.assertLess(len(json.dumps(test.interaction_evidence).encode()), 18000)

    def test_clock_precision_bounds_and_unavailable_time_are_explicit(self):
        values = iter([0, 0.0010006, 0.0010006, 0.0010007, 0.001001])
        trace, record, _ = timeline(clock=lambda: next(values))
        trace.emit("request", "login_post")
        trace.emit("route_enter", "login_post")
        trace.emit("route_return", "login_post")
        trace.close()
        self.assertNotIn("clock_order", record["incompleteReasons"])
        self.assertEqual([r["elapsedMs"] for r in record["events"]], [0, 1.001, 1.001, 1.001, 1.001])

        values = iter([10, 9, float("nan"), float("inf"), 1000])
        trace, record, _ = timeline(clock=lambda: next(values))
        for _ in range(3):
            trace.emit("request", "login_post")
        trace.close()
        self.assertTrue({"clock_order", "clock_unavailable", "elapsed_limit"}.issubset(record["incompleteReasons"]))
        self.assert_private_record(record)

    def test_observer_setup_and_close_faults_cannot_mask_helper_outcome(self):
        for fault in ("constructor", "close"):
            for should_raise in (False, True):
                test = test_object()
                original = AssertionError("original URL assertion")

                @observer.observe_selected_login
                def login(test):
                    if should_raise:
                        raise original
                    return 42

                patch = (mock.patch.object(observer, "LoginTimeline", side_effect=RuntimeError(SECRET))
                         if fault == "constructor" else
                         mock.patch.object(observer.LoginTimeline, "close", side_effect=RuntimeError(SECRET)))
                with patch:
                    if should_raise:
                        with self.assertRaises(AssertionError) as raised:
                            login(test)
                        self.assertIs(raised.exception, original)
                    else:
                        self.assertEqual(login(test), 42)
                self.assertIn("observer_error", test.interaction_evidence[0]["incompleteReasons"])
                self.assert_private_record(test.interaction_evidence[0])

    def test_unreadable_event_and_missing_request_event_are_incomplete_only(self):
        trace, record, page = timeline()
        page.fire("request", object())
        request = Request()
        page.fire("response", Response(request))
        page.fire("requestfinished", request)
        trace.close()
        self.assertTrue({"event_read_failed", "request_event_missing"}.issubset(record["incompleteReasons"]))
        self.assert_private_record(record)

    def test_python_boundary_markers_preserve_body_order_and_return(self):
        trace, record, page = timeline()
        test = test_object(page)
        test._selected_login_observer = trace
        actions = []
        with observer.observe_login_boundary(test, "submit_action"):
            actions.append("original submit")
            trace.emit("request", "login_post")
        with observer.observe_login_boundary(test, "url_assertion"):
            actions.append("original URL assertion")
            trace.emit("response_headers", "login_post", 200)
        trace.close()
        self.assertEqual(actions, ["original submit", "original URL assertion"])
        self.assertEqual([row["event"] for row in record["events"]], [
            "observation_started", "submit_action_enter", "request", "submit_action_return",
            "url_assertion_enter", "response_headers", "url_assertion_return", "observation_ended"])
        self.assert_private_record(record)

        trace, record, page = timeline()
        test = test_object(page)
        test._selected_login_observer = trace
        original_return = object()

        def original_call():
            with observer.observe_login_boundary(test, "submit_action"):
                return original_return

        self.assertIs(original_call(), original_return)
        trace.close()
        self.assertEqual([row["event"] for row in record["events"]], [
            "observation_started", "submit_action_enter", "submit_action_return", "observation_ended"])
        self.assert_private_record(record)

    def test_python_boundary_failure_keeps_exception_and_ignores_observer_faults(self):
        for boundary in ("submit_action", "url_assertion"):
            for broken_observer in (False, True):
                trace, record, page = timeline()
                test = test_object(page)
                test._selected_login_observer = trace
                original = AssertionError("original action or assertion error")
                calls = []
                if broken_observer:
                    trace.emit = mock.Mock(side_effect=RuntimeError(SECRET))
                with self.assertRaises(AssertionError) as raised:
                    with observer.observe_login_boundary(test, boundary):
                        calls.append("original call")
                        raise original
                self.assertIs(raised.exception, original)
                self.assertEqual(calls, ["original call"])
                if broken_observer:
                    self.assertIn("observer_error", record["incompleteReasons"])
                    trace.emit = lambda *args, **kwargs: None
                else:
                    self.assertEqual([row["event"] for row in record["events"]], [
                        "observation_started", boundary + "_enter", boundary + "_raised"])
                trace.close()
                self.assert_private_record(record)

        trace, record, page = timeline()
        test = test_object(page)
        test._selected_login_observer = trace
        calls = []
        for value in (SECRET, [SECRET], None):
            with observer.observe_login_boundary(test, value):
                calls.append("original call")
        trace.close()
        self.assertEqual(calls, ["original call"] * 3)
        self.assertEqual([row["event"] for row in record["events"]], ["observation_started", "observation_ended"])
        self.assert_private_record(record)

    def test_exact_login_helper_actions_assertions_and_default_deadline_are_unchanged(self):
        source = ast.parse(Path(__file__).with_name("product_browser_test.py").read_text())
        selected = next(c for c in source.body if isinstance(c, ast.ClassDef) and c.name == "SelectedProductHarness")
        login = copy.deepcopy(next(m for m in selected.body if isinstance(m, ast.FunctionDef) and m.name == "login"))
        actions = []

        class Locator:
            def __init__(self, label):
                self.label = label

            def __getattr__(self, action):
                return lambda *args, **kwargs: actions.append((action, self.label, args, kwargs))

        class LoginPage(Page):
            def goto(self, *args, **kwargs):
                actions.append(("goto", args, kwargs))

            def get_by_label(self, *args, **kwargs):
                actions.append(("get_by_label", args, kwargs))
                return Locator(args[0])

            def get_by_role(self, *args, **kwargs):
                actions.append(("get_by_role", args, kwargs))
                return Locator(args[0])

            def locator(self, *args, **kwargs):
                actions.append(("locator", args, kwargs))
                return Locator(args[0])

        def expect(target):
            actions.append(("expect", "page" if isinstance(target, Page) else target.label))
            return Locator("expectation")

        namespace = {"observe_selected_login": observer.observe_selected_login,
                     "observe_login_boundary": observer.observe_login_boundary,
                     "expect": expect, "FIXTURE_PASSWORD": SECRET}
        module = ast.fix_missing_locations(ast.Module(body=[login], type_ignores=[]))
        exec(compile(module, "product_browser_test.py:SelectedProductHarness.login", "exec"), namespace)
        wrapped = namespace["login"]
        for keyboard in (False, True):
            snapshots = []
            for helper in (wrapped.__wrapped__, wrapped):
                actions.clear()
                test = test_object(LoginPage())
                test.username = SECRET
                test.assert_product_navigation = lambda: actions.append(("navigation_assertion",))
                helper(test, keyboard=keyboard)
                snapshots.append(copy.deepcopy(actions))
            self.assertEqual(snapshots[0], snapshots[1])
            url_assertions = [row for row in snapshots[1] if row[0] == "to_have_url"]
            self.assertEqual(url_assertions, [("to_have_url", "expectation", (ORIGIN + "/panels",), {})])


if __name__ == "__main__":
    unittest.main(verbosity=2)
