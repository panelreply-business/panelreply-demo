"""One opt-in, uncredited Safari-only experiment on disposable hosted CI.

Apple install-by-label: Command_Line_v10.4_2nd_Ed.pdf, page 50.
Hosted macOS privileges: docs.github.com/en/actions/reference/runners/
github-hosted-runners#administrative-privileges.
Noninteractive sudo and signal limits: sudo-project/sudo at SUDO_1_9_13p2,
docs/sudo.man.in. Reaping sudo never establishes cancellation or rollback.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory
import time

import release_safari_runner as runner
from safari_fixture_observer import observe_fixture
from safari_update_inventory import safe_installation_identity


TARGET_LABEL = "Safari27.2SequoiaAuto-27.2"
TARGET_VERSION = "27.2"
BASE_HOST = {"osVersion": "15.7.9", "osBuild": "24G830", "architecture": "x86_64"}
BASE_VERSION = "26.6"
BASE_BUILD = "20624.4.5.18.1"
BASE_HASHES = {"driver": "837a52713607bebe5bfefdddc6f0914e5a84a3ddadbd78dac5a9b97fa440f50c",
               "executable": "9fa8856a7436c96f23ae1d053077c168e16ba0c82ec446a899ef502d1db6e688",
               "plist": "52a4854edcf022d0c49dbd39ffd10d71384c4d64abc4b64647329f2d20ec942c"}
FIXTURE_SHA256 = "2244272b8541f205097364a2b5f4bddbe508da36a21ae0888e96a7d46085dc18"
INSTALL_ARGV = ("/usr/bin/sudo", "-n", "--", "/usr/sbin/softwareupdate", "--install", TARGET_LABEL)
INSTALL_SECONDS = 600
POST_SECONDS = 360
TERM_SECONDS = 5
KILL_SECONDS = 1
MAX_OUTPUT_BYTES = 256 * 1024
MAX_REPORT_BYTES = 4 * 1024 * 1024
MAX_OUTPUT_LINES = 2048
MAX_LINE_BYTES = 2048
RESULT_NAME = "safari-update-experiment.json"
SOURCE_KEYS = ("sourceCommit", "gitTreeHash", "sourceTreeSha256", "sourceManifest")
CI_REPOSITORY = "panelreply-business/panelreply-demo"
CI_HEAD_REF = "feature/interactive-dual-product-site"
CI_PRIOR_HEAD = "a84af17af829b3f63622010ba82a0e900d11d2de"
MAX_EVENT_BYTES = 256 * 1024
PREINSTALL_ELAPSED_LIMIT = 300


class ExperimentStopped(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise ExperimentStopped(reason)


def _read_json(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_REPORT_BYTES, "REPORT_UNAVAILABLE")
    return json.loads(path.read_bytes())


def _file_hash(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_REPORT_BYTES, "REPORT_UNAVAILABLE")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source_matches(source, expected):
    return source.get("dirty") is False and source.get("workingTreeStatus") == [] \
        and all(source.get(key) == expected.get(key) for key in SOURCE_KEYS)


def _report_source_matches(report, source):
    return _source_matches(report, source) and report.get("sourceChangedDuringRun") is False \
        and report.get("sourceTreeSha256After") == source["sourceTreeSha256"]


def _fixture():
    observed = observe_fixture(runner.IMAGE)
    require(observed.get("status") == "READ" and observed.get("stableIdentityAndMetadata") is True \
            and observed.get("bytesRead") == 26973 and observed.get("sha256") == FIXTURE_SHA256, "FIXTURE_UNCONFIRMED")
    return {"bytes": observed["bytesRead"], "sha256": observed["sha256"], "metadata": observed["pathAfter"]}


def _ci_receipts(env):
    require(sys.platform == "darwin" and os.geteuid() != 0, "ORDINARY_MACOS_USER_REQUIRED")
    require(env.get("GITHUB_ACTIONS") == "true" and env.get("GITHUB_EVENT_NAME") == "pull_request"
            and env.get("RUNNER_ENVIRONMENT") == "github-hosted" and env.get("RUNNER_OS") == "macOS"
            and env.get("RUNNER_ARCH") == "X64" and env.get("GITHUB_REPOSITORY") == CI_REPOSITORY
            and env.get("GITHUB_REF") == "refs/pull/8/merge" and env.get("GITHUB_RUN_ATTEMPT") == "1"
            and env.get("PANELREPLY_SAFARI_UPDATE_OPT_IN") == TARGET_LABEL,
            "ONE_SHOT_HOSTED_PR_REQUIRED")
    event_path = Path(env.get("GITHUB_EVENT_PATH", ""))
    require(event_path.is_file() and not event_path.is_symlink() and event_path.stat().st_size <= MAX_EVENT_BYTES,
            "EVENT_UNCONFIRMED")
    event = _read_json(event_path)
    pr = event.get("pull_request", {})
    head, base = pr.get("head", {}), pr.get("base", {})
    after = event.get("after", "")
    require(event.get("action") == "synchronize" and type(event.get("number")) is int and event["number"] == 8
            and event.get("before") == CI_PRIOR_HEAD and re.fullmatch(r"[0-9a-f]{40}", after)
            and after != CI_PRIOR_HEAD and head.get("sha") == after and head.get("ref") == CI_HEAD_REF
            and base.get("ref") == "main" and pr.get("state") == "open" and pr.get("merged") is False
            and all(repo.get("full_name") == CI_REPOSITORY for repo in (
                event.get("repository", {}), head.get("repo", {}), base.get("repo", {}))), "EVENT_UNCONFIRMED")
    receipts = {"admission": {"event": "pull_request", "action": "synchronize", "pullRequest": 8,
                              "before": CI_PRIOR_HEAD, "after": after, "runAttempt": 1}}
    for name, prefix in (("baseline", "PANELREPLY_BASELINE"), ("screenshots", "PANELREPLY_BASELINE_PREVIEWS")):
        identifier, digest = env.get(prefix + "_ARTIFACT_ID", ""), env.get(prefix + "_ARTIFACT_DIGEST", "")
        require(env.get(prefix + "_UPLOAD_OUTCOME") == "success" and re.fullmatch(r"[1-9][0-9]{0,19}", identifier)
                and re.fullmatch(r"[0-9a-f]{64}", digest), "BASELINE_UPLOAD_UNCONFIRMED")
        receipts[name] = {"artifactId": identifier, "artifactSha256": digest, "uploadOutcome": "success"}
    return receipts


def _baseline(directory, source):
    reports, hashes = {}, {}
    for suite in runner.SUITES:
        filename = directory / (suite + ".json")
        report = _read_json(filename)
        require(report.get("format") == "panelreply-platform-evidence-v1" and _report_source_matches(report, source)
                and report.get("infrastructureErrors") == [], "BASELINE_SOURCE_UNCONFIRMED")
        expected = [test.id() for test in runner.collect()[suite]]
        require([test.get("id") for test in report.get("tests", [])] == expected
                and all(test.get("status") in {"PASS", "FAIL", "ERROR"} for test in report["tests"]), "BASELINE_CASES_UNCONFIRMED")
        reports[suite], hashes[suite] = report, _file_hash(filename)
    callback, spreadsheet = reports["callback-safari"], reports["spreadsheet-manual-safari"]
    require([test["status"] for test in callback["tests"]] == ["PASS"] * 3
            and [test["status"] for test in spreadsheet["tests"]] == ["ERROR", "ERROR", "PASS"], "BASELINE_FAILURE_CHANGED")
    original = spreadsheet["platform"]["nativeSafari"]
    require(original == callback["platform"]["nativeSafari"], "BASELINE_IDENTITY_UNCONFIRMED")
    expected = safe_installation_identity(original["after"])
    require(expected["host"] == BASE_HOST and expected["browser"]["version"] == BASE_VERSION
            and expected["browser"]["build"] == BASE_BUILD
            and expected["driver"]["sha256"] == BASE_HASHES["driver"]
            and expected["browser"]["executableSha256"] == BASE_HASHES["executable"]
            and expected["browser"]["infoPlistSha256"] == BASE_HASHES["plist"], "BASELINE_RUNTIME_CHANGED")
    diagnostics = spreadsheet["uncountedDiagnostics"]
    probe, strict, inventory = (diagnostics[key] for key in ("nativeFileReadProbe", "nativeStrictFileComparison", "nativeSafariUpdateInventory"))
    require(all(item.get("productTestCredit") == 0 and item.get("countedAsProductEvidence") is False
                and item.get("status") == "OBSERVED" for item in (probe, strict, inventory)), "BASELINE_DIAGNOSTICS_UNCONFIRMED")
    identities = [original, probe["nativeIdentity"], *(session["nativeIdentity"] for session in strict["sessions"])]
    require(len(identities) == 4 and all(value["state"] == "OBSERVED" and value["stable"] is True
                and safe_installation_identity(value["before"]) == expected and safe_installation_identity(value["after"]) == expected
                for value in identities), "BASELINE_IDENTITY_UNCONFIRMED")
    require(probe["session"]["cleanup"]["status"] == "CLOSED" and len(probe["modes"]) == 3
            and all(mode["cleanup"]["status"] == "REMOVED" for mode in probe["modes"])
            and strict["comparison"]["status"] == "COMPARABLE" and strict["comparison"]["outcome"] == "BOTH_FAILED"
            and strict["comparison"]["sameNativeIdentity"] is True and strict["comparison"]["separateNativeSessions"] is True
            and strict["comparison"]["strictInteractionObserved"] is True
            and all(session["capability"]["status"] == "ACCEPTED" and session["capability"]["requestConfirmed"] is True
                    and session["capability"]["requested"] is requested and session["capability"]["returned"] is requested
                    and session["capability"]["returnedType"] == "BOOLEAN"
                    for session, requested in zip(strict["sessions"], (False, True)))
            and all(session["session"]["cleanup"]["status"] == "CLOSED" and session["input"]["cleanup"]["status"] == "REMOVED"
                    for session in strict["sessions"]), "BASELINE_CLEANUP_OR_COMPARISON_UNCONFIRMED")
    offered = {"identifier": TARGET_LABEL, "title": "Safari", "version": TARGET_VERSION,
               "recommended": "YES", "actionRequirement": "NOT_REPORTED"}
    require(inventory["command"]["argv"] == ["/usr/sbin/softwareupdate", "--list"]
            and inventory["command"]["status"] == "COMPLETED" and inventory["command"]["returnCode"] == 0
            and inventory["command"]["captureComplete"] is True and inventory["command"]["cleanup"] == "REAPED"
            and inventory["inventory"]["status"] == "PARSED" and inventory["inventory"]["candidates"] == [offered]
            and inventory["installation"]["stable"] is True and inventory["installation"]["matchesOriginal"] is True
            and inventory["installation"]["before"] == expected and inventory["installation"]["after"] == expected,
            "EXACT_OFFER_UNCONFIRMED")
    return reports, hashes, expected, offered


def _install_budget(env):
    started = env.get("PANELREPLY_SAFARI_JOB_START", "")
    require(re.fullmatch(r"[0-9]{10}", started), "JOB_BUDGET_UNCONFIRMED")
    elapsed = time.time() - int(started)
    require(0 <= elapsed <= PREINSTALL_ELAPSED_LIMIT, "JOB_BUDGET_EXHAUSTED")
    # Retain the existing 25-minute job cap. Two command limits consume 16
    # minutes, leaving at least four for identity reads, cleanup and uploads.
    return {"firstStepElapsedSeconds": round(elapsed, 3), "jobLimitSeconds": 1500,
            "installLimitSeconds": INSTALL_SECONDS, "postLimitSeconds": POST_SECONDS,
            "additionalReserveSeconds": 1500 - PREINSTALL_ELAPSED_LIMIT - INSTALL_SECONDS - POST_SECONDS}


def _capture(argv, seconds, *, preview_directory=None):
    """Bound the owned command handle. Cancellation/rollback remain unproven."""
    record = {"status": "INCONCLUSIVE", "argv": list(argv), "returnCode": None, "captureComplete": False,
              "stdoutBytes": 0, "stderrBytes": 0, "cleanup": "NOT_STARTED", "forcedStop": False,
              "cancellationEstablished": False, "rollbackEstablished": False}
    child, output, total = None, [bytearray(), bytearray()], 0
    deadline, reason = time.monotonic() + seconds, None
    try:
        environment = {**os.environ, "LC_ALL": "C", "LANG": "C"}
        if preview_directory is not None:
            environment["PANELREPLY_CAPTURE_DIR"] = str(preview_directory)
        child = subprocess.Popen(list(argv), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 shell=False, bufsize=0, start_new_session=True,
                                 env=environment)
        with selectors.DefaultSelector() as selector:
            for index, pipe in enumerate((child.stdout, child.stderr)):
                selector.register(pipe, selectors.EVENT_READ, index)
            while selector.get_map():
                remaining = deadline - time.monotonic()
                require(remaining > 0, "COMMAND_TIME_LIMIT")
                for key, _ in selector.select(min(remaining, 0.1)):
                    chunk = os.read(key.fd, min(4096, MAX_OUTPUT_BYTES + 1 - total))
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    total += len(chunk)
                    require(total <= MAX_OUTPUT_BYTES, "COMMAND_BYTE_LIMIT")
                    output[key.data].extend(chunk)
        remaining = deadline - time.monotonic()
        require(remaining > 0, "COMMAND_TIME_LIMIT")
        code = child.wait(timeout=remaining)
        record.update({"returnCode": code, "captureComplete": True})
    except ExperimentStopped as error:
        reason = error.args[0]
    except subprocess.TimeoutExpired:
        reason = "COMMAND_TIME_LIMIT"
    except (FileNotFoundError, PermissionError):
        reason = "COMMAND_NOT_ACCESSIBLE"
    except Exception:
        reason = "COMMAND_FAILED"
    finally:
        if child is not None:
            try:
                if child.poll() is None:
                    record["forcedStop"] = True
                    # SIGTERM can be forwarded by sudo. Do not use killall or
                    # escalate cleanup privileges. A timeout always stops the experiment.
                    child.terminate()
                    try:
                        child.wait(timeout=TERM_SECONDS)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait(timeout=KILL_SECONDS)
                else:
                    child.wait(timeout=KILL_SECONDS)
                record["cleanup"] = "OWNED_PROCESS_REAPED"
            except (OSError, subprocess.TimeoutExpired):
                record["cleanup"] = "UNCONFIRMED"
                reason = reason or "COMMAND_CLEANUP_UNCONFIRMED"
            finally:
                for pipe in (child.stdout, child.stderr):
                    try:
                        if pipe is not None:
                            pipe.close()
                    except OSError:
                        reason = reason or "COMMAND_CLEANUP_UNCONFIRMED"
        record.update({"stdoutBytes": len(output[0]), "stderrBytes": len(output[1])})
    if reason is None and record["cleanup"] == "OWNED_PROCESS_REAPED" and not record["forcedStop"]:
        record["status"] = "COMPLETED"
    else:
        record["reason"] = reason or "COMMAND_OUTCOME_UNKNOWN"
    return record, bytes(output[0]), bytes(output[1])


def _install_output(stdout, stderr):
    """Keep only fixed output classes. No captured line or path is exported."""
    result = {"status": "INCONCLUSIVE", "restartObservation": "UNKNOWN", "targetCompletionReported": False,
              "completionReported": False, "lines": 0, "rawOutputRecorded": False}
    try:
        require(not stderr.strip(), "INSTALL_STDERR_UNRECOGNIZED")
        require(stdout.endswith((b"\n", b"\r")), "INSTALL_OUTPUT_INCOMPLETE")
        text = stdout.decode("utf-8", errors="strict")
        require(all(ord(c) >= 32 or c in "\r\n\t" for c in text), "INSTALL_OUTPUT_UNRECOGNIZED")
        targets = ("Safari", "Safari 27.2", TARGET_LABEL)
        for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")[:-1]:
            result["lines"] += 1
            require(result["lines"] <= MAX_OUTPUT_LINES and len(line.encode()) <= MAX_LINE_BYTES, "INSTALL_OUTPUT_LIMIT")
            line = line.strip()
            if not line:
                continue
            if re.search(r"\b(?:restart|reboot|shutdown|logout)\b|shut down|log out", line, re.I):
                result["restartObservation"] = "ACTION_REPORTED"
                raise ExperimentStopped("INSTALL_RESTART_OR_SESSION_ACTION")
            require(not result["completionReported"], "INSTALL_OUTPUT_CONTRADICTORY")
            if line == "Done.":
                require(result["targetCompletionReported"], "INSTALL_OUTPUT_CONTRADICTORY")
                result["completionReported"] = True
                continue
            require(not result["targetCompletionReported"], "INSTALL_OUTPUT_CONTRADICTORY")
            if line in {"Software Update Tool", "Finding available software"}:
                continue
            if line in {"Done with " + target for target in targets}:
                result["targetCompletionReported"] = True
                continue
            if line in {verb + " " + target for verb in ("Downloading", "Downloaded", "Installing") for target in targets}:
                continue
            progress = re.fullmatch(r"(?:Downloading|Downloaded|Installing): ([0-9]{1,3}(?:\.[0-9]{1,2})?)%", line)
            if progress and 0 <= float(progress[1]) <= 100:
                continue
            raise ExperimentStopped("INSTALL_OUTPUT_UNRECOGNIZED")
        require(result["targetCompletionReported"] and result["completionReported"], "INSTALL_COMPLETION_UNCONFIRMED")
        result.update({"status": "RECOGNIZED_COMPLETION", "restartObservation": "NOT_INDICATED_IN_CAPTURED_OUTPUT"})
    except ExperimentStopped as error:
        result["reason"] = error.args[0]
    except Exception:
        result["reason"] = "INSTALL_OUTPUT_UNRECOGNIZED"
    return result


def run_install():
    record, stdout, stderr = _capture(INSTALL_ARGV, INSTALL_SECONDS)
    record["outputObservation"] = _install_output(stdout, stderr)
    record["installationOutcome"] = "COMMAND_REPORTED_SUCCESS" if record["status"] == "COMPLETED" \
        and record["returnCode"] == 0 and record["outputObservation"]["status"] == "RECOGNIZED_COMPLETION" else "UNKNOWN"
    return record


def _write_json(path, value):
    encoded = json.dumps(value, indent=2, allow_nan=False) + "\n"
    require(len(encoded.encode()) <= MAX_REPORT_BYTES, "REPORT_BYTE_LIMIT")
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as target:
            temporary = Path(target.name)
            target.write(encoded)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _observe_installed_target(expected, output):
    """A fresh process uses the original runner and the exact six methods."""
    require(os.geteuid() != 0 and sys.platform == "darwin", "ORDINARY_MACOS_USER_REQUIRED")
    require(expected["host"] == BASE_HOST and expected["browser"]["version"] == TARGET_VERSION, "TARGET_RUNTIME_UNCONFIRMED")
    original_class = runner.NativeSafari
    original_probe = runner.attach_uncounted_file_probe
    class TargetSafari(original_class):
        def start(self):
            super().start()
            require(safe_installation_identity(self.evidence["before"]) == expected
                    and self.evidence["session"]["browserVersion"] == TARGET_VERSION, "TARGET_SESSION_UNCONFIRMED")
    runner.NativeSafari = TargetSafari
    # This isolated child observes the six product methods only. The baseline
    # process has already preserved its separate probes and update inventory.
    runner.attach_uncounted_file_probe = lambda *args: None
    try:
        old_argv = sys.argv
        sys.argv = ["native-safari-runner", "--output-dir", str(output)]
        return runner.main()
    finally:
        sys.argv = old_argv
        runner.NativeSafari = original_class
        runner.attach_uncounted_file_probe = original_probe


def _post_attempt():
    return {"status": "INCONCLUSIVE", "productTestCredit": 0, "countedAsProductEvidence": False,
            "tests": [{"id": test.id(), "status": "EXECUTION_UNCONFIRMED"}
                      for tests in runner.collect().values() for test in tests]}


def run_post_observation(expected, source, output):
    result = {**_post_attempt(), "command": {"status": "NOT_STARTED"}, "products": []}
    try:
        with TemporaryDirectory(prefix="panelreply-safari-uncredited-") as directory:
            scratch = Path(directory)
            expected_file = scratch / "expected-installation.json"
            _write_json(expected_file, expected)
            argv = (sys.executable, str(Path(__file__).resolve()), "--observe-installed-target",
                    "--expected-installation", str(expected_file), "--output-dir", str(scratch / "native"))
            command, _, _ = _capture(argv, POST_SECONDS, preview_directory=output / "previews")
            # Export the bounded command result even on timeout. Never infer
            # NOT_RUN from an incomplete child process or missing report.
            command.pop("argv")
            result["command"] = command
            require(command["status"] == "COMPLETED" and command["returnCode"] in (0, 1), "POST_SUITE_COMMAND_UNCONFIRMED")
            for suite in runner.SUITES:
                report = _read_json(scratch / "native" / (suite + ".json"))
                require(_report_source_matches(report, source), "POST_SOURCE_UNCONFIRMED")
                native = report["platform"]["nativeSafari"]
                require(native["state"] == "OBSERVED" and native["stable"] is True
                        and safe_installation_identity(native["before"]) == expected
                        and safe_installation_identity(native["after"]) == expected
                        and native["session"]["browserVersion"] == TARGET_VERSION, "POST_SESSION_UNCONFIRMED")
                require(report.get("format") == "panelreply-platform-evidence-v1"
                        and [test["id"] for test in report["tests"]] == [test.id() for test in runner.collect()[suite]]
                        and all(test.get("status") in {"PASS", "FAIL", "ERROR", "NOT_RUN"} for test in report["tests"]),
                        "POST_CASES_UNCONFIRMED")
                report.update({"originalFormat": report["format"], "format": "panelreply-uncredited-safari-update-observation-v1",
                               "productTestCredit": 0, "countedAsProductEvidence": False,
                               "experimentTarget": TARGET_LABEL})
                report["counting"] = "Uncredited experiment. Zero product-goal credit. Original required gate remains unchanged."
                _write_json(output / ("uncredited-" + suite + ".json"), report)
                result["products"].append({"suite": suite, "status": report["status"], "totals": report["totals"],
                                "infrastructureErrors": len(report["infrastructureErrors"]),
                                "nativeSessionSha256": native["sessionSha256"], "productTestCredit": 0,
                                "tests": [{"id": test["id"], "status": test["status"]} for test in report["tests"]]})
            result["status"] = "OBSERVED"
            result["tests"] = [test for product in result["products"] for test in product["tests"]]
    except ExperimentStopped as error:
        result.update({"status": "INCONCLUSIVE", "reason": error.args[0]})
    except Exception:
        result.update({"status": "INCONCLUSIVE", "reason": "POST_OBSERVATION_UNAVAILABLE"})
    return result


def execute_experiment(baseline_dir, output, *, installer=run_install, post_observer=run_post_observation):
    result = {"format": "panelreply-safari-update-experiment-v1", "status": "INCONCLUSIVE", "productTestCredit": 0,
              "countedAsProductEvidence": False, "target": TARGET_LABEL, "offeredActionRequirement": "NOT_REPORTED",
              "installer": {"status": "NOT_RUN", "argv": list(INSTALL_ARGV)},
              "installerPolicy": {"attemptLimit": 1, "timeLimitSeconds": INSTALL_SECONDS,
                    "outputByteLimit": MAX_OUTPUT_BYTES, "standardPrivilege": "hosted macOS passwordless sudo, noninteractive, selected before the attempt"},
              "postObservation": {"status": "NOT_RUN", "productTestCredit": 0,
                    "tests": [{"id": test.id(), "status": "NOT_RUN"} for tests in runner.collect().values() for test in tests]},
              "limitations": ["Baseline required-gate results remain unchanged.",
                "A successful command and observed Safari 27.2 do not prove that no restart is needed.",
                "Timeout or forced cleanup cannot establish cancellation or rollback of update-service work.",
                "All resulting observations are uncredited and cannot replace the required native gate."]}
    source, baseline_hashes, fixture_before = None, None, None
    try:
        result["baselineUploads"] = _ci_receipts(os.environ)
        source = runner.source_evidence()
        require(source["sourceCommit"] == os.environ.get("GITHUB_SHA"), "EVENT_SOURCE_UNCONFIRMED")
        _, baseline_hashes, expected, offered = _baseline(baseline_dir, source)
        result.update({"source": {key: source[key] for key in SOURCE_KEYS if key != "sourceManifest"},
                       "baselineFileSha256": baseline_hashes, "offer": offered, "installationBefore": expected})
        require(safe_installation_identity(runner.installation_evidence()) == expected, "PREINSTALL_IDENTITY_CHANGED")
        fixture_before = _fixture()
        result["fixtureBefore"] = fixture_before
        require(_source_matches(runner.source_evidence(), source), "PREINSTALL_SOURCE_CHANGED")
        # A reviewable checkpoint exists before the single mutating command.
        result["phase"] = "PREPARED"
        _write_json(output / RESULT_NAME, result)
        result["jobBudget"] = _install_budget(os.environ)
        result["phase"] = "INSTALL_ATTEMPT_STARTED"
        result["installer"].update({"status": "ATTEMPT_STARTED", "installationOutcome": "UNKNOWN",
                                    "cancellationEstablished": False, "rollbackEstablished": False})
        _write_json(output / RESULT_NAME, result)
        result["installer"] = installer()
        _write_json(output / RESULT_NAME, result)
        require(result["installer"]["installationOutcome"] == "COMMAND_REPORTED_SUCCESS", "INSTALL_OUTCOME_UNCONFIRMED")
        after = safe_installation_identity(runner.installation_evidence())
        result["installationAfter"] = after
        require(after["host"] == BASE_HOST and after["browser"]["version"] == TARGET_VERSION
                and after["driver"]["version"] == "Included with Safari " + TARGET_VERSION + " (" + after["browser"]["build"] + ")",
                "TARGET_RUNTIME_UNCONFIRMED")
        require(_source_matches(runner.source_evidence(), source), "POSTINSTALL_SOURCE_CHANGED")
        result["fixtureAfterInstall"] = _fixture()
        require(result["fixtureAfterInstall"] == fixture_before, "POSTINSTALL_FIXTURE_CHANGED")
        require(all(_file_hash(baseline_dir / (suite + ".json")) == digest for suite, digest in baseline_hashes.items()), "BASELINE_ARTIFACT_CHANGED")
        result["phase"] = "TARGET_OBSERVED"
        _write_json(output / RESULT_NAME, result)
        result["phase"] = "POST_OBSERVATION_ATTEMPT_STARTED"
        result["postObservation"] = _post_attempt()
        _write_json(output / RESULT_NAME, result)
        result["postObservation"] = post_observer(after, source, output)
        require(result["postObservation"]["status"] == "OBSERVED" and result["postObservation"]["productTestCredit"] == 0,
                "POST_OBSERVATION_UNCONFIRMED")
        require(safe_installation_identity(runner.installation_evidence()) == after, "POST_SUITE_IDENTITY_CHANGED")
        result["fixtureAfterObservation"] = _fixture()
        require(result["fixtureAfterObservation"] == fixture_before, "POST_SUITE_FIXTURE_CHANGED")
        result["status"] = "OBSERVED"
        result["phase"] = "FINISHED"
    except ExperimentStopped as error:
        result["reason"] = error.args[0]
    except Exception:
        result["reason"] = "EXPERIMENT_UNAVAILABLE"
    finally:
        if source is not None:
            try:
                result["sourceUnchanged"] = _source_matches(runner.source_evidence(), source)
                if baseline_hashes is not None:
                    result["baselineFilesUnchanged"] = all(_file_hash(baseline_dir / (suite + ".json")) == digest
                                                         for suite, digest in baseline_hashes.items())
                if not result["sourceUnchanged"] or result.get("baselineFilesUnchanged") is False:
                    result.update({"status": "INCONCLUSIVE", "reason": "FINAL_EVIDENCE_CHANGED"})
            except Exception:
                result.update({"status": "INCONCLUSIVE", "reason": "FINAL_EVIDENCE_UNAVAILABLE"})
        _write_json(output / RESULT_NAME, result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute-offered-update", action="store_true")
    parser.add_argument("--observe-installed-target", action="store_true")
    parser.add_argument("--baseline-dir", type=Path)
    parser.add_argument("--expected-installation", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.observe_installed_target and not args.execute_offered_update:
        _ci_receipts(os.environ)
        return _observe_installed_target(safe_installation_identity(_read_json(args.expected_installation)), args.output_dir)
    require(args.execute_offered_update and not args.observe_installed_target and args.baseline_dir is not None,
            "EXPLICIT_EXPERIMENT_MODE_REQUIRED")
    require(args.output_dir.resolve() != args.baseline_dir.resolve()
            and not args.output_dir.resolve().is_relative_to(args.baseline_dir.resolve())
            and not args.baseline_dir.resolve().is_relative_to(args.output_dir.resolve()), "SEPARATE_OUTPUT_REQUIRED")
    result = execute_experiment(args.baseline_dir.resolve(), args.output_dir.resolve())
    print(json.dumps({"status": result["status"], "reason": result.get("reason"), "productTestCredit": 0}))
    return 0 if result["status"] == "OBSERVED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
