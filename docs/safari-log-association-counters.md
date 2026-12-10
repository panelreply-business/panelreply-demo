# Safari log association counters

## Evidence and question

Run 119 retained four PASS and two ERROR outcomes from the original six native
Safari methods. The required 119 controls and the isolated 40 controls passed.
The two product upload reads still rejected with `NotReadableError`.

The isolated trace observation found one new regular log candidate. Its one
bounded `lsof` capture completed with 123 stdout bytes and no stderr. Association
ended with `LOG_ASSOCIATION_MISSING`. No log content was read. The raw `lsof`
bytes were discarded, so their contents cannot be recovered from the receipt.

The published parser reaches that reason only after validating every record's
framing, PID, field set and descriptor number. An eligible writable regular
record with an exact candidate path would either append a match or raise an
identity-specific rejection. Run 119 therefore had no such combination within
the captured records. The failed type, access or path filter remains unknown.

This change exposes those filters through counts from the existing capture.
It does not repair the product error or establish the native logger's writer.

The frozen Run 119 verification receipt has SHA-256
`9ba2993326d6024af9c7f224a17e4806f6e2314c310c7ba7b190e02ee702263d`.

## Fixed observation

`parse_association` accepts an optional plain dictionary collector. The existing
trace entrypoint supplies its association metadata dictionary. The collector
adds one `filterCounts` field and changes no association decision.

| Count | Scope |
| --- | --- |
| `fileRecords` | Records that passed the existing field and descriptor checks |
| `regularRecords` | Those records whose type is exactly `REG` |
| `accessWriteOnly`, `accessReadWrite`, `accessReadOnly` | Exact `w`, `u` or `r` access within regular records |
| `accessMissingOrOther` | Other or absent access within regular records, without retaining its value |
| `writableRegularRecords` | Records that passed the existing type and write-access filter |
| `candidatePathMatches` | Those records with an exact literal candidate-path match |
| `identitySyntaxValid` | Those path matches that passed the existing device and inode syntax checks |
| `deviceMatches`, `inodeMatches` | The separate comparisons for those syntax-valid path matches |
| `identityMatches` | Records that passed the existing combined identity comparison |

Each count is an integer from zero through 256. Identity counters do not
compare unrelated paths or establish anything about other processes.

`scanComplete=true` is set only after the original record loop finishes. Its
scope is `COMPLETE_RECORD_SET`. Missing or ambiguous association can still have
a complete count observation. Completion of the counts is not association.

An earlier parser rejection retains `scanComplete=false` and
`scope=VALIDATED_PREFIX`. These counts describe only checks reached before the
rejection. They do not establish whole-capture or whole-process absence.

## Fault containment and privacy

The collector starts with an unavailable snapshot and keeps working counts
private. Each normal update produces a temporary copy. An update error latches
failure, so later calls cannot publish counts or completeness. Finalization
checks exact keys, integer types, bounds and relationships between stages before
replacing the single `filterCounts` value. An error leaves the unavailable
snapshot with null counts and `scanComplete=false`.

Only an exact plain dictionary is accepted as the output holder. Unsupported
collector types receive no calls. Counter construction, updates and finalization
contain their own ordinary exceptions. The original parser's return value and
exception remain the result of its original checks.

The observation exports no names, paths, descriptor numbers, device or inode
values, unknown strings, raw output or hashes of those values. Its fixed labels
and counts cannot authorize a log read.

## Preserved boundaries

All original parser `require` calls, conditions, `continue` statements, match
append operations, return expression and rejection reasons remain unchanged.
Only fixed observation calls are inserted after checks, with a surrounding
`try/finally` to publish an incomplete prefix when the original parser rejects.

The command stays:

```text
/usr/sbin/lsof -nP -a -p OWNED_PID -d 0-255 -F0pfaDint
```

There is still one invocation, a two-second capture limit, a 64-KiB output
limit and at most 256 file records. No new process, browser command, selection,
file consumer, retry or native session is added. PID, path, access, identity,
capture, cleanup and post-close read requirements remain unchanged.

The original 19 trace and 21 transport/lifecycle controls remain unchanged.
Six added controls cover exact counts and decisions, incomplete identity and
schema prefixes, byte/record/descriptor limits, collector update and snapshot
failures, invalid counter state, privacy and the existing trace entrypoint's
continued refusal to read an unassociated file.

The six product methods, required harness, transport modes, runner, workflow and
installer sources are unchanged. Diagnostic metadata has zero product credit.
Session correlation and record framing remain `UNESTABLISHED`, with no selection
command conclusion.

## Primary source limits

- [WebKit bug 209780, comment 13](https://bugs.webkit.org/show_bug.cgi?id=209780#c13)
  contains a maintainer's 2020 quotation of `safaridriver(1)`. It describes
  instance-wide `--diagnose`, the fixed directory and PID/timestamp naming.
  It does not state that a descriptor remains open, identify every writer
  process or establish the installed Safari 26.6 implementation.
- [Apple's WebDriver documentation](https://developer.apple.com/documentation/webkit/about-webdriver-for-safari.md)
  describes session isolation and concurrency. Those are not log ownership
  or descriptor lifetime guarantees.
- [Selenium's Safari logging documentation](https://www.selenium.dev/documentation/webdriver/browsers/safari/#logging)
  describes logging on or off and the fixed directory. It does not supply a
  logger file lifetime contract.

These sources do not justify reading a file based on its name, selecting a
different process or weakening the existing association gate. A zero count in
one bounded snapshot cannot distinguish a closed descriptor, a descriptor
outside the selected range, another process or another unobserved condition.
No one of those possibilities is established as Run 119's cause.

## Verification state

The single authorized combined run passed all 46 controls in 0.379 seconds,
with exit code zero. It used Python 3.12.14 on Linux 6.18.57 x86_64. The command
was `python -m unittest discover -s tests -p 'safari_*transport_test.py' -v`.
The accepted executable and control hashes were identical before and after.

The [first combined stdout/stderr log](evidence/safari-association-counter-controls46-2026-11-28.log)
and [verification receipt](evidence/safari-association-counter-verification-2026-11-28.json)
preserve the result, source bindings and review evidence. The original 19 trace
and 21 transport/lifecycle controls passed alongside the six new controls.

No 119-control rerun, native Safari, installer or CI action was run for this
candidate. The new controls used synthetic bytes, temporary local files and
process/capture doubles. These local results do not add a native association
observation or change the original product failures.
