# Loopback transport cleanup and duplicate rejection

This change repairs two boundaries in the isolated native File transport diagnostic. It does not change the six product methods, the native session, the file selections, the read operations, the installer or the release gate.

## Recorded failure and source limits

Run 118 failed two existing local transport controls on the Intel Mac worker. The duplicate-request control received `ConnectionResetError(54)` where its unchanged assertion required `http.client.RemoteDisconnected`. The partial-connection control received cleanup `UNCONFIRMED` where its unchanged assertion required `CLOSED`.

The original native runner had already stopped at a separate 25-second new-session timeout. Its six product methods remained `NOT_RUN`. The later control failures do not establish the cause of that startup failure. The isolated native transport and trace steps did not execute.

Two source boundaries explain what this candidate changes without establishing the exact Run 118 kernel behavior.

- The server rejected an authenticated duplicate before reading its declared body. CPython 3.12.10 sends HTTP headers and body chunks in separate `send` calls. Its response parser raises `RemoteDisconnected` for an empty status line, while a socket read error can propagate first. RFC 9112 section 9.6 describes the reset risk when a connection closes with unread incoming data. Run 118 has no packet capture proving that sequence.
- The caller and worker could both close the same accepted socket. The caller could also close the listener while the worker used it. CPython 3.12.10 releases the GIL around socket waits and close or shutdown calls. This supports assigning one closer to each socket. It does not establish the worker's precise wait state or the kernel's behavior in Run 118.

## Duplicate requests

The original header parser still validates the loopback host, origin, token, route, mode and declared length before the duplicate branch. A duplicate with invalid framing or authentication is not drained.

For a validated duplicate, the server discards only its declared body. It uses the original absolute request deadline and the existing 65,536-byte body limit. Reads request at most 4,096 bytes at a time. Already received prefix bytes count toward the declared length. The discard function returns a count, never payload bytes.

The request remains `DUPLICATE_BODY` and `INCONCLUSIVE` whether discard finishes, times out or fails. Successful discard can record `bodyComplete=true` and the received byte count. It cannot record a payload hash, establish a fixture match, send a response or receive delivery credit. Failed discard cannot turn the duplicate into a partial-body continuation.

This preserves the original EOF assertion. It does not widen accepted exceptions to include a reset.

## Socket ownership and cleanup

The worker owns closing each accepted socket and a started listener. The caller sets stop and resume, then requests shutdown of the active socket while holding the same ownership lock. It does not close that accepted socket. The worker clears its active reference after its one close attempt.

An accept that returns after stop is set closes in the worker without publishing an active request or incrementing the request count. The listener retains its existing 0.1-second accept timeout. A thread that never started cannot close its listener, so the caller handles that case. The two-second join limit is unchanged.

Close errors retain uncertainty. A failed accepted-socket close sets `ownedConnection=UNCONFIRMED`, including a late accept that was never published. The handle is not retained for another shutdown or close attempt. A listener-only failure leaves accepted-connection truth separate. Overall cleanup remains `UNCONFIRMED` after either close failure or while the worker remains alive. Error output uses the fixed `SOCKET_CLOSE_UNCONFIRMED` category and does not retain exception text.

## Controls and preservation

All 15 original transport test methods remain source-exact, including the original `RemoteDisconnected` and `CLOSED` assertions. All module constants and the four original parsing/read functions remain unchanged. The request limit is still five seconds and the join limit is still two seconds.

Six added controls cover the changed boundaries.

| Control | Evidence it checks |
| --- | --- |
| Duplicate admission and discard | Authentication, fixed rejection, complete and incomplete discard, no reply or payload hash, no partial continuation |
| Discard bounds | Original absolute deadline, declared byte limit and bounded reads |
| Cancellation before and during read | Caller shutdown holds the lock and the worker closes each socket once |
| Accept after stop | No request publication, count or later caller shutdown |
| Listener close failure | One attempt, no retry and overall cleanup uncertainty |
| Accepted close failure | Published and late-accept paths remain uncertain after repeated cleanup calls, with no retained active handle or later shutdown |

The unchanged workflow discovery command ran once on the reviewed executable bytes.

```sh
python -m unittest discover -s tests -p 'safari_*transport_test.py' -v
```

It passed 40 of 40 controls in 0.428 seconds, exit 0. This comprises 15 original transport controls, six additions and 19 unchanged trace controls. The local runtime was Python 3.12.14 on Linux 6.18.57 x86_64. Source hashes matched before and after execution.

These controls use synthetic loopback traffic, socket doubles and native-session doubles. They give zero product credit. No native browser, installer, CI run or required 119-control rerun occurred for this candidate. Passing on Linux does not establish a native Mac result or resolve the Safari file-access failure.

The [verification receipt](evidence/safari-loopback-lifecycle-verification-2026-11-28.json) binds source, protected-file comparisons, review and the [full first control log](evidence/safari-loopback-lifecycle-controls40-2026-11-28.log).

## Primary source references

- [CPython 3.12.10 HTTP client](https://github.com/python/cpython/blob/v3.12.10/Lib/http/client.py), `_send_output` and `HTTPResponse._read_status`.
- [CPython 3.12.10 socket implementation](https://github.com/python/cpython/blob/v3.12.10/Modules/socketmodule.c), `internal_select`, `sock_call_ex`, `sock_close` and `sock_shutdown`.
- [RFC 9112 section 9.6](https://www.rfc-editor.org/rfc/rfc9112.html#section-9.6), connection tear-down behavior and unread incoming data.
