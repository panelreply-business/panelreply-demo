"""Uncredited comparison of native-selected File reads and loopback bodies.

This separate CI step reads finalized original reports and never writes them.
It owns one diagnostic session and a loopback sink. No installer or product
endpoint is used. A transport observation cannot establish a product pass.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re

import release_safari_runner as runner
import safari_pty_inventory as evidence
import safari_update_experiment as historical
from safari_native_file_probe import ERROR_NAMES, LOST_SESSION_ERRORS, _error_fields, _native_identity
from safari_update_inventory import safe_installation_identity
from safari_file_transport_server import LoopbackSink, MODES
from safari_driver_trace import TraceMetadata


RESULT_NAME = "safari-native-file-transport.json"
SCRIPT_SECONDS = 5
PAGE_SECONDS = 5
OPERATION_MS = 4000
FIXTURE_BYTES = 26973
FIXTURE_SHA = "2244272b8541f205097364a2b5f4bddbe508da36a21ae0888e96a7d46085dc18"
SETUP = """
const expectedOrigin = arguments[0], mode = arguments[1];
if (location.origin !== expectedOrigin || location.pathname !== '/probe/' + mode ||
    !['array-buffer','raw-file','multipart-file'].includes(mode)) return {status:'UNAVAILABLE'};
const input = document.querySelector('#native-file');
if (!input || input.disabled || input.files.length !== 0 || navigator.serviceWorker?.controller)
    return {status:'UNAVAILABLE'};
const state = {input, mode, calls:0, events:[], overflow:false, controller:null};
state.listener = event => {
    if (state.events.length >= 8) { state.overflow = true; return; }
    state.events.push({type:event.type, trusted:event.isTrusted === true});
};
input.addEventListener('input', state.listener);
input.addEventListener('change', state.listener);
window.__panelreplyFileTransport = state;
return {status:'PREPARED', disabled:false, fileCount:0,
    serviceWorkerControlled:false, secureContext:isSecureContext};
"""
OPERATION = """
const expectedOrigin = arguments[0], mode = arguments[1], token = arguments[2];
const done = arguments[arguments.length - 1];
const result = {selection:{status:'UNAVAILABLE'}, operation:{status:'NOT_RUN', calls:0,
    fileReadCalls:0, fetchCalls:0, readStatus:'NOT_RUN', failureStage:null,
    bytes:null, sha256:null, httpStatus:null, error:null},
    timeout:false, cancellationEstablished:false};
const names = new Set(['Error','TypeError','RangeError','ReferenceError','SyntaxError',
    'NotReadableError','NotFoundError','InvalidStateError','AbortError','SecurityError',
    'NotSupportedError','UnknownError','OperationError','DataError','QuotaExceededError','TimeoutError']);
const errorFields = error => {
    let name = 'OtherError', code = null;
    try { if (names.has(error?.name)) name = error.name; } catch (_) {}
    try { if (Number.isInteger(error?.code) && Math.abs(error.code) <= 2147483647) code = error.code; } catch (_) {}
    return {name,code};
};
let complete = false, timer = null, phase = 'SETUP';
const finish = () => {
    if (complete) return;
    complete = true;
    if (timer !== null) clearTimeout(timer);
    done(result);
};
const fail = error => {
    if (complete) return;
    result.operation.status = 'REJECTED'; result.operation.error = errorFields(error);
    result.operation.failureStage = phase;
    if (phase === 'FILE_READ') result.operation.readStatus = 'REJECTED';
    finish();
};
try {
    const state = window.__panelreplyFileTransport;
    if (location.origin !== expectedOrigin || location.pathname !== '/probe/' + mode || !state ||
        state.mode !== mode || state.calls !== 0 || state.input.disabled || state.input.files.length !== 1 ||
        navigator.serviceWorker?.controller) { finish(); return; }
    const file = state.input.files[0];
    result.selection = {status:'OBSERVED', fileCount:state.input.files.length, bytes:file.size,
        filenameMatches:file.name === 'complete.png', typeMatches:file.type === 'image/png',
        disabled:state.input.disabled, events:state.events, overflow:state.overflow,
        serviceWorkerControlled:false};
    if (file.size !== 26973 || file.name !== 'complete.png' || file.type !== 'image/png') { finish(); return; }
    state.calls = 1;
    result.operation.calls = 1;
    result.operation.status = 'WAITING';
    timer = setTimeout(() => {
        if (complete) return;
        result.timeout = true; result.operation.status = 'TIMED_OUT';
        if (result.operation.readStatus === 'ATTEMPTED') result.operation.readStatus = 'TIMED_OUT';
        try { state.controller?.abort(); } catch (_) {}
        finish();
    }, 4000);
    if (mode === 'array-buffer') {
        result.operation.fileReadCalls = 1;
        result.operation.readStatus = 'ATTEMPTED'; phase = 'FILE_READ';
        file.arrayBuffer().then(async buffer => {
            if (complete) return;
            result.operation.readStatus = 'RESOLVED'; phase = 'READ_RESULT';
            if (!(buffer instanceof ArrayBuffer) || buffer.byteLength > 65536) throw new TypeError();
            result.operation.bytes = buffer.byteLength;
            phase = 'DIGEST';
            const digest = await crypto.subtle.digest('SHA-256', buffer);
            if (complete) return;
            result.operation.sha256 = Array.from(new Uint8Array(digest), value => value.toString(16).padStart(2,'0')).join('');
            result.operation.status = 'RESOLVED'; finish();
        }).catch(fail);
    } else {
        let body = file;
        if (mode === 'multipart-file') {
            body = new FormData();
            body.append('fixture', file);
        } else if (mode !== 'raw-file') throw new TypeError();
        state.controller = new AbortController();
        result.operation.fetchCalls = 1;
        phase = 'FETCH';
        fetch('/sink/' + mode, {method:'POST', body, credentials:'omit', cache:'no-store',
            redirect:'error', signal:state.controller.signal, headers:{'X-PanelReply-File-Probe':token}})
            .then(response => {
                if (complete) return;
                result.operation.httpStatus = response.status;
                result.operation.status = 'RESOLVED';
                response.body?.cancel().catch(() => {});
                finish();
            }).catch(fail);
    }
} catch (error) { fail(error); }
"""
CLEANUP = """
const state = window.__panelreplyFileTransport;
if (state) {
    state.input.removeEventListener('input', state.listener);
    state.input.removeEventListener('change', state.listener);
    state.controller?.abort();
    state.input.remove();
}
return {status:Reflect.deleteProperty(window, '__panelreplyFileTransport') ? 'REMOVED' : 'UNAVAILABLE'};
"""


def require(condition, reason):
    if not condition:
        raise evidence.ObservationStopped(reason)


def _mode_record(mode):
    return {"mode": mode, "setup": {"status": "NOT_RUN"}, "selection": {"status": "NOT_RUN"},
            "operation": {"status": "NOT_RUN"}, "serverRecords": [],
            "cleanup": {"status": "NOT_RUN"}, "outcome": "INCONCLUSIVE"}


def _browser_record(value, mode):
    require(isinstance(value, dict) and isinstance(value.get("selection"), dict)
            and isinstance(value.get("operation"), dict), "BROWSER_SCHEMA")
    selected, operation = value["selection"], value["operation"]
    require(selected.get("status") == "OBSERVED" and type(selected.get("fileCount")) is int and selected["fileCount"] == 1
            and type(selected.get("bytes")) is int and selected["bytes"] == FIXTURE_BYTES
            and selected.get("filenameMatches") is True and selected.get("typeMatches") is True
            and selected.get("disabled") is False and selected.get("serviceWorkerControlled") is False
            and selected.get("overflow") is False
            and selected.get("events") == [{"type": "input", "trusted": True}, {"type": "change", "trusted": True}]
            and all(type(event.get("trusted")) is bool for event in selected["events"]), "SELECTION_UNCONFIRMED")
    status = operation.get("status")
    require(status in {"RESOLVED", "REJECTED", "TIMED_OUT"} and type(value.get("timeout")) is bool
            and (status == "TIMED_OUT") == value["timeout"], "BROWSER_SCHEMA")
    require(type(operation.get("calls")) is int and operation["calls"] == 1
            and type(operation.get("fileReadCalls")) is int and type(operation.get("fetchCalls")) is int
            and (operation["fileReadCalls"], operation["fetchCalls"]) == ((1, 0) if mode == "array-buffer" else (0, 1)), "CALL_COUNT_UNCONFIRMED")
    result = {key: operation.get(key) for key in ("status", "calls", "fileReadCalls", "fetchCalls", "readStatus", "failureStage", "bytes", "sha256", "httpStatus")}
    number = result["bytes"]
    require(number is None or type(number) is int and 0 <= number <= 65536, "BROWSER_SCHEMA")
    digest = result["sha256"]
    require(digest is None or isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest), "BROWSER_SCHEMA")
    http_status = result["httpStatus"]
    require(http_status is None or type(http_status) is int and 100 <= http_status <= 599, "BROWSER_SCHEMA")
    error = operation.get("error")
    result["error"] = None
    if error is not None:
        require(isinstance(error, dict), "BROWSER_SCHEMA")
        code = error.get("code")
        result["error"] = {"name": error.get("name") if error.get("name") in ERROR_NAMES else "OtherError",
                           "code": code if type(code) is int and abs(code) <= 2147483647 else None}
    require((status == "REJECTED") == (result["error"] is not None), "BROWSER_SCHEMA")
    read_status, failure = result["readStatus"], result["failureStage"]
    require((failure is None) if status != "REJECTED" else failure in {"FILE_READ", "READ_RESULT", "DIGEST", "FETCH"}, "BROWSER_SCHEMA")
    if mode == "array-buffer":
        require(http_status is None and read_status in {"RESOLVED", "REJECTED", "TIMED_OUT"}, "BROWSER_SCHEMA")
        if status == "RESOLVED":
            require(read_status == "RESOLVED" and number is not None and digest is not None, "READ_RESULT_UNCONFIRMED")
        elif status == "REJECTED":
            require((read_status == "REJECTED" and failure == "FILE_READ" and number is None and digest is None)
                    or (read_status == "RESOLVED" and failure == "DIGEST" and number is not None and digest is None)
                    or (read_status == "RESOLVED" and failure == "READ_RESULT" and number is None and digest is None), "BROWSER_SCHEMA")
        else:
            require(digest is None and ((read_status == "TIMED_OUT" and number is None)
                    or (read_status == "RESOLVED" and number is not None)), "BROWSER_SCHEMA")
    else:
        require(read_status == "NOT_RUN" and number is None and digest is None
                and ((status == "RESOLVED" and http_status is not None)
                     or (status != "RESOLVED" and http_status is None))
                and (failure == "FETCH" if status == "REJECTED" else failure is None), "BROWSER_SCHEMA")
    return {"status": "OBSERVED", "fileCount": 1, "bytes": FIXTURE_BYTES,
            "filenameAndTypeMatch": True, "trustedInputAndChange": True, "disabled": False,
            "serviceWorkerControlled": False}, {**result, "timeout": value["timeout"], "cancellationEstablished": False}


def _mode_outcome(record):
    if record["selection"].get("status") != "OBSERVED" or record["cleanup"].get("status") != "REMOVED":
        return "INCONCLUSIVE"
    records = record["serverRecords"]
    pages = [item for item in records if item["route"] == "PAGE"]
    bodies = [item for item in records if item["route"] == "BODY"]
    if len(pages) != 1 or pages[0]["status"] != "SERVED" or any(item["status"] == "INCONCLUSIVE" for item in records):
        return "INCONCLUSIVE"
    operation = record["operation"]
    if operation.get("timeout") or operation.get("status") not in {"RESOLVED", "REJECTED"}:
        return "INCONCLUSIVE"
    if record["mode"] == "array-buffer":
        if bodies:
            return "INCONCLUSIVE"
        if operation["status"] == "REJECTED":
            return "OPERATION_REJECTED" if operation.get("readStatus") == "REJECTED" and operation.get("failureStage") == "FILE_READ" else "INCONCLUSIVE"
        return "READ_MATCH" if operation.get("bytes") == FIXTURE_BYTES and operation.get("sha256") == FIXTURE_SHA else "READ_MISMATCH"
    if len(bodies) == 1 and bodies[0]["status"] == "RECEIVED" and bodies[0]["bodyComplete"] is True:
        if operation["status"] == "RESOLVED" and operation.get("httpStatus") == 200:
            return "PAYLOAD_MATCH" if bodies[0]["matchesFixture"] is True else "PAYLOAD_MISMATCH"
    if not bodies and operation["status"] == "REJECTED":
        return "OPERATION_REJECTED"
    return "INCONCLUSIVE"


def _run_mode(driver, sink, mode):
    record = _mode_record(mode)
    prepared, lost, stage = False, False, "setup"
    try:
        sink.begin_mode(mode)
        driver.get(sink.origin + "/probe/" + mode)
        prepared = True
        setup = driver.execute_script(SETUP, sink.origin, mode)
        require(setup == {"status": "PREPARED", "disabled": False, "fileCount": 0,
                          "serviceWorkerControlled": False, "secureContext": True}, "PAGE_UNCONFIRMED")
        record["setup"] = setup
        stage = "selection"
        driver.find_element("id", "native-file").send_keys(str(runner.IMAGE))
        record["selection"] = {"status": "COMMAND_COMPLETED"}
        stage = "operation"
        record["selection"], record["operation"] = _browser_record(
            driver.execute_async_script(OPERATION, sink.origin, mode, sink.token), mode)
    except Exception as error:
        record[stage] = {"status": "UNAVAILABLE", "error": _error_fields(error)}
        lost = type(error).__name__ in LOST_SESSION_ERRORS
    finally:
        if prepared and not lost:
            try:
                value = driver.execute_script(CLEANUP)
                require(value == {"status": "REMOVED"}, "PAGE_CLEANUP_UNCONFIRMED")
                record["cleanup"] = value
            except Exception as error:
                record["cleanup"] = {"status": "UNAVAILABLE", "error": _error_fields(error)}
                lost = type(error).__name__ in LOST_SESSION_ERRORS
        elif lost:
            record["cleanup"] = {"status": "NOT_RUN", "reason": "SESSION_UNAVAILABLE"}
        try:
            record["serverRecords"] = sink.finish_mode(mode)
            record["serverObservation"] = "OBSERVED"
        except Exception:
            record["serverObservation"] = "UNAVAILABLE"
        record["outcome"] = _mode_outcome(record)
    return record, lost


def diagnostic_native():
    # A service-only option avoids SE_DEBUG's Python command-body console logs.
    return runner.NativeSafari(enable_diagnostic_logging=True)


def observe_transports(expected, checkpoint, native_factory=diagnostic_native, sink_factory=LoopbackSink,
                       trace_factory=TraceMetadata):
    result = {"status": "INCONCLUSIVE", "session": {"start": "NOT_RUN", "cleanup": "NOT_RUN"},
              "modes": [_mode_record(mode) for mode in MODES], "server": {"status": "NOT_RUN"},
              "nativeIdentity": None, "sessionSha256": None}
    if os.environ.get("SE_DEBUG"):
        # Refuse before any Selenium import, service or browser operation.
        return {**result, "reason": "CLIENT_DEBUG_ENV_PRESENT"}
    native, sink, trace, trace_failure = None, None, None, None
    try:
        sink = sink_factory(FIXTURE_BYTES, FIXTURE_SHA)
        sink.start()
        result["server"] = {"status": "STARTED"}
        checkpoint(result)
        native = native_factory()
        native.expected_installation = expected
        result["session"]["start"] = "ATTEMPTED"
        checkpoint(result)
        try:
            trace = trace_factory()
            trace.before_start()
        except Exception:
            trace_failure = "SETUP_UNAVAILABLE"
        native.start()
        result["session"]["start"] = "STARTED"
        require(safe_installation_identity(native.evidence["before"]) == expected, "IDENTITY_CHANGED")
        native.driver.set_page_load_timeout(PAGE_SECONDS)
        native.driver.set_script_timeout(SCRIPT_SECONDS)
        for index, mode in enumerate(MODES):
            result["modes"][index]["setup"]["status"] = "ATTEMPTED"
            checkpoint(result)
            result["modes"][index], lost = _run_mode(native.driver, sink, mode)
            checkpoint(result)
            record = result["modes"][index]
            operation = record["operation"]
            if lost or record["cleanup"].get("status") != "REMOVED" \
                    or record["selection"].get("status") != "OBSERVED" \
                    or record.get("serverObservation") != "OBSERVED" \
                    or operation.get("status") not in {"RESOLVED", "REJECTED"} or operation.get("timeout") is not False:
                result["stopReason"] = "SESSION_OR_MODE_COMPLETION_UNCONFIRMED"
                break
            server_state = sink.snapshot()
            if server_state.get("ownedConnection") != "CLOSED":
                result["stopReason"] = "SERVER_CONNECTION_UNCONFIRMED"
                break
            server_status = server_state.get("status")
            if server_status == "AWAITING_MODE_DECISION":
                if mode == "array-buffer" or operation["status"] != "REJECTED" or operation.get("failureStage") != "FETCH":
                    result["stopReason"] = "PARTIAL_REQUEST_WITHOUT_SETTLED_REJECTION"
                    break
                sink.allow_next_after_rejected_partial(mode)
                server_status = sink.snapshot().get("status")
            if server_status != "OBSERVED":
                result["stopReason"] = "SERVER_STATE_UNCONFIRMED"
                break
    except Exception as error:
        result["reason"] = "OBSERVER_UNAVAILABLE"
        result["error"] = _error_fields(error)
    finally:
        if native is not None:
            try:
                native.finish_observation()
                result["nativeIdentity"] = _native_identity(native)
                fingerprint = native.evidence.get("sessionSha256")
                if isinstance(fingerprint, str) and re.fullmatch(r"[0-9a-f]{64}", fingerprint):
                    result["sessionSha256"] = fingerprint
            except Exception:
                result["identityObservation"] = "UNAVAILABLE"
            if trace is not None:
                try:
                    trace.before_close(native, runner.IMAGE)
                except Exception:
                    trace_failure = "ASSOCIATION_UNAVAILABLE"
            try:
                native.close()
                result["session"]["cleanup"] = "CLOSED"
            except Exception:
                result["session"]["cleanup"] = "UNAVAILABLE"
        if sink is not None:
            try:
                result["server"] = sink.close()
            except Exception:
                result["server"] = {"status": "INCONCLUSIVE", "cleanup": "UNAVAILABLE"}
    identity = result["nativeIdentity"]
    if "reason" not in result and "stopReason" not in result and identity is not None and identity["state"] == "OBSERVED" and identity["stable"] \
            and identity["before"] == identity["after"] == expected and result["sessionSha256"] is not None \
            and result["session"]["cleanup"] == "CLOSED" and result["server"].get("cleanup") == "CLOSED" \
            and result["server"].get("status") == "OBSERVED" \
            and all(mode["outcome"] != "INCONCLUSIVE" for mode in result["modes"]):
        result["status"] = "OBSERVED"
    # Preserve the transport outcome before attaching uncredited trace metadata.
    # No trace exception or unknown framing can relabel an original observation.
    if trace is not None:
        try:
            result["driverTrace"] = trace.finish(result["session"]["cleanup"] == "CLOSED")
        except Exception:
            trace_failure = "FINALIZATION_UNAVAILABLE"
    if trace_failure is not None:
        result["driverTrace"] = {"status": "UNAVAILABLE", "reason": trace_failure,
            "ownSessionCorrelation": "UNESTABLISHED", "selectionCommandConclusion": None,
            "productTestCredit": 0, "countedAsProductEvidence": False}
    return result


def _baseline(directory, source):
    """Check finalized methods and owned cleanup, never inventory grammar."""
    reports, hashes = {}, {}
    for suite, tests in runner.collect().items():
        report, digest = evidence._read_report(directory / (suite + ".json"))
        require(report.get("format") == "panelreply-platform-evidence-v1" and evidence._source_matches(report, source)
                and report.get("sourceChangedDuringRun") is False
                and report.get("sourceTreeSha256After") == source["sourceTreeSha256"]
                and report.get("infrastructureErrors") == [], "BASELINE_SOURCE_OR_CLEANUP_UNCONFIRMED")
        require([test.get("id") for test in report.get("tests", [])] == [test.id() for test in tests]
                and all(test.get("status") in {"PASS", "FAIL", "ERROR"} for test in report["tests"]), "BASELINE_CASES_UNCONFIRMED")
        reports[suite], hashes[suite] = report, digest
    sheet = reports["spreadsheet-manual-safari"]
    original = sheet["platform"]["nativeSafari"]
    require(original == reports["callback-safari"]["platform"]["nativeSafari"], "BASELINE_IDENTITY_UNCONFIRMED")
    expected = safe_installation_identity(original["after"])
    diagnostics = sheet["uncountedDiagnostics"]
    prior_read, strict, piped = (diagnostics[key] for key in (
        "nativeFileReadProbe", "nativeStrictFileComparison", "nativeSafariUpdateInventory"))
    require(all(item.get("productTestCredit") == 0 and item.get("countedAsProductEvidence") is False
                for item in (prior_read, strict, piped)), "BASELINE_DIAGNOSTICS_UNCONFIRMED")
    require(prior_read.get("status") in {"OBSERVED", "PARTIAL", "UNAVAILABLE"}
            and strict.get("status") in {"OBSERVED", "INCONCLUSIVE"}
            and piped.get("status") in {"OBSERVED", "INCONCLUSIVE"}, "BASELINE_DIAGNOSTICS_UNCONFIRMED")
    require(prior_read["session"]["cleanup"]["status"] == "CLOSED" and len(prior_read["modes"]) == 3
            and all(mode["cleanup"]["status"] == "REMOVED" for mode in prior_read["modes"])
            and len(strict["sessions"]) == 2
            and all(session["session"]["cleanup"]["status"] == "CLOSED"
                    and session["input"]["cleanup"]["status"] == "REMOVED" for session in strict["sessions"]),
            "BASELINE_SESSION_CLEANUP_UNCONFIRMED")
    identities = [original, prior_read["nativeIdentity"], *(session["nativeIdentity"] for session in strict["sessions"])]
    require(all(value["state"] == "OBSERVED" and value["stable"] is True
                and safe_installation_identity(value["before"]) == expected
                and safe_installation_identity(value["after"]) == expected for value in identities), "BASELINE_IDENTITY_UNCONFIRMED")
    command = piped["command"]
    require(command.get("argv") == list(evidence.INVENTORY_ARGV) and command.get("cleanup") == "REAPED"
            and piped["installation"] == {"before": expected, "after": expected, "stable": True, "matchesOriginal": True},
            "PIPED_INVENTORY_CLEANUP_OR_IDENTITY_UNCONFIRMED")
    admission = {"nativeFileReadProbeStatus": prior_read["status"], "strictComparisonStatus": strict["status"],
        "pipedInventoryStatus": piped["status"], "nativeSessionCleanup": "CLOSED", "pipedOwnedProcessCleanup": "REAPED",
        "inventoryParsingRequired": False}
    return hashes, expected, sheet, admission


def _prior_pty(path, source, expected, hashes):
    value, digest = evidence._read_report(path)
    require(value.get("format") == "panelreply-safari-pty-inventory-v1"
            and value.get("productTestCredit") == 0 and value.get("countedAsProductEvidence") is False
            and value.get("status") in {"OBSERVED", "INCONCLUSIVE"}
            and value.get("sourceUnchanged") is True,
            "PRIOR_DIAGNOSTIC_UNCONFIRMED")
    # The prior PTY helper can stop before either command when its broader
    # inventory parser is inconclusive. Its persisted pre-launch state proves
    # no owned process needs cleanup. Fresh baseline/source checks above apply.
    not_run = value.get("phase") == "PRECHECK" and all(
        value.get(key) == {"status": "NOT_RUN"} for key in ("processSnapshot", "ptyInventory"))
    if not_run and "installation" not in value:
        require(value.get("status") == "INCONCLUSIVE" and "source" not in value
                and "baselineFileSha256" not in value, "PRIOR_DIAGNOSTIC_UNCONFIRMED")
        return digest, {"status": value["status"], "commandAdmission": "NO_COMMAND_ATTEMPT", "inventoryParsingRequired": False}
    require(value.get("source") == {key: source[key] for key in evidence.SOURCE_KEYS if key != "sourceManifest"}
            and value.get("baselineFilesUnchanged") is True and value.get("baselineFileSha256") == hashes
            and value.get("installation") == {"before": expected, "after": expected, "matchesBaseline": True, "stable": True},
            "PRIOR_DIAGNOSTIC_UNCONFIRMED")
    for key in ("processSnapshot", "ptyInventory"):
        command = value.get(key, {}).get("command", {})
        require(command.get("cleanup") == "OWNED_PROCESS_REAPED" and command.get("descriptors") == "CLOSED",
                "PRIOR_DIAGNOSTIC_CLEANUP_UNCONFIRMED")
    return digest, {"status": value["status"], "commandAdmission": "OWNED_PROCESSES_REAPED_DESCRIPTORS_CLOSED", "inventoryParsingRequired": False}


def execute_observation(baseline_dir, pty_file, output, observer=observe_transports):
    baseline_dir, pty_file, output = baseline_dir.resolve(), pty_file.resolve(), output.resolve()
    for protected in (baseline_dir, pty_file.parent, runner.ROOT):
        require(output != protected and protected not in output.parents and output not in protected.parents, "SEPARATE_OUTPUT_REQUIRED")
    result = {"format": "panelreply-native-file-transport-v1", "status": "INCONCLUSIVE", "phase": "PRECHECK",
        "recordedAt": datetime.now(timezone.utc).isoformat(), "productTestCredit": 0, "countedAsProductEvidence": False,
        "sourceUnchanged": None, "baselineFilesUnchanged": None, "priorPtyFileUnchanged": None,
        "fixtureUnchanged": None, "observation": {"status": "NOT_RUN"},
        "limits": {"modes": 3, "nativeSessions": 1, "postsPerBodyMode": 1, "operationMs": OPERATION_MS,
            "scriptSeconds": SCRIPT_SECONDS, "pageSeconds": PAGE_SECONDS, "requestSeconds": 5,
            "serverSeconds": 120, "serverJoinSeconds": 2, "headerBytes": 8192, "headerLines": 32,
            "lineBytes": 2048, "bodyBytes": 65536, "requests": 12},
        "limitations": ["An isolated origin, page, input position and session differ from the product.",
            "Request success alone does not establish file delivery. The sink checks received payload size and hash.",
            "The body path shares file references and access preparation with blob reads. No grant bypass is established.",
            "The observed installed runtime supplies this result. It does not establish another Safari version's behavior.",
            "No product request, original method, installer or permission action is repeated.",
            "Each mode is attempted once in fixed order with a fresh native selection. Cross-mode causality is not established.",
            "Timeouts and cleanup uncertainty remain inconclusive. Cancellation of an asynchronous file read is not established."]}
    source, hashes, fixture, prior_hash = None, None, None, None
    if (output / RESULT_NAME).exists():
        return {**result, "reason": "ATTEMPT_ALREADY_RECORDED"}
    try:
        require(os.environ.get("PANELREPLY_SAFARI_PROVISIONING_REQUIRED", "false") == "false", "EXISTING_RUNTIME_REQUIRED")
        result["baselineUploads"] = evidence._upload_receipts(os.environ)
        identifier = os.environ.get("PANELREPLY_PRIOR_PTY_ARTIFACT_ID", "")
        digest = os.environ.get("PANELREPLY_PRIOR_PTY_ARTIFACT_DIGEST", "")
        require(os.environ.get("PANELREPLY_PRIOR_PTY_UPLOAD_OUTCOME") == "success"
                and re.fullmatch(r"[1-9][0-9]{0,19}", identifier) and re.fullmatch(r"[0-9a-f]{64}", digest), "PRIOR_UPLOAD_UNCONFIRMED")
        result["priorPtyUpload"] = {"artifactId": identifier, "artifactSha256": digest, "uploadOutcome": "success"}
        source = runner.source_evidence()
        require(source.get("dirty") is False and source.get("workingTreeStatus") == [], "SOURCE_NOT_CLEAN")
        require(source["sourceCommit"] == os.environ.get("GITHUB_SHA"), "EVENT_SOURCE_UNCONFIRMED")
        hashes, expected, sheet, admission = _baseline(baseline_dir, source)
        prior_hash, prior_admission = _prior_pty(pty_file, source, expected, hashes)
        require(any(test.get("status") in {"FAIL", "ERROR"} and any(item.get("kind") == "source-upload"
            and item.get("status") == "ATTEMPTED" for item in test.get("inputEvidence", [])) for test in sheet["tests"]), "NO_FAILED_UPLOAD")
        result.update({"source": {key: source[key] for key in evidence.SOURCE_KEYS if key != "sourceManifest"},
                       "baselineFileSha256": hashes, "priorPtyFileSha256": prior_hash, "expectedInstallation": expected,
                       "priorDiagnosticAdmission": admission, "priorPtyAdmission": prior_admission})
        fixture = historical._fixture()
        result["fixtureBefore"] = fixture
        require(safe_installation_identity(runner.installation_evidence()) == expected, "IDENTITY_CHANGED")
        def checkpoint(value):
            result.update({"phase": "DIAGNOSTIC_ATTEMPT_STARTED", "observation": value})
            evidence._write_json(output / RESULT_NAME, result)
        result["observation"] = observer(expected, checkpoint)
        result["phase"] = "FINISHED"
        if result["observation"]["status"] == "OBSERVED":
            result["status"] = "OBSERVED"
    except evidence.ObservationStopped as error:
        result["reason"] = error.args[0]
    except Exception:
        result["reason"] = "OBSERVER_UNAVAILABLE"
    finally:
        if fixture is not None:
            try:
                result["fixtureAfter"] = historical._fixture()
                result["fixtureUnchanged"] = result["fixtureAfter"] == fixture
            except Exception:
                result["fixtureUnchanged"] = None
        if source is not None:
            try:
                result["sourceUnchanged"] = evidence._source_matches(runner.source_evidence(), source)
            except Exception:
                result["sourceUnchanged"] = None
        if hashes is not None:
            try:
                result["baselineFilesUnchanged"] = all(evidence._read_report(baseline_dir / (suite + ".json"))[1] == digest for suite, digest in hashes.items())
            except Exception:
                result["baselineFilesUnchanged"] = None
        if prior_hash is not None:
            try:
                result["priorPtyFileUnchanged"] = evidence._read_report(pty_file)[1] == prior_hash
            except Exception:
                result["priorPtyFileUnchanged"] = None
        if not all(result[key] is True for key in ("fixtureUnchanged", "sourceUnchanged", "baselineFilesUnchanged", "priorPtyFileUnchanged")):
            result["status"] = "INCONCLUSIVE"
            result.setdefault("reason", "FINAL_EVIDENCE_UNCONFIRMED")
        evidence._write_json(output / RESULT_NAME, result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-dir", required=True, type=Path)
    parser.add_argument("--prior-pty-file", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    result = execute_observation(args.baseline_dir, args.prior_pty_file, args.output_dir)
    print("PANELREPLY_SAFARI_FILE_TRANSPORT=" + json.dumps({key: result[key] for key in ("status", "productTestCredit")}))
    return 0 if result["status"] == "OBSERVED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
