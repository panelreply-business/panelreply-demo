"""Read existing native logs for one failed synthetic Safari upload.

No logging configuration, permission, browser or product state is changed.
Raw output stays in bounded process memory and is never returned or saved.
NO_MATCH cannot establish that Safari had permission to read the fixture.

Command/range support: developer.apple.com/documentation/technotes/
tn3163-understanding-the-synchronization-of-nspersistentcloudkitcontainer
NDJSON support: github.com/apple-oss-distributions/IOHIDFamily/blob/
777ccd9698845aadf711e32d843c8c9b777431d9/tools/hidlogparse
WebKit messages: NetworkConnectionToWebProcess.cpp, SandboxExtensionCocoa.mm
and Platform/IPC/Connection.h at f57a3e54829575e8b25869bdb40c86ad8f90124a.
The exact open-panel consume-failure message is from WebProcess/WebPage/
WebPage.cpp at a46cac825f122ffd3b19b27e6f8ab79515c74142.
These source messages do not establish installed Safari source equivalence.
"""

from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import selectors
import subprocess
import sys
import time


MAX_INTERVAL_SECONDS = 60
COMMAND_SECONDS = 8
STOP_SECONDS = 1
MAX_OUTPUT_BYTES = 256 * 1024
READ_CHUNK = 16 * 1024
MAX_EVENT_BYTES = 16 * 1024
MAX_SCANNED_EVENTS = 128
MAX_RECORDED_EVENTS = 16
MAX_SCHEMA_SAMPLES = 4
SCHEMA_FIELDS = ("eventMessage", "timestamp", "processImagePath", "eventType", "messageType", "processID", "subsystem")
MISSING = object()
WEBKIT_PROCESSES = frozenset(("Safari", "safaridriver", "com.apple.WebKit.WebContent",
                             "com.apple.WebKit.Networking", "com.apple.WebKit.GPU"))
SANDBOX_PROCESSES = frozenset(("sandboxd", "kernel"))
OPEN_PANEL_CONSUME_FAILURE = "WebPage::extendSandboxForFileFromOpenPanel(): Could not consume a sandbox extension"
TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:[+-]\d{2}:?\d{2}|Z)\Z")
SANDBOX_DENIAL = re.compile(r"\bSandbox:\s+(?P<denied_process>Safari|com\.apple\.WebKit\.(?:WebContent|Networking|GPU))"
                            r"\(\d{1,10}\)\s+(?P<system_policy>System Policy:\s+)?deny\(\d{1,8}\)\s+(?P<operation>file-read-(?:data|metadata))\b")
UNAVAILABLE_REASONS = frozenset(("COMMAND_TIME_LIMIT", "COMMAND_BYTE_LIMIT", "COMMAND_FAILED",
    "COMMAND_NOT_ACCESSIBLE", "COMMAND_IO_ERROR", "EVENT_COUNT_LIMIT", "EVENT_BYTE_LIMIT",
    "UNSUPPORTED_EVENT_SCHEMA", "INVALID_INTERVAL", "UNSUPPORTED_HOST", "INVALID_FIXTURE_PATH"))


class ObservationUnavailable(Exception):
    """Only fixed reason codes cross the diagnostic boundary."""

    def __init__(self, reason, partial_stdout=b""):
        super().__init__(reason)
        # Private bounded input for parsing, never a returned report field.
        self.partial_stdout = partial_stdout


def _reason_code(error):
    reason = error.args[0] if len(error.args) == 1 else None
    return reason if isinstance(reason, str) and reason in UNAVAILABLE_REASONS else "OBSERVER_FAILED"


def _bounded_stdout(command):
    """Drain both pipes under a combined byte cap without storing stderr."""
    process = None
    output = bytearray()
    bytes_read = 0
    deadline = time.monotonic() + COMMAND_SECONDS
    try:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, bufsize=0, shell=False)
        with selectors.DefaultSelector() as selector:
            for pipe in (process.stdout, process.stderr):
                selector.register(pipe, selectors.EVENT_READ)
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ObservationUnavailable("COMMAND_TIME_LIMIT")
                for key, _ in selector.select(min(remaining, 0.1)):
                    chunk = os.read(key.fd, min(READ_CHUNK, MAX_OUTPUT_BYTES + 1 - bytes_read))
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    bytes_read += len(chunk)
                    if bytes_read > MAX_OUTPUT_BYTES:
                        raise ObservationUnavailable("COMMAND_BYTE_LIMIT")
                    if key.fileobj is process.stdout:
                        output.extend(chunk)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ObservationUnavailable("COMMAND_TIME_LIMIT")
        try:
            return_code = process.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            raise ObservationUnavailable("COMMAND_TIME_LIMIT") from None
        if return_code != 0:
            raise ObservationUnavailable("COMMAND_FAILED")
        return bytes(output)
    except ObservationUnavailable as error:
        error.partial_stdout = bytes(output)
        raise
    except (FileNotFoundError, PermissionError):
        raise ObservationUnavailable("COMMAND_NOT_ACCESSIBLE", bytes(output)) from None
    except OSError:
        raise ObservationUnavailable("COMMAND_IO_ERROR", bytes(output)) from None
    finally:
        if process is not None:
            try:
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=STOP_SECONDS)
            except (OSError, subprocess.TimeoutExpired):
                pass
            finally:
                for pipe in (process.stdout, process.stderr):
                    if pipe is not None:
                        pipe.close()


def _owned_path_matches(message, paths):
    # A path prefix or filename alone is insufficient to identify the fixture.
    return any(re.search(r"(?<![A-Za-z0-9_./-])" + re.escape(path)
                         + r"(?=$|[\s\"'\]\)>:,;])", message) for path in paths)


def _classification(message, process, owned):
    lowered = message.lower()
    if process in SANDBOX_PROCESSES and owned:
        denial = SANDBOX_DENIAL.search(message)
        if denial:
            return "SYSTEM_POLICY_FILE_READ_DENIED" if denial.group("system_policy") else "SANDBOX_FILE_READ_DENIED"
    if process not in WEBKIT_PROCESSES:
        return None
    # This exact statement contains no path and cannot identify our fixture.
    if process == "com.apple.WebKit.WebContent" and message == OPEN_PANEL_CONSUME_FAILURE:
        return "SANDBOX_EXTENSION_CONSUME_FAILURE"
    if "could not create a sandbox extension for" in lowered:
        return "SANDBOX_EXTENSION_FAILURE"
    if "registerinternalfilebloburl" in lowered and "replacementpath is not allowed" in lowered:
        return "WEBKIT_FILE_PATH_REJECTED"
    if "registerinternalbloburloptionallyfilebacked" in lowered \
            and "refusing to back a blob with a file path this process is not allowed" in lowered:
        return "WEBKIT_FILE_BACKED_BLOB_REJECTED"
    if "registerinternalfilebloburl" in lowered \
            and ("invalid message dispatched" in lowered or "received an invalid message" in lowered):
        return "WEBKIT_FILE_BLOB_REGISTRATION_REJECTED"
    return None


def _parse_state():
    return {"events": [], "eventsTruncated": False, "schema": {
        "format": "panelreply-native-log-schema-v1", "incomplete": False,
        "recordsScanned": 0, "eventRecords": 0, "objectsWithoutEventMessage": 0,
        "unknownRecords": 0, "outsideIntervalRecords": 0, "maximumSamples": MAX_SCHEMA_SAMPLES,
        "samples": [], "samplesTruncated": False}}


def _type_code(value):
    if value is MISSING:
        return "MISSING"
    return {type(None): "NULL", bool: "BOOLEAN", int: "NUMBER", float: "NUMBER",
            str: "STRING", list: "ARRAY", dict: "OBJECT"}.get(type(value), "OTHER")


def _schema_problem(state, reason, index, item=MISSING):
    schema = state["schema"]
    schema["incomplete"] = True
    schema["unknownRecords"] += 1
    if isinstance(item, dict) and "eventMessage" not in item:
        schema["objectsWithoutEventMessage"] += 1
    if len(schema["samples"]) >= MAX_SCHEMA_SAMPLES:
        schema["samplesTruncated"] = True
        return
    fields = {key: _type_code(item.get(key, MISSING)) if isinstance(item, dict) else "MISSING"
              for key in SCHEMA_FIELDS}
    stamp = item.get("timestamp") if isinstance(item, dict) else None
    path = item.get("processImagePath") if isinstance(item, dict) else None
    timestamp_shape = {"separator": "MISSING_OR_OTHER", "fractionDigits": None, "timezone": "MISSING_OR_OTHER"}
    if isinstance(stamp, str):
        timestamp_shape["separator"] = {" ": "SPACE", "T": "T"}.get(stamp[10:11], "MISSING_OR_OTHER")
        fraction = re.search(r"\d{2}:\d{2}:\d{2}\.(\d+)", stamp)
        timestamp_shape["fractionDigits"] = min(len(fraction[1]), 18) if fraction else 0
        for pattern, code in [(r"Z$", "Z"), (r"[+-]\d{2}:\d{2}$", "COLON_OFFSET"), (r"[+-]\d{4}$", "BASIC_OFFSET")]:
            if re.search(pattern, stamp):
                timestamp_shape["timezone"] = code
                break
    path_shape = "MISSING_OR_OTHER" if not isinstance(path, str) else "EMPTY" if not path \
        else "ABSOLUTE" if path.startswith("/") else "BARE_KERNEL" if path == "kernel" else "RELATIVE_OR_OTHER"
    schema["samples"].append({"reason": reason, "lineIndex": index,
        "jsonType": "UNPARSED_PARTIAL" if reason == "INCOMPLETE_FINAL_RECORD" else "INVALID_JSON" if item is MISSING else _type_code(item), "fields": fields,
        "timestampShape": timestamp_shape, "processPathShape": path_shape})


def _parse_events(data, paths, started, ended, state=None, capture_complete=True):
    state = _parse_state() if state is None else state
    records, schema = state["events"], state["schema"]
    if len(data) > MAX_OUTPUT_BYTES:
        raise ObservationUnavailable("COMMAND_BYTE_LIMIT")
    # NDJSON uses LF record boundaries. A lone CR must not make a fragment
    # from an incomplete capture look like a separate complete record.
    lines = data.split(b"\n")
    for line_number, line in enumerate(lines):
        if line_number < len(lines) - 1:
            line += b"\n"
        if not line.strip():
            continue
        schema["recordsScanned"] += 1
        index = schema["recordsScanned"]
        if index > MAX_SCANNED_EVENTS:
            raise ObservationUnavailable("EVENT_COUNT_LIMIT")
        if len(line) > MAX_EVENT_BYTES:
            raise ObservationUnavailable("EVENT_BYTE_LIMIT")
        if not capture_complete and line_number == len(lines) - 1 and not line.endswith(b"\n"):
            # A partial capture ending after a closing brace still does not
            # prove that the original NDJSON line ended there.
            _schema_problem(state, "INCOMPLETE_FINAL_RECORD", index)
            continue
        try:
            item = json.loads(line)
        except (ValueError, TypeError, UnicodeError, RecursionError):
            _schema_problem(state, "JSON_DECODE_FAILED", index)
            continue
        if not isinstance(item, dict):
            _schema_problem(state, "TOP_LEVEL_NOT_OBJECT", index, item)
            continue
        # Apple's hidlogparse skips these objects and malformed lines. Here
        # their presence stays inconclusive while later valid events remain
        # observable. No unsupported record is silently treated as no match.
        if "eventMessage" not in item:
            _schema_problem(state, "OBJECT_WITHOUT_EVENT_MESSAGE", index, item)
            continue
        message, stamp, image_path = item.get("eventMessage"), item.get("timestamp"), item.get("processImagePath")
        reason = "EVENT_MESSAGE_TYPE" if not isinstance(message, str) \
            else "TIMESTAMP_TYPE" if not isinstance(stamp, str) \
            else "TIMESTAMP_FORMAT" if not TIMESTAMP.fullmatch(stamp) \
            else "PROCESS_PATH_TYPE" if not isinstance(image_path, str) \
            else "PROCESS_PATH_FORMAT" if not image_path.startswith("/") or len(image_path) > 4096 else None
        if reason:
            _schema_problem(state, reason, index, item)
            continue
        try:
            instant = datetime.fromisoformat(stamp).astimezone(timezone.utc)
        except (ValueError, OverflowError):
            _schema_problem(state, "TIMESTAMP_VALUE", index, item)
            continue
        schema["eventRecords"] += 1
        if not started <= instant.timestamp() <= ended:
            schema["outsideIntervalRecords"] += 1
            continue
        process = image_path.rsplit("/", 1)[-1]
        owned = _owned_path_matches(message, paths)
        category = _classification(message, process, owned)
        if category is None:
            continue
        if len(records) >= MAX_RECORDED_EVENTS:
            state["eventsTruncated"] = True
            continue
        record = {"classification": category, "process": process,
                  "timestamp": instant.isoformat(timespec="microseconds"), "ownedFixtureMatch": owned}
        if category in {"SANDBOX_FILE_READ_DENIED", "SYSTEM_POLICY_FILE_READ_DENIED"}:
            denial = SANDBOX_DENIAL.search(message)
            record.update({"deniedProcess": denial["denied_process"], "operation": denial["operation"]})
        records.append(record)
    if schema["incomplete"]:
        raise ObservationUnavailable("UNSUPPORTED_EVENT_SCHEMA")
    return records, state["eventsTruncated"]


def _quote_predicate(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def observe_upload_logs(filename, started, ended):
    """Called only after the fixed fixture's original upload fails, never on success."""
    result = {"format": "panelreply-native-upload-log-v1", "status": "UNAVAILABLE", "events": [],
              "scope": "original failed synthetic upload interval", "rawMessagesRecorded": False,
              "pathsRecorded": False, "credentialsRecorded": False, "captureComplete": False,
              "limits": {"intervalSeconds": MAX_INTERVAL_SECONDS, "commandSeconds": COMMAND_SECONDS,
                         "stopSeconds": STOP_SECONDS, "combinedBytes": MAX_OUTPUT_BYTES,
                         "eventBytes": MAX_EVENT_BYTES, "scannedEvents": MAX_SCANNED_EVENTS,
                         "recordedEvents": MAX_RECORDED_EVENTS, "schemaSamples": MAX_SCHEMA_SAMPLES}}
    state = None
    try:
        if type(started) not in (int, float) or type(ended) not in (int, float) \
                or not math.isfinite(started) or not math.isfinite(ended) \
                or not 0 <= ended - started <= MAX_INTERVAL_SECONDS:
            raise ObservationUnavailable("INVALID_INTERVAL")
        begin = datetime.fromtimestamp(started, timezone.utc)
        finish = datetime.fromtimestamp(ended, timezone.utc)
        result.update({"intervalStart": begin.isoformat(timespec="microseconds"),
                       "intervalEnd": finish.isoformat(timespec="microseconds"),
                       "queryRounding": "enclosing seconds; records filtered to exact interval"})
        if sys.platform != "darwin":
            raise ObservationUnavailable("UNSUPPORTED_HOST")
        filename = Path(filename)
        if not filename.is_absolute():
            raise ObservationUnavailable("INVALID_FIXTURE_PATH")
        paths = tuple(dict.fromkeys((str(filename), str(filename.resolve()), filename.as_uri())))
        fixture_filter = " OR ".join("message CONTAINS " + _quote_predicate(path) for path in paths)
        webkit_filter = " OR ".join("process == " + _quote_predicate(name) for name in sorted(WEBKIT_PROCESSES))
        predicate = ('((process == "sandboxd" OR process == "kernel") AND '
                     '(message CONTAINS[c] "WebKit" OR message CONTAINS[c] "Safari") AND '
                     'message CONTAINS[c] "deny(" AND '
                     '(message CONTAINS "file-read-data" OR message CONTAINS "file-read-metadata") AND (' + fixture_filter + ')) OR '
                     '((' + webkit_filter + ') AND ('
                     'message CONTAINS "Could not create a sandbox extension for" OR '
                     '(message CONTAINS[c] "registerInternalFileBlobURL" AND '
                     '(message CONTAINS "replacementPath is not allowed" OR '
                     'message CONTAINS[c] "invalid message")) OR '
                     '(message CONTAINS "registerInternalBlobURLOptionallyFileBacked" AND '
                     'message CONTAINS "refusing to back a blob with a file path this process is not allowed")))')
        predicate += ' OR (process == "com.apple.WebKit.WebContent" AND message == ' \
            + _quote_predicate(OPEN_PANEL_CONSUME_FAILURE) + ')'
        command = ["/usr/bin/log", "show", "--style", "ndjson", "--info", "--debug",
                   "--start", datetime.fromtimestamp(math.floor(started), timezone.utc).strftime("%Y-%m-%d %H:%M:%S%z"),
                   "--end", datetime.fromtimestamp(math.ceil(ended), timezone.utc).strftime("%Y-%m-%d %H:%M:%S%z"),
                   "--predicate", predicate]
        capture_error = None
        try:
            data = _bounded_stdout(command)
            result["captureComplete"] = True
        except ObservationUnavailable as error:
            capture_error = error
            data = error.partial_stdout
        state = _parse_state()
        parse_error = None
        try:
            _parse_events(data, paths, started, ended, state, capture_complete=result["captureComplete"])
        except ObservationUnavailable as error:
            parse_error = error
            state["schema"]["incomplete"] = True
        result.update({"events": state["events"], "eventsTruncated": state["eventsTruncated"],
                       "schemaObservation": state["schema"]})
        if capture_error is not None:
            if parse_error is not None:
                result["schemaReason"] = _reason_code(parse_error)
            raise capture_error
        if parse_error is not None:
            raise parse_error
        result["status"] = "MATCHES" if result["events"] else "NO_MATCH"
    except ObservationUnavailable as error:
        result["reason"] = _reason_code(error)
    except Exception:
        # Never include the exception text: subprocess/schema errors can contain
        # a command, a path, a message or an entire private output record.
        result["reason"] = "OBSERVER_FAILED"
    return result
