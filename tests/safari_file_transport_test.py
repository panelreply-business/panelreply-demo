"""Control tests only: bounded loopback requests and native-session doubles."""

from copy import deepcopy
import hashlib
import http.client
import json
from pathlib import Path
import socket
import subprocess
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import Mock, patch

import safari_file_transport_probe as probe
import safari_file_transport_server as server


IDENTITY = {"browser": {"bundleIdentifier": "com.apple.Safari", "version": "26.6", "build": "20624.4.5.18.1",
    "infoPlistSha256": "1" * 64, "executableSha256": "2" * 64},
    "driver": {"version": "Included with Safari 26.6 (20624.4.5.18.1)", "sha256": "3" * 64},
    "host": {"osVersion": "15.7.9", "osBuild": "24G830", "architecture": "x86_64"}}
SOURCE = {"sourceCommit": "a" * 40, "gitTreeHash": "b" * 40, "sourceTreeSha256": "c" * 64,
          "sourceManifest": [], "dirty": False, "workingTreeStatus": []}
FIXTURE = {"bytes": probe.FIXTURE_BYTES, "sha256": probe.FIXTURE_SHA, "metadata": {"inode": "1"}}


def browser_value(mode, status="RESOLVED"):
    return {"selection": {"status": "OBSERVED", "fileCount": 1, "bytes": probe.FIXTURE_BYTES,
        "filenameMatches": True, "typeMatches": True, "disabled": False,
        "serviceWorkerControlled": False, "overflow": False,
        "events": [{"type": "input", "trusted": True}, {"type": "change", "trusted": True}]},
        "operation": {"status": status, "calls": 1, "fileReadCalls": int(mode == "array-buffer"),
            "fetchCalls": int(mode != "array-buffer"),
            "readStatus": status if mode == "array-buffer" else "NOT_RUN",
            "failureStage": ("FILE_READ" if mode == "array-buffer" else "FETCH") if status == "REJECTED" else None,
            "bytes": probe.FIXTURE_BYTES if mode == "array-buffer" and status == "RESOLVED" else None,
            "sha256": probe.FIXTURE_SHA if mode == "array-buffer" and status == "RESOLVED" else None,
            "httpStatus": 200 if mode != "array-buffer" and status == "RESOLVED" else None,
            "error": {"name": "NotReadableError", "code": 0} if status == "REJECTED" else None},
        "timeout": status == "TIMED_OUT"}


def mode_records(mode, match=True):
    values = [{"mode": mode, "route": "PAGE", "status": "SERVED"}]
    if mode != "array-buffer":
        values.append({"mode": mode, "route": "BODY", "status": "RECEIVED", "bodyComplete": True,
                       "payloadBytes": probe.FIXTURE_BYTES, "payloadSha256": probe.FIXTURE_SHA,
                       "matchesFixture": match})
    return values


def multipart(payload, boundary=b"FixedBoundary"):
    return (b"--" + boundary + b'\r\nContent-Disposition: form-data; name="fixture"; filename="complete.png"\r\n'
            b"Content-Type: image/png\r\n\r\n" + payload + b"\r\n--" + boundary + b"--\r\n")


def native_double():
    native = Mock()
    native.evidence = {"state": "OBSERVED", "before": deepcopy(IDENTITY), "after": deepcopy(IDENTITY),
        "stable": True, "session": {"browserName": "Safari", "browserVersion": "26.6", "platformName": "macOS"},
        "sessionSha256": "d" * 64}
    native.start.side_effect = lambda: None if native.expected_installation == IDENTITY else (_ for _ in ()).throw(AssertionError())
    native.driver.execute_script.side_effect = [value for _ in server.MODES for value in (
        {"status": "PREPARED", "disabled": False, "fileCount": 0, "serviceWorkerControlled": False, "secureContext": True},
        {"status": "REMOVED"})]
    native.driver.execute_async_script.side_effect = [browser_value(mode) for mode in server.MODES]
    return native


def sink_double():
    sink = Mock()
    sink.origin, sink.token = "http://127.0.0.1:1234", "synthetic-token"
    sink.finish_mode.side_effect = mode_records
    sink.snapshot.return_value = {"status": "OBSERVED", "ownedConnection": "CLOSED"}
    sink.close.return_value = {"status": "OBSERVED", "cleanup": "CLOSED", "records": []}
    return sink


class SafariFileTransportTests(unittest.TestCase):
    def test_headers_bound_framing_route_origin_token_and_unsupported_transfer(self):
        valid = (b"POST /sink/raw-file HTTP/1.1\r\nHost: 127.0.0.1:1234\r\nOrigin: http://127.0.0.1:1234\r\n"
                 b"X-PanelReply-File-Probe: token\r\nContent-Length: 7\r\nContent-Type: image/png\r\n\r\n")
        self.assertEqual(server.parse_headers(valid, "127.0.0.1:1234", "token")[-1], 7)
        invalid = [valid.replace(b"token", b"foreign"), valid.replace(b"Origin: http://127.0.0.1:1234", b"Origin: http://example.test"),
            valid.replace(b"Host: 127.0.0.1:1234", b"Host: example.test"), valid.replace(b"Content-Length: 7", b"Content-Length: 65537"),
            valid.replace(b"Content-Length: 7", b"Transfer-Encoding: chunked"), valid.replace(b"Content-Length: 7", b"Content-Length: -1"),
            valid.replace(b"Content-Length: 7", b"Content-Length: 07"), valid.replace(b"Content-Length: 7\r\n", b""),
            valid.replace(b"Content-Length: 7", b"Content-Length: 7\r\nContent-Length: 7"),
            valid.replace(b"Content-Length: 7", b"Expect: 100-continue\r\nContent-Length: 7"),
            valid.replace(b"/sink/raw-file", b"/api/panel-projects"), valid.replace(b"HTTP/1.1", b"HTTP/2"),
            valid.replace(b"image/png", b"image/\x00png"), valid.replace(b"Content-Type: image/png", b"X: " + b"a" * 2049),
            valid[:-2] + b"".join(b"X%d: v\r\n" % index for index in range(32)) + b"\r\n",
            valid[:-2] + b"X: " + b"a" * 8192 + b"\r\n\r\n"]
        for raw in invalid:
            with self.subTest(length=len(raw)), self.assertRaises(server.RejectedRequest):
                server.parse_headers(raw, "127.0.0.1:1234", "token")

    def test_multipart_checks_one_actual_file_payload_and_rejects_unknown_envelopes(self):
        payload = b"synthetic\x00\xffbytes"
        body = multipart(payload)
        content_type = "multipart/form-data; boundary=FixedBoundary"
        self.assertEqual(server.file_payload(body, content_type, "multipart-file"), payload)
        self.assertEqual(server.file_payload(body[:-2], content_type, "multipart-file"), payload)
        self.assertEqual(server.file_payload(payload, "image/png", "raw-file"), payload)
        invalid = [body[:-5], body.replace(b"complete.png", b"foreign.png"), body.replace(b'name="fixture"', b'name="other"'),
            body.replace(b"image/png", b"text/plain"), body.replace(b"\r\nContent-Type", b"\nContent-Type"),
            body.replace(b"Content-Type: image/png", b"Content-Type: image/png\r\nX-Unknown: secret"),
            body.replace(payload, payload + b"\r\n--FixedBoundary\r\nextra"), b"x" * 65537]
        for value in invalid:
            with self.subTest(length=len(value)), self.assertRaises(server.RejectedRequest):
                server.file_payload(value, content_type, "multipart-file")
        with self.assertRaises(server.RejectedRequest):
            server.file_payload(body, content_type + "; extra=secret", "multipart-file")

    def test_real_loopback_records_server_bytes_and_hash_without_returning_content(self):
        payload = b"LOCAL_CONTROL_PAYLOAD\x00\xff"
        sink = server.LoopbackSink(len(payload), hashlib.sha256(payload).hexdigest())
        sink.start()
        try:
            for mode in server.MODES:
                sink.begin_mode(mode)
                connection = http.client.HTTPConnection(sink.authority, timeout=5)
                connection.request("GET", "/probe/" + mode)
                response = connection.getresponse()
                self.assertEqual(response.status, 200)
                self.assertEqual(response.read(), server.PAGE)
                connection.close()
                sink.finish_mode(mode)
                if mode == "array-buffer":
                    continue
                body = payload if mode == "raw-file" else multipart(payload)
                kind = "image/png" if mode == "raw-file" else "multipart/form-data; boundary=FixedBoundary"
                connection = http.client.HTTPConnection(sink.authority, timeout=5)
                connection.request("POST", "/sink/" + mode, body=body,
                    headers={"Origin": sink.origin, "X-PanelReply-File-Probe": sink.token, "Content-Type": kind})
                response = connection.getresponse()
                self.assertEqual(response.status, 200)
                self.assertEqual(response.read(), b'{"status":"RECORDED"}')
                connection.close()
                observed = sink.finish_mode(mode)[-1]
                self.assertEqual(observed["payloadBytes"], len(payload))
                self.assertEqual(observed["payloadSha256"], hashlib.sha256(payload).hexdigest())
                self.assertTrue(observed["matchesFixture"])
                self.assertEqual(observed["bodyBytes"], len(body))
            snapshot = sink.close()
            self.assertEqual(snapshot["requestCount"], 5)
            self.assertEqual(snapshot["cleanup"], "CLOSED")
            encoded = json.dumps(snapshot)
            for secret in ("LOCAL_CONTROL_PAYLOAD", sink.token, sink.origin, "Content-Disposition"):
                self.assertNotIn(secret, encoded)
        finally:
            sink.close()

    def test_empty_raw_body_and_duplicate_request_cannot_establish_file_delivery(self):
        sink = server.LoopbackSink(3, hashlib.sha256(b"abc").hexdigest())
        sink.start()
        try:
            sink.begin_mode("raw-file")
            headers = {"Origin": sink.origin, "X-PanelReply-File-Probe": sink.token, "Content-Type": "image/png"}
            connection = http.client.HTTPConnection(sink.authority, timeout=5)
            connection.request("POST", "/sink/raw-file", body=b"", headers=headers)
            response = connection.getresponse()
            self.assertEqual(response.status, 200)
            response.read()
            connection.close()
            record = sink.finish_mode("raw-file")[0]
            self.assertEqual(record["payloadBytes"], 0)
            self.assertFalse(record["matchesFixture"])
            connection = http.client.HTTPConnection(sink.authority, timeout=5)
            connection.request("POST", "/sink/raw-file", body=b"abc", headers=headers)
            with self.assertRaises(http.client.RemoteDisconnected):
                connection.getresponse()
            connection.close()
            records = sink.finish_mode("raw-file")
            self.assertEqual(records[-1]["reason"], "DUPLICATE_BODY")
            self.assertEqual(sink.snapshot()["status"], "INCONCLUSIVE")
        finally:
            sink.close()

    def test_partial_raw_request_is_preserved_and_requires_settled_continuation(self):
        payload = b"abc"
        sink = server.LoopbackSink(len(payload), hashlib.sha256(payload).hexdigest())
        sink.start()
        try:
            sink.begin_mode("raw-file")
            client = socket.create_connection(("127.0.0.1", sink.listener.getsockname()[1]), timeout=5)
            try:
                header = ("POST /sink/raw-file HTTP/1.1\r\nHost: " + sink.authority + "\r\nOrigin: " + sink.origin
                    + "\r\nX-PanelReply-File-Probe: " + sink.token + "\r\nContent-Type: image/png\r\nContent-Length: 3\r\n\r\n")
                client.sendall(header.encode() + b"a")
                client.shutdown(socket.SHUT_WR)
                self.assertEqual(client.recv(1024), b"")
            finally:
                client.close()
            record = sink.finish_mode("raw-file")[0]
            self.assertEqual(record["status"], "INCONCLUSIVE")
            self.assertEqual(record["reason"], "BODY_INCOMPLETE")
            self.assertEqual(record["bodyBytes"], 1)
            self.assertFalse(record["bodyComplete"])
            self.assertIsNone(record["payloadSha256"])
            self.assertEqual(sink.snapshot()["status"], "AWAITING_MODE_DECISION")
            self.assertEqual(sink.snapshot()["ownedConnection"], "CLOSED")
            with self.assertRaises(server.RejectedRequest):
                sink.begin_mode("multipart-file")
            sink.allow_next_after_rejected_partial("raw-file")
            sink.begin_mode("multipart-file")
            connection = http.client.HTTPConnection(sink.authority, timeout=5)
            connection.request("POST", "/sink/multipart-file", body=multipart(payload), headers={
                "Origin": sink.origin, "X-PanelReply-File-Probe": sink.token,
                "Content-Type": "multipart/form-data; boundary=FixedBoundary"})
            response = connection.getresponse()
            self.assertEqual(response.status, 200)
            response.read(); connection.close()
            self.assertTrue(sink.finish_mode("multipart-file")[-1]["matchesFixture"])
            self.assertEqual(sink.snapshot()["records"][0]["status"], "INCONCLUSIVE")
        finally:
            self.assertEqual(sink.close()["cleanup"], "CLOSED")

    def test_header_body_and_reply_use_remaining_absolute_deadlines(self):
        connection = Mock()
        connection.recv.return_value = b"partial"
        clock = Mock(side_effect=[0, 0, 6])
        with self.assertRaisesRegex(server.RejectedRequest, "REQUEST_TIME_LIMIT"):
            server.read_headers(connection, 5, clock)
        connection.recv.assert_called_once()
        connection.reset_mock()
        with self.assertRaisesRegex(server.RejectedRequest, "BODY_FRAMING"):
            server.read_body(connection, b"extra", 1, 5, lambda: 0)
        connection.recv.assert_not_called()
        connection.recv.return_value = b""
        with self.assertRaisesRegex(server.RejectedRequest, "BODY_INCOMPLETE"):
            server.read_body(connection, b"", 4, 5, lambda: 0)
        sink = server.LoopbackSink(1, "a" * 64)
        with patch.object(server.time, "monotonic", side_effect=[4.5, 4.75]):
            sink._reply(connection, 5, 200)
        connection.settimeout.assert_called_with(0.25)
        connection.sendall.reset_mock()
        with patch.object(server.time, "monotonic", return_value=6), self.assertRaises(server.RejectedRequest):
            sink._reply(connection, 5, 200)
        connection.sendall.assert_not_called()

    def test_server_closes_partial_connection_and_unstarted_thread_without_masking_failure(self):
        sink = server.LoopbackSink(1, "a" * 64)
        with patch.object(server.threading.Thread, "start", side_effect=RuntimeError("PRIVATE_START")):
            with self.assertRaisesRegex(RuntimeError, "PRIVATE_START"):
                sink.start()
        self.assertEqual(sink.close()["cleanup"], "CLOSED")
        self.assertEqual(sink.listener.fileno(), -1)
        self.assertNotIn("PRIVATE_START", json.dumps(sink.snapshot()))
        sink = server.LoopbackSink(1, "a" * 64)
        entered, request = threading.Event(), sink._request
        def observe_request(connection):
            entered.set()
            request(connection)
        sink._request = observe_request
        sink.start()
        client = socket.create_connection(("127.0.0.1", sink.listener.getsockname()[1]), timeout=5)
        try:
            client.sendall(b"GET ")
            self.assertTrue(entered.wait(2))
            self.assertEqual(sink.close()["cleanup"], "CLOSED")
            self.assertFalse(sink.thread.is_alive())
            self.assertEqual(sink.listener.fileno(), -1)
        finally:
            client.close()
            sink.close()

    def test_browser_schema_counts_trust_and_server_payload_are_independent(self):
        for mode in server.MODES:
            for status in ("RESOLVED", "REJECTED", "TIMED_OUT"):
                value = browser_value(mode, status)
                selected, operation = probe._browser_record(value, mode)
                record = {**probe._mode_record(mode), "selection": selected, "operation": operation,
                          "serverRecords": mode_records(mode), "cleanup": {"status": "REMOVED"}}
                if status == "TIMED_OUT":
                    self.assertEqual(probe._mode_outcome(record), "INCONCLUSIVE")
                elif status == "RESOLVED":
                    self.assertEqual(probe._mode_outcome(record), "READ_MATCH" if mode == "array-buffer" else "PAYLOAD_MATCH")
                if mode != "array-buffer" and status == "RESOLVED":
                    record["serverRecords"][-1]["matchesFixture"] = False
                    self.assertEqual(probe._mode_outcome(record), "PAYLOAD_MISMATCH")
                    record["serverRecords"][-1]["bodyComplete"] = False
                    self.assertEqual(probe._mode_outcome(record), "INCONCLUSIVE")
        invalid = []
        for key, value in (("fileCount", True), ("bytes", 5), ("disabled", True), ("overflow", True)):
            raw = browser_value("array-buffer"); raw["selection"][key] = value; invalid.append(raw)
        raw = browser_value("array-buffer"); raw["selection"]["events"][0]["trusted"] = 1; invalid.append(raw)
        raw = browser_value("array-buffer"); raw["operation"]["calls"] = 2; invalid.append(raw)
        raw = browser_value("array-buffer"); raw["operation"]["fetchCalls"] = 1; invalid.append(raw)
        for key in ("bytes", "sha256"):
            raw = browser_value("array-buffer"); raw["operation"][key] = None; invalid.append(raw)
        for value in invalid:
            with self.assertRaises(probe.evidence.ObservationStopped):
                probe._browser_record(value, "array-buffer")
        raw = browser_value("raw-file", "REJECTED")
        raw["operation"]["error"] = {"name": "PRIVATE_SECRET", "message": "PRIVATE_SECRET", "code": -4}
        self.assertNotIn("PRIVATE_SECRET", json.dumps(probe._browser_record(raw, "raw-file")))

    def test_digest_failure_preserves_resolved_file_read_without_claiming_mismatch(self):
        # A plain test double exercises the actual injected script. It is not a
        # browser File and supplies no repository fixture bytes.
        script = """
const input = {disabled:false, files:[{size:26973, name:'complete.png', type:'image/png',
    arrayBuffer:() => Promise.resolve(new ArrayBuffer(3))}]};
globalThis.window = {__panelreplyFileTransport:{input, mode:'array-buffer', calls:0,
    events:[{type:'input',trusted:true},{type:'change',trusted:true}], overflow:false}};
globalThis.location = {origin:'http://127.0.0.1:1234', pathname:'/probe/array-buffer'};
Object.defineProperty(globalThis, 'navigator', {value:{}, configurable:true});
Object.defineProperty(globalThis, 'crypto', {value:{subtle:{digest:async () => {
    const error = new Error('PRIVATE_DIGEST'); error.name = 'OperationError'; throw error;
}}}, configurable:true});
new Promise(resolve => new Function(SCRIPT)('http://127.0.0.1:1234', 'array-buffer', 'test', resolve))
    .then(value => process.stdout.write(JSON.stringify(value)));
""".replace("SCRIPT", json.dumps(probe.OPERATION))
        command = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=5, check=True)
        selected, operation = probe._browser_record(json.loads(command.stdout), "array-buffer")
        self.assertEqual(operation["readStatus"], "RESOLVED")
        self.assertEqual(operation["failureStage"], "DIGEST")
        self.assertEqual(operation["bytes"], 3)
        self.assertIsNone(operation["sha256"])
        self.assertEqual(operation["error"], {"name": "OperationError", "code": None})
        self.assertNotIn("PRIVATE_DIGEST", command.stdout)
        record = {**probe._mode_record("array-buffer"), "selection": selected, "operation": operation,
                  "serverRecords": mode_records("array-buffer"), "cleanup": {"status": "REMOVED"}}
        self.assertEqual(probe._mode_outcome(record), "INCONCLUSIVE")

    def test_three_native_selections_keep_single_operations_and_matching_identity(self):
        native, sink = native_double(), sink_double()
        checkpoint = Mock()
        result = probe.observe_transports(IDENTITY, checkpoint, lambda: native, lambda *_args: sink)
        self.assertEqual(result["status"], "OBSERVED")
        self.assertEqual([item["mode"] for item in result["modes"]], list(server.MODES))
        self.assertEqual([item["outcome"] for item in result["modes"]], ["READ_MATCH", "PAYLOAD_MATCH", "PAYLOAD_MATCH"])
        native.start.assert_called_once(); native.close.assert_called_once(); sink.close.assert_called_once()
        self.assertEqual(native.driver.find_element.return_value.send_keys.call_count, 3)
        for call in native.driver.find_element.return_value.send_keys.call_args_list:
            self.assertEqual(call.args, (str(probe.runner.IMAGE),))
        self.assertEqual(native.driver.execute_async_script.call_count, 3)
        self.assertEqual([call.args[0] for call in native.driver.get.call_args_list], [sink.origin + "/probe/" + mode for mode in server.MODES])
        self.assertEqual([item["operation"]["fileReadCalls"] for item in result["modes"]], [1, 0, 0])
        self.assertEqual([item["operation"]["fetchCalls"] for item in result["modes"]], [0, 1, 1])

    def test_checkpoint_setup_cleanup_and_identity_failures_remain_inconclusive(self):
        for failure in ("checkpoint", "server-start", "native-close", "server-close", "identity"):
            with self.subTest(failure=failure):
                native, sink = native_double(), sink_double()
                factory = Mock(return_value=native)
                checkpoint = Mock(side_effect=OSError("PRIVATE_WRITE")) if failure == "checkpoint" else Mock()
                if failure == "server-start": sink.start.side_effect = OSError("PRIVATE_SERVER")
                if failure == "native-close": native.close.side_effect = OSError("PRIVATE_CLOSE")
                if failure == "server-close": sink.close.return_value = {"status": "OBSERVED", "cleanup": "UNCONFIRMED"}
                if failure == "identity": native.evidence["after"]["driver"]["sha256"] = "e" * 64
                result = probe.observe_transports(IDENTITY, checkpoint, factory, lambda *_args: sink)
                self.assertEqual(result["status"], "INCONCLUSIVE")
                sink.close.assert_called_once()
                if failure in ("checkpoint", "server-start"):
                    factory.assert_not_called()
                else:
                    native.close.assert_called_once()
                self.assertNotIn("PRIVATE_", json.dumps(result))

    def test_next_mode_requires_settled_browser_closed_connection_and_page_cleanup(self):
        for kind in ("rejected-partial", "timeout", "resolved-partial", "active", "page-cleanup", "server-wait"):
            with self.subTest(kind=kind):
                native, sink = native_double(), sink_double()
                state = "TIMED_OUT" if kind == "timeout" else "RESOLVED" if kind == "resolved-partial" else "REJECTED"
                native.driver.execute_async_script.side_effect = [browser_value("array-buffer"),
                    browser_value("raw-file", state), browser_value("multipart-file")]
                partial = [*mode_records("raw-file")[:1], {"mode": "raw-file", "route": "BODY",
                    "status": "INCONCLUSIVE", "bodyComplete": False, "bodyBytes": 1, "reason": "BODY_INCOMPLETE"}]
                sink.finish_mode.side_effect = [mode_records("array-buffer"), partial, mode_records("multipart-file")]
                closed = {"status": "OBSERVED", "ownedConnection": "CLOSED"}
                awaiting = {"status": "AWAITING_MODE_DECISION", "ownedConnection": "ACTIVE" if kind == "active" else "CLOSED"}
                sink.snapshot.side_effect = [closed, awaiting, closed, closed]
                if kind == "page-cleanup":
                    values = list(native.driver.execute_script.side_effect)
                    values[3] = {"status": "UNAVAILABLE"}
                    native.driver.execute_script.side_effect = values
                if kind == "server-wait":
                    sink.finish_mode.side_effect = [mode_records("array-buffer"), server.RejectedRequest("SERVER_BUSY")]
                result = probe.observe_transports(IDENTITY, Mock(), lambda: native, lambda *_args: sink)
                self.assertEqual(result["status"], "INCONCLUSIVE")
                if kind == "rejected-partial":
                    sink.allow_next_after_rejected_partial.assert_called_once_with("raw-file")
                    self.assertEqual(native.driver.execute_async_script.call_count, 3)
                    self.assertEqual(result["modes"][2]["outcome"], "PAYLOAD_MATCH")
                else:
                    sink.allow_next_after_rejected_partial.assert_not_called()
                    self.assertEqual(native.driver.execute_async_script.call_count, 2)
                    self.assertEqual(result["modes"][2]["operation"]["status"], "NOT_RUN")
                self.assertEqual(result["modes"][1]["outcome"], "INCONCLUSIVE")
                native.close.assert_called_once(); sink.close.assert_called_once()
        native, sink = native_double(), sink_double()
        sink.snapshot.side_effect = [{"status": "OBSERVED", "ownedConnection": "CLOSED"}] * 2 + [
            {"status": "INCONCLUSIVE", "ownedConnection": "CLOSED"}]
        result = probe.observe_transports(IDENTITY, Mock(), lambda: native, lambda *_args: sink)
        self.assertEqual(result["modes"][-1]["outcome"], "PAYLOAD_MATCH")
        self.assertEqual(result["stopReason"], "SERVER_STATE_UNCONFIRMED")
        self.assertEqual(result["status"], "INCONCLUSIVE")

    def observation_fixture(self, directory):
        baseline, prior, output = directory / "baseline", directory / "prior", directory / "output"
        baseline.mkdir(); prior.mkdir()
        native_identity = deepcopy(native_double().evidence)
        files = {suite: {"format": "panelreply-platform-evidence-v1", **deepcopy(SOURCE),
            "sourceChangedDuringRun": False, "sourceTreeSha256After": SOURCE["sourceTreeSha256"], "infrastructureErrors": [],
            "platform": {"nativeSafari": native_identity},
            "tests": [{"id": test.id(), "status": "PASS"} for test in tests]}
            for suite, tests in probe.runner.collect().items()}
        sheet = files["spreadsheet-manual-safari"]
        sheet["tests"][0].update({"status": "ERROR", "inputEvidence": [{"kind": "source-upload", "status": "ATTEMPTED"}]})
        uncounted = {"status": "OBSERVED", "productTestCredit": 0, "countedAsProductEvidence": False}
        sheet["uncountedDiagnostics"] = {
            "nativeFileReadProbe": {**uncounted, "session": {"cleanup": {"status": "CLOSED"}},
                "modes": [{"cleanup": {"status": "REMOVED"}} for _ in range(3)], "nativeIdentity": native_identity},
            "nativeStrictFileComparison": {**uncounted, "sessions": [
                {"session": {"cleanup": {"status": "CLOSED"}}, "input": {"cleanup": {"status": "REMOVED"}},
                 "nativeIdentity": native_identity} for _ in range(2)]},
            "nativeSafariUpdateInventory": {**uncounted, "command": {
                "argv": list(probe.evidence.INVENTORY_ARGV), "status": "COMPLETED", "cleanup": "REAPED"},
                "installation": {"before": IDENTITY, "after": IDENTITY, "stable": True, "matchesOriginal": True}}}
        hashes = {}
        for name, value in files.items():
            path = baseline / (name + ".json")
            path.write_text(json.dumps(value))
            hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        previous = {"format": "panelreply-safari-pty-inventory-v1", **uncounted,
            "source": {key: SOURCE[key] for key in ("sourceCommit", "gitTreeHash", "sourceTreeSha256")},
            "sourceUnchanged": True, "baselineFilesUnchanged": True, "baselineFileSha256": hashes,
            "installation": {"before": IDENTITY, "after": IDENTITY, "matchesBaseline": True, "stable": True},
            "processSnapshot": {"command": {"cleanup": "OWNED_PROCESS_REAPED", "descriptors": "CLOSED"}},
            "ptyInventory": {"command": {"cleanup": "OWNED_PROCESS_REAPED", "descriptors": "CLOSED"}}}
        path = prior / "prior.json"; path.write_text(json.dumps(previous))
        env = {"PANELREPLY_SAFARI_PROVISIONING_REQUIRED": "false", "GITHUB_SHA": SOURCE["sourceCommit"],
               "PANELREPLY_PRIOR_PTY_ARTIFACT_ID": "123", "PANELREPLY_PRIOR_PTY_ARTIFACT_DIGEST": "f" * 64,
               "PANELREPLY_PRIOR_PTY_UPLOAD_OUTCOME": "success"}
        return baseline, path, output, hashes, env

    def test_prior_cleanup_allows_unparsed_inventory_but_rejects_unknown_execution(self):
        with TemporaryDirectory() as temporary:
            baseline, prior, output, _hashes, _env = self.observation_fixture(Path(temporary))
            sheet_path = baseline / "spreadsheet-manual-safari.json"
            original = json.loads(sheet_path.read_text())
            sheet = deepcopy(original)
            piped = sheet["uncountedDiagnostics"]["nativeSafariUpdateInventory"]
            piped.update({"status": "INCONCLUSIVE", "inventory": {"status": "INCONCLUSIVE"}})
            sheet_path.write_text(json.dumps(sheet))
            hashes, identity, _sheet, admission = probe._baseline(baseline, SOURCE)
            self.assertEqual(identity, IDENTITY)
            self.assertEqual(admission["pipedInventoryStatus"], "INCONCLUSIVE")
            self.assertFalse(admission["inventoryParsingRequired"])
            stopped = {"format": "panelreply-safari-pty-inventory-v1", "status": "INCONCLUSIVE",
                "productTestCredit": 0, "countedAsProductEvidence": False, "phase": "PRECHECK", "sourceUnchanged": True,
                "processSnapshot": {"status": "NOT_RUN"}, "ptyInventory": {"status": "NOT_RUN"}}
            prior.write_text(json.dumps(stopped))
            self.assertEqual(probe._prior_pty(prior, SOURCE, IDENTITY, hashes)[1]["commandAdmission"], "NO_COMMAND_ATTEMPT")
            for field, value in (("phase", "PTY_INVENTORY_ATTEMPT_STARTED"),
                                 ("ptyInventory", {"status": "EXECUTION_UNCONFIRMED"}),
                                 ("sourceUnchanged", False)):
                record = {**stopped, field: value}
                prior.write_text(json.dumps(record))
                with self.subTest(field=field), self.assertRaises(probe.evidence.ObservationStopped):
                    probe._prior_pty(prior, SOURCE, IDENTITY, hashes)
            for failure in ("native-cleanup", "piped-cleanup", "source", "identity", "unfinished-case", "wrong-id"):
                changed = deepcopy(original)
                if failure == "native-cleanup":
                    changed["uncountedDiagnostics"]["nativeFileReadProbe"]["session"]["cleanup"]["status"] = "UNAVAILABLE"
                if failure == "piped-cleanup":
                    changed["uncountedDiagnostics"]["nativeSafariUpdateInventory"]["command"]["cleanup"] = "UNCONFIRMED"
                if failure == "source": changed["dirty"] = True
                if failure == "identity": changed["platform"]["nativeSafari"]["after"]["driver"]["sha256"] = "9" * 64
                if failure == "unfinished-case": changed["tests"][0]["status"] = "NOT_RUN"
                if failure == "wrong-id": changed["tests"][0]["id"] = "foreign.test"
                sheet_path.write_text(json.dumps(changed))
                with self.subTest(failure=failure), self.assertRaises(probe.evidence.ObservationStopped):
                    probe._baseline(baseline, SOURCE)

    def test_admission_and_final_evidence_do_not_modify_original_reports_or_repeat(self):
        for failure in (None, "dirty", "provisioning", "upload", "prior-cleanup", "fixture-drift", "source-drift"):
            with self.subTest(failure=failure), TemporaryDirectory() as temporary:
                baseline, prior, output, hashes, env = self.observation_fixture(Path(temporary))
                protected = {path: path.read_bytes() for path in [*baseline.iterdir(), prior]}
                before, after = deepcopy(SOURCE), deepcopy(SOURCE)
                if failure == "dirty": before["dirty"] = True
                if failure == "source-drift": after["dirty"] = True
                if failure == "provisioning": env["PANELREPLY_SAFARI_PROVISIONING_REQUIRED"] = "true"
                if failure == "upload": env["PANELREPLY_PRIOR_PTY_ARTIFACT_DIGEST"] = ""
                if failure == "prior-cleanup":
                    data = json.loads(prior.read_text()); data["processSnapshot"]["command"]["cleanup"] = "UNCONFIRMED"
                    prior.write_text(json.dumps(data)); protected[prior] = prior.read_bytes()
                fixtures = [deepcopy(FIXTURE), deepcopy(FIXTURE)]
                if failure == "fixture-drift": fixtures[1]["metadata"]["inode"] = "2"
                observer = Mock(return_value={"status": "OBSERVED"})
                with patch.dict(probe.os.environ, env), patch.object(probe.evidence, "_upload_receipts", return_value={}), \
                     patch.object(probe.runner, "source_evidence", side_effect=[before, after]), \
                     patch.object(probe.runner, "installation_evidence", return_value=IDENTITY), \
                     patch.object(probe.historical, "_fixture", side_effect=fixtures):
                    result = probe.execute_observation(baseline, prior, output, observer)
                self.assertEqual(result["status"], "OBSERVED" if failure is None else "INCONCLUSIVE")
                self.assertEqual(result["productTestCredit"], 0)
                self.assertFalse(result["countedAsProductEvidence"])
                if failure in ("dirty", "provisioning", "upload", "prior-cleanup"):
                    observer.assert_not_called()
                for path, raw in protected.items(): self.assertEqual(path.read_bytes(), raw)
                receipt_bytes = (output / probe.RESULT_NAME).read_bytes()
                blocked = probe.execute_observation(baseline, prior, output, observer)
                self.assertEqual(blocked["reason"], "ATTEMPT_ALREADY_RECORDED")
                self.assertEqual((output / probe.RESULT_NAME).read_bytes(), receipt_bytes)

    def test_separate_output_and_atomic_persistence_failure_preserve_original_bytes(self):
        with TemporaryDirectory() as temporary:
            baseline, prior, output, hashes, env = self.observation_fixture(Path(temporary))
            for bad in (baseline, baseline / "child", prior.parent, Path(temporary)):
                with self.assertRaises(probe.evidence.ObservationStopped):
                    probe.execute_observation(baseline, prior, bad)
            protected = {path: path.read_bytes() for path in [*baseline.iterdir(), prior]}
            native, sink = native_double(), sink_double()
            def observer(expected, checkpoint):
                return probe.observe_transports(expected, checkpoint, lambda: native, lambda *_args: sink)
            with patch.dict(probe.os.environ, env), patch.object(probe.evidence, "_upload_receipts", return_value={}), \
                 patch.object(probe.runner, "source_evidence", return_value=SOURCE), \
                 patch.object(probe.runner, "installation_evidence", return_value=IDENTITY), \
                 patch.object(probe.historical, "_fixture", return_value=FIXTURE), \
                 patch.object(probe.evidence.os, "replace", side_effect=OSError("PRIVATE_REPLACE")):
                with self.assertRaises(OSError):
                    probe.execute_observation(baseline, prior, output, observer)
            native.start.assert_not_called()
            sink.close.assert_called_once()
            for path, raw in protected.items(): self.assertEqual(path.read_bytes(), raw)
            self.assertEqual(list(output.iterdir()), [])

    def test_duplicate_discard_preserves_rejection_and_never_hashes_or_serves_payload(self):
        for variant in ("prefetched", "split", "incomplete", "timeout", "bad-prefix", "unauthenticated"):
            with self.subTest(variant=variant):
                sink = server.LoopbackSink(3, "a" * 64)
                sink.authority, sink.mode = "127.0.0.1:1", "raw-file"
                sink.deadline = server.time.monotonic() + server.SERVER_SECONDS
                sink.records = [{"route": "BODY", "mode": "raw-file"}]
                token = "wrong" if variant == "unauthenticated" else sink.token
                raw = ("POST /sink/raw-file HTTP/1.1\r\nHost: " + sink.authority
                    + "\r\nOrigin: http://" + sink.authority + "\r\nX-PanelReply-File-Probe: " + token
                    + "\r\nContent-Type: image/png\r\nContent-Length: 3\r\n\r\n").encode()
                prefix = b"abc" if variant == "prefetched" else b"abcd" if variant == "bad-prefix" else b"a"
                connection = Mock()
                connection.recv.side_effect = [b"b", b"c"] if variant == "split" else [b""]
                if variant == "timeout":
                    connection.recv.side_effect = TimeoutError("PRIVATE_DISCARD_ERROR")
                with patch.object(server, "read_headers", return_value=(raw, bytearray(prefix))), \
                     patch.object(server, "discard_body", wraps=server.discard_body) as discard, \
                     patch.object(server.hashlib, "sha256") as hashing:
                    sink._request(connection)
                record = sink.records[-1]
                self.assertEqual(record["reason"], "POST_ORIGIN_OR_TOKEN" if variant == "unauthenticated" else "DUPLICATE_BODY")
                self.assertEqual(record["status"], "INCONCLUSIVE")
                self.assertEqual(record["bodyComplete"], variant in {"prefetched", "split"})
                for key in ("payloadBytes", "payloadSha256", "matchesFixture"):
                    self.assertIsNone(record[key])
                hashing.assert_not_called()
                connection.sendall.assert_not_called()
                self.assertEqual(sink.snapshot()["status"], "INCONCLUSIVE")
                self.assertIsNone(sink.partial_mode)
                self.assertNotIn("PRIVATE_DISCARD_ERROR", json.dumps(sink.snapshot()))
                if variant == "unauthenticated":
                    discard.assert_not_called()
                    connection.recv.assert_not_called()
                else:
                    discard.assert_called_once()
                if variant in {"prefetched", "bad-prefix"}:
                    connection.recv.assert_not_called()
                if variant in {"prefetched", "split"}:
                    self.assertEqual(record["bodyBytes"], 3)

    def test_duplicate_discard_keeps_absolute_deadline_and_declared_byte_bound(self):
        connection, counts = Mock(), []
        connection.recv.side_effect = [b"b", b"cd"]
        clock = Mock(side_effect=[4, 4.5, 4.75, 4.875])
        self.assertEqual(server.discard_body(connection, b"a", 4, 5, clock, progress=counts.append), 4)
        self.assertEqual(counts, [1, 2, 4])
        self.assertEqual([call.args for call in connection.recv.call_args_list], [(3,), (2,)])
        self.assertEqual([call.args for call in connection.settimeout.call_args_list], [(0.5,), (0.125,)])
        connection.reset_mock()
        with self.assertRaisesRegex(server.RejectedRequest, "REQUEST_TIME_LIMIT"):
            server.discard_body(connection, b"", 1, 5, lambda: 6)
        connection.recv.assert_not_called()
        for prefix, length in ((b"extra", 1), (b"", server.MAX_BODY_BYTES + 1)):
            with self.subTest(length=length), self.assertRaisesRegex(server.RejectedRequest, "BODY_FRAMING"):
                server.discard_body(connection, prefix, length, 5, lambda: 0)
            connection.recv.assert_not_called()
        connection.recv.side_effect = lambda count: b"x" * count
        self.assertEqual(server.discard_body(connection, b"", server.MAX_BODY_BYTES, 5, lambda: 0), server.MAX_BODY_BYTES)
        self.assertTrue(all(0 < call.args[0] <= 4096 for call in connection.recv.call_args_list))

    def test_worker_keeps_close_ownership_when_caller_cancels_before_or_during_read(self):
        for stage in ("before-read", "during-read"):
            with self.subTest(stage=stage):
                sink = server.LoopbackSink(1, "a" * 64)
                sink.authority, sink.deadline = "127.0.0.1:1", server.time.monotonic() + server.SERVER_SECONDS
                connection, listener = Mock(), Mock()
                sink.listener = listener
                listener.accept.return_value = (connection, ("127.0.0.1", 1))
                entered, shutdown = threading.Event(), threading.Event()
                closed, shutdown_locks = [], []
                connection.close.side_effect = lambda: closed.append(("connection", threading.get_ident(), sink.lock.locked()))
                listener.close.side_effect = lambda: closed.append(("listener", threading.get_ident(), sink.lock.locked()))
                def signal_shutdown(how):
                    shutdown_locks.append(sink.lock.locked())
                    shutdown.set()
                connection.shutdown.side_effect = signal_shutdown
                request = sink._request
                def blocked_read(_count):
                    entered.set()
                    if not shutdown.wait(server.JOIN_SECONDS):
                        raise TimeoutError("LOCAL_CONTROL_BARRIER")
                    return b""
                if stage == "during-read":
                    connection.recv.side_effect = blocked_read
                else:
                    connection.recv.return_value = b""
                    def before_request(value):
                        entered.set()
                        if not shutdown.wait(server.JOIN_SECONDS):
                            raise TimeoutError("LOCAL_CONTROL_BARRIER")
                        request(value)
                    sink._request = before_request
                sink.thread = threading.Thread(target=sink._serve, daemon=True)
                sink.thread.start()
                try:
                    self.assertTrue(entered.wait(server.JOIN_SECONDS))
                    result = sink.close()
                    self.assertEqual(result["cleanup"], "CLOSED")
                    self.assertFalse(sink.thread.is_alive())
                    connection.shutdown.assert_called_once_with(socket.SHUT_RDWR)
                    self.assertEqual(shutdown_locks, [True])
                    self.assertEqual(closed, [("connection", sink.thread.ident, True), ("listener", sink.thread.ident, True)])
                    self.assertEqual(result["ownedConnection"], "CLOSED")
                finally:
                    shutdown.set()
                    sink.stop.set()
                    if sink.thread.is_alive():
                        sink.thread.join(server.JOIN_SECONDS)

    def test_accept_returning_after_stop_is_closed_without_request_publication(self):
        sink = server.LoopbackSink(1, "a" * 64)
        sink.deadline = server.time.monotonic() + server.SERVER_SECONDS
        connection, listener = Mock(), Mock()
        sink.listener = listener
        entered, release = threading.Event(), threading.Event()
        closed, joins = [], []
        def accept_after_stop():
            entered.set()
            if not release.wait(server.JOIN_SECONDS):
                raise TimeoutError("LOCAL_ACCEPT_BARRIER")
            return connection, ("127.0.0.1", 1)
        listener.accept.side_effect = accept_after_stop
        connection.close.side_effect = lambda: closed.append(("connection", threading.get_ident()))
        listener.close.side_effect = lambda: closed.append(("listener", threading.get_ident()))
        sink._request = Mock()
        sink.thread = threading.Thread(target=sink._serve, daemon=True)
        join = sink.thread.join
        def release_on_join(timeout):
            joins.append(timeout)
            self.assertTrue(sink.stop.is_set())
            release.set()
            join(timeout)
        sink.thread.join = release_on_join
        sink.thread.start()
        try:
            self.assertTrue(entered.wait(server.JOIN_SECONDS))
            result = sink.close()
            self.assertEqual(joins, [server.JOIN_SECONDS])
            self.assertEqual(result["cleanup"], "CLOSED")
            self.assertFalse(sink.thread.is_alive())
            sink._request.assert_not_called()
            connection.shutdown.assert_not_called()
            self.assertEqual(result["requestCount"], 0)
            self.assertEqual(result["records"], [])
            self.assertEqual(result["ownedConnection"], "CLOSED")
            self.assertEqual(closed, [("connection", sink.thread.ident), ("listener", sink.thread.ident)])
        finally:
            release.set()
            sink.stop.set()
            if sink.thread.is_alive():
                join(server.JOIN_SECONDS)

    def test_failed_socket_close_is_not_retried_or_reported_as_confirmed(self):
        sink = server.LoopbackSink(1, "a" * 64)
        sink.listener = Mock()
        sink.listener.close.side_effect = OSError("PRIVATE_SOCKET_CLOSE")
        for _attempt in range(2):
            result = sink.close()
            self.assertEqual(result["cleanup"], "UNCONFIRMED")
            self.assertEqual(result["ownedConnection"], "CLOSED")
            self.assertEqual(result["reason"], "SOCKET_CLOSE_UNCONFIRMED")
            self.assertNotIn("PRIVATE_SOCKET_CLOSE", json.dumps(result))
        sink.listener.close.assert_called_once()

    def test_failed_accepted_close_keeps_connection_uncertain_without_retaining_or_retrying_it(self):
        for stage in ("published", "late-accept"):
            with self.subTest(stage=stage):
                sink = server.LoopbackSink(1, "a" * 64)
                sink.deadline = server.time.monotonic() + server.SERVER_SECONDS
                connection, listener = Mock(), Mock()
                sink.listener = listener
                connection.close.side_effect = OSError("PRIVATE_ACCEPTED_CLOSE")
                def accepted():
                    if stage == "late-accept":
                        sink.stop.set()
                    return connection, ("127.0.0.1", 1)
                listener.accept.side_effect = accepted
                sink._request = Mock(side_effect=lambda _connection: sink.stop.set())
                sink.thread = threading.Thread(target=sink._serve, daemon=True)
                sink.thread.start()
                sink.thread.join(server.JOIN_SECONDS)
                self.assertFalse(sink.thread.is_alive())
                self.assertIsNone(sink.active)
                self.assertTrue(sink.idle.is_set())
                self.assertEqual(sink.snapshot()["ownedConnection"], "UNCONFIRMED")
                for _attempt in range(2):
                    result = sink.close()
                    self.assertEqual(result["cleanup"], "UNCONFIRMED")
                    self.assertEqual(result["ownedConnection"], "UNCONFIRMED")
                    self.assertEqual(result["reason"], "SOCKET_CLOSE_UNCONFIRMED")
                    self.assertNotIn("PRIVATE_ACCEPTED_CLOSE", json.dumps(result))
                self.assertEqual(result["requestCount"], int(stage == "published"))
                if stage == "published":
                    sink._request.assert_called_once_with(connection)
                else:
                    sink._request.assert_not_called()
                connection.close.assert_called_once()
                listener.close.assert_called_once()
                connection.shutdown.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
