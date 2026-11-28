"""Bounded structural metadata from a process-associated Safari diagnostic log.

This does not recognize Safari's record framing or prove a record's session.
No raw log, pathname, session token, script or unknown string is returned.
"""

import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time

from safari_pty_inventory import _capture


MAX_ENTRIES = 64
LSOF_BYTES = 64 * 1024
LSOF_SECONDS = 2
MAX_FILE_BYTES = 1024 * 1024
MAX_LINES = 4096
MAX_LINE_BYTES = 64 * 1024
MAX_SAMPLES = 24
READ_SECONDS = 2
MARKERS = {"AutomationProtocol: SEND ": "AUTOMATION_SEND_MARKER",
           "AutomationProtocol: RECV ": "AUTOMATION_RECV_MARKER",
           "HTTPServer: ": "HTTP_SERVER_MARKER"}
METHODS = {"Automation.setFilesToSelectForFileUpload": "LEGACY_FILE_METHOD_LITERAL",
           "Automation.setFilesForInputFileUpload": "DIRECT_FILE_METHOD_LITERAL"}
KEYS = frozenset(("id", "method", "params", "result", "error", "sessionId", "value",
                  "capabilities", "filenames", "fileContents", "browsingContextHandle", "nodeHandle", "frameHandle"))
TOKEN = re.compile(r"(?P<DATE>[0-9]{4}-[0-9]{2}-[0-9]{2})|"
                   r"(?P<TIME>[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?(?:Z|[+-][0-9]{2}:?[0-9]{2})?)|"
                   r"(?P<SPACE>[ \t]+)|(?P<HEX>0x[0-9a-fA-F]+)|(?P<NUMBER>[0-9]+)|"
                   r"(?P<WORD>[a-zA-Z_]+)|(?P<OPEN_BRACKET>\[)|(?P<CLOSE_BRACKET>\])|"
                   r"(?P<OPEN_PAREN>\()|(?P<CLOSE_PAREN>\))|(?P<COLON>:)|(?P<DOT>\.)|"
                   r"(?P<DASH>-)|(?P<SLASH>/)|(?P<QUOTE>[\"'])|(?P<OTHER>.)")


class Unavailable(Exception):
    pass


class Descriptors:
    """Track each acquired FD through one close attempt, including failures.

    An uncertain close is never retried after native code may reuse its number.
    Other acquired FDs still receive cleanup attempts.
    """
    def __init__(self):
        self.owned = set()
        self.uncertain = False
        self.opened = self.close_attempts = 0

    def open(self, *args, **kwargs):
        descriptor = os.open(*args, **kwargs)
        self.owned.add(descriptor)
        self.opened += 1
        return descriptor

    def close(self, descriptor):
        if descriptor not in self.owned:
            return
        self.owned.remove(descriptor)
        self.close_attempts += 1
        try:
            os.close(descriptor)
        except OSError:
            self.uncertain = True
            raise

    def finish(self):
        for descriptor in tuple(self.owned):
            try:
                self.close(descriptor)
            except OSError:
                pass


def require(value, reason):
    if not value:
        raise Unavailable(reason)


def kind(value):
    if value is None:
        return "NULL"
    if type(value) is bool:
        return "BOOLEAN"
    if type(value) is int:
        return "INTEGER"
    if type(value) is float:
        return "NUMBER"
    if isinstance(value, str):
        return "STRING"
    if isinstance(value, dict):
        return "OBJECT"
    if isinstance(value, list):
        return "ARRAY"
    return "OTHER"


def _object(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, "DUPLICATE_JSON_KEY")
        value[key] = item
    return value


def _json_shape(text, fixture, session):
    # Check nesting before calling the decoder. Unknown framing is still
    # unknown even when the selected physical-line suffix is valid JSON.
    depth, quoted, escaped = 0, False, False
    for char in text:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in "[{":
            depth += 1
            require(depth <= 16, "JSON_DEPTH_LIMIT")
        elif char in "]}":
            depth -= 1
    try:
        value = json.loads(text, object_pairs_hook=_object,
                           parse_constant=lambda _value: (_ for _ in ()).throw(Unavailable("JSON_CONSTANT")))
    except (ValueError, UnicodeError, RecursionError):
        return {"status": "NOT_COMPLETE_JSON"}
    record = {"status": "PARSED_PHYSICAL_SUFFIX", "type": kind(value)}
    if not isinstance(value, dict):
        return record
    record["fields"] = {key: kind(value[key]) for key in sorted(KEYS.intersection(value))}
    record["unknownKeyCount"] = len(set(value) - KEYS)
    record["methodValueClass"] = METHODS.get(value.get("method"), "OTHER_OR_MISSING") \
        if isinstance(value.get("method"), str) else "OTHER_OR_MISSING"
    params = value.get("params")
    if isinstance(params, dict):
        record["parameterFields"] = {key: kind(params[key]) for key in sorted(KEYS.intersection(params))}
        record["unknownParameterKeyCount"] = len(set(params) - KEYS)
        names = params.get("filenames")
        record["filenameListCount"] = len(names) if isinstance(names, list) else None
        record["singleFixturePathLiteralMatch"] = bool(isinstance(names, list) and len(names) == 1
                                                        and isinstance(names[0], str) and names[0] == fixture)
    matches = []
    if isinstance(value.get("sessionId"), str):
        matches.append({"field": "sessionId", "matchesKnownSessionLiteral": value["sessionId"] == session})
    if isinstance(value.get("value"), dict) and isinstance(value["value"].get("sessionId"), str):
        matches.append({"field": "value.sessionId", "matchesKnownSessionLiteral": value["value"]["sessionId"] == session})
    if matches:
        record["sessionLiteralComparisons"] = matches
    return record


def observe_structure(raw, fixture, session, *, clock=time.monotonic):
    """Lexical/schema observations only. No record or session interpretation."""
    require(len(raw) <= MAX_FILE_BYTES, "TRACE_BYTE_LIMIT")
    deadline = clock() + READ_SECONDS
    lines = raw.split(b"\n") if raw else []
    terminated = raw.endswith(b"\n")
    if terminated:
        lines.pop()
    result = {"status": "SCHEMA_OBSERVED", "recordFraming": "UNESTABLISHED",
        "ownSessionCorrelation": "UNESTABLISHED", "selectionCommandConclusion": None,
        "physicalLines": len(lines), "finalLineTerminated": terminated,
        "utf8": "UNOBSERVED", "samples": [], "samplesTruncated": False,
        "markerLineCounts": dict.fromkeys(MARKERS.values(), 0),
        "lineShapeCounts": {}, "lineEndingCounts": {"CRLF": 0, "LF": 0, "FRAGMENT": int(bool(raw) and not terminated)}}
    require(len(lines) <= MAX_LINES, "TRACE_LINE_LIMIT")
    seen = set()
    for index, line in enumerate(lines, 1):
        require(clock() < deadline, "TRACE_PARSE_TIME_LIMIT")
        require(len(line) <= MAX_LINE_BYTES, "TRACE_LINE_BYTE_LIMIT")
        if line.endswith(b"\r") and (terminated or index < len(lines)):
            line = line[:-1]
            result["lineEndingCounts"]["CRLF"] += 1
        elif terminated or index < len(lines):
            result["lineEndingCounts"]["LF"] += 1
        text = line.decode("utf-8", errors="strict")
        result["utf8"] = "VALID"
        sample = {"lineIndex": index, "lineBytes": len(line), "lineShape": "EMPTY" if not line else "OTHER"}
        found = [(text.find(marker), marker, label) for marker, label in MARKERS.items() if marker in text]
        for _position, _marker, label in found:
            result["markerLineCounts"][label] += 1
        if any(ord(char) < 32 and char != "\t" or ord(char) == 127 for char in text):
            sample["lineShape"] = "CONTROL_PRESENT"
        elif found:
            position, marker, label = min(found)
            prefix = text[:position]
            sample.update({"lineShape": "FIXED_MARKER_PRESENT", "marker": label,
                "markerPosition": "LINE_START" if position == 0 else "AFTER_WHITESPACE" if prefix.isspace() else "AFTER_OTHER",
                "prefixBytes": len(prefix.encode()), "prefixTokens": [], "prefixTruncated": len(prefix.encode()) > 256})
            for token in TOKEN.finditer(prefix.encode()[:256].decode("utf-8", errors="ignore")):
                if len(sample["prefixTokens"]) == 48:
                    sample["prefixTruncated"] = True
                    break
                sample["prefixTokens"].append(token.lastgroup)
            suffix = text[position + len(marker):].strip(" \t")
            sample["suffixStarts"] = "OBJECT" if suffix.startswith("{") else "ARRAY" if suffix.startswith("[") else "OTHER"
            if suffix.startswith(("{", "[")):
                try:
                    sample["jsonShape"] = _json_shape(suffix, fixture, session)
                except Unavailable as error:
                    sample["jsonShape"] = {"status": error.args[0]}
        elif text.lstrip(" \t").startswith(("{", "[")):
            sample["lineShape"] = "JSON_LIKE_LINE"
            try:
                sample["jsonShape"] = _json_shape(text.strip(" \t"), fixture, session)
            except Unavailable as error:
                sample["jsonShape"] = {"status": error.args[0]}
        shape = sample["lineShape"]
        result["lineShapeCounts"][shape] = result["lineShapeCounts"].get(shape, 0) + 1
        signature = json.dumps({key: value for key, value in sample.items() if key not in {"lineIndex", "lineBytes"}}, sort_keys=True)
        if signature not in seen:
            seen.add(signature)
            if len(result["samples"]) < MAX_SAMPLES:
                result["samples"].append(sample)
            else:
                result["samplesTruncated"] = True
    return result


def _metadata(value):
    return {"device": value.st_dev, "inode": value.st_ino, "uid": value.st_uid,
            "links": value.st_nlink, "mode": value.st_mode, "bytes": value.st_size,
            "modifiedNs": value.st_mtime_ns, "changedNs": value.st_ctime_ns}


def _safe_regular(value):
    return stat.S_ISREG(value["mode"]) and value["uid"] == os.getuid() and value["links"] == 1


def _snapshot(parent, descriptors):
    try:
        descriptor = descriptors.open("com.apple.WebDriver", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    except FileNotFoundError:
        # Only absence at the final-directory open is an empty snapshot.
        return None, {}, {"status": "DIRECTORY_ABSENT", "entries": 0}, None
    try:
        info = os.fstat(descriptor)
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid(), "LOG_DIRECTORY_UNCONFIRMED")
        values = {}
        with os.scandir(descriptor) as entries:
            for entry in entries:
                require(len(values) < MAX_ENTRIES, "DIRECTORY_ENTRY_LIMIT")
                values[entry.name] = _metadata(entry.stat(follow_symlinks=False))
        return descriptor, values, {"status": "OBSERVED", "entries": len(values)}, (info.st_dev, info.st_ino)
    except Exception:
        descriptors.close(descriptor)
        raise


def _open_parent(home, descriptors):
    require(home.is_absolute() and ".." not in home.parts and len(home.parts) <= 32, "HOME_PATH_UNCONFIRMED")
    descriptor = descriptors.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for component in (*home.parts[1:], "Library", "Logs"):
            next_descriptor = descriptors.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=descriptor)
            descriptors.close(descriptor)
            descriptor = next_descriptor
        require(os.fstat(descriptor).st_uid == os.getuid(), "LOG_PARENT_UNCONFIRMED")
        return descriptor
    except Exception:
        descriptors.finish()
        raise


ASSOCIATION_COUNTER_KEYS = ("fileRecords", "regularRecords", "accessWriteOnly", "accessReadWrite",
    "accessReadOnly", "accessMissingOrOther", "writableRegularRecords", "candidatePathMatches",
    "identitySyntaxValid", "deviceMatches", "inodeMatches", "identityMatches")


class _AssociationCounts:
    """Publish fixed counts without changing the association parser's decision."""
    def __init__(self, collector):
        self.collector = collector if type(collector) is dict else None
        self.counts = None
        self.failed = True
        if self.collector is None:
            return
        try:
            self.collector["filterCounts"] = {"status": "UNAVAILABLE", "scanComplete": False,
                "scope": "UNAVAILABLE", "counts": None, "reason": "COUNTER_OBSERVER_FAILED"}
            self.counts = dict.fromkeys(ASSOCIATION_COUNTER_KEYS, 0)
            self.failed = False
        except Exception:
            pass

    @staticmethod
    def _updated(counts, event, fields, metadata):
        updated = counts.copy()
        if event == "FILE_RECORD":
            updated["fileRecords"] += 1
            if fields.get(b"t") == b"REG":
                updated["regularRecords"] += 1
                key = {b"w": "accessWriteOnly", b"u": "accessReadWrite", b"r": "accessReadOnly"}.get(
                    fields.get(b"a"), "accessMissingOrOther")
                updated[key] += 1
        elif event == "WRITABLE_REGULAR":
            updated["writableRegularRecords"] += 1
        elif event == "CANDIDATE_PATH":
            updated["candidatePathMatches"] += 1
        elif event == "IDENTITY_SYNTAX":
            updated["identitySyntaxValid"] += 1
            updated["deviceMatches"] += int(int(fields[b"D"], 16) == metadata["device"])
            updated["inodeMatches"] += int(int(fields[b"i"]) == metadata["inode"])
        elif event == "IDENTITY_MATCH":
            updated["identityMatches"] += 1
        else:
            raise ValueError("Unknown counter event")
        if set(updated) != set(ASSOCIATION_COUNTER_KEYS) or any(
                type(value) is not int or not 0 <= value <= 256 for value in updated.values()):
            raise ValueError("Invalid counter state")
        return updated

    def record(self, event, fields=None, metadata=None):
        if self.failed:
            return
        try:
            self.counts = self._updated(self.counts, event, fields, metadata)
        except Exception:
            self.failed = True

    def finish(self, scan_complete):
        if self.collector is None or self.failed:
            return
        try:
            counts = self.counts.copy()
            if type(counts) is not dict or set(counts) != set(ASSOCIATION_COUNTER_KEYS) or any(
                    type(value) is not int or not 0 <= value <= 256 for value in counts.values()):
                raise ValueError("Invalid counter state")
            require(counts["regularRecords"] <= counts["fileRecords"]
                and counts["regularRecords"] == sum(counts[key] for key in (
                    "accessWriteOnly", "accessReadWrite", "accessReadOnly", "accessMissingOrOther"))
                and counts["writableRegularRecords"] == counts["accessWriteOnly"] + counts["accessReadWrite"]
                and counts["candidatePathMatches"] <= counts["writableRegularRecords"]
                and counts["identitySyntaxValid"] <= counts["candidatePathMatches"]
                and counts["deviceMatches"] <= counts["identitySyntaxValid"]
                and counts["inodeMatches"] <= counts["identitySyntaxValid"]
                and counts["identityMatches"] <= min(counts["deviceMatches"], counts["inodeMatches"]),
                "COUNTER_OBSERVER_FAILED")
            self.collector["filterCounts"] = {"status": "OBSERVED" if scan_complete else "INCOMPLETE",
                "scanComplete": scan_complete, "scope": "COMPLETE_RECORD_SET" if scan_complete else "VALIDATED_PREFIX",
                "counts": counts}
        except Exception:
            pass


def parse_association(raw, pid, directory, candidates, *, collector=None):
    """Parse explicit NUL lsof fields without exporting their names/values."""
    observation = _AssociationCounts(collector)
    scan_complete = False
    try:
        require(raw and len(raw) <= LSOF_BYTES and raw.endswith(b"\x00\n"), "LSOF_FORMAT_UNCONFIRMED")
        blocks = raw.split(b"\x00\n")[:-1]
        require(1 <= len(blocks) <= 257, "LSOF_RECORD_LIMIT")
        require(blocks[0] == ("p" + str(pid)).encode(), "LSOF_PID_UNCONFIRMED")
        matches = []
        for block in blocks[1:]:
            require(block.startswith(b"f"), "LSOF_FILE_SET_UNCONFIRMED")
            fields = {}
            for field in block.split(b"\x00"):
                require(field and field[:1] in (b"f", b"a", b"D", b"i", b"n", b"t"), "LSOF_FIELD_UNCONFIRMED")
                key = field[:1]
                require(key not in fields, "LSOF_FIELD_UNCONFIRMED")
                fields[key] = field[1:]
            require(re.fullmatch(rb"[0-9]{1,3}", fields.get(b"f", b"")) and int(fields[b"f"]) <= 255,
                    "LSOF_DESCRIPTOR_UNCONFIRMED")
            observation.record("FILE_RECORD", fields)
            if fields.get(b"t") != b"REG" or fields.get(b"a") not in {b"w", b"u"}:
                continue
            observation.record("WRITABLE_REGULAR")
            for name, metadata in candidates.items():
                if fields.get(b"n") != os.fsencode(str(directory / name)):
                    continue
                observation.record("CANDIDATE_PATH")
                require(re.fullmatch(rb"0x[0-9a-fA-F]{1,16}", fields.get(b"D", b""))
                        and re.fullmatch(rb"[0-9]{1,20}", fields.get(b"i", b"")), "LSOF_IDENTITY_UNCONFIRMED")
                observation.record("IDENTITY_SYNTAX", fields, metadata)
                require(int(fields[b"D"], 16) == metadata["device"] and int(fields[b"i"]) == metadata["inode"],
                        "LSOF_IDENTITY_MISMATCH")
                observation.record("IDENTITY_MATCH")
                matches.append((name, metadata))
        scan_complete = True
        require(len(matches) == 1, "LOG_ASSOCIATION_MISSING" if not matches else "LOG_ASSOCIATION_AMBIGUOUS")
        return matches[0]
    finally:
        observation.finish(scan_complete)


class TraceMetadata:
    def __init__(self, *, home=None, capture=_capture, platform=None, enabled=None):
        self.home = Path.home() if home is None else Path(home)
        self.capture = capture
        self.platform = sys.platform if platform is None else platform
        self.enabled = os.environ.get("PANELREPLY_SAFARI_TRACE_METADATA") == "1" if enabled is None else enabled
        self.descriptors = Descriptors()
        self.parent = self.before_descriptor = self.directory = self.process = None
        self.before = {}
        self.before_directory = None
        self.associated_directory = None
        self.candidate = None
        self.session = self.fixture = None
        self.result = {"format": "panelreply-safari-driver-trace-metadata-v1", "status": "NOT_RUN",
            "productTestCredit": 0, "countedAsProductEvidence": False, "ownSessionCorrelation": "UNESTABLISHED",
            "recordFraming": "UNESTABLISHED", "selectionCommandConclusion": None,
            "rawTextRecorded": False, "pathsRecorded": False, "scriptsRecorded": False, "tokensRecorded": False,
            "before": {"status": "NOT_RUN"}, "after": {"status": "NOT_RUN"},
            "service": {"status": "NOT_OBSERVED"}, "association": {"status": "NOT_RUN"},
            "content": {"status": "NOT_READ"}, "metadataDescriptors": "NOT_OPENED",
            "limits": {"directoryEntries": MAX_ENTRIES, "lsofInvocations": 1, "lsofSeconds": LSOF_SECONDS,
                "lsofBytes": LSOF_BYTES, "fileBytesRetained": MAX_FILE_BYTES,
                "fileBytesReadIncludingSentinel": MAX_FILE_BYTES + 1, "physicalLines": MAX_LINES,
                "lineBytes": MAX_LINE_BYTES, "schemaSamples": MAX_SAMPLES, "readSeconds": READ_SECONDS,
                "parseSeconds": READ_SECONDS, "filesystemBudgetsAreCooperative": True},
            "limitations": ["A process-open association is not proof of creation, sole writer or session.",
                "Markers and parsed physical-line suffixes describe structure, not commands executed by our session.",
                "The native logger has no configured byte cap. Observer read limits do not cap bytes it writes.",
                "No absence, successful file grant or product result follows from this metadata."]}

    def _unavailable(self, reason):
        self.result.update({"status": "UNAVAILABLE", "reason": reason})

    def before_start(self):
        if self.enabled is not True or self.platform != "darwin":
            self.result["status"] = "DISABLED"
            return
        try:
            self.parent = _open_parent(self.home, self.descriptors)
            self.result["metadataDescriptors"] = "OPEN"
            self.before_descriptor, self.before, self.result["before"], self.before_directory = _snapshot(self.parent, self.descriptors)
            self.result["status"] = "PREPARED"
        except Unavailable as error:
            self._unavailable(error.args[0])
        except (OSError, ValueError):
            self._unavailable("DIRECTORY_UNAVAILABLE")

    def before_close(self, native, fixture):
        if self.result["status"] != "PREPARED":
            return
        try:
            self.process = native.service.process
            args, pid = self.process.args, self.process.pid
            require(isinstance(args, (list, tuple)) and len(args) == 4
                    and args[0] == "/usr/bin/safaridriver" and args[1] == "-p"
                    and isinstance(args[2], str) and re.fullmatch(r"[0-9]{1,5}", args[2])
                    and 1 <= int(args[2]) <= 65535 and args[3] == "--diagnose", "DIAGNOSE_ARGV_UNCONFIRMED")
            require(type(pid) is int and 1 <= pid <= 2147483647 and self.process.poll() is None, "OWNED_SERVICE_NOT_LIVE")
            session = native.driver.session_id
            require(isinstance(session, str) and 1 <= len(session) <= 256
                    and hashlib.sha256(session.encode()).hexdigest() == native.evidence.get("sessionSha256"), "KNOWN_SESSION_UNCONFIRMED")
            self.session, self.fixture = session, str(fixture)
            self.result["service"] = {"status": "OBSERVED", "pid": pid, "installedPathAndDiagnoseArgv": True,
                "liveBeforeAssociation": True, "knownSessionSha256": native.evidence["sessionSha256"]}
            self.directory, after, self.result["after"], directory_identity = _snapshot(self.parent, self.descriptors)
            self.associated_directory = directory_identity
            require(self.directory is not None and (self.before_directory is None or self.before_directory == directory_identity),
                    "LOG_DIRECTORY_CHANGED_OR_MISSING")
            old_identities = {(item["device"], item["inode"]) for item in self.before.values()}
            candidates = {name: value for name, value in after.items() if name not in self.before
                and (value["device"], value["inode"]) not in old_identities and _safe_regular(value)}
            self.result["association"]["newRegularCandidates"] = len(candidates)
            require(candidates, "NO_NEW_REGULAR_LOG")
            argv = ["/usr/sbin/lsof", "-nP", "-a", "-p", str(pid), "-d", "0-255", "-F0pfaDint"]
            command, stdout, stderr = self.capture(argv, LSOF_SECONDS, stdout_pty=False, max_bytes=LSOF_BYTES)
            self.result["association"]["command"] = command
            live = self.process.poll() is None
            self.result["service"]["liveAfterAssociation"] = live
            require(live, "OWNED_SERVICE_NOT_LIVE")
            require(command.get("status") == "COMPLETED" and command.get("returnCode") == 0
                    and command.get("captureComplete") is True and command.get("cleanup") == "OWNED_PROCESS_REAPED"
                    and command.get("descriptors") == "CLOSED" and not stderr, "LSOF_CAPTURE_UNCONFIRMED")
            self.candidate = parse_association(stdout, pid, self.home / "Library/Logs/com.apple.WebDriver", candidates,
                collector=self.result["association"])
            self.result["association"].update({"status": "PROCESS_OPEN_ASSOCIATION", "writableRegularDescriptor": True,
                "sameDeviceAndInode": True, "newEntry": True, "soleWriterEstablished": False, "creationEstablished": False})
        except Unavailable as error:
            self._unavailable(error.args[0])
        except Exception:
            self._unavailable("ASSOCIATION_OBSERVER_FAILED")

    def finish(self, session_closed):
        descriptor = None
        try:
            if self.candidate is None:
                return self.result
            exit_code = self.process.poll()
            require(session_closed is True and type(exit_code) is int and -128 <= exit_code <= 255,
                    "OWNED_SERVICE_CLOSE_UNCONFIRMED")
            self.result["service"]["exitObservedAfterClose"] = True
            directory = os.stat("com.apple.WebDriver", dir_fd=self.parent, follow_symlinks=False)
            held = os.fstat(self.directory)
            require(stat.S_ISDIR(directory.st_mode) and directory.st_uid == os.getuid()
                    and (directory.st_dev, directory.st_ino) == (held.st_dev, held.st_ino) == self.associated_directory,
                    "LOG_DIRECTORY_CHANGED_AFTER_CLOSE")
            self.result["association"]["sameDirectoryEntryAfterClose"] = True
            name, associated = self.candidate
            descriptor = self.descriptors.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=self.directory)
            before = _metadata(os.fstat(descriptor))
            require(_safe_regular(before) and all(before[key] == associated[key] for key in ("device", "inode", "uid", "links", "mode")),
                    "LOG_OBJECT_CHANGED")
            require(before == _metadata(os.stat(name, dir_fd=self.directory, follow_symlinks=False)), "LOG_OBJECT_CHANGED")
            self.result["content"] = {"status": "READ_ATTEMPTED", "observedFileBytes": before["bytes"]}
            require(0 <= before["bytes"] <= MAX_FILE_BYTES, "TRACE_BYTE_LIMIT")
            deadline = time.monotonic() + READ_SECONDS
            data = bytearray()
            read_bytes = 0
            while True:
                require(time.monotonic() < deadline, "TRACE_READ_TIME_LIMIT")
                chunk = os.read(descriptor, min(65536, MAX_FILE_BYTES + 1 - len(data)))
                if not chunk:
                    break
                read_bytes += len(chunk)
                capacity = MAX_FILE_BYTES - len(data)
                data.extend(chunk[:capacity])
                self.result["content"].update({"bytesReadIncludingSentinel": read_bytes, "retainedBytes": len(data)})
                require(len(chunk) <= capacity, "TRACE_BYTE_LIMIT")
            after = _metadata(os.fstat(descriptor))
            require(before == after == _metadata(os.stat(name, dir_fd=self.directory, follow_symlinks=False))
                    and len(data) == before["bytes"], "LOG_CHANGED_DURING_READ")
            self.result["content"].update({"status": "READ_COMPLETE", "bytesRead": len(data),
                "sha256": hashlib.sha256(data).hexdigest(), "hashScope": "COMPLETE_ASSOCIATED_FILE",
                "stableMetadata": True, "fileReadComplete": True})
            self.result["structure"] = observe_structure(bytes(data), self.fixture, self.session)
            self.result["status"] = "METADATA_OBSERVED"
        except Unavailable as error:
            self._unavailable(error.args[0])
        except UnicodeError:
            self._unavailable("TRACE_UTF8_UNCONFIRMED")
        except Exception:
            self._unavailable("TRACE_READ_UNAVAILABLE")
        finally:
            self.descriptors.finish()
            self.directory = self.before_descriptor = self.parent = None
            self.session = self.fixture = self.before = self.candidate = None
            self.result["metadataDescriptors"] = "UNCONFIRMED" if self.descriptors.uncertain else "CLOSED"
            self.result["descriptorCounts"] = {"opened": self.descriptors.opened, "closeAttempts": self.descriptors.close_attempts}
            if self.descriptors.uncertain:
                self._unavailable("METADATA_CLEANUP_UNCONFIRMED")
        return self.result
