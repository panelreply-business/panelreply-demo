"""One declared native Safari runtime trial before the first browser session.

Only the next own-repository PR8 transition from the reviewed head, attempt 1,
can install. Unknown installation never permits native tests or a fallback.
Historical Run 111 completion grammar remains the admission rule.
"""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import time

import release_safari_runner as runner
import safari_pty_inventory as transport
import safari_update_experiment as historic
import safari_update_inventory as inventory
from safari_provisioning_output import observe_output, completion_evidence_matches


PRIOR_HEAD = "59703284a5eed9bef2ed1014d159e119d57c1d0b"
REQUIRED_ENV = "PANELREPLY_SAFARI_PROVISIONING_REQUIRED"
PREPARE_NAME = "safari-provisioning-preflight.json"
RESULT_NAME = "safari-provisioning-result.json"
FORMAT = "panelreply-safari-provisioning-v1"
PREPARE_FORMAT = "panelreply-safari-provisioning-preflight-v1"
MAX_BYTES = 256 * 1024
INSTALL_SECONDS = 600
TERM_SECONDS = 5
KILL_SECONDS = 1
SOURCE_KEYS = ("sourceCommit", "gitTreeHash", "sourceTreeSha256")


class ProvisioningStopped(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise ProvisioningStopped(reason)


def required(env=None):
    env = os.environ if env is None else env
    # A malformed explicit mode cannot silently use the stock runtime.
    return env.get(REQUIRED_ENV, "false") != "false"


def _admission(env):
    require(env.get(REQUIRED_ENV) == "true" and sys.platform == "darwin" and os.geteuid() != 0,
            "DECLARED_ORDINARY_MACOS_TRIAL_REQUIRED")
    require(env.get("GITHUB_ACTIONS") == "true" and env.get("GITHUB_EVENT_NAME") == "pull_request"
        and env.get("RUNNER_ENVIRONMENT") == "github-hosted" and env.get("RUNNER_OS") == "macOS"
        and env.get("RUNNER_ARCH") == "X64" and env.get("GITHUB_REPOSITORY") == historic.CI_REPOSITORY
        and env.get("GITHUB_REF") == "refs/pull/8/merge" and env.get("GITHUB_RUN_ATTEMPT") == "1",
        "ONE_SHOT_HOSTED_PR_REQUIRED")
    path = Path(env.get("GITHUB_EVENT_PATH", ""))
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= historic.MAX_EVENT_BYTES,
            "EVENT_UNCONFIRMED")
    event = historic._read_json(path)
    pr = event.get("pull_request", {})
    head, base = pr.get("head", {}), pr.get("base", {})
    after, run_id, merge = event.get("after", ""), env.get("GITHUB_RUN_ID", ""), env.get("GITHUB_SHA", "")
    require(event.get("action") == "synchronize" and type(event.get("number")) is int and event["number"] == 8
        and event.get("before") == PRIOR_HEAD and isinstance(after, str) and re.fullmatch(r"[0-9a-f]{40}", after)
        and after != PRIOR_HEAD and head.get("sha") == after and head.get("ref") == historic.CI_HEAD_REF
        and base.get("ref") == "main" and pr.get("state") == "open" and pr.get("merged") is False
        and all(repo.get("full_name") == historic.CI_REPOSITORY for repo in (
            event.get("repository", {}), head.get("repo", {}), base.get("repo", {})))
        and re.fullmatch(r"[1-9][0-9]{0,19}", run_id) and re.fullmatch(r"[0-9a-f]{40}", merge), "EVENT_UNCONFIRMED")
    return {"event": "pull_request", "action": "synchronize", "pullRequest": 8, "before": PRIOR_HEAD,
            "after": after, "runId": run_id, "runAttempt": 1, "testedMergeCommit": merge}


def _source():
    value = runner.source_evidence()
    require(value.get("dirty") is False and value.get("workingTreeStatus") == [], "SOURCE_NOT_CLEAN")
    require(value["sourceCommit"] == os.environ.get("GITHUB_SHA"), "SOURCE_EVENT_MISMATCH")
    return value


def _source_summary(value):
    return {key: value[key] for key in SOURCE_KEYS}


def _known_base():
    return {"host": dict(historic.BASE_HOST),
        "browser": {"bundleIdentifier": "com.apple.Safari", "version": historic.BASE_VERSION,
            "build": historic.BASE_BUILD, "infoPlistSha256": historic.BASE_HASHES["plist"],
            "executableSha256": historic.BASE_HASHES["executable"]},
        "driver": {"version": "Included with Safari " + historic.BASE_VERSION + " (" + historic.BASE_BUILD + ")",
                   "sha256": historic.BASE_HASHES["driver"]}}


def _identity():
    return inventory.safe_installation_identity(runner.installation_evidence())


def _target(value):
    return value["host"] == historic.BASE_HOST and value["browser"]["version"] == historic.TARGET_VERSION \
        and value["driver"]["version"] == "Included with Safari " + historic.TARGET_VERSION + " (" + value["browser"]["build"] + ")"


def _offer(value):
    expected = {"identifier": historic.TARGET_LABEL, "title": "Safari", "version": historic.TARGET_VERSION,
                "recommended": "YES", "actionRequirement": "NOT_REPORTED"}
    require(value.get("status") == "OBSERVED" and value["inventory"]["status"] == "PARSED"
        and value["inventory"]["candidates"] == [expected]
        and value["command"]["argv"] == list(inventory.COMMAND) and value["command"]["status"] == "COMPLETED"
        and value["command"]["returnCode"] == 0 and value["command"]["captureComplete"] is True
        and value["command"]["cleanup"] == "REAPED" and value["installation"]["stable"] is True
        and value["installation"]["matchesOriginal"] is True
        and value["installation"]["before"] == _known_base() and value["installation"]["after"] == _known_base(),
        "EXACT_BASE_AND_OFFER_UNCONFIRMED")
    return expected


def _write(path, result):
    path.parent.mkdir(parents=True, exist_ok=True)
    historic._write_json(path, result)


def prepare(output):
    result = {"format": PREPARE_FORMAT, "status": "INCONCLUSIVE", "productTestCredit": 0,
              "countedAsProductEvidence": False, "nativeSessionsStarted": 0, "installerInvocations": 0,
              "recordedAt": datetime.now(timezone.utc).isoformat()}
    source = None
    try:
        result["admission"] = _admission(os.environ)
        source = _source()
        result["source"] = _source_summary(source)
        result["fixture"] = historic._fixture()
        result["inventory"] = inventory.observe_safari_update_inventory(runner.installation_evidence, _known_base())
        result["offer"] = _offer(result["inventory"])
        # This snapshot does not claim process absence and is not install admission.
        result["processSnapshot"] = transport.observe_processes()
        require(historic._source_matches(_source(), source), "SOURCE_CHANGED")
        require(historic._fixture() == result["fixture"], "FIXTURE_CHANGED")
        result["status"] = "PREPARED"
    except ProvisioningStopped as error:
        result["reason"] = error.args[0]
    except Exception:
        result["reason"] = "PREFLIGHT_UNAVAILABLE"
    _write(output / PREPARE_NAME, result)
    return result


def _preflight_receipt(path, source):
    value = historic._read_json(path)
    require(value.get("format") == PREPARE_FORMAT and value.get("status") == "PREPARED"
        and value.get("productTestCredit") == 0 and value.get("countedAsProductEvidence") is False
        and value.get("nativeSessionsStarted") == 0 and value.get("installerInvocations") == 0
        and value.get("admission") == _admission(os.environ) and value.get("source") == _source_summary(source),
        "PREFLIGHT_RECEIPT_UNCONFIRMED")
    require(value.get("offer") == _offer(value["inventory"]), "EXACT_OFFER_UNCONFIRMED")
    require(value["fixture"] == historic._fixture(), "FIXTURE_CHANGED")
    return value


def _upload_receipt(env):
    identifier, digest = env.get("PANELREPLY_PROVISIONING_ARTIFACT_ID", ""), env.get("PANELREPLY_PROVISIONING_ARTIFACT_DIGEST", "")
    require(env.get("PANELREPLY_PROVISIONING_UPLOAD_OUTCOME") == "success"
        and re.fullmatch(r"[1-9][0-9]{0,19}", identifier) and re.fullmatch(r"[0-9a-f]{64}", digest),
        "PREFLIGHT_UPLOAD_UNCONFIRMED")
    return {"artifactId": identifier, "artifactSha256": digest, "uploadOutcome": "success"}


def _budget(env):
    start = env.get("PANELREPLY_SAFARI_PROVISIONING_START", "")
    require(re.fullmatch(r"[0-9]{10}", start), "JOB_BUDGET_UNCONFIRMED")
    elapsed = time.time() - int(start)
    require(0 <= elapsed <= 300, "JOB_BUDGET_EXHAUSTED")
    return {"firstStepElapsedSeconds": round(elapsed, 3), "jobLimitSeconds": 1500,
            "installLimitSeconds": INSTALL_SECONDS, "remainingAfterInstallCapSeconds": 1500 - elapsed - INSTALL_SECONDS}


def phase_observation(stdout, stderr, capture_complete):
    """Only fixed labels/counts survive, even when completion is unknown.

    App-quit phrases are reported in Macjutsu/super issue279, February2025.
    That first-hand log ends in an error and is not a completion contract.
    """
    phases = {key: 0 for key in ("TOOL_HEADER", "FINDING_UPDATES", "ATTEMPTING_APP_QUIT", "WAITING_FOR_APP_QUIT",
        "APPS_QUIT_REPORTED", "DOWNLOADING_TARGET", "TARGET_DOWNLOAD_REPORTED", "INSTALLING_TARGET",
        "DOWNLOAD_PROGRESS", "INSTALL_PROGRESS", "TARGET_COMPLETION_REPORTED", "COMMAND_DONE_REPORTED",
        "INSTALL_ERROR_REPORTED", "RESTART_OR_SESSION_ACTION_REPORTED")}
    fixed = {"Software Update Tool": "TOOL_HEADER", "Finding available software": "FINDING_UPDATES",
        "Attempting to quit apps: (": "ATTEMPTING_APP_QUIT", "Waiting for user to quit any relevant apps": "WAITING_FOR_APP_QUIT",
        "Successfully quit all apps": "APPS_QUIT_REPORTED", "Done.": "COMMAND_DONE_REPORTED",
        "Error installing updates.": "INSTALL_ERROR_REPORTED"}
    for target in ("Safari", "Safari 27.2", historic.TARGET_LABEL):
        for verb, phase in (("Downloading", "DOWNLOADING_TARGET"), ("Downloaded", "TARGET_DOWNLOAD_REPORTED"),
                            ("Installing", "INSTALLING_TARGET"), ("Done with", "TARGET_COMPLETION_REPORTED")):
            fixed[verb + " " + target] = phase
    result = {"status": "OBSERVED", "captureComplete": capture_complete is True, "counts": phases,
              "linesInspected": 0, "unknownLines": 0, "incompleteLines": 0,
              "lastRecognizedPhaseByStream": {"stdout": None, "stderr": None}, "crossStreamOrderEstablished": False,
              "rawOutputRecorded": False, "completionAdmission": False}
    for stream, raw in (("stdout", stdout), ("stderr", stderr)):
        lines = raw.splitlines()
        if raw and not raw.endswith((b"\n", b"\r")):
            result["incompleteLines"] += 1
        for index, line in enumerate(lines):
            if result["linesInspected"] >= historic.MAX_OUTPUT_LINES:
                result["status"] = "INCOMPLETE"
                break
            result["linesInspected"] += 1
            if len(line) > historic.MAX_LINE_BYTES:
                result["unknownLines"] += 1
                continue
            try:
                text = line.decode("ascii", errors="strict").strip()
            except UnicodeError:
                result["unknownLines"] += 1
                continue
            if not text:
                continue
            if index == len(lines) - 1 and raw and not raw.endswith((b"\n", b"\r")):
                result["unknownLines"] += 1
                continue
            phase = fixed.get(text)
            if re.search(r"\b(?:restart|reboot|shutdown|logout)\b|shut down|log out", text, re.I):
                phase = "RESTART_OR_SESSION_ACTION_REPORTED"
            progress = re.fullmatch(r"(Downloading|Downloaded|Installing): ([0-9]{1,3}(?:\.[0-9]{1,2})?)%", text)
            if progress and 0 <= float(progress[2]) <= 100:
                phase = "INSTALL_PROGRESS" if progress[1] == "Installing" else "DOWNLOAD_PROGRESS"
            if phase:
                phases[phase] += 1
                result["lastRecognizedPhaseByStream"][stream] = phase
            else:
                result["unknownLines"] += 1
    if not capture_complete or result["unknownLines"] or result["incompleteLines"]:
        result["status"] = "INCOMPLETE"
    return result


def run_installer():
    command, stdout, stderr = transport._capture(historic.INSTALL_ARGV, INSTALL_SECONDS, stdout_pty=True,
        max_bytes=MAX_BYTES, term_seconds=TERM_SECONDS, kill_seconds=KILL_SECONDS)
    command["phaseObservation"] = phase_observation(stdout, stderr, command["captureComplete"])
    command["outputObservation"], command["provisioningOutputObservation"] = observe_output(stdout, stderr, command["captureComplete"])
    command.update({"cancellationEstablished": False, "rollbackEstablished": False})
    command["installationOutcome"] = "COMMAND_REPORTED_SUCCESS" if command["status"] == "COMPLETED" \
        and command["returnCode"] == 0 and command["captureComplete"] is True and command["descriptors"] == "CLOSED" \
        and command["cleanup"] == "OWNED_PROCESS_REAPED" and command["forcedStop"] is False \
        and command["outputObservation"]["status"] == "RECOGNIZED_COMPLETION" \
        and command["provisioningOutputObservation"]["status"] == "RECOGNIZED_COMPLETION" else "UNKNOWN"
    return command


def install(output, *, installer=run_installer):
    result = {"format": FORMAT, "status": "INCONCLUSIVE", "productTestCredit": 0, "countedAsProductEvidence": False,
        "target": historic.TARGET_LABEL, "phase": "PRECHECK", "installerAttempts": 0,
        "installer": {"status": "NOT_RUN", "installationOutcome": "UNKNOWN", "argv": list(historic.INSTALL_ARGV)},
        "nativeMethodsAuthorized": False, "cancellationEstablished": False, "rollbackEstablished": False,
        "sourceUnchanged": None, "preflightFileUnchanged": None}
    source, preflight = None, None
    try:
        require(not (output / RESULT_NAME).exists(), "ATTEMPT_ALREADY_RECORDED")
        result["admission"] = _admission(os.environ)
        source = _source()
        result["source"] = _source_summary(source)
        preflight = _preflight_receipt(output / PREPARE_NAME, source)
        result["preflightFileSha256"] = historic._file_hash(output / PREPARE_NAME)
        result["preflightUpload"] = _upload_receipt(os.environ)
        result.update({"fixtureBefore": preflight["fixture"], "offer": preflight["offer"]})
        result["installationBefore"] = _identity()
        require(result["installationBefore"] == _known_base(), "BASE_RUNTIME_CHANGED")
        require(historic._source_matches(_source(), source), "SOURCE_CHANGED")
        result["jobBudget"] = _budget(os.environ)
        result.update({"phase": "INSTALL_ATTEMPT_STARTED", "installerAttempts": 1})
        result["installer"].update({"status": "EXECUTION_UNCONFIRMED", "cancellationEstablished": False, "rollbackEstablished": False})
        _write(output / RESULT_NAME, result)
        result["installer"] = installer()
        _write(output / RESULT_NAME, result)
    except ProvisioningStopped as error:
        result["reason"] = error.args[0]
    except Exception:
        result["reason"] = "PROVISIONING_UNAVAILABLE"
    finally:
        if result["installerAttempts"]:
            try:
                result["installationAfter"] = {"status": "OBSERVED", "identity": _identity()}
            except Exception:
                result["installationAfter"] = {"status": "UNAVAILABLE"}
            try:
                result["fixtureAfter"] = historic._fixture()
            except Exception:
                result["fixtureAfter"] = None
        if source is not None:
            try:
                result["sourceUnchanged"] = historic._source_matches(_source(), source)
            except Exception:
                result["sourceUnchanged"] = None
        if result.get("preflightFileSha256") is not None:
            try:
                result["preflightFileUnchanged"] = result["preflightFileSha256"] == historic._file_hash(output / PREPARE_NAME)
            except Exception:
                result["preflightFileUnchanged"] = None
    try:
        require("reason" not in result and result["installer"].get("installationOutcome") == "COMMAND_REPORTED_SUCCESS",
                "INSTALL_OUTCOME_UNCONFIRMED")
        require(result["sourceUnchanged"] is True and result["preflightFileUnchanged"] is True, "SOURCE_OR_PREFLIGHT_CHANGED")
        after = result["installationAfter"]
        require(after["status"] == "OBSERVED" and _target(after["identity"]), "TARGET_RUNTIME_UNCONFIRMED")
        result["installationConfirmed"] = _identity()
        require(result["installationConfirmed"] == after["identity"], "TARGET_RUNTIME_UNSTABLE")
        require(result["fixtureAfter"] == result["fixtureBefore"], "FIXTURE_CHANGED")
        result.update({"status": "CONFIRMED", "phase": "PROVISIONING_CONFIRMED", "nativeMethodsAuthorized": True})
    except ProvisioningStopped as error:
        result["reason"] = result.get("reason", error.args[0])
    except Exception:
        result["reason"] = result.get("reason", "PROVISIONING_UNAVAILABLE")
    # Duplicate invocation may not erase the prior attempt's evidence.
    if result.get("reason") != "ATTEMPT_ALREADY_RECORDED":
        _write(output / RESULT_NAME, result)
    return result


def validate_for_native(path, source):
    """No native session starts unless every receipt and current identity agrees."""
    result = {"status": "UNCONFIRMED", "productTestCredit": 0, "countedAsProductEvidence": False}
    try:
        require(source.get("dirty") is False and source.get("workingTreeStatus") == [], "SOURCE_NOT_CLEAN")
        admission = _admission(os.environ)
        value = historic._read_json(path)
        require(value.get("format") == FORMAT and value.get("status") == "CONFIRMED"
            and value.get("phase") == "PROVISIONING_CONFIRMED" and value.get("installerAttempts") == 1
            and value.get("nativeMethodsAuthorized") is True and value.get("productTestCredit") == 0
            and value.get("countedAsProductEvidence") is False and value.get("admission") == admission
            and value.get("source") == _source_summary(source) and value.get("sourceUnchanged") is True
            and value.get("preflightFileUnchanged") is True, "PROVISIONING_RECEIPT_UNCONFIRMED")
        command = value["installer"]
        require(command.get("argv") == list(historic.INSTALL_ARGV) and command.get("status") == "COMPLETED"
            and command.get("returnCode") == 0 and command.get("captureComplete") is True
            and command.get("stdoutTransport") == "PTY" and command.get("stdin") == "DEVNULL"
            and command.get("stderrTransport") == "PIPE" and command.get("forcedStop") is False
            and command.get("cleanup") == "OWNED_PROCESS_REAPED" and command.get("descriptors") == "CLOSED"
            and command.get("installationOutcome") == "COMMAND_REPORTED_SUCCESS"
            and command["outputObservation"]["status"] == "RECOGNIZED_COMPLETION"
            and command["outputObservation"]["targetCompletionReported"] is True
            and command["outputObservation"]["completionReported"] is True, "INSTALL_OUTCOME_UNCONFIRMED")
        require(completion_evidence_matches(command), "PROVISIONING_OUTPUT_EVIDENCE_UNCONFIRMED")
        require(value.get("preflightUpload") == _upload_receipt(os.environ), "PREFLIGHT_UPLOAD_UNCONFIRMED")
        preflight = _preflight_receipt(path.parent / PREPARE_NAME, source)
        require(historic._file_hash(path.parent / PREPARE_NAME) == value["preflightFileSha256"], "PREFLIGHT_CHANGED")
        expected = inventory.safe_installation_identity(value["installationConfirmed"])
        require(_target(expected) and value["installationAfter"] == {"status": "OBSERVED", "identity": expected}
            and value["installationBefore"] == _known_base(), "TARGET_RUNTIME_UNCONFIRMED")
        require(_identity() == expected, "TARGET_RUNTIME_CHANGED")
        require(value["fixtureBefore"] == value["fixtureAfter"] == preflight["fixture"] == historic._fixture(), "FIXTURE_CHANGED")
        result.update({"status": "CONFIRMED", "receiptSha256": historic._file_hash(path),
                       "expectedInstallation": expected, "target": historic.TARGET_LABEL})
    except ProvisioningStopped as error:
        result["reason"] = error.args[0]
    except Exception:
        result["reason"] = "PROVISIONING_RECEIPT_UNAVAILABLE"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--install", action="store_true")
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    output = Path(args.output_dir).resolve()
    result = prepare(output) if args.prepare else install(output)
    print("PANELREPLY_SAFARI_PROVISIONING=" + json.dumps({key: result[key] for key in ("status", "productTestCredit")}))
    return 0 if result["status"] in {"PREPARED", "CONFIRMED"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
