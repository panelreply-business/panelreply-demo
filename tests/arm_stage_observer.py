"""Uncredited, opt-in Python boundary records for one ARM WebKit suite.

No browser object is read by this module. A terminal record describes only the
records written before descriptor close. The separate fixed runner log line
reports the one-attempt close outcome. Neither is a product result.
"""

import hashlib
import json
import os
import platform
import re
import stat
import sys


FORMAT = "panelreply-arm-stage-observation-v1"
DIRECTORY = "panelreply-arm-stage-diagnostic"
FILENAME = "stages.ndjson"
MAX_EVENTS = 2048
MAX_EVENT_BYTES = 128
MAX_HEADER_BYTES = 512
MAX_TERMINAL_BYTES = 256
MAX_CLOSE_LOG_BYTES = 1024
MAX_FILE_BYTES = 256 * 1024
MAX_PARENT_COMPONENTS = 32
MAX_PARENT_BYTES = 4096
MAX_MANIFEST_ENTRIES = 1024
MAX_MANIFEST_PATH_BYTES = 256
MAX_MANIFEST_BYTES = 256 * 1024
OUTPUT_DIRECTORY = "_runner_file_commands"
OWNERSHIP_OUTPUT = b"\npanelreply_arm_stage_owned=true\n"
MAX_OUTPUT_EXISTING_BYTES = 64 * 1024
CLASS_LAYOUT = (
    ("browser_test.DemoBrowserTests", 11),
    ("intake_browser_test.IntakeBrowserTests", 42),
    ("ui_browser_test.WorkspaceBrowserTests", 12),
    ("design_browser_test.DesignBrowserTests", 27),
)
RESULT_STAGES = frozenset(("result_start", "result_update", "result_stop"))
RUNNER_STAGES = frozenset(("suite_run", "source_after", "report_write"))
INTAKE_STAGES = frozenset((
    "setup", "new_context", "route", "new_page", "default_timeout",
    "pageerror_handler", "console_handler", "goto", "method", "teardown",
    "context_close",
))
CLASS_STAGES = frozenset((
    "class_setup", "playwright_start", "browser_launch", "class_teardown",
    "browser_close", "playwright_stop", "server_shutdown", "server_close",
    "thread_join", "directory_cleanup",
))
EDGES = frozenset(("ENTER", "RETURN", "RAISE"))
REASONS = frozenset((
    "NONE", "SETUP_ERROR", "IDENTITY_UNCONFIRMED", "EVENT_LIMIT", "BYTE_LIMIT",
    "ENCODING_ERROR", "WRITE_ERROR", "SCHEMA_ERROR", "OBSERVATION_ERROR",
))
_ACTIVE = None


def _json_line(value):
    return (json.dumps(value, separators=(",", ":"), ensure_ascii=True) + "\n").encode("ascii")


def _parent_spec():
    parent = os.environ.get("RUNNER_TEMP")
    if type(parent) is not str or not parent.startswith("/") or len(parent.encode("utf-8")) > MAX_PARENT_BYTES:
        return None
    components = parent.split("/")[1:]
    if not components or len(components) > MAX_PARENT_COMPONENTS or any(part in ("", ".", "..") for part in components):
        return None
    if not all(hasattr(os, name) for name in ("O_DIRECTORY", "O_NOFOLLOW", "O_CLOEXEC", "O_NONBLOCK", "geteuid")):
        return None
    return parent, components


def _manifest_matches(source):
    manifest = source.get("sourceManifest")
    if type(manifest) is not list or not 1 <= len(manifest) <= MAX_MANIFEST_ENTRIES:
        return False
    paths = []
    canonical_bytes = 2
    canonical_hash = hashlib.sha256(b"[")
    for entry in manifest:
        if type(entry) is not dict or set(entry) != {"path", "sha256"}:
            return False
        path, digest = entry["path"], entry["sha256"]
        if (type(path) is not str or not path.isascii() or not 1 <= len(path) <= MAX_MANIFEST_PATH_BYTES
                or re.fullmatch(r"[A-Za-z0-9_.@/+\-]+", path) is None
                or any(part in ("", ".", "..") for part in path.split("/"))
                or type(digest) is not str or re.fullmatch(r"[0-9a-f]{64}", digest) is None):
            return False
        raw = json.dumps({"path": path, "sha256": digest}, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        canonical_bytes += len(raw) + bool(paths)
        if canonical_bytes > MAX_MANIFEST_BYTES:
            return False
        if paths:
            canonical_hash.update(b",")
        canonical_hash.update(raw)
        paths.append(path)
    if paths != sorted(paths) or len(set(paths)) != len(paths):
        return False
    canonical_hash.update(b"]")
    return canonical_hash.hexdigest() == source["sourceTreeSha256"]


def _registration(source, cases, identifiers, suite):
    """Reject an inactive invocation before any filesystem operation."""
    if (os.environ.get("PANELREPLY_ARM_STAGE_OBSERVATION") != "1"
            or os.environ.get("PANELREPLY_ARM_STAGE_PREPARED") != "1"
            or platform.system() != "Darwin" or platform.machine().lower() != "arm64"
            or suite != "portable" or os.environ.get("PANELREPLY_BROWSER") != "webkit"
            or os.environ.get("PANELREPLY_BROWSER_CHANNEL")
            or os.environ.get("PANELREPLY_CHROMIUM_EXECUTABLE")):
        return None
    if not isinstance(source, dict) or source.get("dirty") is not False or source.get("workingTreeStatus") != []:
        return None
    for field, size in (("sourceCommit", 40), ("gitTreeHash", 40), ("sourceTreeSha256", 64)):
        value = source.get(field)
        if type(value) is not str or re.fullmatch("[0-9a-f]{" + str(size) + "}", value) is None:
            return None
    if not _manifest_matches(source):
        return None
    if type(cases) is not list or type(identifiers) is not list or len(cases) != 92 or len(identifiers) != 92:
        return None
    if len({id(case) for case in cases}) != 92 or any(type(value) is not str for value in identifiers):
        return None
    if len(set(identifiers)) != 92:
        return None
    registry = {}
    start = 0
    for class_id, (prefix, count) in enumerate(CLASS_LAYOUT, 1):
        selected = identifiers[start:start + count]
        pattern = re.escape(prefix) + r"\.test_[A-Za-z0-9_]{1,160}"
        if selected != sorted(selected) or any(re.fullmatch(pattern, value) is None for value in selected):
            return None
        for offset, case in enumerate(cases[start:start + count], start + 1):
            registry[id(case)] = (offset, class_id)
        start += count
    parent_spec = _parent_spec()
    if parent_spec is None:
        return None
    parent, components = parent_spec
    header = {"kind": "header", "format": FORMAT,
              **{key: source[key] for key in ("sourceCommit", "gitTreeHash", "sourceTreeSha256")},
              "caseIdsSha256": hashlib.sha256(json.dumps(identifiers, separators=(",", ":")).encode()).hexdigest(),
              "caseCount": 92, "platform": "darwin/arm64", "engine": "webkit",
              "channel": "bundled", "suite": "portable"}
    return registry, parent, components, header


class _InactiveScope:
    def __enter__(self):
        return None

    def __exit__(self, _kind, _value, _traceback):
        return False


_INACTIVE_SCOPE = _InactiveScope()


class _Scope:
    def __init__(self, observation, stage_name, case, class_id):
        self.observation = observation
        self.stage_name = stage_name
        self.case = case
        self.class_id = class_id

    def _record(self, edge):
        try:
            self.observation.event(self.stage_name, edge, self.case, self.class_id)
        except Exception:
            self.observation.disable("OBSERVATION_ERROR")

    def __enter__(self):
        self._record("ENTER")
        return None

    def __exit__(self, kind, _value, _traceback):
        self._record("RETURN" if kind is None else "RAISE")
        return False


def stage(stage_name, case=None, *, class_id=0):
    if _ACTIVE is None:
        return _INACTIVE_SCOPE
    return _Scope(_ACTIVE, stage_name, case, class_id)


class _Observation:
    def __init__(self, registration, *, preparing=False):
        self.registry, self.parent, self.components, self.header = registration
        self.preparing = preparing
        self.directory_created = False
        self.owned = {}
        self.parent_fd = None
        self.directory_fd = None
        self.file_fd = None
        self.identities = {}
        self.healthy = True
        self.reason = "NONE"
        self.stream_broken = False
        self.events = 0
        self.bytes_written = 0
        self.terminal_written = False
        self.identity = "NOT_OPENED"
        self.file_close = "NOT_OPENED"
        self.directory_close = "NOT_OPENED"
        self.output_close = "NOT_OPENED"
        self.output_write = "NOT_ATTEMPTED"
        self.output_reason = "NOT_ATTEMPTED"
        self.output_append_attempts = 0
        self.output_confirmed_bytes = 0
        self.close_attempts = {"file": 0, "directory": 0, "output": 0}
        self.logged = False

    def disable(self, reason):
        self.healthy = False
        if self.reason == "NONE":
            self.reason = reason if reason in REASONS else "OBSERVATION_ERROR"

    def _own(self, fd, role):
        self.owned[fd] = role
        return fd

    def _close(self, fd):
        # Remove ownership before the syscall. Never retry an uncertain close.
        role = self.owned.pop(fd, None)
        if role is None:
            return
        self.close_attempts[role] += 1
        try:
            os.close(fd)
        except Exception:
            if role == "file":
                self.file_close = "UNCONFIRMED"
            elif role == "output":
                self.output_close = "UNCONFIRMED"
            else:
                self.directory_close = "UNCONFIRMED"
            return
        if role == "file":
            self.file_close = "CONFIRMED"
        elif role == "output":
            self.output_close = "CONFIRMED"
        elif self.directory_close != "UNCONFIRMED":
            self.directory_close = "CONFIRMED"

    @staticmethod
    def _identity(info):
        return info.st_dev, info.st_ino, info.st_uid, stat.S_IFMT(info.st_mode)

    @staticmethod
    def _directory(info, private=False):
        return (stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
                and info.st_mode & (0o077 if private else 0o022) == 0)

    def _open_parent(self):
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
        current = self._own(os.open("/", flags), "directory")
        for part in self.components:
            following = self._own(os.open(part, flags, dir_fd=current), "directory")
            if not stat.S_ISDIR(os.fstat(following).st_mode):
                raise OSError("directory")
            self._close(current)
            if self.directory_close == "UNCONFIRMED":
                raise OSError("close")
            current = following
        self.parent_fd = current
        parent_info = os.fstat(current)
        if not self._directory(parent_info):
            raise OSError("parent")
        self.identities["parent"] = self._identity(parent_info)

    def _open_directory(self, *, create):
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
        if create:
            # Only the optional prep step creates the directory. An existing
            # entry is never reused, removed or overwritten by preparation.
            os.mkdir(DIRECTORY, mode=0o700, dir_fd=self.parent_fd)
            self.directory_created = True
        self.directory_fd = self._own(os.open(DIRECTORY, flags, dir_fd=self.parent_fd), "directory")
        directory_info = os.fstat(self.directory_fd)
        named_directory = os.stat(DIRECTORY, dir_fd=self.parent_fd, follow_symlinks=False)
        if (not self._directory(directory_info, private=True)
                or self._identity(directory_info) != self._identity(named_directory)):
            raise OSError("owned directory")
        self.identities["directory"] = self._identity(directory_info)

    def open(self):
        self._open_parent()
        self._open_directory(create=False)
        file_flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC
        self.file_fd = self._own(os.open(FILENAME, file_flags, 0o600, dir_fd=self.directory_fd), "file")
        info = os.fstat(self.file_fd)
        named = os.stat(FILENAME, dir_fd=self.directory_fd, follow_symlinks=False)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_nlink != 1 or info.st_size != 0 or info.st_mode & 0o077
                or self._identity(info) != self._identity(named)):
            raise OSError("owned file")
        self.identities["file"] = self._identity(info)
        self.identity = "CONFIRMED"
        self._write(self.header, MAX_HEADER_BYTES)

    def prepare(self):
        self._open_parent()
        self._open_directory(create=True)
        self.identity = "CONFIRMED"
        self._publish_ownership()

    def _publish_ownership(self):
        """Prep only: append the fixed directory fact, never a close/result claim."""
        value = os.environ.get("GITHUB_OUTPUT")
        prefix = self.parent + "/" + OUTPUT_DIRECTORY + "/"
        if type(value) is not str or len(value) != len(prefix) + 47 or not value.startswith(prefix):
            self.output_reason = "OUTPUT_PATH_UNCONFIRMED"
            return
        name = value[len(prefix):]
        if re.fullmatch(r"set_output_[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", name) is None:
            self.output_reason = "OUTPUT_PATH_UNCONFIRMED"
            return
        directory_fd = output_fd = None
        try:
            flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
            directory_fd = self._own(os.open(OUTPUT_DIRECTORY, flags, dir_fd=self.parent_fd), "directory")
            if not self._directory(os.fstat(directory_fd)):
                raise OSError("output directory")
            named = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
            if (not stat.S_ISREG(named.st_mode) or named.st_uid != os.geteuid()
                    or named.st_nlink != 1 or named.st_mode & 0o022
                    or not 0 <= named.st_size <= MAX_OUTPUT_EXISTING_BYTES):
                raise OSError("output file")
            flags = os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
            output_fd = self._own(os.open(name, flags, dir_fd=directory_fd), "output")
            held = os.fstat(output_fd)
            if (self._identity(held) != self._identity(named) or held.st_nlink != 1
                    or held.st_mode & 0o022 or not 0 <= held.st_size <= MAX_OUTPUT_EXISTING_BYTES):
                raise OSError("output identity")
            self.output_append_attempts = 1
            written = os.write(output_fd, OWNERSHIP_OUTPUT)
            if type(written) is int and 0 <= written <= len(OWNERSHIP_OUTPUT):
                self.output_confirmed_bytes = written
            if type(written) is int and written == len(OWNERSHIP_OUTPUT):
                self.output_write = "CONFIRMED"
                self.output_reason = "NONE"
            else:
                # The runner's later parse outcome is unknown, even if the
                # acknowledged prefix happens to include the whole value.
                self.output_write = "UNCONFIRMED"
                self.output_reason = "OUTPUT_PARTIAL_WRITE"
        except Exception:
            if self.output_append_attempts:
                self.output_write = "UNCONFIRMED"
                self.output_reason = "OUTPUT_WRITE_ERROR"
            else:
                self.output_reason = "OUTPUT_OPEN_ERROR"
        finally:
            if output_fd is not None:
                self._close(output_fd)
            if directory_fd is not None:
                self._close(directory_fd)

    def _write(self, value, line_limit, *, terminal=False):
        if self.file_fd is None or self.stream_broken:
            return False
        try:
            raw = _json_line(value)
        except Exception:
            self.disable("ENCODING_ERROR")
            return False
        if len(raw) > line_limit:
            self.disable("ENCODING_ERROR")
            return False
        reserve = 0 if terminal else MAX_TERMINAL_BYTES
        if self.bytes_written + len(raw) + reserve > MAX_FILE_BYTES:
            self.disable("BYTE_LIMIT")
            return False
        try:
            written = os.write(self.file_fd, raw)
        except Exception:
            self.stream_broken = True
            self.disable("WRITE_ERROR")
            return False
        if type(written) is not int or not 0 <= written <= len(raw):
            self.stream_broken = True
            self.disable("WRITE_ERROR")
            return False
        self.bytes_written += written
        if written != len(raw):
            self.stream_broken = True
            self.disable("WRITE_ERROR")
            return False
        return True

    def event(self, stage_name, edge, case, class_id):
        if not self.healthy:
            return
        if (type(stage_name) is not str or len(stage_name) > 32 or not stage_name.isascii()
                or type(edge) is not str or edge not in EDGES or type(class_id) is not int):
            self.disable("SCHEMA_ERROR")
            return
        case_id, registered_class = self.registry.get(id(case), (0, 0))
        if case is not None:
            class_id = registered_class
        allowed = (
            stage_name in RESULT_STAGES and class_id == registered_class
            and (case_id > 0 or stage_name == "result_update" and case is not None)
            or stage_name in RUNNER_STAGES and case is None and class_id == 0
            or stage_name in INTAKE_STAGES and case_id > 0 and class_id == 2
            or stage_name in CLASS_STAGES and case is None and class_id == 2
        )
        if not allowed or not 0 <= case_id <= 92 or not 0 <= class_id <= 4:
            self.disable("SCHEMA_ERROR")
            return
        if self.events >= MAX_EVENTS:
            self.disable("EVENT_LIMIT")
            return
        record = {"v": 1, "seq": self.events + 1, "case": case_id, "class": class_id,
                  "stage": stage_name, "edge": edge}
        if self._write(record, MAX_EVENT_BYTES):
            self.events += 1

    def _verify_named_identity(self):
        if self.file_fd is None and not self.preparing:
            return
        try:
            parent = os.stat(self.parent, follow_symlinks=False)
            directory = os.stat(DIRECTORY, dir_fd=self.parent_fd, follow_symlinks=False)
            held_parent = os.fstat(self.parent_fd)
            held_directory = os.fstat(self.directory_fd)
            valid = (self._identity(parent) == self.identities["parent"] == self._identity(held_parent)
                     and self._identity(directory) == self.identities["directory"] == self._identity(held_directory)
                     and self._directory(parent) and self._directory(held_parent)
                     and self._directory(directory, private=True) and self._directory(held_directory, private=True))
            if not self.preparing:
                named = os.stat(FILENAME, dir_fd=self.directory_fd, follow_symlinks=False)
                held = os.fstat(self.file_fd)
                valid = (valid and self._identity(named) == self.identities["file"] == self._identity(held)
                         and held.st_nlink == 1 and held.st_mode & 0o077 == 0
                         and held.st_size == self.bytes_written)
        except Exception:
            valid = False
        self.identity = "CONFIRMED" if valid else "UNCONFIRMED"
        if not valid:
            self.disable("IDENTITY_UNCONFIRMED")

    def finish_records(self):
        self._verify_named_identity()
        if self.preparing or self.file_fd is None or self.stream_broken:
            return
        # This precedes close and therefore makes no descriptor-close claim.
        terminal = {"kind": "terminal", "records": "COMPLETE" if self.healthy else "INCOMPLETE",
                    "reason": self.reason, "events": self.events,
                    "confirmedBytesBeforeTerminal": self.bytes_written}
        self.terminal_written = self._write(terminal, MAX_TERMINAL_BYTES, terminal=True)

    def close_owned(self):
        for fd in reversed(tuple(self.owned)):
            self._close(fd)

    def log_close(self):
        if self.logged:
            return
        self.logged = True
        record = {"format": FORMAT, "kind": "close-observation",
                  "purpose": "prepare" if self.preparing else "observe", "fileClose": self.file_close,
                  "directoryCloses": self.directory_close, "fileCloseAttempts": self.close_attempts["file"],
                  "directoryCloseAttempts": self.close_attempts["directory"],
                  "namedIdentityBeforeClose": self.identity, "terminalWritten": self.terminal_written,
                  "events": self.events, "confirmedBytesWritten": self.bytes_written, "reason": self.reason}
        if self.preparing:
            record.update({"freshDirectoryCreated": self.directory_created,
                  "ownershipOutputWrite": self.output_write, "ownershipOutputReason": self.output_reason,
                  "ownershipOutputAppendAttempts": self.output_append_attempts,
                  "ownershipOutputConfirmedBytes": self.output_confirmed_bytes,
                  "ownershipOutputClose": self.output_close, "ownershipOutputCloseAttempts": self.close_attempts["output"],
                  "runnerOutputParse": "NOT_OBSERVED"})
        try:
            line = "PANELREPLY_ARM_STAGE_CLOSE=" + _json_line(record).decode("ascii")
            if len(line.encode("ascii")) > MAX_CLOSE_LOG_BYTES:
                return
            sys.stdout.write(line)
            sys.stdout.flush()
        except Exception:
            # No retry, alternate stream, raw exception or changed test outcome.
            pass


def start_observation(source, cases, identifiers, suite):
    global _ACTIVE
    if _ACTIVE is not None:
        return
    try:
        registration = _registration(source, cases, identifiers, suite)
    except Exception:
        return
    if registration is None:
        return
    try:
        observation = _Observation(registration)
        _ACTIVE = observation
        observation.open()
    except Exception:
        if _ACTIVE is not None:
            _ACTIVE.disable("SETUP_ERROR")


def finish_observation():
    global _ACTIVE
    observation, _ACTIVE = _ACTIVE, None
    if observation is None:
        return
    try:
        observation.finish_records()
    except Exception:
        observation.disable("OBSERVATION_ERROR")
    finally:
        observation.close_owned()
        observation.log_close()


def prepare_directory():
    """Optional CI step. Its failures do not belong to the product step."""
    if (os.environ.get("PANELREPLY_ARM_STAGE_OBSERVATION") != "1"
            or platform.system() != "Darwin" or platform.machine().lower() != "arm64"):
        return 1
    try:
        parent_spec = _parent_spec()
    except Exception:
        return 1
    if parent_spec is None:
        return 1
    parent, components = parent_spec
    observation = _Observation(({}, parent, components, None), preparing=True)
    try:
        observation.prepare()
    except Exception:
        observation.disable("SETUP_ERROR")
    finally:
        try:
            observation.finish_records()
        except Exception:
            observation.disable("OBSERVATION_ERROR")
        finally:
            observation.close_owned()
            observation.log_close()
    confirmed = (observation.healthy and observation.directory_created
                 and observation.identity == "CONFIRMED" and observation.directory_close == "CONFIRMED"
                 and observation.output_write == "CONFIRMED" and observation.output_close == "CONFIRMED")
    return 0 if confirmed else 1


if __name__ == "__main__":
    if sys.argv[1:] != ["--prepare"]:
        raise SystemExit(2)
    raise SystemExit(prepare_directory())
