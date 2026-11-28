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
COMMAND_SECONDS = 4
STOP_SECONDS = 1
MAX_OUTPUT_BYTES = 256 * 1024
READ_CHUNK = 16 * 1024
MAX_EVENT_BYTES = 16 * 1024
MAX_SCANNED_EVENTS = 128
MAX_RECORDED_EVENTS = 16
WEBKIT_PROCESSES = frozenset(("Safari", "safaridriver", "com.apple.WebKit.WebContent",
                             "com.apple.WebKit.Networking", "com.apple.WebKit.GPU"))
SANDBOX_PROCESSES = frozenset(("sandboxd", "kernel"))
TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:[+-]\d{2}:?\d{2}|Z)\Z")
SANDBOX_DENIAL = re.compile(r"\bSandbox:\s+(?:Safari|com\.apple\.WebKit\.(?:WebContent|Networking|GPU))"
                            r"\(\d{1,10}\)\s+(?P<system_policy>System Policy:\s+)?deny\(\d{1,8}\)\s+file-read-(?:data|metadata)\b")
UNAVAILABLE_REASONS = frozenset(("COMMAND_TIME_LIMIT", "COMMAND_BYTE_LIMIT", "COMMAND_FAILED",
    "COMMAND_NOT_ACCESSIBLE", "COMMAND_IO_ERROR", "EVENT_COUNT_LIMIT", "EVENT_BYTE_LIMIT",
    "UNSUPPORTED_EVENT_SCHEMA", "INVALID_INTERVAL", "UNSUPPORTED_HOST", "INVALID_FIXTURE_PATH"))


class ObservationUnavailable(Exception):
    """Only fixed reason codes cross the diagnostic boundary."""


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
    except (FileNotFoundError, PermissionError):
        raise ObservationUnavailable("COMMAND_NOT_ACCESSIBLE") from None
    except OSError:
        raise ObservationUnavailable("COMMAND_IO_ERROR") from None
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


def _parse_events(data, paths, started, ended):
    if len(data) > MAX_OUTPUT_BYTES:
        raise ObservationUnavailable("COMMAND_BYTE_LIMIT")
    records, scanned, truncated = [], 0, False
    for line in data.splitlines():
        if not line.strip():
            continue
        scanned += 1
        if scanned > MAX_SCANNED_EVENTS:
            raise ObservationUnavailable("EVENT_COUNT_LIMIT")
        if len(line) > MAX_EVENT_BYTES:
            raise ObservationUnavailable("EVENT_BYTE_LIMIT")
        try:
            item = json.loads(line)
            if not isinstance(item, dict):
                raise ValueError()
            message, stamp, image_path = item.get("eventMessage"), item.get("timestamp"), item.get("processImagePath")
            if not isinstance(message, str) or not isinstance(stamp, str) or not TIMESTAMP.fullmatch(stamp) \
                    or not isinstance(image_path, str) or not image_path.startswith("/") or len(image_path) > 4096:
                raise ValueError()
            instant = datetime.fromisoformat(stamp).astimezone(timezone.utc)
        except (ValueError, TypeError, UnicodeError, RecursionError):
            raise ObservationUnavailable("UNSUPPORTED_EVENT_SCHEMA") from None
        if not started <= instant.timestamp() <= ended:
            continue
        process = image_path.rsplit("/", 1)[-1]
        owned = _owned_path_matches(message, paths)
        category = _classification(message, process, owned)
        if category is None:
            continue
        if len(records) >= MAX_RECORDED_EVENTS:
            truncated = True
            continue
        records.append({"classification": category, "process": process,
                        "timestamp": instant.isoformat(timespec="microseconds"), "ownedFixtureMatch": owned})
    return records, truncated


def _quote_predicate(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def observe_upload_logs(filename, started, ended):
    """Called only after the fixed fixture's original upload fails, never on success."""
    result = {"format": "panelreply-native-upload-log-v1", "status": "UNAVAILABLE", "events": [],
              "scope": "original failed synthetic upload interval", "rawMessagesRecorded": False,
              "pathsRecorded": False, "credentialsRecorded": False,
              "limits": {"intervalSeconds": MAX_INTERVAL_SECONDS, "commandSeconds": COMMAND_SECONDS,
                         "stopSeconds": STOP_SECONDS, "combinedBytes": MAX_OUTPUT_BYTES,
                         "eventBytes": MAX_EVENT_BYTES, "scannedEvents": MAX_SCANNED_EVENTS,
                         "recordedEvents": MAX_RECORDED_EVENTS}}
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
        command = ["/usr/bin/log", "show", "--style", "ndjson", "--info", "--debug",
                   "--start", datetime.fromtimestamp(math.floor(started), timezone.utc).strftime("%Y-%m-%d %H:%M:%S%z"),
                   "--end", datetime.fromtimestamp(math.ceil(ended), timezone.utc).strftime("%Y-%m-%d %H:%M:%S%z"),
                   "--predicate", predicate]
        records, truncated = _parse_events(_bounded_stdout(command), paths, started, ended)
        result.update({"status": "MATCHES" if records else "NO_MATCH", "events": records, "eventsTruncated": truncated})
    except ObservationUnavailable as error:
        reason = error.args[0] if len(error.args) == 1 else None
        result["reason"] = reason if reason in UNAVAILABLE_REASONS else "OBSERVER_FAILED"
    except Exception:
        # Never include the exception text: subprocess/schema errors can contain
        # a command, a path, a message or an entire private output record.
        result["reason"] = "OBSERVER_FAILED"
    return result
