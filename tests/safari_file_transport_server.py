"""Bounded loopback sink for an uncredited, native-selected fixture upload.

The server never reads or serves fixture content. It hashes only received
payload bytes and retains fixed metadata. No application route is involved.
"""

from copy import deepcopy
import hashlib
import re
import secrets
import socket
import threading
import time


MODES = ("array-buffer", "raw-file", "multipart-file")
MAX_HEADER_BYTES = 8192
MAX_HEADER_LINES = 32
MAX_LINE_BYTES = 2048
MAX_BODY_BYTES = 65536
MAX_REQUESTS = 12
REQUEST_SECONDS = 5
SERVER_SECONDS = 120
JOIN_SECONDS = 2
PAGE = b'<!doctype html><meta charset="utf-8"><title>Native file observation</title><link rel="icon" href="data:,"><input id="native-file" type="file" accept="image/png">'


class RejectedRequest(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise RejectedRequest(reason)


def parse_headers(raw, authority, token):
    require(len(raw) <= MAX_HEADER_BYTES and raw.endswith(b"\r\n\r\n"), "HEADER_BOUND")
    lines = raw[:-4].split(b"\r\n")
    require(1 <= len(lines) <= MAX_HEADER_LINES and all(len(line) <= MAX_LINE_BYTES for line in lines), "HEADER_LINE_BOUND")
    require(all(all(32 <= byte < 127 or byte == 9 for byte in line) for line in lines), "HEADER_ENCODING")
    first = re.fullmatch(rb"(GET|POST) (/[^ ]{1,100}) HTTP/1\.1", lines[0])
    require(first is not None, "REQUEST_LINE")
    method, path = (part.decode("ascii") for part in first.groups())
    fields = {}
    for line in lines[1:]:
        match = re.fullmatch(rb"([A-Za-z0-9!#$%&'*+.^_`|~-]+):[ \t]*([^\r\n]*)", line)
        require(match is not None, "HEADER_FIELD")
        name, value = match.group(1).decode().lower(), match.group(2).decode().strip()
        require(name not in fields, "DUPLICATE_HEADER")
        fields[name] = value
    require(fields.get("host") == authority and "transfer-encoding" not in fields, "HOST_OR_TRANSFER")
    require("expect" not in fields, "EXPECT_UNSUPPORTED")
    length = fields.get("content-length", "0")
    require(re.fullmatch(r"0|[1-9][0-9]{0,5}", length) is not None and int(length) <= MAX_BODY_BYTES, "BODY_BOUND")
    length = int(length)
    if method == "GET":
        require(path in {"/probe/" + mode for mode in MODES} or path == "/favicon.ico", "ROUTE")
        require(length == 0, "GET_BODY")
    else:
        require(path in {"/sink/raw-file", "/sink/multipart-file"}, "ROUTE")
        require("content-length" in fields and fields.get("origin") == "http://" + authority
                and fields.get("x-panelreply-file-probe") == token, "POST_ORIGIN_OR_TOKEN")
    return method, path, fields, length


def file_payload(body, content_type, mode):
    require(len(body) <= MAX_BODY_BYTES, "BODY_BOUND")
    if mode == "raw-file":
        require(content_type == "image/png", "RAW_CONTENT_TYPE")
        return body
    require(mode == "multipart-file", "BODY_MODE")
    match = re.fullmatch(r'multipart/form-data;[ \t]*boundary=(?:"([A-Za-z0-9\x27()+_,./:=?-]{1,70})"|([A-Za-z0-9\x27()+_,./:=?-]{1,70}))', content_type)
    require(match is not None, "MULTIPART_CONTENT_TYPE")
    boundary = (match.group(1) or match.group(2)).encode("ascii")
    prefix, suffix = b"--" + boundary + b"\r\n", b"\r\n--" + boundary + b"--"
    require(body.startswith(prefix), "MULTIPART_START")
    content = body[len(prefix):]
    if content.endswith(suffix + b"\r\n"):
        content = content[:-len(suffix + b"\r\n")]
    elif content.endswith(suffix):
        content = content[:-len(suffix)]
    else:
        raise RejectedRequest("MULTIPART_END")
    require(b"\r\n--" + boundary not in content, "MULTIPART_PART_COUNT")
    split = content.find(b"\r\n\r\n")
    require(0 <= split <= MAX_LINE_BYTES, "MULTIPART_HEADER_BOUND")
    headers, payload = content[:split].split(b"\r\n"), content[split + 4:]
    require(len(headers) == 2, "MULTIPART_HEADERS")
    values = {}
    for header in headers:
        name, separator, value = header.partition(b":")
        require(separator == b":" and name.lower() not in values, "MULTIPART_HEADERS")
        values[name.lower()] = value.strip()
    require(values == {b"content-disposition": b'form-data; name="fixture"; filename="complete.png"',
                       b"content-type": b"image/png"}, "MULTIPART_METADATA")
    return payload


def read_headers(connection, deadline, clock=time.monotonic):
    data = bytearray()
    while b"\r\n\r\n" not in data:
        require(clock() < deadline, "REQUEST_TIME_LIMIT")
        connection.settimeout(max(0.001, deadline - clock()))
        chunk = connection.recv(min(4096, MAX_HEADER_BYTES + 1 - len(data)))
        require(bool(chunk), "HEADER_INCOMPLETE")
        data.extend(chunk)
        if b"\r\n\r\n" not in data:
            require(len(data) <= MAX_HEADER_BYTES, "HEADER_BOUND")
    boundary = data.index(b"\r\n\r\n") + 4
    require(boundary <= MAX_HEADER_BYTES, "HEADER_BOUND")
    return bytes(data[:boundary]), bytearray(data[boundary:])


def read_body(connection, prefix, length, deadline, clock=time.monotonic, *, progress=None):
    require(len(prefix) <= length <= MAX_BODY_BYTES, "BODY_FRAMING")
    data = bytearray(prefix)
    if progress is not None:
        progress(len(data))
    while len(data) < length:
        require(clock() < deadline, "REQUEST_TIME_LIMIT")
        connection.settimeout(max(0.001, deadline - clock()))
        chunk = connection.recv(min(4096, length - len(data)))
        require(bool(chunk), "BODY_INCOMPLETE")
        data.extend(chunk)
        if progress is not None:
            progress(len(data))
    return bytes(data)


def discard_body(connection, prefix, length, deadline, clock=time.monotonic, *, progress=None):
    """Discard one already validated duplicate body without retaining payload."""
    require(len(prefix) <= length <= MAX_BODY_BYTES, "BODY_FRAMING")
    count = len(prefix)
    if progress is not None:
        progress(count)
    while count < length:
        require(clock() < deadline, "REQUEST_TIME_LIMIT")
        connection.settimeout(max(0.001, deadline - clock()))
        chunk = connection.recv(min(4096, length - count))
        require(bool(chunk), "BODY_INCOMPLETE")
        count += len(chunk)
        if progress is not None:
            progress(count)
    return count


class LoopbackSink:
    def __init__(self, expected_bytes, expected_sha256):
        require(type(expected_bytes) is int and 0 < expected_bytes < MAX_BODY_BYTES
                and re.fullmatch(r"[0-9a-f]{64}", expected_sha256) is not None, "FIXTURE_METADATA")
        self.expected_bytes, self.expected_sha256 = expected_bytes, expected_sha256
        self.token = secrets.token_hex(16)
        self.listener = self.active = self.thread = None
        self.stop = threading.Event()
        self.idle = threading.Event()
        self.idle.set()
        self.resume = threading.Event()
        self.resume.set()
        self.lock = threading.Lock()
        self.mode = None
        self.modes_started = []
        self.records = []
        self.request_count = 0
        self.fatal = None
        self.partial_mode = None
        self.partial_decisions = []
        self.cleanup = "NOT_STARTED"
        self.listener_close_attempted = False
        self.close_failed = False
        self.accepted_close_failed = False

    def start(self):
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self.listener.bind(("127.0.0.1", 0))
            self.listener.listen(4)
            self.listener.settimeout(0.1)
            self.authority = "127.0.0.1:" + str(self.listener.getsockname()[1])
            self.origin = "http://" + self.authority
            self.deadline = time.monotonic() + SERVER_SECONDS
            self.thread = threading.Thread(target=self._serve, name="safari-file-loopback", daemon=True)
            self.thread.start()
            self.cleanup = "UNCONFIRMED"
        except Exception:
            try:
                self.close()
            except Exception:
                self.cleanup = "UNCONFIRMED"
            raise

    def begin_mode(self, mode):
        require(self.idle.wait(JOIN_SECONDS), "SERVER_BUSY")
        with self.lock:
            require(mode in MODES and mode not in self.modes_started and self.active is None
                    and self.fatal is None and self.partial_mode is None, "MODE_STATE")
            self.mode = mode
            self.modes_started.append(mode)

    def _reply(self, connection, deadline, code, body=b"", html=False):
        require(time.monotonic() < deadline, "REQUEST_TIME_LIMIT")
        connection.settimeout(max(0.001, deadline - time.monotonic()))
        kind = b"text/html; charset=utf-8" if html else b"application/json"
        headers = b"HTTP/1.1 " + str(code).encode() + b" Result\r\nContent-Type: " + kind
        headers += b"\r\nContent-Length: " + str(len(body)).encode() + b"\r\nConnection: close\r\nCache-Control: no-store"
        headers += b"\r\nContent-Security-Policy: default-src 'none'; connect-src 'self'; img-src data:; form-action 'none'; base-uri 'none'\r\n\r\n"
        connection.sendall(headers + body)

    def _request(self, connection):
        record = {"route": "UNCONFIRMED", "mode": None, "status": "INCONCLUSIVE",
                  "bodyComplete": False, "bodyBytes": None, "payloadBytes": None,
                  "payloadSha256": None, "matchesFixture": None}
        try:
            deadline = min(self.deadline, time.monotonic() + REQUEST_SECONDS)
            raw_headers, prefix = read_headers(connection, deadline)
            method, path, fields, length = parse_headers(raw_headers, self.authority, self.token)
            record["headerBytes"] = len(raw_headers)
            record["declaredBodyBytes"] = length
            mode = path.rsplit("/", 1)[-1]
            with self.lock:
                current = self.mode
                duplicate = method == "POST" and any(item["route"] == "BODY" and item["mode"] == mode for item in self.records)
            if path == "/favicon.ico":
                record.update({"route": "FAVICON", "status": "IGNORED"})
                self._reply(connection, deadline, 204)
                return
            require(mode == current, "MODE_MISMATCH")
            record.update({"route": "PAGE" if method == "GET" else "BODY", "mode": mode})
            if duplicate:
                # Authentication, route and length checks already succeeded.
                # Drain only this bounded body before closing, so unread input
                # need not turn the intended empty response into a TCP reset.
                # A failed discard never replaces the duplicate rejection.
                try:
                    count = discard_body(connection, prefix, length, deadline,
                        progress=lambda value: record.update({"bodyBytes": value}))
                    record.update({"bodyComplete": True, "bodyBytes": count})
                except Exception:
                    pass
                raise RejectedRequest("DUPLICATE_BODY")
            body = read_body(connection, prefix, length, deadline,
                             progress=lambda count: record.update({"bodyBytes": count}))
            record.update({"bodyComplete": True, "bodyBytes": len(body)})
            if method == "GET":
                record["status"] = "SERVED"
                self._reply(connection, deadline, 200, PAGE, html=True)
            else:
                payload = file_payload(body, fields.get("content-type", ""), mode)
                digest = hashlib.sha256(payload).hexdigest()
                record.update({"status": "RECEIVED", "payloadBytes": len(payload), "payloadSha256": digest,
                    "matchesFixture": len(payload) == self.expected_bytes and digest == self.expected_sha256})
                # The response never contains received bytes, headers, paths or names.
                self._reply(connection, deadline, 200, b'{"status":"RECORDED"}')
        except RejectedRequest as error:
            record["reason"] = error.args[0]
        except (TimeoutError, socket.timeout):
            record["reason"] = "REQUEST_TIME_LIMIT"
        except OSError:
            record["reason"] = "SOCKET_ERROR"
        except Exception:
            record["reason"] = "SERVER_UNAVAILABLE"
        finally:
            if "reason" in record:
                record["status"] = "INCONCLUSIVE"
            with self.lock:
                if len(self.records) < MAX_REQUESTS:
                    self.records.append(record)
                else:
                    self.fatal = "REQUEST_COUNT_BOUND"
                if record["status"] == "INCONCLUSIVE":
                    if record["route"] == "BODY" and record["mode"] in {"raw-file", "multipart-file"} \
                            and record["bodyComplete"] is False and record.get("reason") in {"BODY_INCOMPLETE", "SOCKET_ERROR"}:
                        self.partial_mode = record["mode"]
                        self.resume.clear()
                    else:
                        self.fatal = self.fatal or "REQUEST_INCONCLUSIVE"

    def _serve(self):
        try:
            while not self.stop.is_set():
                if time.monotonic() >= self.deadline:
                    self.fatal = "SERVER_TIME_LIMIT"
                    break
                if not self.resume.wait(0.1):
                    continue
                if self.stop.is_set():
                    break
                try:
                    connection, address = self.listener.accept()
                except socket.timeout:
                    continue
                except OSError:
                    if not self.stop.is_set():
                        self.fatal = "ACCEPT_UNAVAILABLE"
                    break
                with self.lock:
                    if self.stop.is_set():
                        self._close_socket_locked(connection, accepted=True)
                        break
                    self.active = connection
                    self.idle.clear()
                    self.request_count += 1
                try:
                    if address[0] != "127.0.0.1" or self.request_count > MAX_REQUESTS:
                        self.fatal = "REQUEST_COUNT_OR_PEER_BOUND"
                    else:
                        self._request(connection)
                finally:
                    with self.lock:
                        self._close_socket_locked(connection, accepted=True)
                        self.active = None
                        self.idle.set()
                if self.fatal is not None:
                    break
        except Exception:
            self.fatal = "SERVER_UNAVAILABLE"
        finally:
            with self.lock:
                self._close_listener_locked()

    def _close_socket_locked(self, connection, *, accepted=False):
        # The worker owns accepted sockets. The caller holds the same lock
        # while requesting shutdown, so it never races an FD close/reuse.
        try:
            connection.close()
        except OSError:
            self.close_failed = True
            if accepted:
                self.accepted_close_failed = True
            self.fatal = self.fatal or "SOCKET_CLOSE_UNCONFIRMED"

    def _close_listener_locked(self):
        if self.listener is not None and not self.listener_close_attempted:
            self.listener_close_attempted = True
            self._close_socket_locked(self.listener)

    def snapshot(self):
        with self.lock:
            status = "INCONCLUSIVE" if self.fatal is not None else "AWAITING_MODE_DECISION" if self.partial_mode is not None else "OBSERVED"
            return {"status": status, "reason": self.fatal,
                    "requestCount": self.request_count, "records": deepcopy(self.records), "cleanup": self.cleanup,
                    "ownedConnection": "UNCONFIRMED" if self.accepted_close_failed else "CLOSED" if self.active is None and self.idle.is_set() else "ACTIVE",
                    "pendingPartialMode": self.partial_mode, "partialDecisions": deepcopy(self.partial_decisions),
                    "contentRecorded": False, "headersRecorded": False, "pathsRecorded": False}

    def finish_mode(self, mode):
        require(self.idle.wait(JOIN_SECONDS), "SERVER_BUSY")
        return [item for item in self.snapshot()["records"] if item["mode"] == mode]

    def allow_next_after_rejected_partial(self, mode):
        """Caller must first confirm fetch rejection and removed-page cleanup."""
        require(self.idle.wait(JOIN_SECONDS), "SERVER_BUSY")
        with self.lock:
            require(self.active is None and self.fatal is None and self.partial_mode == mode
                    and mode in {"raw-file", "multipart-file"}, "PARTIAL_CONTINUATION_UNCONFIRMED")
            bodies = [item for item in self.records if item["mode"] == mode and item["route"] == "BODY"]
            require(len(bodies) == 1 and bodies[0]["status"] == "INCONCLUSIVE"
                    and bodies[0]["bodyComplete"] is False
                    and bodies[0].get("reason") in {"BODY_INCOMPLETE", "SOCKET_ERROR"}, "PARTIAL_CONTINUATION_UNCONFIRMED")
            self.partial_decisions.append({"mode": mode, "decision": "REJECTED_FETCH_AND_CLOSED_CONNECTION"})
            self.partial_mode = None
            self.resume.set()

    def close(self):
        self.stop.set()
        self.resume.set()
        with self.lock:
            if self.active is not None:
                try:
                    self.active.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            # Once started, the worker closes its listener after the existing
            # 0.1-second accept wait. It also closes its active socket once.
            # A thread that never started cannot own listener cleanup.
            if self.thread is None or self.thread.ident is None:
                self._close_listener_locked()
        if self.thread is not None and self.thread.ident is not None:
            self.thread.join(JOIN_SECONDS)
        with self.lock:
            ended = self.thread is None or not self.thread.is_alive()
            self.cleanup = "CLOSED" if ended and not self.close_failed else "UNCONFIRMED"
        return self.snapshot()
