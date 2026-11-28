"""Bounded passive metadata for the existing selected-product login helper.

No browser actions, request interception, body/header reads, timers or assertions
are added here. Event times describe when this Python client receives an event.
Two stages copy cached relative Request.timing fields for the first login POST
and workspace GET. Neither clock measures server admission or auth work.
"""

from contextlib import contextmanager
from functools import wraps
import math
import time


KIND = "selected-login-passive-timeline"
MAX_OBSERVATIONS = 3
MAX_EVENTS = 32
MAX_REQUESTS = 16
MAX_ELAPSED_MS = 60000
TIMING_FIELDS = ("domainLookupStart", "domainLookupEnd", "connectStart",
                 "secureConnectionStart", "connectEnd", "requestStart",
                 "responseStart", "responseEnd")
_TIMING_TARGETS = frozenset({"login_post", "workspace_document"})
_TIMING_STAGES = {"response_headers": "headers", "request_finished": "finished"}
_TIMING_REASONS = frozenset({"read_failed", "invalid_schema", "missing_fields",
                            "invalid_fields", "time_order", "repeated_target",
                            "repeated_stage", "stage_unobserved", "observer_error"})
_TIMING_PAIRS = (("domainLookupStart", "domainLookupEnd"),
                 ("connectStart", "connectEnd"),
                 ("connectStart", "secureConnectionStart"),
                 ("secureConnectionStart", "connectEnd"),
                 ("connectEnd", "requestStart"),
                 ("requestStart", "responseStart"),
                 ("responseStart", "responseEnd"))
_EVENTS = frozenset({"observation_started", "request", "route_enter",
                     "route_return", "route_raised", "response_headers",
                     "request_finished", "request_failed",
                     "main_frame_navigation", "observation_ended",
                     "submit_action_enter", "submit_action_return", "submit_action_raised",
                     "url_assertion_enter", "url_assertion_return", "url_assertion_raised"})
_TARGETS = frozenset({"login_document", "login_post", "workspace_document"})
_REASONS = frozenset({"observer_error", "invalid_configuration", "clock_unavailable",
                      "clock_order", "elapsed_limit", "event_limit", "request_limit",
                      "observation_limit", "nested_observation", "listener_attach_failed",
                      "listener_detach_failed", "event_read_failed", "invalid_status",
                      "request_in_flight_at_stop", "request_event_missing",
                      "unobserved_main_frame_target"})


def _timing_snapshot(request):
    """Copy eight cached fields. No RPC, epoch, unknown keys or mutable alias."""
    try:
        raw = request.timing
    except Exception:
        return {"status": "UNAVAILABLE", "reason": "read_failed"}, ["read_failed"]
    if type(raw) is not dict:
        return {"status": "UNAVAILABLE", "reason": "invalid_schema"}, ["invalid_schema"]
    values, observed, missing, invalid = {}, {}, [], []
    for field in TIMING_FIELDS:
        if field not in raw:
            values[field] = None
            missing.append(field)
            continue
        value = raw[field]
        if (type(value) not in (int, float)
                or not (value == -1 or 0 <= value <= MAX_ELAPSED_MS)
                or not math.isfinite(value)):
            values[field] = None
            invalid.append(field)
            continue
        values[field] = round(value, 3)
        if value >= 0:
            observed[field] = value
    pairs = [(observed[left], observed[right]) for left, right in _TIMING_PAIRS
             if left in observed and right in observed]
    inverted = any(left > right for left, right in pairs)
    order = ("INCONSISTENT" if inverted else "CONSISTENT" if pairs else "UNESTABLISHED")
    reasons = (["missing_fields"] if missing else []) + (["invalid_fields"] if invalid else [])
    if inverted:
        reasons.append("time_order")
    return {"status": "PARTIAL" if reasons else "CAPTURED", "valuesMs": values,
            "missingFields": missing, "invalidFields": invalid, "order": order}, reasons


class LoginTimeline:
    def __init__(self, page, origin, product, home, record, clock=time.monotonic):
        self.page = page
        self.record = record
        self.clock = clock
        self.active = False
        self.listeners = []
        self.requests = []
        self.timing_targets = set()
        self.timing = {"status": "NOT_OBSERVED", "requests": [], "omittedRequests": 0,
                       "incomplete": False, "incompleteReasons": []}
        self.record["resourceTiming"] = self.timing
        self.started = None
        self.last_ms = 0
        self.allowed = {}
        homes = {"callback": "/", "spreadsheet": "/panels"}
        if (type(origin) is not str or len(origin) > 100
                or not origin.startswith("http://127.0.0.1:")
                or not origin.removeprefix("http://127.0.0.1:").isascii()
                or not origin.removeprefix("http://127.0.0.1:").isdigit()
                or not 0 < int(origin.removeprefix("http://127.0.0.1:")) <= 65535
                or type(product) is not str or product not in homes or home != homes[product]):
            self.flag("invalid_configuration")
        else:
            self.allowed = {("GET", origin + "/login"): "login_document",
                            ("POST", origin + "/api/login"): "login_post",
                            ("GET", origin + home): "workspace_document"}

    def flag(self, reason):
        reason = reason if reason in _REASONS else "observer_error"
        self.record["incomplete"] = True
        if reason not in self.record["incompleteReasons"]:
            self.record["incompleteReasons"].append(reason)

    def flag_timing(self, reason):
        reason = reason if reason in _TIMING_REASONS else "observer_error"
        self.timing["incomplete"] = True
        self.timing["status"] = "INCOMPLETE"
        if reason not in self.timing["incompleteReasons"]:
            self.timing["incompleteReasons"].append(reason)

    def capture_timing(self, row, event):
        stage = _TIMING_STAGES.get(event)
        selected = row.get("timing")
        if stage is None or selected is None:
            return
        if selected[stage]["status"] != "NOT_OBSERVED":
            self.flag_timing("repeated_stage")
            return
        # Consume this observed stage before any cache copy can fail. A later
        # duplicate callback must not retry it or relabel it as unobserved.
        selected[stage] = {"status": "UNAVAILABLE", "reason": "observer_error"}
        snapshot, reasons = _timing_snapshot(row["request"])
        selected[stage] = snapshot
        for reason in reasons:
            self.flag_timing(reason)
        if not self.timing["incomplete"]:
            self.timing["status"] = "CAPTURED"

    def elapsed(self):
        try:
            now = self.clock()
            if type(now) not in (int, float) or not math.isfinite(now):
                raise ValueError
            if self.started is None:
                self.started = now
            value = (now - self.started) * 1000
            if value > MAX_ELAPSED_MS:
                self.flag("elapsed_limit")
                value = MAX_ELAPSED_MS
            value = round(value, 3)
            if value < self.last_ms:
                self.flag("clock_order")
                value = self.last_ms
            self.last_ms = value
        except Exception:
            self.flag("clock_unavailable")
        return self.last_ms

    def emit(self, event, target=None, status=None):
        if not self.active:
            return
        if event not in _EVENTS or (target is not None and target not in _TARGETS):
            self.flag("observer_error")
            return
        if len(self.record["events"]) >= MAX_EVENTS:
            self.flag("event_limit")
            return
        row = {"event": event, "elapsedMs": self.elapsed()}
        if target is not None:
            row["target"] = target
        if status is not None:
            if type(status) is int and 100 <= status <= 599:
                row["status"] = status
            else:
                self.flag("invalid_status")
        self.record["events"].append(row)

    def track(self, request):
        for row in self.requests:
            if row["request"] is request:
                return row
        target = self.allowed.get((request.method, request.url))
        if target is None:
            return None
        if len(self.requests) >= MAX_REQUESTS:
            self.flag("request_limit")
            return None
        row = {"request": request, "target": target, "issued": False, "done": False}
        if target in _TIMING_TARGETS:
            if target in self.timing_targets:
                self.timing["omittedRequests"] += 1
                self.flag_timing("repeated_target")
            else:
                self.timing_targets.add(target)
                selected = {"target": target, "requestOrdinal": len(self.requests) + 1,
                            "headers": {"status": "NOT_OBSERVED"},
                            "finished": {"status": "NOT_OBSERVED"}}
                self.timing["requests"].append(selected)
                row["timing"] = selected
        self.requests.append(row)
        return row

    def receive(self, event, value):
        if not self.active:
            return
        try:
            if event == "main_frame_navigation":
                if value is not self.page.main_frame:
                    return
                target = self.allowed.get(("GET", value.url))
                if target not in ("login_document", "workspace_document"):
                    self.flag("unobserved_main_frame_target")
                    return
                self.emit(event, target)
                return
            request = value.request if event == "response_headers" else value
            row = self.track(request)
            if row is None:
                return
            if event == "request":
                row["issued"] = True
            elif event in ("request_finished", "request_failed"):
                row["done"] = True
            status = value.status if event == "response_headers" else None
            if event == "response_headers" and status is None:
                self.flag("invalid_status")
            self.emit(event, row["target"], status)
            # The event callback timestamp stays before this cache-only copy.
            # Duplicate stages cannot overwrite an earlier immutable snapshot.
            try:
                self.capture_timing(row, event)
            except Exception:
                self.flag_timing("observer_error")
        except Exception:
            self.flag("event_read_failed")

    def route(self, event, route):
        if not self.active:
            return
        try:
            row = self.track(route.request)
            if row is not None:
                self.emit(event, row["target"])
        except Exception:
            self.flag("event_read_failed")

    def start(self):
        self.active = True
        self.emit("observation_started")
        for native, label in (("request", "request"), ("response", "response_headers"),
                              ("requestfinished", "request_finished"),
                              ("requestfailed", "request_failed"),
                              ("framenavigated", "main_frame_navigation")):
            callback = lambda value, event=label: self.receive(event, value)
            # Retain the pair before registration so a partially failing on()
            # still gets a best-effort removal of this observer's own callback.
            self.listeners.append((native, callback))
            try:
                self.page.on(native, callback)
            except Exception:
                self.flag("listener_attach_failed")

    def close(self):
        try:
            if any(not row["done"] for row in self.requests):
                self.flag("request_in_flight_at_stop")
            if any(not row["issued"] for row in self.requests):
                self.flag("request_event_missing")
            for selected in self.timing["requests"]:
                if any(selected[stage]["status"] == "NOT_OBSERVED" for stage in ("headers", "finished")):
                    self.flag_timing("stage_unobserved")
            self.emit("observation_ended")
        finally:
            self.active = False
            for event, callback in self.listeners:
                try:
                    self.page.remove_listener(event, callback)
                except Exception:
                    self.flag("listener_detach_failed")
            self.listeners.clear()
            self.requests.clear()
            self.timing_targets.clear()


def _begin(test):
    observer = None
    record = None
    try:
        current = getattr(test, "_selected_login_observer", None)
        if current is not None:
            current.flag("nested_observation")
            return None
        evidence = getattr(test, "interaction_evidence", None)
        if evidence is None:
            evidence = []
            test.interaction_evidence = evidence
        if type(evidence) is not list:
            return None
        owned = [row for row in evidence if type(row) is dict and row.get("kind") == KIND]
        if len(owned) >= MAX_OBSERVATIONS:
            owned[-1]["incomplete"] = True
            if "observation_limit" not in owned[-1]["incompleteReasons"]:
                owned[-1]["incompleteReasons"].append("observation_limit")
            return None
        record = {"kind": KIND, "events": [], "incomplete": False, "incompleteReasons": []}
        evidence.append(record)
        observer = LoginTimeline(test.page, test.origin, test.product_id, test.home_path, record)
        test._selected_login_observer = observer
        observer.start()
        return observer
    except Exception:
        if record is not None:
            record["incomplete"] = True
            record["incompleteReasons"].append("observer_error")
        if observer is not None:
            return observer
        return None


def _end(test, observer):
    if observer is None:
        return
    try:
        observer.close()
    except Exception:
        observer.active = False
        observer.flag("observer_error")
    finally:
        try:
            if getattr(test, "_selected_login_observer", None) is observer:
                test._selected_login_observer = None
        except Exception:
            pass


def observe_selected_login(method):
    @wraps(method)
    def observed(test, *args, **kwargs):
        observer = None
        try:
            observer = _begin(test)
        except Exception:
            pass
        try:
            return method(test, *args, **kwargs)
        finally:
            try:
                _end(test, observer)
            except Exception:
                pass
    return observed


def _mark_boundary(test, event):
    observer = None
    try:
        observer = getattr(test, "_selected_login_observer", None)
        if observer is not None:
            observer.emit(event)
    except Exception:
        try:
            if observer is not None:
                observer.flag("observer_error")
        except Exception:
            pass


@contextmanager
def observe_login_boundary(test, boundary):
    """Mark Python API call boundaries, without timing the native operation."""
    labels = {
        "submit_action": ("submit_action_enter", "submit_action_return", "submit_action_raised"),
        "url_assertion": ("url_assertion_enter", "url_assertion_return", "url_assertion_raised"),
    }
    events = labels.get(boundary) if type(boundary) is str else None
    if events is not None:
        _mark_boundary(test, events[0])
    try:
        yield
    except BaseException:
        if events is not None:
            _mark_boundary(test, events[2])
        raise
    else:
        if events is not None:
            _mark_boundary(test, events[1])


@contextmanager
def observe_login_route(test, route):
    observer = None
    try:
        observer = getattr(test, "_selected_login_observer", None)
        if observer is not None:
            observer.route("route_enter", route)
    except Exception:
        observer = None
    try:
        yield
    except BaseException:
        try:
            if observer is not None:
                observer.route("route_raised", route)
        except Exception:
            pass
        raise
    else:
        try:
            if observer is not None:
                observer.route("route_return", route)
        except Exception:
            pass
