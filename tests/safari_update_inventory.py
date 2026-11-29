"""Uncredited, ordinary-user Safari update inventory after finalized evidence.

Only /usr/sbin/softwareupdate --list is invoked. No update package is selected,
downloaded or installed. Raw output is bounded in memory and never recorded.
The text parser recognises an observed CLI layout, not a stable Apple API.

Apple command support: www.apple.com/server/docs/Command_Line.pdf (2003),
and developer.apple.com/documentation/xcode/installing-the-command-line-tools.
Modern Label/Title/Version output observation: developer.apple.com/forums/
thread/823762 (reporter's output, not an Apple schema guarantee).
"""

import os
import re
import selectors
import subprocess
import sys
import time


COMMAND = ("/usr/sbin/softwareupdate", "--list")
COMMAND_SECONDS = 30
STOP_SECONDS = 1
MAX_OUTPUT_BYTES = 64 * 1024
READ_CHUNK = 4096
MAX_LINE_BYTES = 2048
MAX_LINES = 128
MAX_RECORDS = 32
MAX_SAFARI_RECORDS = 4
REASONS = frozenset(("UNSUPPORTED_HOST", "ORDINARY_USER_REQUIRED", "IDENTITY_UNAVAILABLE",
    "IDENTITY_MISMATCH", "IDENTITY_CHANGED", "COMMAND_TIME_LIMIT", "COMMAND_BYTE_LIMIT",
    "COMMAND_FAILED", "COMMAND_NOT_ACCESSIBLE", "COMMAND_IO_ERROR", "COMMAND_CLEANUP_UNCONFIRMED",
    "OUTPUT_ENCODING", "OUTPUT_LINE_LIMIT", "OUTPUT_RECORD_LIMIT", "UNSUPPORTED_OUTPUT_SCHEMA",
    "CONTRADICTORY_OUTPUT", "INCOMPLETE_OUTPUT", "UNSUPPORTED_SAFARI_RECORD", "OBSERVER_FAILED"))
IDENTITY_FIELDS = {"browser": ("bundleIdentifier", "version", "build", "infoPlistSha256", "executableSha256"),
                   "driver": ("version", "sha256"), "host": ("osVersion", "osBuild", "architecture")}
LABEL = re.compile(r"[*-] Label: (?P<label>[A-Za-z0-9][A-Za-z0-9 ._()+-]{0,159})")
DETAIL = re.compile(r"Title: (?P<title>[A-Za-z0-9][A-Za-z0-9 ._()+-]{0,127}), "
    r"Version: (?P<version>[A-Za-z0-9][A-Za-z0-9._+-]{0,63}), "
    r"Size: [0-9]{1,12}(?:K|KB|KiB|MB|MiB), Recommended: (?P<recommended>YES|NO),"
    r"(?: Action: (?P<action>restart),)?")
SAFARI_LABEL = re.compile(r"Safari[0-9][A-Za-z0-9._+-]{0,126}")
VERSION = re.compile(r"[0-9]{1,3}(?:\.[0-9]{1,3}){0,3}")


class InventoryUnavailable(Exception):
    pass


def _reason(error):
    value = error.args[0] if isinstance(error, InventoryUnavailable) and len(error.args) == 1 else None
    return value if isinstance(value, str) and value in REASONS else "OBSERVER_FAILED"


def safe_installation_identity(value):
    """Only fixed identity fields, never executable paths or arbitrary text."""
    try:
        result = {part: {key: value[part][key] for key in keys} for part, keys in IDENTITY_FIELDS.items()}
        browser, driver, host = (result[key] for key in ("browser", "driver", "host"))
        if any(not isinstance(item, str) for section in result.values() for item in section.values()):
            raise ValueError()
        if browser["bundleIdentifier"] != "com.apple.Safari" or not VERSION.fullmatch(browser["version"]) \
                or not re.fullmatch(r"[0-9A-Za-z.]{1,64}", browser["build"]) \
                or driver["version"] != "Included with Safari " + browser["version"] + " (" + browser["build"] + ")" \
                or not re.fullmatch(r"15\.[0-9]{1,3}(?:\.[0-9]{1,3})?", host["osVersion"]) \
                or not re.fullmatch(r"[0-9]{2}[A-Z][0-9]{1,5}[a-z]?", host["osBuild"]) \
                or host["architecture"] != "x86_64" \
                or any(not re.fullmatch(r"[0-9a-f]{64}", value) for value in (
                    browser["infoPlistSha256"], browser["executableSha256"], driver["sha256"])):
            raise ValueError()
        return result
    except (KeyError, TypeError, ValueError):
        raise InventoryUnavailable("IDENTITY_UNAVAILABLE") from None


def _command_record():
    return {"argv": list(COMMAND), "status": "NOT_RUN", "returnCode": None,
            "captureComplete": False, "stdoutBytes": 0, "stderrBytes": 0, "cleanup": "NOT_RUN"}


def _bounded_inventory(record):
    """Capture one fixed read-only command, with joint pipe and wall-time caps."""
    child, stdout, stderr, total = None, bytearray(), bytearray(), 0
    deadline = time.monotonic() + COMMAND_SECONDS
    failure = None
    try:
        child = subprocess.Popen(list(COMMAND), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, bufsize=0, shell=False,
            env={**os.environ, "LC_ALL": "C", "LANG": "C"})
        record["status"] = "RUNNING"
        with selectors.DefaultSelector() as selector:
            for pipe in (child.stdout, child.stderr):
                selector.register(pipe, selectors.EVENT_READ)
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise InventoryUnavailable("COMMAND_TIME_LIMIT")
                for key, _ in selector.select(min(remaining, 0.1)):
                    chunk = os.read(key.fd, min(READ_CHUNK, MAX_OUTPUT_BYTES + 1 - total))
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    total += len(chunk)
                    if total > MAX_OUTPUT_BYTES:
                        raise InventoryUnavailable("COMMAND_BYTE_LIMIT")
                    if key.fileobj is child.stdout:
                        stdout.extend(chunk)
                        record["stdoutBytes"] = len(stdout)
                    else:
                        stderr.extend(chunk)
                        record["stderrBytes"] = len(stderr)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise InventoryUnavailable("COMMAND_TIME_LIMIT")
        try:
            code = child.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            raise InventoryUnavailable("COMMAND_TIME_LIMIT") from None
        record["returnCode"] = code if type(code) is int and -128 <= code <= 255 else None
        record["captureComplete"] = True
        if type(code) is not int or code != 0:
            raise InventoryUnavailable("COMMAND_FAILED")
    except InventoryUnavailable as error:
        failure = _reason(error)
    except (FileNotFoundError, PermissionError):
        failure = "COMMAND_NOT_ACCESSIBLE"
    except OSError:
        failure = "COMMAND_IO_ERROR"
    except Exception:
        failure = "OBSERVER_FAILED"
    finally:
        if child is not None:
            try:
                if child.poll() is None:
                    child.kill()
                child.wait(timeout=STOP_SECONDS)
                record["cleanup"] = "REAPED"
            except (OSError, subprocess.TimeoutExpired):
                record["cleanup"] = "UNCONFIRMED"
                failure = failure or "COMMAND_CLEANUP_UNCONFIRMED"
            finally:
                for pipe in (child.stdout, child.stderr):
                    try:
                        if pipe is not None:
                            pipe.close()
                    except OSError:
                        record["cleanup"] = "UNCONFIRMED"
                        failure = failure or "COMMAND_CLEANUP_UNCONFIRMED"
    record["status"] = "INCONCLUSIVE" if failure else "COMPLETED"
    if failure:
        record["reason"] = failure
        raise InventoryUnavailable(failure)
    return bytes(stdout), bytes(stderr)


def _parse_inventory(stdout, stderr):
    if len(stdout) + len(stderr) > MAX_OUTPUT_BYTES:
        raise InventoryUnavailable("COMMAND_BYTE_LIMIT")
    markers = {"Software Update Tool": 0, "Finding available software": 0,
               "Software Update found the following new or updated software:": 0,
               "No new software available.": 0}
    records, candidates, labels, lines = 0, [], set(), 0
    for raw in (stdout, stderr):
        if raw and not raw.endswith(b"\n"):
            raise InventoryUnavailable("INCOMPLETE_OUTPUT")
        try:
            text = raw.decode("utf-8", errors="strict").replace("\r\n", "\n")
        except UnicodeError:
            raise InventoryUnavailable("OUTPUT_ENCODING") from None
        if any(ord(character) < 32 and character not in "\n\t" or ord(character) > 126 for character in text):
            raise InventoryUnavailable("OUTPUT_ENCODING")
        pending = None
        # Every physical line consumes the same budget, including whitespace.
        # The final split sentinel is not another line after the required LF.
        for line in text.split("\n")[:-1]:
            lines += 1
            if lines > MAX_LINES or len(line.encode()) > MAX_LINE_BYTES:
                raise InventoryUnavailable("OUTPUT_LINE_LIMIT")
            if not line.strip():
                continue
            line = line.strip()
            if pending is not None:
                detail = DETAIL.fullmatch(line)
                if detail is None:
                    raise InventoryUnavailable("UNSUPPORTED_OUTPUT_SCHEMA")
                fields = detail.groupdict()
                records += 1
                if records > MAX_RECORDS:
                    raise InventoryUnavailable("OUTPUT_RECORD_LIMIT")
                if pending in labels:
                    raise InventoryUnavailable("CONTRADICTORY_OUTPUT")
                labels.add(pending)
                if pending.lower().startswith("safari") or fields["title"].lower().startswith("safari"):
                    if fields["title"] != "Safari" or not SAFARI_LABEL.fullmatch(pending) or not VERSION.fullmatch(fields["version"]):
                        raise InventoryUnavailable("UNSUPPORTED_SAFARI_RECORD")
                    candidates.append({"identifier": pending, "title": "Safari", "version": fields["version"],
                        "recommended": fields["recommended"],
                        "actionRequirement": "RESTART_REPORTED" if fields["action"] == "restart" else "NOT_REPORTED"})
                    if len(candidates) > MAX_SAFARI_RECORDS:
                        raise InventoryUnavailable("OUTPUT_RECORD_LIMIT")
                pending = None
            elif line in markers:
                markers[line] += 1
                if markers[line] > 1:
                    raise InventoryUnavailable("CONTRADICTORY_OUTPUT")
            else:
                label = LABEL.fullmatch(line)
                if label is None:
                    raise InventoryUnavailable("UNSUPPORTED_OUTPUT_SCHEMA")
                pending = label["label"]
        if pending is not None:
            raise InventoryUnavailable("INCOMPLETE_OUTPUT")
    listed, empty = markers["Software Update found the following new or updated software:"], markers["No new software available."]
    if not markers["Software Update Tool"] or not markers["Finding available software"]:
        raise InventoryUnavailable("INCOMPLETE_OUTPUT")
    if listed and empty or empty and records:
        raise InventoryUnavailable("CONTRADICTORY_OUTPUT")
    if not ((listed == 1 and records > 0 and not empty) or (empty == 1 and not listed and not records)):
        raise InventoryUnavailable("INCOMPLETE_OUTPUT")
    return {"status": "PARSED", "records": records, "nonSafariRecords": records - len(candidates),
            "statement": "CLI_REPORTED_NO_UPDATES" if empty else "SAFARI_CANDIDATES_REPORTED" if candidates else "NO_SAFARI_CANDIDATE_REPORTED",
            "candidates": candidates}


def observe_safari_update_inventory(identity_reader, expected_identity):
    result = {"format": "panelreply-native-safari-update-inventory-v1", "status": "INCONCLUSIVE",
        "productTestCredit": 0, "scope": "ordinary-user inventory on the original Intel macOS 15 installation",
        "rawOutputRecorded": False, "pathsRecorded": False, "credentialsRecorded": False,
        "limits": {"commandSeconds": COMMAND_SECONDS, "stopSeconds": STOP_SECONDS,
                   "combinedBytes": MAX_OUTPUT_BYTES, "lineBytes": MAX_LINE_BYTES, "lines": MAX_LINES,
                   "records": MAX_RECORDS, "safariRecords": MAX_SAFARI_RECORDS},
        "command": _command_record(), "installation": {"before": None, "after": None, "matchesOriginal": False, "stable": False},
        "inventory": {"status": "INCONCLUSIVE", "statement": None, "candidates": []},
        "limitations": ["Inventory only. No update is selected, downloaded or installed.",
                        "A reported candidate is not proof of successful installation or a fix for the native read failure.",
                        "The text layout is an observed CLI format, not a stable Apple machine-readable schema.",
                        "An absent action is NOT_REPORTED, not proof that restart, authentication or other steps are unnecessary.",
                        "A reported empty list describes only this completed command on this host at this time."]}
    expected = None
    try:
        if sys.platform != "darwin":
            raise InventoryUnavailable("UNSUPPORTED_HOST")
        if os.geteuid() == 0:
            raise InventoryUnavailable("ORDINARY_USER_REQUIRED")
        expected = safe_installation_identity(expected_identity)
        result["installation"]["before"] = safe_installation_identity(identity_reader())
        result["installation"]["matchesOriginal"] = result["installation"]["before"] == expected
        if not result["installation"]["matchesOriginal"]:
            raise InventoryUnavailable("IDENTITY_MISMATCH")
        result["inventory"] = _parse_inventory(*_bounded_inventory(result["command"]))
    except Exception as error:
        result["reason"] = _reason(error)
    finally:
        if result["installation"]["before"] is not None:
            try:
                after = safe_installation_identity(identity_reader())
                result["installation"]["after"] = after
                result["installation"]["stable"] = result["installation"]["before"] == after
                if after != expected or not result["installation"]["stable"]:
                    result["reason"] = result.get("reason", "IDENTITY_CHANGED")
            except Exception:
                result["reason"] = result.get("reason", "IDENTITY_UNAVAILABLE")
    if "reason" in result:
        result["inventory"] = {"status": "INCONCLUSIVE", "statement": None, "candidates": []}
    else:
        result["status"] = "OBSERVED"
    return result
