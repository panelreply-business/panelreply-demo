"""Uncredited false/true strict-file comparison after finalized Safari evidence.

Each setting owns a separate native session and the same below-fold enabled
input layout. Only an exact returned boolean capability permits selection.
The existing native file-read script makes one read, with no File/Blob
injection, application request, input fallback, or permission change.

W3C WebDriver, 2026-11-26, Element Send Keys defines the interaction checks.
It does not define this capability as a sandbox permission or file grant.
"""

import math
from pathlib import Path
import re

from safari_fixture_observer import MAX_BYTES, observe_fixture
from safari_native_file_probe import (
    LOST_SESSION_ERRORS, MAX_EVENTS, PAGE_TIMEOUT_SECONDS, PROBE_CLEANUP_SCRIPT,
    PROBE_INPUT_ID, PROBE_READ_SCRIPT, PROBE_SETUP_SCRIPT, READ_TIMEOUT_MS,
    SCRIPT_TIMEOUT_SECONDS, _error_fields, _fixture_fields, _mode_record,
    _native_identity, _safe_browser_observation,
)


STRICT_VALUES = (False, True)
MAX_GEOMETRY = 100000

STRICT_LAYOUT_SCRIPT = """
const state = window.__panelreplyNativeFileProbe;
if (location.href !== 'about:blank' || !state || !state.input ||
    state.input.disabled || state.input.files.length !== 0 ||
    !Number.isFinite(window.innerHeight) || window.innerHeight < 1 || window.innerHeight > 10000)
    return {status:'UNAVAILABLE'};
const spacer = document.createElement('div');
spacer.style.height = String(window.innerHeight + 128) + 'px';
state.input.style.display = 'block';
state.input.style.width = '240px';
state.input.style.height = '32px';
document.body.insertBefore(spacer, state.input);
state.strictProbeSpacer = spacer;
return {status:'PREPARED'};
"""

STRICT_GEOMETRY_SCRIPT = """
const state = window.__panelreplyNativeFileProbe;
if (location.href !== 'about:blank' || !state || !state.input) return {status:'UNAVAILABLE'};
const input = state.input, rect = input.getBoundingClientRect(), height = window.innerHeight;
return {status:'OBSERVED', disabled:input.disabled, focused:document.activeElement === input,
    belowFold:rect.top >= height, inViewport:rect.top >= 0 && rect.bottom <= height,
    inputTop:rect.top, inputBottom:rect.bottom, inputHeight:rect.height,
    viewportHeight:height, scrollY:window.scrollY};
"""

STRICT_CLEANUP_SCRIPT = """
const strictState = window.__panelreplyNativeFileProbe;
if (strictState && strictState.strictProbeSpacer) strictState.strictProbeSpacer.remove();
""" + PROBE_CLEANUP_SCRIPT


def _geometry(value):
    if not isinstance(value, dict) or value.get("status") != "OBSERVED":
        raise ValueError()
    result = {"status": "OBSERVED"}
    for key in ("disabled", "focused", "belowFold", "inViewport"):
        if type(value.get(key)) is not bool:
            raise ValueError()
        result[key] = value[key]
    for key in ("inputTop", "inputBottom", "inputHeight", "viewportHeight", "scrollY"):
        number = value.get(key)
        if type(number) not in (int, float) or not math.isfinite(number) or abs(number) > MAX_GEOMETRY:
            raise ValueError()
        result[key] = number
    if result["inputHeight"] <= 0 or result["viewportHeight"] <= 0 \
            or result["inputBottom"] <= result["inputTop"] \
            or result["belowFold"] != (result["inputTop"] >= result["viewportHeight"]) \
            or result["inViewport"] != (result["inputTop"] >= 0 and result["inputBottom"] <= result["viewportHeight"]):
        raise ValueError()
    return result


def _capability(native, requested):
    sent = native.evidence.get("requestedCapabilities")
    request_confirmed = isinstance(sent, dict) and type(sent.get("strictFileInteractability")) is bool \
        and sent["strictFileInteractability"] is requested
    returned = native.driver.capabilities
    present = isinstance(returned, dict) and "strictFileInteractability" in returned
    value = returned.get("strictFileInteractability") if present else None
    result = {"name": "strictFileInteractability", "requested": requested,
              "requestConfirmed": request_confirmed, "returned": value if type(value) is bool else None,
              "returnedType": "BOOLEAN" if type(value) is bool else "OTHER" if present else "MISSING",
              "status": "INCONCLUSIVE"}
    if not request_confirmed:
        result["reason"] = "REQUEST_NOT_CONFIRMED"
    elif not present:
        result["reason"] = "CAPABILITY_OMITTED"
    elif type(value) is not bool:
        result["reason"] = "CAPABILITY_TYPE_MISMATCH"
    elif value is not requested:
        result["reason"] = "CAPABILITY_VALUE_MISMATCH"
    else:
        result["status"] = "ACCEPTED"
    return result


def _input_record():
    result = _mode_record("enabled")
    result.pop("mode")
    result.update({"beforeSelection": None, "afterSelection": None})
    return result


def _run_input(driver, filename, fixture_bytes):
    result = _input_record()
    stage, prepared, lost = "setup", False, False
    try:
        driver.get("about:blank")
        prepared = True
        setup = driver.execute_script(PROBE_SETUP_SCRIPT)
        if not isinstance(setup, dict) or setup.get("status") != "PREPARED" \
                or setup.get("disabled") is not False or type(setup.get("fileCount")) is not int or setup["fileCount"] != 0:
            raise ValueError()
        layout = driver.execute_script(STRICT_LAYOUT_SCRIPT)
        if not isinstance(layout, dict) or layout.get("status") != "PREPARED":
            raise ValueError()
        result["beforeSelection"] = _geometry(driver.execute_script(STRICT_GEOMETRY_SCRIPT))
        if result["beforeSelection"]["belowFold"] is not True or result["beforeSelection"]["disabled"] \
                or result["beforeSelection"]["focused"] or result["beforeSelection"]["scrollY"] != 0:
            raise ValueError()
        result["setup"] = {"status": "PREPARED", "disabledAtSelection": False}
        stage = "selection"
        driver.find_element("id", PROBE_INPUT_ID).send_keys(str(filename))
        result["selection"]["status"] = "COMMAND_COMPLETED"
        result["afterSelection"] = _geometry(driver.execute_script(STRICT_GEOMETRY_SCRIPT))
        if result["afterSelection"]["disabled"]:
            raise ValueError()
        stage = "read"
        value = driver.execute_async_script(PROBE_READ_SCRIPT, "enabled", READ_TIMEOUT_MS)
        result["selection"], result["read"] = _safe_browser_observation(value, fixture_bytes)
    except Exception as error:
        result[stage] = {**result[stage], "status": "UNAVAILABLE", "error": _error_fields(error)}
        if stage == "read" and type(error).__name__ == "TimeoutException":
            result["read"]["timeout"] = {"status": "DRIVER_SCRIPT_LIMIT", "milliseconds": SCRIPT_TIMEOUT_SECONDS * 1000}
        lost = type(error).__name__ in LOST_SESSION_ERRORS
    finally:
        if prepared and not lost:
            try:
                cleanup = driver.execute_script(STRICT_CLEANUP_SCRIPT)
                if not isinstance(cleanup, dict) or cleanup.get("status") != "REMOVED":
                    raise ValueError()
                result["cleanup"] = {"status": "REMOVED"}
            except Exception as error:
                result["cleanup"] = {"status": "UNAVAILABLE", "error": _error_fields(error)}
        elif lost:
            result["cleanup"] = {"status": "NOT_RUN", "reason": "SESSION_UNAVAILABLE"}
    return result


def _session_record(requested):
    return {"requestedStrictFileInteractability": requested,
            "capability": {"status": "NOT_RUN", "requested": requested},
            "session": {key: {"status": "NOT_RUN"} for key in ("start", "configuration", "identity", "cleanup")},
            "nativeIdentity": None, "sessionSha256": None, "input": _input_record()}


def _run_session(native_factory, requested, filename, fixture_bytes):
    result = _session_record(requested)
    native, stage = None, "start"
    try:
        native = native_factory(strict_file_interactability=requested)
        native.start()
        result["session"]["start"] = {"status": "STARTED"}
        stage = "configuration"
        result["capability"] = _capability(native, requested)
        if result["capability"]["status"] == "ACCEPTED":
            native.driver.set_script_timeout(SCRIPT_TIMEOUT_SECONDS)
            native.driver.set_page_load_timeout(PAGE_TIMEOUT_SECONDS)
            result["session"]["configuration"] = {"status": "CONFIGURED"}
            result["input"] = _run_input(native.driver, filename, fixture_bytes)
    except Exception as error:
        result["session"][stage] = {"status": "UNAVAILABLE", "error": _error_fields(error)}
    finally:
        if native is not None:
            try:
                native.finish_observation()
                result["nativeIdentity"] = _native_identity(native)
                fingerprint = native.evidence.get("sessionSha256")
                if isinstance(fingerprint, str) and re.fullmatch(r"[0-9a-f]{64}", fingerprint):
                    result["sessionSha256"] = fingerprint
                identity = result["nativeIdentity"]
                complete = identity["state"] == "OBSERVED" and identity["stable"] \
                    and identity["before"] == identity["after"] and result["sessionSha256"] is not None \
                    and all(isinstance(fields, dict) and all(isinstance(value, str) for value in fields.values())
                            for fields in identity["before"].values())
                result["session"]["identity"] = {"status": "OBSERVED" if complete else "UNAVAILABLE"}
            except Exception as error:
                result["session"]["identity"] = {"status": "UNAVAILABLE", "error": _error_fields(error)}
            try:
                native.close()
                result["session"]["cleanup"] = {"status": "CLOSED"}
            except Exception as error:
                result["session"]["cleanup"] = {"status": "UNAVAILABLE", "error": _error_fields(error)}
    return result


def _comparison(result):
    sessions = result["sessions"]
    comparison = {"status": "INCONCLUSIVE", "outcome": None, "sameNativeIdentity": False,
                  "separateNativeSessions": False, "strictInteractionObserved": False}
    if not result["fixture"]["stable"]:
        return {**comparison, "reason": "FIXTURE_UNCONFIRMED"}
    if any(item["capability"]["status"] != "ACCEPTED" for item in sessions):
        return {**comparison, "reason": "CAPABILITY_UNCONFIRMED"}
    if any(item["session"]["identity"]["status"] != "OBSERVED" for item in sessions):
        return {**comparison, "reason": "NATIVE_IDENTITY_UNCONFIRMED"}
    comparison["sameNativeIdentity"] = sessions[0]["nativeIdentity"]["before"] == sessions[1]["nativeIdentity"]["before"]
    comparison["separateNativeSessions"] = sessions[0]["sessionSha256"] != sessions[1]["sessionSha256"]
    if not comparison["sameNativeIdentity"] or not comparison["separateNativeSessions"]:
        return {**comparison, "reason": "NATIVE_SESSION_COMPARISON_UNCONFIRMED"}
    if any(item["session"]["cleanup"]["status"] != "CLOSED" or item["input"]["cleanup"]["status"] != "REMOVED"
           for item in sessions):
        return {**comparison, "reason": "CLEANUP_UNCONFIRMED"}
    before = [item["input"]["beforeSelection"] for item in sessions]
    if before[0] is None or before[0] != before[1] or any(item["input"]["setup"]["status"] != "PREPARED" for item in sessions):
        return {**comparison, "reason": "IDENTICAL_LAYOUT_UNCONFIRMED"}
    after = sessions[1]["input"]["afterSelection"]
    comparison["strictInteractionObserved"] = isinstance(after, dict) and after["focused"] \
        and after["inViewport"] and not after["disabled"] and after["scrollY"] > 0
    if not comparison["strictInteractionObserved"]:
        return {**comparison, "reason": "STRICT_INTERACTION_UNCONFIRMED"}
    for item in sessions:
        selected, read = item["input"]["selection"], item["input"]["read"]
        if selected["status"] != "OBSERVED" or selected["fileCount"] != 1 or selected["matchesFixtureBytes"] is not True \
                or any(selected[key] != 1 for key in ("inputEvents", "changeEvents", "trustedInputEvents", "trustedChangeEvents")) \
                or selected["untrustedEvents"] != 0 or selected["eventOverflow"]:
            return {**comparison, "reason": "NATIVE_SELECTION_UNCONFIRMED"}
        if read["calls"] != 1 or read["status"] not in {"RESOLVED", "REJECTED", "THREW"} \
                or read["timeout"]["status"] != "NOT_OCCURRED" \
                or any(read[key] is not False for key in ("disabledAtStart", "disabledImmediatelyAfterCall", "disabledAfterModeAction")) \
                or (read["status"] in {"REJECTED", "THREW"} and not isinstance(read["error"], dict)) \
                or (read["status"] == "RESOLVED" and (read["matchesSelectedBytes"] is not True or read["bytesRead"] != result["fixture"]["before"]["bytesRead"])):
            return {**comparison, "reason": "NATIVE_READ_UNCONFIRMED"}
    resolved = [item["input"]["read"]["status"] == "RESOLVED" for item in sessions]
    comparison.update({"status": "COMPARABLE", "outcome": "BOTH_RESOLVED" if all(resolved) else "BOTH_FAILED" if not any(resolved)
                       else "STRICT_ONLY_RESOLVED" if resolved[1] else "NONSTRICT_ONLY_RESOLVED"})
    return comparison


def run_strict_file_probe(native_factory, fixture_path):
    result = {"format": "panelreply-native-strict-file-probe-v1", "status": "INCONCLUSIVE", "productTestCredit": 0,
              "scope": "separate sequential about:blank sessions with explicit false and true capabilities",
              "fileContentRecorded": False, "errorMessagesRecorded": False, "pathsRecorded": False,
              "limits": {"sessions": 2, "readsPerSession": 1, "readMilliseconds": READ_TIMEOUT_MS,
                         "scriptSeconds": SCRIPT_TIMEOUT_SECONDS, "pageLoadSeconds": PAGE_TIMEOUT_SECONDS,
                         "eventRecordsPerSession": MAX_EVENTS, "fixtureBytes": MAX_BYTES, "geometryMagnitude": MAX_GEOMETRY},
              "fixture": {"before": None, "after": None, "stable": False},
              "sessions": [_session_record(value) for value in STRICT_VALUES],
              "limitations": ["No product test or release credit.",
                              "The capability controls interaction checks, not OS permissions or sandbox grants.",
                              "The identical synthetic layout differs from the product origin, layout and session.",
                              "A differing read outcome does not alone identify a SafariDriver or OS defect."]}
    filename, before = None, None
    try:
        filename = Path(fixture_path).absolute()
        before = observe_fixture(filename)
        result["fixture"]["before"] = _fixture_fields(before)
        if result["fixture"]["before"]["status"] == "READ" and result["fixture"]["before"]["stableIdentityAndMetadata"]:
            for index, requested in enumerate(STRICT_VALUES):
                if index and result["sessions"][index - 1]["session"]["cleanup"]["status"] != "CLOSED":
                    result["sessions"][index]["session"]["start"] = {"status": "NOT_RUN", "reason": "PREVIOUS_SESSION_CLEANUP_UNCONFIRMED"}
                    break
                result["sessions"][index] = _run_session(native_factory, requested, filename,
                                                        result["fixture"]["before"]["bytesRead"])
    except Exception as error:
        result["error"] = _error_fields(error)
    finally:
        if filename is not None:
            try:
                after = observe_fixture(filename)
                result["fixture"]["after"] = _fixture_fields(after)
                result["fixture"]["stable"] = isinstance(before, dict) \
                    and result["fixture"]["before"] == result["fixture"]["after"] \
                    and result["fixture"]["after"]["status"] == "READ" \
                    and before.get("pathBefore") == after.get("pathAfter")
            except Exception as error:
                result["fixture"]["after"] = {"status": "UNAVAILABLE", "error": _error_fields(error)}
    result["comparison"] = _comparison(result)
    result["status"] = "OBSERVED" if result["comparison"]["status"] == "COMPARABLE" else "INCONCLUSIVE"
    return result
