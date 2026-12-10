"""Provisioning-only recognition of one sourced Safari app-quit block.

Macjutsu/super issue 279 is a first-hand transcript on another runtime. Its
installation ends in error. It supports this block's shape, not completion.
The historical completion parser remains unchanged and owns the final grammar.
"""

import hashlib
import re

import safari_update_experiment as historic


FORMAT = "panelreply-safari-provisioning-output-v1"
BLOCK = (
    ("Attempting to quit apps: (", "APP_QUIT_LIST_START"),
    ('"com.apple.Safari.SafariQuickLookPreview",', "APP_QUIT_QUICKLOOK_COMMA"),
    ('"com.apple.Safari"', "APP_QUIT_SAFARI_FINAL"),
    (")", "APP_QUIT_LIST_END"),
    ("Waiting for user to quit any relevant apps", "APP_QUIT_WAIT"),
    ("Successfully quit all apps", "APP_QUIT_SUCCESS_REPORTED"),
)
BLOCK_VARIANTS = tuple(variant for _, variant in BLOCK)
FIXED = {"": "EMPTY", "Software Update Tool": "TOOL_HEADER",
    "Finding available software": "FINDING_UPDATES", "Done.": "COMMAND_DONE"}
FIXED.update(BLOCK)
for target, label in (("Safari", "SAFARI"), ("Safari 27.2", "SAFARI_VERSION"),
                       (historic.TARGET_LABEL, "SAFARI_LABEL")):
    for verb, prefix in (("Downloading", "DOWNLOADING"), ("Downloaded", "DOWNLOADED"),
                          ("Installing", "INSTALLING"), ("Done with", "TARGET_COMPLETION")):
        FIXED[verb + " " + target] = prefix + "_" + label
PROGRESS_VARIANTS = {verb: "PROGRESS_" + verb.upper() for verb in ("Downloading", "Downloaded", "Installing")}
ALLOWED_VARIANTS = set(FIXED.values()) | set(PROGRESS_VARIANTS.values())
ACTIVITY_VARIANTS = {value for value in ALLOWED_VARIANTS if value.startswith(
    ("DOWNLOADING_", "DOWNLOADED_", "INSTALLING_", "PROGRESS_", "TARGET_COMPLETION_"))} | {"COMMAND_DONE"}


class OutputRejected(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise OutputRejected(reason)


def _physical_lines(raw):
    # Match the historical CR/LF normalization. splitlines() would also split
    # other control/Unicode separators and could silently change the grammar.
    text = raw.decode("utf-8", errors="strict")
    require(all(ord(char) >= 32 or char in "\r\n\t" for char in text), "ORIGINAL_OUTPUT_CONTROL_CHARACTER")
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized:
        return []
    lines = normalized.split("\n")
    if normalized.endswith("\n"):
        lines.pop()
    require(len(lines) <= historic.MAX_OUTPUT_LINES, "ORIGINAL_OUTPUT_LINE_LIMIT")
    require(all(len(line.encode("utf-8")) <= historic.MAX_LINE_BYTES for line in lines), "ORIGINAL_OUTPUT_LINE_BYTES")
    return lines


def _variant(line):
    value = line.strip()
    if value in FIXED:
        return FIXED[value]
    progress = re.fullmatch(r"(Downloading|Downloaded|Installing): ([0-9]{1,3}(?:\.[0-9]{1,2})?)%", value)
    if progress and 0 <= float(progress[2]) <= 100:
        return PROGRESS_VARIANTS[progress[1]]
    return "UNKNOWN"


def _block_lines(variants):
    starts = [index for index, variant in enumerate(variants) if variant == BLOCK_VARIANTS[0]]
    require(len(starts) <= 1, "APP_QUIT_BLOCK_DUPLICATE")
    removed = []
    if starts:
        start = starts[0]
        require(tuple(variants[start:start + len(BLOCK)]) == BLOCK_VARIANTS, "APP_QUIT_BLOCK_INVALID")
        require(not any(variant in ACTIVITY_VARIANTS for variant in variants[:start]), "APP_QUIT_BLOCK_MISPLACED")
        removed = list(range(start + 1, start + len(BLOCK) + 1))
    require(all(index + 1 in removed or variant not in BLOCK_VARIANTS for index, variant in enumerate(variants)),
            "APP_QUIT_BLOCK_FRAGMENT")
    return removed


def observe_output(stdout, stderr, capture_complete):
    """Return completion plus bounded metadata, never raw captured lines."""
    evidence = {"format": FORMAT, "status": "INCONCLUSIVE", "captureComplete": capture_complete is True,
        "boundsValidated": False, "historicalParserDelegated": False, "stderrUnchanged": True,
        "appQuitBlocks": 0, "removedPhysicalLines": [], "rawOutputRecorded": False,
        "reportedQuitDoesNotEstablishProcessAbsence": True, "streams": {}}
    completion = {"status": "INCONCLUSIVE", "reason": "PROVISIONING_OUTPUT_UNCONFIRMED"}
    for name, raw in (("stdout", stdout), ("stderr", stderr)):
        evidence["streams"][name] = {"capturedBytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "hashScope": "COMPLETE_CAPTURE" if capture_complete is True else "CAPTURED_PREFIX",
            "finalTerminator": raw.endswith((b"\n", b"\r")), "physicalLines": None,
            "sequenceComplete": False, "sequence": []}
    try:
        require(len(stdout) + len(stderr) <= historic.MAX_OUTPUT_BYTES, "ORIGINAL_OUTPUT_BYTE_LIMIT")
        # Validate both original streams before removing or delegating a line.
        original = {"stdout": _physical_lines(stdout), "stderr": _physical_lines(stderr)}
        for name, lines in original.items():
            evidence["streams"][name].update({"physicalLines": len(lines), "sequenceComplete": True,
                "sequence": [{"line": index + 1, "variant": _variant(line)} for index, line in enumerate(lines)]})
        require(stdout.endswith((b"\n", b"\r")), "ORIGINAL_OUTPUT_INCOMPLETE")
        evidence["boundsValidated"] = True
        variants = [item["variant"] for item in evidence["streams"]["stdout"]["sequence"]]
        removed = _block_lines(variants)
        evidence.update({"appQuitBlocks": int(bool(removed)), "removedPhysicalLines": removed})
        remaining = [line for index, line in enumerate(original["stdout"]) if index + 1 not in removed]
        delegated = ("\n".join(remaining) + "\n").encode("utf-8") if removed else stdout
        evidence["historicalParserDelegated"] = True
        evidence["delegatedPhysicalLines"] = len(remaining)
        completion = historic._install_output(delegated, stderr)
        if completion.get("status") == "RECOGNIZED_COMPLETION" and capture_complete is True:
            evidence["status"] = "RECOGNIZED_COMPLETION"
        else:
            evidence["reason"] = "CAPTURE_INCOMPLETE" if capture_complete is not True else completion.get("reason", "HISTORICAL_COMPLETION_UNCONFIRMED")
    except OutputRejected as error:
        completion = {"status": "INCONCLUSIVE", "reason": error.args[0]}
        evidence["reason"] = error.args[0]
    except UnicodeError:
        completion = {"status": "INCONCLUSIVE", "reason": "ORIGINAL_OUTPUT_DECODE_ERROR"}
        evidence["reason"] = completion["reason"]
    return completion, evidence


def completion_evidence_matches(command):
    """Require the new fixed evidence alongside the original receipt checks."""
    try:
        value = command["provisioningOutputObservation"]
        require(value["format"] == FORMAT and value["status"] == "RECOGNIZED_COMPLETION"
            and value["captureComplete"] is True and value["boundsValidated"] is True
            and value["historicalParserDelegated"] is True and value["stderrUnchanged"] is True
            and value["rawOutputRecorded"] is False, "OUTPUT_EVIDENCE_UNCONFIRMED")
        require(set(value["streams"]) == {"stdout", "stderr"}, "OUTPUT_STREAMS_UNCONFIRMED")
        variants = {}
        for name in ("stdout", "stderr"):
            stream = value["streams"][name]
            require(type(stream["capturedBytes"]) is int and stream["capturedBytes"] == command[name + "Bytes"]
                and 0 <= stream["capturedBytes"] <= historic.MAX_OUTPUT_BYTES
                and re.fullmatch(r"[0-9a-f]{64}", stream["sha256"])
                and stream["hashScope"] == "COMPLETE_CAPTURE" and stream["sequenceComplete"] is True
                and type(stream["physicalLines"]) is int and 0 <= stream["physicalLines"] <= historic.MAX_OUTPUT_LINES,
                "OUTPUT_STREAM_UNCONFIRMED")
            sequence = stream["sequence"]
            require(len(sequence) == stream["physicalLines"] and all(set(item) == {"line", "variant"}
                and type(item["line"]) is int and item["line"] == index + 1 and item["variant"] in ALLOWED_VARIANTS
                for index, item in enumerate(sequence)), "OUTPUT_SEQUENCE_UNCONFIRMED")
            variants[name] = [item["variant"] for item in sequence]
        require(sum(value["streams"][name]["capturedBytes"] for name in variants) <= historic.MAX_OUTPUT_BYTES
            and value["streams"]["stdout"]["finalTerminator"] is True
            and all(variant == "EMPTY" for variant in variants["stderr"]), "OUTPUT_STREAM_UNCONFIRMED")
        removed = _block_lines(variants["stdout"])
        require(value["removedPhysicalLines"] == removed and type(value["appQuitBlocks"]) is int
            and value["appQuitBlocks"] == int(bool(removed)), "OUTPUT_BLOCK_UNCONFIRMED")
        remaining = [variant for index, variant in enumerate(variants["stdout"]) if index + 1 not in removed]
        require(value["delegatedPhysicalLines"] == len(remaining)
            and command["outputObservation"]["lines"] == len(remaining), "OUTPUT_LINE_COUNT_UNCONFIRMED")
        target_done, command_done = False, False
        for variant in remaining:
            if variant == "EMPTY":
                continue
            require(not command_done, "OUTPUT_SEQUENCE_CONTRADICTORY")
            if variant == "COMMAND_DONE":
                require(target_done, "OUTPUT_SEQUENCE_CONTRADICTORY")
                command_done = True
                continue
            require(not target_done, "OUTPUT_SEQUENCE_CONTRADICTORY")
            if variant.startswith("TARGET_COMPLETION_"):
                target_done = True
        require(target_done and command_done, "OUTPUT_COMPLETION_UNCONFIRMED")
        return True
    except (KeyError, TypeError, ValueError, OutputRejected):
        return False
