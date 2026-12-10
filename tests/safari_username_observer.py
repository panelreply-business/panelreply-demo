"""Bounded observations of the original three callback username fills.

The observer changes no input, focus, call argument, deadline or assertion.
Only fixture comparisons, lengths and fixed metadata leave this module.
Instrumentation can change timing. A passing observation is not a repair.
"""

from contextlib import contextmanager
import json
import math
import re
import time
from urllib.parse import urlsplit
import uuid


FORMAT = "panelreply-callback-username-observation-v1"
MAX_EVENTS = 160
MAX_COMMAND_EVENTS = 16
MAX_BODY_BYTES = 4096
MAX_LENGTH = 120
MAX_ELAPSED_MS = 120000
METHODS = frozenset({
    "test_contact_hold_and_keyboard_dirty_edit_guard",
    "test_intake_status_persistence_and_sign_out",
    "test_schedule_reschedule_outcome_follow_up_and_cancel",
})
EVENTS = frozenset({"focus", "blur", "focusin", "focusout", "keydown", "keyup", "beforeinput", "input", "change"})
STATE_KEYS = frozenset({"activeTarget", "valueLength", "fixtureMatches", "fixturePrefixMatches", "selectionStart", "selectionEnd"})
_MISSING = object()


DOM_BEGIN = r"""
const element = arguments[0], expected = arguments[1], owner = arguments[2];
const key = '__panelreplyCallbackUsernameObservation';
if (!element || element.ownerDocument !== document || element.id !== 'username'
    || element.tagName !== 'INPUT' || element.type !== 'text'
    || typeof expected !== 'string' || !/^safari-callback-[123]@example\.test$/.test(expected)
    || typeof owner !== 'string' || !/^[a-f0-9]{32}$/.test(owner)
    || Object.prototype.hasOwnProperty.call(window, key)) return {status: 'UNAVAILABLE'};
const types = ['focus', 'blur', 'focusin', 'focusout', 'keydown', 'keyup', 'beforeinput', 'input', 'change'];
const events = [], attached = [];
let recording = true, truncated = false, failed = false;
let started = null;
try { started = performance.now(); } catch (_) { failed = true; }
const elapsed = () => {
    const value = performance.now() - started;
    if (started === null || !Number.isFinite(value) || value < 0 || value > 120000) throw new Error();
    return Math.round(value * 1000) / 1000;
};
const bounded = value => Number.isSafeInteger(value) && value >= 0 && value <= 120 ? value : null;
const snapshot = () => {
    const value = element.value;
    if (typeof value !== 'string') throw new Error();
    return {activeTarget: document.activeElement === element, valueLength: bounded(value.length),
        fixtureMatches: value === expected, fixturePrefixMatches: expected.startsWith(value),
        selectionStart: bounded(element.selectionStart), selectionEnd: bounded(element.selectionEnd)};
};
let initial = null;
try { initial = snapshot(); } catch (_) { failed = true; }
const listener = event => {
    if (!recording || event.target !== element) return;
    try {
        if (events.length >= 160) { truncated = true; return; }
        events.push({event: event.type, trusted: event.isTrusted === true,
            defaultPrevented: event.defaultPrevented === true, elapsedMs: elapsed(), ...snapshot()});
    } catch (_) { failed = true; }
};
const stop = () => {
    recording = false;
    let cleanup = 'REMOVED', final = null;
    for (const type of attached) {
        try { element.removeEventListener(type, listener, false); }
        catch (_) { cleanup = 'UNCONFIRMED'; }
    }
    try { final = snapshot(); } catch (_) { failed = true; }
    try {
        if (window[key]?.owner !== owner || !Reflect.deleteProperty(window, key)) cleanup = 'UNCONFIRMED';
    } catch (_) { cleanup = 'UNCONFIRMED'; }
    return {status: 'OBSERVED', clock: 'DOM_PERFORMANCE_RELATIVE', cleanup, initial, final, events, truncated, failed};
};
try {
    Object.defineProperty(window, key, {configurable: true, value: {owner, stop}});
    for (const type of types) {
        // Record ownership before attachment, including a throwing add call.
        attached.push(type);
        element.addEventListener(type, listener, {capture: false, passive: true});
    }
    return {status: 'INSTALLED'};
} catch (_) {
    failed = true;
    try { stop(); } catch (_) {}
    return {status: 'UNAVAILABLE'};
}
"""

DOM_END = r"""
const owner = arguments[0], key = '__panelreplyCallbackUsernameObservation';
try {
    const state = window[key];
    if (!state || state.owner !== owner || typeof state.stop !== 'function') return {status: 'UNAVAILABLE'};
    return state.stop();
} catch (_) { return {status: 'UNAVAILABLE'}; }
"""


def _state(value):
    if type(value) is not dict or set(value) != STATE_KEYS:
        raise ValueError()
    for key in ("activeTarget", "fixtureMatches", "fixturePrefixMatches"):
        if type(value[key]) is not bool:
            raise ValueError()
    for key in ("valueLength", "selectionStart", "selectionEnd"):
        if value[key] is not None and (type(value[key]) is not int or not 0 <= value[key] <= MAX_LENGTH):
            raise ValueError()
    return dict(value)


def _dom_record(value):
    """Copy only the fixed schema, never arbitrary browser-returned fields."""
    if type(value) is not dict or value.get("status") != "OBSERVED":
        raise ValueError()
    if value.get("clock") != "DOM_PERFORMANCE_RELATIVE":
        raise ValueError()
    if value.get("cleanup") not in ("REMOVED", "UNCONFIRMED"):
        raise ValueError()
    if type(value.get("truncated")) is not bool or type(value.get("failed")) is not bool:
        raise ValueError()
    events = value.get("events")
    if type(events) is not list or len(events) > MAX_EVENTS:
        raise ValueError()
    safe = {"status": "OBSERVED", "clock": "DOM_PERFORMANCE_RELATIVE", "cleanup": value["cleanup"], "truncated": value["truncated"],
            "failed": value["failed"], "initial": _state(value["initial"]), "final": _state(value["final"]), "events": []}
    for item in events:
        if type(item) is not dict or set(item) != STATE_KEYS | {"event", "trusted", "defaultPrevented", "elapsedMs"}:
            raise ValueError()
        if item["event"] not in EVENTS or type(item["trusted"]) is not bool or type(item["defaultPrevented"]) is not bool:
            raise ValueError()
        if type(item["elapsedMs"]) not in (int, float) or not math.isfinite(item["elapsedMs"]) \
                or not 0 <= item["elapsedMs"] <= MAX_ELAPSED_MS:
            raise ValueError()
        safe["events"].append({"event": item["event"], "trusted": item["trusted"],
                               "defaultPrevented": item["defaultPrevented"], "elapsedMs": item["elapsedMs"],
                               **_state({key: item[key] for key in STATE_KEYS})})
    return safe


class UsernameObservation:
    def __init__(self, test, element, expected, record):
        self.test, self.element, self.expected, self.record = test, element, expected, record
        self.owner = uuid.uuid4().hex
        self.executor = self.original = self.wrapper = None
        self.previous = _MISSING
        self.active = False
        self.started = time.monotonic()
        self.body_outcome = "UNOBSERVED"

    def incomplete(self, reason):
        # Diagnostic failures must never replace an original return/exception.
        try:
            self.record["incomplete"] = True
            if reason not in self.record["incompleteReasons"]:
                self.record["incompleteReasons"].append(reason)
        except BaseException:
            pass

    def _kind(self, args, kwargs):
        method = args[0] if args else kwargs.get("method")
        url = args[1] if len(args) > 1 else kwargs.get("url")
        body = args[2] if len(args) > 2 else kwargs.get("body")
        if type(method) is not str or type(url) is not str:
            return None, None
        path = urlsplit(url).path
        routes = {("POST", self.element_path + "/clear"): "CLEAR",
                  ("POST", self.element_path + "/value"): "SEND_KEYS",
                  ("GET", self.element_path + "/property/value"): "GET_VALUE"}
        kind = routes.get((method, path))
        payload = None
        if kind == "SEND_KEYS" or (method == "POST" and path == self.script_path):
            if type(body) is not str or len(body) > MAX_BODY_BYTES:
                if kind:
                    self.incomplete("COMMAND_BODY_UNOBSERVABLE")
                return kind, None
            try:
                if len(body.encode("utf-8")) > MAX_BODY_BYTES:
                    raise ValueError()
                payload = json.loads(body)
            except (ValueError, UnicodeError):
                if kind:
                    self.incomplete("COMMAND_BODY_UNOBSERVABLE")
                return kind, None
            if type(payload) is not dict:
                if kind:
                    self.incomplete("COMMAND_BODY_UNOBSERVABLE")
                return kind, None
            if kind is None and payload.get("script") == "return arguments[0][arguments[1]]" \
                    and payload.get("args") == [{"element-6066-11e4-a52e-4f735466cecf": self.element_id}, "value"]:
                kind = "GET_VALUE_FALLBACK"
        return kind, payload

    def _boundary(self, kind, boundary, payload=None, result=None):
        events = self.record["commands"]
        if len(events) >= MAX_COMMAND_EVENTS:
            self.record["commandEventsTruncated"] = True
            self.incomplete("COMMAND_EVENT_LIMIT")
            return
        elapsed = (time.monotonic() - self.started) * 1000
        if not math.isfinite(elapsed) or not 0 <= elapsed <= MAX_ELAPSED_MS:
            elapsed = None
            self.incomplete("COMMAND_CLOCK_UNAVAILABLE")
        event = {"kind": kind, "boundary": boundary, "elapsedMs": round(elapsed, 3) if elapsed is not None else None}
        if kind == "SEND_KEYS" and boundary == "CALL":
            text = payload.get("text") if type(payload) is dict else None
            values = payload.get("value") if type(payload) is dict else None
            event.update({"textLength": len(text) if type(text) is str and len(text) <= MAX_LENGTH else None,
                "textMatchesFixture": type(text) is str and text == self.expected if payload is not None else None,
                "valueListLength": len(values) if type(values) is list and len(values) <= MAX_LENGTH else None,
                "valueListMatchesFixture": type(values) is list and values == list(self.expected) if payload is not None else None,
                "bodyObservation": "INSPECTED" if payload is not None else "UNOBSERVED"})
        if kind in ("GET_VALUE", "GET_VALUE_FALLBACK") and boundary == "RETURN":
            value = result.get("value") if type(result) is dict else None
            success = type(result) is dict and ("status" not in result or type(result["status"]) is int and result["status"] == 0)
            observed = success and type(value) is str and len(value) <= MAX_LENGTH
            event.update({"resultLength": len(value) if observed else None,
                "resultMatchesFixture": value == self.expected if observed else None,
                "resultObservation": "INSPECTED" if observed else "UNOBSERVED"})
        events.append(event)

    def _note(self, kind, boundary, payload=None, result=None):
        try:
            self._boundary(kind, boundary, payload, result)
        except BaseException:
            self.incomplete("COMMAND_OBSERVER_FAILED")

    def start(self):
        try:
            result = self.test.driver.execute_script(DOM_BEGIN, self.element, self.expected, self.owner)
            if type(result) is not dict or result.get("status") != "INSTALLED":
                self.incomplete("DOM_SETUP_UNAVAILABLE")
        except BaseException:
            self.incomplete("DOM_SETUP_UNAVAILABLE")
        try:
            self.executor = self.test.driver.command_executor
            self.element_id, session = self.element._id, self.test.driver.session_id
            if type(self.element_id) is not str or type(session) is not str or not self.element_id or not session:
                raise ValueError()
            self.element_path = "/session/" + session + "/element/" + self.element_id
            self.script_path = "/session/" + session + "/execute/sync"
            self.previous = vars(self.executor).get("_request", _MISSING)
            self.original = self.executor._request
            if not callable(self.original):
                raise ValueError()
            self.active = True

            def wrapped(*args, **kwargs):
                if not self.active:
                    return self.original(*args, **kwargs)
                kind, payload = None, None
                try:
                    kind, payload = self._kind(args, kwargs)
                except BaseException:
                    self.incomplete("COMMAND_OBSERVER_FAILED")
                if kind:
                    self._note(kind, "CALL", payload)
                try:
                    result = self.original(*args, **kwargs)
                except BaseException:
                    if kind:
                        self._note(kind, "RAISED")
                    raise
                if kind:
                    self._note(kind, "RETURN", result=result)
                return result

            self.wrapper = wrapped
            self.executor._request = wrapped
            self.record["commandObserver"] = "INSTALLED"
        except BaseException:
            self.incomplete("COMMAND_SETUP_UNAVAILABLE")

    def close(self):
        # Disable the Python wrapper before any cleanup RPC. Even failed
        # restoration cannot make it inspect a later password command.
        self.active = False
        if self.wrapper is not None:
            try:
                if self.executor._request is not self.wrapper:
                    raise ValueError()
                if self.previous is _MISSING:
                    del self.executor._request
                else:
                    self.executor._request = self.previous
                self.record["commandCleanup"] = "RESTORED"
            except BaseException:
                self.incomplete("COMMAND_CLEANUP_UNCONFIRMED")
        try:
            raw = self.test.driver.execute_script(DOM_END, self.owner)
            safe = _dom_record(raw)
            self.record["dom"] = safe
            if safe["cleanup"] != "REMOVED":
                self.incomplete("DOM_CLEANUP_UNCONFIRMED")
            if safe["truncated"]:
                self.incomplete("DOM_EVENT_LIMIT")
            if safe["failed"]:
                self.incomplete("DOM_OBSERVER_FAILED")
        except BaseException:
            self.incomplete("DOM_CLEANUP_UNAVAILABLE")
        self.record["originalBodyOutcome"] = self.body_outcome
        try:
            self._check_requests()
        except BaseException:
            self.incomplete("SERIALIZED_REQUEST_SEQUENCE_UNCONFIRMED")
        self.record["status"] = "INCOMPLETE" if self.record["incomplete"] else "OBSERVED"

    def _check_requests(self):
        # These are serialized HTTP boundaries. Selenium may raise after an
        # HTTP return. Partial/unsupported observation never means success.
        events = self.record["commands"]
        if len(events) not in (6, 8):
            raise ValueError()
        kinds = ["CLEAR", "SEND_KEYS", "GET_VALUE"] + (["GET_VALUE_FALLBACK"] if len(events) == 8 else [])
        for index, kind in enumerate(kinds):
            call, end = events[index * 2:index * 2 + 2]
            if call["kind"] != kind or call["boundary"] != "CALL" or end["kind"] != kind \
                    or end["boundary"] not in ("RETURN", "RAISED"):
                raise ValueError()
            if index < 2 and end["boundary"] != "RETURN":
                raise ValueError()
        if events[-1].get("resultObservation") != "INSPECTED":
            self.incomplete("PROPERTY_VALUE_UNOBSERVED")


@contextmanager
def observe_callback_username_fill(test, selector, value, element):
    eligible = getattr(test, "product_id", None) == "callback" and selector == "#username" \
        and getattr(test, "_testMethodName", None) in METHODS and type(value) is str \
        and re.fullmatch(r"safari-callback-[123]@example\.test", value) \
        and value == getattr(test, "username", None) and not getattr(test, "_callback_username_observed", False)
    if not eligible:
        yield
        return
    record = {"kind": "callback-username-observation", "format": FORMAT, "status": "INCOMPLETE",
        "productTestCredit": 0, "countedAsProductEvidence": False, "maximumEvents": MAX_EVENTS,
        "maximumCommandEvents": MAX_COMMAND_EVENTS, "commands": [], "commandEventsTruncated": False,
        "commandBoundaryScope": "SERIALIZED_HTTP_REQUEST", "commandClock": "PYTHON_MONOTONIC_RELATIVE",
        "maximumElapsedMs": MAX_ELAPSED_MS, "clocksShared": False, "originalBodyOutcome": "UNOBSERVED",
        "commandObserver": "UNAVAILABLE", "commandCleanup": "UNCONFIRMED", "dom": {"status": "UNAVAILABLE"},
        "incomplete": False, "incompleteReasons": [], "rawTextRecorded": False,
        "passwordObserved": False, "originalActionsRepeated": False,
        "passingObservationDoesNotEstablishRepair": True}
    try:
        test._callback_username_observed = True
        test.input_evidence.append(record)
        observer = UsernameObservation(test, element, value, record)
    except BaseException:
        try:
            record["incomplete"] = True
            record["incompleteReasons"].append("OBSERVER_SETUP_UNAVAILABLE")
        except BaseException:
            pass
        yield
        return
    try:
        observer.start()
    except BaseException:
        observer.incomplete("OBSERVER_SETUP_FAILED")
    try:
        yield
    except BaseException:
        observer.body_outcome = "RAISED"
        raise
    else:
        observer.body_outcome = "RETURNED"
    finally:
        try:
            observer.close()
        except BaseException:
            observer.incomplete("OBSERVER_CLOSE_FAILED")
