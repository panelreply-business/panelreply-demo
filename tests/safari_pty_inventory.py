"""Uncredited, read-only PTY inventory after finalized native Safari evidence.

One softwareupdate --list invocation changes stdout transport only. Stdin is
DEVNULL, stderr remains a pipe, and no controlling terminal is configured.
The process snapshot exports exact reported-name counts, not binary identity.
"""

import argparse
from datetime import datetime, timezone
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import subprocess
import sys
from tempfile import NamedTemporaryFile
import time

import release_safari_runner as runner
import safari_update_inventory as inventory


INVENTORY_ARGV = ("/usr/sbin/softwareupdate", "--list")
PROCESS_ARGV = ("/bin/ps", "-A", "-c", "-o", "comm=")
INVENTORY_SECONDS = 30
PROCESS_SECONDS = 2
TERM_SECONDS = 1
KILL_SECONDS = 1
MAX_BYTES = 64 * 1024
MAX_PROCESS_LINES = 2048
MAX_PROCESS_LINE_BYTES = 2048
MAX_REPORT_BYTES = 4 * 1024 * 1024
RESULT_NAME = "safari-pty-inventory.json"
PROCESS_NAMES = {"Safari": "SAFARI_NAME", "safaridriver": "SAFARIDRIVER_NAME",
                 "softwareupdate": "SOFTWAREUPDATE_NAME", "softwareupdated": "SOFTWAREUPDATED_NAME"}
SOURCE_KEYS = ("sourceCommit", "gitTreeHash", "sourceTreeSha256", "sourceManifest")


class ObservationStopped(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise ObservationStopped(reason)


def _eof(fd, master, error, platform):
    # Linux's owned PTY master reports peer closure as EIO. Other read errors
    # are never EOF. Stream EOF still requires a separate bounded child wait.
    return master is not None and fd == master and platform.startswith("linux") and error.errno == errno.EIO


def _capture(argv, seconds, *, stdout_pty=False, max_bytes=None, term_seconds=None, kill_seconds=None):
    max_bytes = MAX_BYTES if max_bytes is None else max_bytes
    term_seconds = TERM_SECONDS if term_seconds is None else term_seconds
    kill_seconds = KILL_SECONDS if kill_seconds is None else kill_seconds
    record = {"status": "INCONCLUSIVE", "argv": list(argv), "returnCode": None,
        "startedAt": datetime.now(timezone.utc).isoformat(),
        "captureComplete": False, "stdoutBytes": 0, "stderrBytes": 0,
        "stdoutFirstByteMs": None, "stderrFirstByteMs": None, "elapsedMs": None,
        "stdoutEnd": "UNOBSERVED", "stderrEnd": "UNOBSERVED",
        "stdoutTransport": "PTY" if stdout_pty else "PIPE", "stdin": "DEVNULL", "stderrTransport": "PIPE",
        "controllingTerminalConfigured": False, "inputForwarding": False,
        "byteLimitExceeded": False,
        "forcedStop": False, "stopAction": "NONE", "cleanup": "NOT_STARTED", "descriptors": "NOT_OPENED",
        "cleanupEscalation": None, "cleanupFailure": None}
    started = time.monotonic()
    deadline = started + seconds
    child, master, slave, reason = None, None, None, None
    output = [bytearray(), bytearray()]
    try:
        if stdout_pty:
            master, slave = os.openpty()
            require(os.isatty(master) and os.isatty(slave), "PTY_UNCONFIRMED")
        child = subprocess.Popen(list(argv), stdin=subprocess.DEVNULL,
            stdout=slave if stdout_pty else subprocess.PIPE, stderr=subprocess.PIPE,
            shell=False, bufsize=0, start_new_session=True, close_fds=True,
            env={**os.environ, "LC_ALL": "C", "LANG": "C"})
        record["cleanup"] = "UNCONFIRMED"
        if slave is not None:
            os.close(slave)
            slave = None
        with selectors.DefaultSelector() as selector:
            selector.register(master if stdout_pty else child.stdout, selectors.EVENT_READ, 0)
            selector.register(child.stderr, selectors.EVENT_READ, 1)
            while selector.get_map():
                remaining = deadline - time.monotonic()
                require(remaining > 0, "COMMAND_TIME_LIMIT")
                for key, _ in selector.select(min(remaining, 0.1)):
                    end = "EMPTY_READ"
                    try:
                        chunk = os.read(key.fd, min(4096, max_bytes + 1 - sum(map(len, output))))
                    except OSError as error:
                        if not _eof(key.fd, master, error, sys.platform):
                            raise
                        chunk, end = b"", "LINUX_PTY_EIO"
                    prefix = "stdout" if key.data == 0 else "stderr"
                    if not chunk:
                        record[prefix + "End"] = end
                        selector.unregister(key.fileobj)
                        continue
                    if record[prefix + "FirstByteMs"] is None:
                        record[prefix + "FirstByteMs"] = round((time.monotonic() - started) * 1000, 3)
                    capacity = max_bytes - sum(map(len, output))
                    output[key.data].extend(chunk[:capacity])
                    if len(chunk) > capacity:
                        record["byteLimitExceeded"] = True
                        raise ObservationStopped("COMMAND_BYTE_LIMIT")
        remaining = deadline - time.monotonic()
        require(remaining > 0, "COMMAND_TIME_LIMIT")
        code = child.wait(timeout=remaining)
        record["returnCode"] = code if type(code) is int and -128 <= code <= 255 else None
        record["captureComplete"] = True
        require(type(code) is int and code == 0, "COMMAND_FAILED")
    except ObservationStopped as error:
        reason = error.args[0]
    except subprocess.TimeoutExpired:
        reason = "COMMAND_TIME_LIMIT"
    except (FileNotFoundError, PermissionError):
        reason = "COMMAND_NOT_ACCESSIBLE"
    except OSError:
        reason = "COMMAND_IO_ERROR"
    except Exception:
        reason = "OBSERVER_FAILED"
    finally:
        if child is not None:
            cleanup_stage = "POLL"
            try:
                record["ownedChildRunningAtCleanup"] = child.poll() is None
                if record["ownedChildRunningAtCleanup"]:
                    record.update({"forcedStop": True, "stopAction": "TERM"})
                    cleanup_stage = "TERM"
                    child.terminate()
                    try:
                        cleanup_stage = "TERM_WAIT"
                        child.wait(timeout=term_seconds)
                    except subprocess.TimeoutExpired:
                        record["cleanupEscalation"] = {"stage": "TERM_WAIT", "class": "TIMEOUT"}
                        record["stopAction"] = "KILL"
                        cleanup_stage = "KILL"
                        child.kill()
                        cleanup_stage = "KILL_WAIT"
                        child.wait(timeout=kill_seconds)
                else:
                    cleanup_stage = "REAP_EXITED"
                    child.wait(timeout=kill_seconds)
                record["cleanup"] = "OWNED_PROCESS_REAPED"
            except (OSError, subprocess.TimeoutExpired) as error:
                record["cleanup"] = "UNCONFIRMED"
                record["cleanupFailure"] = {"stage": cleanup_stage,
                    "class": "TIMEOUT" if isinstance(error, subprocess.TimeoutExpired) else "OS_ERROR"}
                reason = reason or "COMMAND_CLEANUP_UNCONFIRMED"
        closed = True
        for descriptor in (master, slave):
            if descriptor is not None:
                try:
                    os.close(descriptor)
                except OSError:
                    closed = False
        if child is not None:
            for pipe in (child.stdout, child.stderr):
                if pipe is not None:
                    try:
                        pipe.close()
                    except OSError:
                        closed = False
        record["descriptors"] = "CLOSED" if closed else "UNCONFIRMED"
        if not closed:
            reason = reason or "COMMAND_CLEANUP_UNCONFIRMED"
        record.update({"stdoutBytes": len(output[0]), "stderrBytes": len(output[1]),
                       "elapsedMs": round((time.monotonic() - started) * 1000, 3)})
    if reason is None and record["cleanup"] == "OWNED_PROCESS_REAPED" and not record["forcedStop"]:
        record["status"] = "COMPLETED"
    else:
        record["reason"] = reason or "COMMAND_OUTCOME_UNCONFIRMED"
    return record, bytes(output[0]), bytes(output[1])


def _process_counts(stdout, stderr):
    require(not stderr and stdout.endswith(b"\n") and len(stdout) <= MAX_BYTES, "PROCESS_OUTPUT_UNCONFIRMED")
    try:
        lines = stdout.decode("utf-8", errors="strict").split("\n")[:-1]
    except UnicodeError:
        raise ObservationStopped("PROCESS_OUTPUT_UNCONFIRMED") from None
    require(0 < len(lines) <= MAX_PROCESS_LINES, "PROCESS_LINE_LIMIT")
    counts = dict.fromkeys(PROCESS_NAMES.values(), 0)
    unmatched = 0
    for line in lines:
        require(len(line.encode()) <= MAX_PROCESS_LINE_BYTES and line.isprintable() and bool(line.strip()),
                "PROCESS_OUTPUT_UNCONFIRMED")
        label = PROCESS_NAMES.get(line.strip())
        if label is None:
            unmatched += 1
        else:
            counts[label] += 1
    return {"status": "OBSERVED", "reportedNameMatches": counts,
            "physicalLines": len(lines), "unmatchedNameLines": unmatched,
            "binaryIdentityEstablished": False, "persistenceEstablished": False, "installerBlockerEstablished": False}


def observe_processes():
    command, stdout, stderr = _capture(PROCESS_ARGV, PROCESS_SECONDS)
    # Count retained LF-delimited output before validation, including a final
    # fragment. Incomplete capture does not establish the full process count.
    captured_lines = stdout.count(b"\n") + int(bool(stdout) and not stdout.endswith(b"\n"))
    result = {"status": "INCONCLUSIVE", "command": command, "reportedNameMatches": None,
              "capturedPhysicalLines": captured_lines}
    try:
        require(command["status"] == "COMPLETED", "PROCESS_COMMAND_UNCONFIRMED")
        result.update(_process_counts(stdout, stderr))
    except ObservationStopped as error:
        result["reason"] = error.args[0]
    return result


def _inventory_counts(value):
    require(value.get("status") == "PARSED" and value.get("statement") in {
        "CLI_REPORTED_NO_UPDATES", "SAFARI_CANDIDATES_REPORTED", "NO_SAFARI_CANDIDATE_REPORTED"}, "INVENTORY_UNCONFIRMED")
    candidates, records, other = value.get("candidates"), value.get("records"), value.get("nonSafariRecords")
    require(isinstance(candidates, list) and len(candidates) <= inventory.MAX_SAFARI_RECORDS
            and type(records) is int and 0 <= records <= inventory.MAX_RECORDS and type(other) is int
            and 0 <= other <= records and other + len(candidates) == records, "INVENTORY_UNCONFIRMED")
    statement = "CLI_REPORTED_NO_UPDATES" if records == 0 else "SAFARI_CANDIDATES_REPORTED" if candidates else "NO_SAFARI_CANDIDATE_REPORTED"
    require(value["statement"] == statement, "INVENTORY_UNCONFIRMED")
    for candidate in candidates:
        require(isinstance(candidate, dict) and candidate.get("title") == "Safari"
            and isinstance(candidate.get("identifier"), str) and inventory.SAFARI_LABEL.fullmatch(candidate["identifier"])
            and isinstance(candidate.get("version"), str) and inventory.VERSION.fullmatch(candidate["version"])
            and candidate.get("recommended") in {"YES", "NO"}
            and candidate.get("actionRequirement") in {"RESTART_REPORTED", "NOT_REPORTED"}, "INVENTORY_UNCONFIRMED")
    return {"status": "PARSED", "statement": value["statement"], "records": records,
            "safariCandidates": len(candidates), "nonSafariRecords": other}


def observe_inventory():
    command, stdout, stderr = _capture(INVENTORY_ARGV, INVENTORY_SECONDS, stdout_pty=True)
    result = {"status": "INCONCLUSIVE", "command": command, "inventory": {"status": "INCONCLUSIVE"}}
    parsed = None
    try:
        require(command["status"] == "COMPLETED", "INVENTORY_COMMAND_UNCONFIRMED")
        parsed = inventory._parse_inventory(stdout, stderr)
        result.update({"status": "OBSERVED", "inventory": _inventory_counts(parsed)})
    except ObservationStopped as error:
        result["reason"] = error.args[0]
    except inventory.InventoryUnavailable as error:
        result["reason"] = inventory._reason(error)
    return result, parsed


def _source_matches(value, source):
    return value.get("dirty") is False and value.get("workingTreeStatus") == [] \
        and all(value.get(key) == source.get(key) for key in SOURCE_KEYS)


def _read_report(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_REPORT_BYTES, "BASELINE_UNAVAILABLE")
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def _baseline(directory, source):
    reports, hashes = {}, {}
    for suite, tests in runner.collect().items():
        report, digest = _read_report(directory / (suite + ".json"))
        require(report.get("format") == "panelreply-platform-evidence-v1" and _source_matches(report, source)
            and report.get("sourceChangedDuringRun") is False and report.get("sourceTreeSha256After") == source["sourceTreeSha256"]
            and report.get("infrastructureErrors") == [], "BASELINE_SOURCE_OR_CLEANUP_UNCONFIRMED")
        require([test.get("id") for test in report.get("tests", [])] == [test.id() for test in tests]
            and all(test.get("status") in {"PASS", "FAIL", "ERROR"} for test in report["tests"]), "BASELINE_CASES_UNCONFIRMED")
        reports[suite], hashes[suite] = report, digest
    sheet = reports["spreadsheet-manual-safari"]
    original = sheet["platform"]["nativeSafari"]
    require(original == reports["callback-safari"]["platform"]["nativeSafari"], "BASELINE_IDENTITY_UNCONFIRMED")
    expected = inventory.safe_installation_identity(original["after"])
    diagnostics = sheet["uncountedDiagnostics"]
    probe, strict, piped = (diagnostics[key] for key in ("nativeFileReadProbe", "nativeStrictFileComparison", "nativeSafariUpdateInventory"))
    require(all(item.get("status") == "OBSERVED" and item.get("productTestCredit") == 0
                and item.get("countedAsProductEvidence") is False for item in (probe, strict, piped)), "BASELINE_DIAGNOSTICS_UNCONFIRMED")
    require(probe["session"]["cleanup"]["status"] == "CLOSED" and len(probe["modes"]) == 3
            and all(mode["cleanup"]["status"] == "REMOVED" for mode in probe["modes"])
            and len(strict["sessions"]) == 2
            and all(session["session"]["cleanup"]["status"] == "CLOSED" and session["input"]["cleanup"]["status"] == "REMOVED"
                    for session in strict["sessions"]), "BASELINE_SESSION_CLEANUP_UNCONFIRMED")
    identities = [original, probe["nativeIdentity"], *(session["nativeIdentity"] for session in strict["sessions"])]
    require(all(value["state"] == "OBSERVED" and value["stable"] is True
            and inventory.safe_installation_identity(value["before"]) == expected
            and inventory.safe_installation_identity(value["after"]) == expected for value in identities), "BASELINE_IDENTITY_UNCONFIRMED")
    command = piped["command"]
    require(command.get("argv") == list(INVENTORY_ARGV) and command.get("status") == "COMPLETED"
            and command.get("returnCode") == 0 and command.get("captureComplete") is True and command.get("cleanup") == "REAPED"
            and piped["installation"]["stable"] is True and piped["installation"]["matchesOriginal"] is True
            and piped["installation"]["before"] == expected and piped["installation"]["after"] == expected,
            "PIPED_INVENTORY_UNCONFIRMED")
    require(all(type(command.get(key)) is int and 0 <= command[key] <= MAX_BYTES
                for key in ("stdoutBytes", "stderrBytes"))
            and command["stdoutBytes"] + command["stderrBytes"] <= MAX_BYTES, "PIPED_INVENTORY_UNCONFIRMED")
    _inventory_counts(piped["inventory"])
    return hashes, expected, piped


def _upload_receipts(env):
    require(sys.platform == "darwin" and os.geteuid() != 0, "ORDINARY_MACOS_USER_REQUIRED")
    require(env.get("GITHUB_ACTIONS") == "true" and env.get("RUNNER_ENVIRONMENT") == "github-hosted"
            and env.get("RUNNER_OS") == "macOS" and env.get("RUNNER_ARCH") == "X64"
            and env.get("PANELREPLY_PRIOR_UPDATE_STEP") == "skipped", "READ_ONLY_HOST_UNCONFIRMED")
    result = {}
    for name, prefix in (("baseline", "PANELREPLY_BASELINE"), ("screenshots", "PANELREPLY_BASELINE_PREVIEWS")):
        identifier, digest = env.get(prefix + "_ARTIFACT_ID", ""), env.get(prefix + "_ARTIFACT_DIGEST", "")
        require(env.get(prefix + "_UPLOAD_OUTCOME") == "success" and re.fullmatch(r"[1-9][0-9]{0,19}", identifier)
                and re.fullmatch(r"[0-9a-f]{64}", digest), "BASELINE_UPLOAD_UNCONFIRMED")
        result[name] = {"artifactId": identifier, "artifactSha256": digest, "uploadOutcome": "success"}
    return result


def _write_json(path, value):
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, prefix=".safari-pty-", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(value, stream, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def execute_observation(baseline_dir, output):
    baseline_dir, output = baseline_dir.resolve(), output.resolve()
    require(baseline_dir != output and baseline_dir not in output.parents and output not in baseline_dir.parents,
            "SEPARATE_OUTPUT_REQUIRED")
    result = {"format": "panelreply-safari-pty-inventory-v1", "status": "INCONCLUSIVE",
        "productTestCredit": 0, "countedAsProductEvidence": False, "rawOutputRecorded": False,
        "processArgumentsRecorded": False, "processPathsRecorded": False, "phase": "PRECHECK",
        "limits": {"inventorySeconds": INVENTORY_SECONDS, "processSeconds": PROCESS_SECONDS,
                   "eachCombinedBytes": MAX_BYTES, "processPhysicalLines": MAX_PROCESS_LINES,
                   "termSeconds": TERM_SECONDS, "killSeconds": KILL_SECONDS},
        "processSnapshot": {"status": "NOT_RUN"}, "ptyInventory": {"status": "NOT_RUN"},
        "comparison": {"status": "INCONCLUSIVE", "causalIsolation": False},
        "limitations": ["One post-cleanup snapshot counts exact reported names, not executable identity, persistence or an installer blocker.",
            "The PTY and prior pipe observations occur at different times. Service, cache and network state can differ.",
            "Inventory transport observations do not establish installer output behavior or the cause of Run 111.",
            "No update is selected, downloaded or installed. No application is quit.",
            "Unknown output, capture or identity stays inconclusive. An absent action does not prove no restart is required.",
            "Reaping an owned read-only command does not attest to background service state."]}
    source, hashes, expected = None, None, None
    try:
        result["baselineUploads"] = _upload_receipts(os.environ)
        source = runner.source_evidence()
        require(source.get("dirty") is False and source.get("workingTreeStatus") == [], "SOURCE_NOT_CLEAN")
        require(source["sourceCommit"] == os.environ.get("GITHUB_SHA"), "EVENT_SOURCE_UNCONFIRMED")
        hashes, expected, piped = _baseline(baseline_dir, source)
        result.update({"source": {key: source[key] for key in SOURCE_KEYS if key != "sourceManifest"},
                       "baselineFileSha256": hashes,
                       "pipedInventory": {"inventory": _inventory_counts(piped["inventory"]), "firstByteTimingAvailable": False,
                           "stdoutBytes": piped["command"]["stdoutBytes"], "stderrBytes": piped["command"]["stderrBytes"]}})
        before = inventory.safe_installation_identity(runner.installation_evidence())
        result["installation"] = {"before": before, "after": None, "matchesBaseline": before == expected, "stable": False}
        require(before == expected, "IDENTITY_CHANGED")
        result.update({"phase": "PROCESS_SNAPSHOT_ATTEMPT_STARTED", "processSnapshot": {"status": "EXECUTION_UNCONFIRMED"}})
        _write_json(output / RESULT_NAME, result)
        result["processSnapshot"] = observe_processes()
        result.update({"phase": "PTY_INVENTORY_ATTEMPT_STARTED", "ptyInventory": {"status": "EXECUTION_UNCONFIRMED"}})
        _write_json(output / RESULT_NAME, result)
        result["ptyInventory"], parsed = observe_inventory()
        require(result["ptyInventory"]["status"] == "OBSERVED", "PTY_INVENTORY_UNCONFIRMED")
        result["comparison"] = {"status": "OBSERVED_AT_DIFFERENT_TIMES", "inventoryEqual": parsed == piped["inventory"],
                                "pipedFirstByteTimingAvailable": False, "causalIsolation": False}
        require(result["processSnapshot"]["status"] == "OBSERVED", "PROCESS_SNAPSHOT_UNCONFIRMED")
        result.update({"status": "OBSERVED", "phase": "FINISHED"})
    except ObservationStopped as error:
        result["reason"] = error.args[0]
    except Exception:
        result["reason"] = "OBSERVER_UNAVAILABLE"
    finally:
        if expected is not None and result.get("installation", {}).get("before") is not None:
            try:
                after = inventory.safe_installation_identity(runner.installation_evidence())
                result["installation"].update({"after": after, "stable": after == result["installation"]["before"]})
                if after != expected or not result["installation"]["stable"]:
                    result.update({"status": "INCONCLUSIVE", "reason": "IDENTITY_CHANGED"})
            except Exception:
                result.update({"status": "INCONCLUSIVE", "reason": "IDENTITY_UNAVAILABLE"})
        if source is not None:
            try:
                result["sourceUnchanged"] = _source_matches(runner.source_evidence(), source)
                if hashes is not None:
                    result["baselineFilesUnchanged"] = all(
                        _read_report(baseline_dir / (suite + ".json"))[1] == digest for suite, digest in hashes.items())
                if not result["sourceUnchanged"] or result.get("baselineFilesUnchanged") is False:
                    result.update({"status": "INCONCLUSIVE", "reason": "FINAL_EVIDENCE_UNCONFIRMED"})
            except Exception:
                result.update({"status": "INCONCLUSIVE", "reason": "FINAL_EVIDENCE_UNCONFIRMED"})
        if result["status"] != "OBSERVED":
            result["comparison"]["status"] = "INCONCLUSIVE"
        _write_json(output / RESULT_NAME, result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    result = execute_observation(Path(args.baseline_dir), Path(args.output_dir))
    print("PANELREPLY_SAFARI_PTY_INVENTORY=" + json.dumps({key: result[key] for key in ("status", "productTestCredit")}))
    return 0 if result["status"] == "OBSERVED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
