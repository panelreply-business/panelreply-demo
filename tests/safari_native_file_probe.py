"""Uncredited native File observations in a separate, disposable Safari session.

The caller finalizes the six product journeys before using this helper. Each
mode selects the same existing synthetic fixture through native send_keys on
an enabled input in a fresh about:blank document. Only the input's disabled
state changes around one File.arrayBuffer call. No product request, injected
File or Blob, replacement read, file write, or permission change is involved.

These observations cannot establish a product pass or identify an OS cause.
An about:blank session has a different origin and context from the product.
"""

from pathlib import Path
import re

from safari_fixture_observer import MAX_BYTES, observe_fixture


MODES = ("enabled", "disabled-before-read", "read-start-then-disable")
PROBE_INPUT_ID = "panelreply-native-file-probe"
READ_TIMEOUT_MS = 4000
SCRIPT_TIMEOUT_SECONDS = 5
PAGE_TIMEOUT_SECONDS = 5
MAX_EVENTS = 8
ERROR_NAMES = frozenset((
    "Error", "TypeError", "RangeError", "ReferenceError", "SyntaxError",
    "NotReadableError", "NotFoundError", "InvalidStateError", "AbortError",
    "SecurityError", "NotSupportedError", "UnknownError", "OperationError",
    "DataError", "QuotaExceededError", "TimeoutError", "OtherError",
    "RuntimeError", "ValueError", "AttributeError", "KeyError", "OSError",
    "FileNotFoundError", "PermissionError", "IsADirectoryError",
    "TimeoutException", "WebDriverException", "JavascriptException",
    "InvalidSessionIdException", "NoSuchWindowException", "NoSuchElementException",
    "StaleElementReferenceException", "InvalidElementStateException",
    "ElementNotInteractableException", "InvalidArgumentException",
    "SessionNotCreatedException", "NoSuchDriverException", "SafariUnavailable",
    "ConnectionRefusedError", "ConnectionResetError", "BrokenPipeError",
    "MaxRetryError", "ProtocolError", "ReadTimeoutError",
))
LOST_SESSION_ERRORS = frozenset((
    "InvalidSessionIdException", "NoSuchWindowException", "SessionNotCreatedException",
    "NoSuchDriverException", "ConnectionRefusedError", "ConnectionResetError",
    "BrokenPipeError", "MaxRetryError", "ProtocolError", "ReadTimeoutError",
))


PROBE_SETUP_SCRIPT = """
if (location.href !== 'about:blank') return {status:'UNAVAILABLE'};
const input = document.createElement('input');
input.type = 'file';
input.id = 'panelreply-native-file-probe';
input.accept = 'image/png,image/jpeg';
input.disabled = false;
const state = {input, inputEvents:0, changeEvents:0, trustedInputEvents:0,
    trustedChangeEvents:0, untrustedEvents:0, eventOverflow:false, eventCount:0};
const record = event => {
    if (state.eventCount >= 8) { state.eventOverflow = true; return; }
    state.eventCount += 1;
    if (event.type === 'input') {
        state.inputEvents += 1;
        if (event.isTrusted === true) state.trustedInputEvents += 1;
    } else if (event.type === 'change') {
        state.changeEvents += 1;
        if (event.isTrusted === true) state.trustedChangeEvents += 1;
    }
    if (event.isTrusted !== true) state.untrustedEvents += 1;
};
state.record = record;
input.addEventListener('input', record);
input.addEventListener('change', record);
document.body.appendChild(input);
window.__panelreplyNativeFileProbe = state;
return {status:'PREPARED', disabled:input.disabled, fileCount:input.files.length};
"""


PROBE_READ_SCRIPT = """
const mode = arguments[0];
const requestedLimit = arguments[1];
const done = arguments[arguments.length - 1];
const limit = Number.isInteger(requestedLimit) && requestedLimit > 0 && requestedLimit <= 4000
    ? requestedLimit : 4000;
const output = {
    selection:{status:'UNAVAILABLE', fileCount:0, bytes:null, inputEvents:0, changeEvents:0,
        trustedInputEvents:0, trustedChangeEvents:0, untrustedEvents:0, eventOverflow:false},
    read:{status:'NOT_RUN', calls:0, disabledAtStart:null, disabledImmediatelyAfterCall:null,
        disabledAfterModeAction:null, bytesRead:null, matchesSelectedBytes:null, error:null,
        timeout:{status:'NOT_OCCURRED', milliseconds:limit}}
};
const names = new Set(['Error','TypeError','RangeError','ReferenceError','SyntaxError',
    'NotReadableError','NotFoundError','InvalidStateError','AbortError','SecurityError',
    'NotSupportedError','UnknownError','OperationError','DataError','QuotaExceededError','TimeoutError']);
const errorFields = error => {
    let name = 'OtherError', code = null;
    try { if (error && names.has(error.name)) name = error.name; } catch (_) {}
    try {
        if (error && Number.isInteger(error.code) && Math.abs(error.code) <= 2147483647)
            code = error.code;
    } catch (_) {}
    return {name,code};
};
let completed = false;
let timer = null;
const finish = () => {
    if (completed) return;
    completed = true;
    if (timer !== null) clearTimeout(timer);
    done(output);
};
try {
    const state = window.__panelreplyNativeFileProbe;
    if (location.href !== 'about:blank' || !state || !state.input ||
        !['enabled','disabled-before-read','read-start-then-disable'].includes(mode)) {
        finish(); return;
    }
    const input = state.input;
    const selection = output.selection;
    for (const key of ['inputEvents','changeEvents','trustedInputEvents','trustedChangeEvents',
        'untrustedEvents','eventOverflow']) selection[key] = state[key];
    selection.fileCount = input.files ? input.files.length : 0;
    if (selection.fileCount !== 1 || input.disabled) { finish(); return; }
    const file = input.files[0];
    if (!Number.isInteger(file.size) || file.size < 1 || file.size > 2097152) {
        finish(); return;
    }
    selection.bytes = file.size;
    selection.status = 'OBSERVED';
    const read = output.read;
    if (mode === 'disabled-before-read') input.disabled = true;
    read.disabledAtStart = input.disabled;
    read.status = 'WAITING';
    timer = setTimeout(() => {
        if (completed) return;
        read.status = 'TIMED_OUT';
        read.timeout.status = 'READ_TIME_LIMIT';
        finish();
    }, limit);
    let pending, thrown = false, originalError;
    try {
        read.calls = 1;
        pending = file.arrayBuffer();
    } catch (error) { thrown = true; originalError = error; }
    read.disabledImmediatelyAfterCall = input.disabled;
    if (mode === 'read-start-then-disable') input.disabled = true;
    read.disabledAfterModeAction = input.disabled;
    if (thrown) {
        read.status = 'THREW'; read.error = errorFields(originalError); finish(); return;
    }
    Promise.prototype.then.call(pending, buffer => {
        if (completed) return;
        try {
            if (!(buffer instanceof ArrayBuffer) || !Number.isInteger(buffer.byteLength) ||
                buffer.byteLength > 2097152) {
                read.status = 'OBSERVATION_ERROR';
            } else {
                read.status = 'RESOLVED';
                read.bytesRead = buffer.byteLength;
                read.matchesSelectedBytes = buffer.byteLength === selection.bytes;
            }
        } catch (error) { read.status = 'OBSERVATION_ERROR'; read.error = errorFields(error); }
        finish();
    }, error => {
        if (completed) return;
        read.status = 'REJECTED'; read.error = errorFields(error); finish();
    });
} catch (error) {
    output.read.status = 'OBSERVATION_ERROR';
    output.read.error = errorFields(error);
    finish();
}
"""


PROBE_CLEANUP_SCRIPT = """
const state = window.__panelreplyNativeFileProbe;
if (state && state.input) {
    state.input.removeEventListener('input', state.record);
    state.input.removeEventListener('change', state.record);
    state.input.remove();
}
if (!Reflect.deleteProperty(window, '__panelreplyNativeFileProbe')) return {status:'UNAVAILABLE'};
return {status:'REMOVED'};
"""


def _error_fields(error):
    name = type(error).__name__
    number = None
    try:
        number = getattr(error, "errno", None)
    except Exception:
        pass
    return {"name": name if name in ERROR_NAMES else "OtherError",
            "code": number if type(number) is int and abs(number) <= 2147483647 else None}


def _fixture_fields(observation):
    result = {"status": "UNAVAILABLE", "bytesRead": 0, "sha256": None,
              "stableIdentityAndMetadata": False}
    if not isinstance(observation, dict):
        return result
    if observation.get("status") in {"READ", "NOT_READ", "CHANGED", "ERROR"}:
        result["status"] = observation["status"]
    count = observation.get("bytesRead")
    if type(count) is int and 0 <= count <= MAX_BYTES:
        result["bytesRead"] = count
    digest = observation.get("sha256")
    if isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest):
        result["sha256"] = digest
    result["stableIdentityAndMetadata"] = observation.get("stableIdentityAndMetadata") is True
    return result


def _identity_text(value):
    # Versions, hashes, bundle identifiers and OS tokens, never paths or URLs.
    return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9 ._:+()-]{1,160}", value) else None


def _installation_identity(value):
    if not isinstance(value, dict):
        return None
    result = {}
    for category, fields in (
        ("browser", ("bundleIdentifier", "version", "build", "infoPlistSha256", "executableSha256")),
        ("driver", ("version", "sha256")),
        ("host", ("osVersion", "osBuild", "architecture")),
    ):
        entry = value.get(category)
        result[category] = {key: _identity_text(entry.get(key)) for key in fields} if isinstance(entry, dict) else None
    return result


def _native_identity(native):
    evidence = native.evidence
    if not isinstance(evidence, dict):
        raise ValueError()
    session = evidence.get("session")
    observed = {}
    if isinstance(session, dict):
        for key in ("browserName", "browserVersion", "platformName", "safari:platformVersion",
                    "safari:platformBuildVersion", "safari:automationVersion"):
            value = session.get(key)
            if type(value) is int and 0 <= value <= 2147483647:
                observed[key] = value
            elif key in session:
                observed[key] = _identity_text(value)
        if "safari:useSimulator" in session:
            observed["safari:useSimulator"] = session["safari:useSimulator"] if type(session["safari:useSimulator"]) is bool else None
    return {"state": "OBSERVED" if evidence.get("state") == "OBSERVED" else "UNAVAILABLE",
            "before": _installation_identity(evidence.get("before")),
            "after": _installation_identity(evidence.get("after")),
            "stable": evidence.get("stable") is True, "session": observed}


def _mode_record(mode):
    return {"mode": mode, "setup": {"status": "NOT_RUN"},
            "selection": {"status": "NOT_RUN", "fileCount": 0, "bytes": None,
                          "inputEvents": 0, "changeEvents": 0, "trustedInputEvents": 0,
                          "trustedChangeEvents": 0, "untrustedEvents": 0,
                          "eventOverflow": False, "matchesFixtureBytes": None},
            "read": {"status": "NOT_RUN", "calls": 0, "disabledAtStart": None,
                     "disabledImmediatelyAfterCall": None, "disabledAfterModeAction": None,
                     "bytesRead": None, "matchesSelectedBytes": None, "error": None,
                     "timeout": {"status": "NOT_RUN", "milliseconds": READ_TIMEOUT_MS}},
            "cleanup": {"status": "NOT_RUN"}}


def _safe_browser_observation(value, fixture_bytes):
    if not isinstance(value, dict) or not isinstance(value.get("selection"), dict) \
            or not isinstance(value.get("read"), dict):
        raise ValueError()
    selection, read = value["selection"], value["read"]
    if selection.get("status") not in {"OBSERVED", "UNAVAILABLE"} \
            or read.get("status") not in {"NOT_RUN", "RESOLVED", "REJECTED", "THREW", "TIMED_OUT", "OBSERVATION_ERROR"}:
        raise ValueError()
    result = _mode_record("enabled")
    selected, reading = result["selection"], result["read"]
    selected["status"], reading["status"] = selection["status"], read["status"]
    for key in ("fileCount", "inputEvents", "changeEvents", "trustedInputEvents", "trustedChangeEvents", "untrustedEvents"):
        number = selection.get(key)
        if type(number) is not int or not 0 <= number <= MAX_EVENTS:
            raise ValueError()
        selected[key] = number
    for key in ("bytes",):
        number = selection.get(key)
        if number is not None and (type(number) is not int or not 1 <= number <= MAX_BYTES):
            raise ValueError()
        selected[key] = number
    if type(selection.get("eventOverflow")) is not bool:
        raise ValueError()
    selected["eventOverflow"] = selection["eventOverflow"]
    selected["matchesFixtureBytes"] = selected["bytes"] == fixture_bytes if selected["bytes"] is not None else None
    if type(read.get("calls")) is not int or read["calls"] not in (0, 1):
        raise ValueError()
    reading["calls"] = read["calls"]
    for key in ("disabledAtStart", "disabledImmediatelyAfterCall", "disabledAfterModeAction", "matchesSelectedBytes"):
        if read.get(key) is not None and type(read[key]) is not bool:
            raise ValueError()
        reading[key] = read.get(key)
    number = read.get("bytesRead")
    if number is not None and (type(number) is not int or not 0 <= number <= MAX_BYTES):
        raise ValueError()
    reading["bytesRead"] = number
    error = read.get("error")
    if error is not None:
        if not isinstance(error, dict):
            raise ValueError()
        code = error.get("code")
        reading["error"] = {"name": error.get("name") if error.get("name") in ERROR_NAMES else "OtherError",
                            "code": code if type(code) is int and abs(code) <= 2147483647 else None}
    timeout = read.get("timeout")
    if not isinstance(timeout, dict) or timeout.get("status") not in {"NOT_OCCURRED", "READ_TIME_LIMIT"}:
        raise ValueError()
    reading["timeout"] = {"status": timeout["status"], "milliseconds": READ_TIMEOUT_MS}
    return selected, reading


def _run_mode(driver, mode, filename, fixture_bytes):
    result = _mode_record(mode)
    stage = "setup"
    session_lost = False
    prepared = False
    try:
        driver.get("about:blank")
        prepared = True
        setup = driver.execute_script(PROBE_SETUP_SCRIPT)
        if not isinstance(setup, dict) or setup.get("status") != "PREPARED" \
                or setup.get("disabled") is not False or type(setup.get("fileCount")) is not int \
                or setup["fileCount"] != 0:
            raise ValueError()
        result["setup"] = {"status": "PREPARED", "disabledAtSelection": False}
        stage = "selection"
        element = driver.find_element("id", PROBE_INPUT_ID)
        element.send_keys(str(filename))
        result["selection"]["status"] = "COMMAND_COMPLETED"
        stage = "read"
        value = driver.execute_async_script(PROBE_READ_SCRIPT, mode, READ_TIMEOUT_MS)
        result["selection"], result["read"] = _safe_browser_observation(value, fixture_bytes)
    except Exception as error:
        result[stage]["status"] = "UNAVAILABLE"
        result[stage]["error"] = _error_fields(error)
        if stage == "read" and type(error).__name__ == "TimeoutException":
            result["read"]["timeout"] = {"status": "DRIVER_SCRIPT_LIMIT", "milliseconds": SCRIPT_TIMEOUT_SECONDS * 1000}
        session_lost = type(error).__name__ in LOST_SESSION_ERRORS
    finally:
        if prepared and not session_lost:
            try:
                cleanup = driver.execute_script(PROBE_CLEANUP_SCRIPT)
                if not isinstance(cleanup, dict) or cleanup.get("status") != "REMOVED":
                    raise ValueError()
                result["cleanup"] = {"status": "REMOVED"}
            except Exception as error:
                result["cleanup"] = {"status": "UNAVAILABLE", "error": _error_fields(error)}
                session_lost = type(error).__name__ in LOST_SESSION_ERRORS
        elif session_lost:
            result["cleanup"] = {"status": "NOT_RUN", "reason": "SESSION_UNAVAILABLE"}
    return result, session_lost


def run_native_file_probe(native_factory, fixture_path):
    """Return bounded diagnostic observations without throwing into the caller.

    native_factory creates a new NativeSafari instance. This helper owns only
    that instance and never sees the original product session or result data.
    The caller supplies its existing repository fixture, not a selected path.
    """
    result = {"format": "panelreply-native-file-probe-v1", "status": "UNAVAILABLE",
              "scope": "separate about:blank native selection diagnostic", "productTestCredit": 0,
              "fileContentRecorded": False, "errorMessagesRecorded": False, "pathsRecorded": False,
              "limits": {"modes": len(MODES), "readsPerMode": 1, "readMilliseconds": READ_TIMEOUT_MS,
                         "scriptSeconds": SCRIPT_TIMEOUT_SECONDS, "pageLoadSeconds": PAGE_TIMEOUT_SECONDS,
                         "eventRecordsPerMode": MAX_EVENTS, "fixtureBytes": MAX_BYTES},
              "fixture": {"before": None, "after": None, "stable": False},
              "nativeIdentity": None,
              "session": {"start": {"status": "NOT_RUN"}, "configuration": {"status": "NOT_RUN"},
                          "identity": {"status": "NOT_RUN"}, "cleanup": {"status": "NOT_RUN"}},
              "modes": [_mode_record(mode) for mode in MODES],
              "limitations": ["No product test or release credit.",
                              "A separate about:blank session differs from the product origin, layout, input position and session.",
                              "All modes resolving cannot isolate product input disabling or establish product success.",
                              "A failed read does not identify its OS or browser cause."]}
    native = None
    filename = None
    before = None
    stage = "start"
    try:
        filename = Path(fixture_path).absolute()
        before = observe_fixture(filename)
        result["fixture"]["before"] = _fixture_fields(before)
        if result["fixture"]["before"]["status"] != "READ" \
                or not result["fixture"]["before"]["stableIdentityAndMetadata"]:
            result["session"]["start"] = {"status": "NOT_RUN", "reason": "FIXTURE_UNAVAILABLE"}
        else:
            native = native_factory()
            native.start()
            result["session"]["start"] = {"status": "STARTED"}
            stage = "configuration"
            driver = native.driver
            driver.set_script_timeout(SCRIPT_TIMEOUT_SECONDS)
            driver.set_page_load_timeout(PAGE_TIMEOUT_SECONDS)
            result["session"]["configuration"] = {"status": "CONFIGURED"}
            session_lost = False
            for index, mode in enumerate(MODES):
                if session_lost:
                    result["modes"][index]["setup"] = {"status": "NOT_RUN", "reason": "SESSION_UNAVAILABLE"}
                    continue
                result["modes"][index], session_lost = _run_mode(driver, mode, filename,
                                                                  result["fixture"]["before"]["bytesRead"])
    except Exception as error:
        result["session"][stage] = {"status": "UNAVAILABLE", "error": _error_fields(error)}
    finally:
        if native is not None:
            try:
                native.finish_observation()
                result["session"]["identity"] = {"status": "OBSERVED"}
            except Exception as error:
                result["session"]["identity"] = {"status": "UNAVAILABLE", "error": _error_fields(error)}
            try:
                result["nativeIdentity"] = _native_identity(native)
                if result["nativeIdentity"]["state"] != "OBSERVED" or not result["nativeIdentity"]["stable"]:
                    result["session"]["identity"] = {"status": "UNAVAILABLE", "reason": "NATIVE_IDENTITY_UNAVAILABLE"}
            except Exception as error:
                result["session"]["identity"] = {"status": "UNAVAILABLE", "error": _error_fields(error)}
            try:
                native.close()
                result["session"]["cleanup"] = {"status": "CLOSED"}
            except Exception as error:
                result["session"]["cleanup"] = {"status": "UNAVAILABLE", "error": _error_fields(error)}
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
    observed = sum(mode["read"]["status"] in {"RESOLVED", "REJECTED", "THREW", "TIMED_OUT"}
                   for mode in result["modes"])
    complete = observed == len(MODES) and result["fixture"]["stable"] \
        and isinstance(result["nativeIdentity"], dict) and result["nativeIdentity"]["state"] == "OBSERVED" \
        and result["nativeIdentity"]["stable"] \
        and result["session"]["identity"]["status"] == "OBSERVED" \
        and result["session"]["cleanup"]["status"] == "CLOSED" \
        and all(mode["cleanup"]["status"] == "REMOVED" for mode in result["modes"])
    result["status"] = "OBSERVED" if complete else "PARTIAL" if observed else "UNAVAILABLE"
    result["observedModes"] = observed
    return result
