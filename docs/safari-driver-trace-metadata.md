# Safari trace metadata observation

This observation follows the completed Run 117 evidence. The original six
methods remain four PASS and two ERROR. Both upload reads rejected with
`NotReadableError`. The native log filter retained no consumption-failure event.
Both captures completed. Each schema observation remains incomplete because
one object lacked `eventMessage`.
This does not establish absence of a consumption failure.

## Question and scope

The upstream legacy `setFilesToSelectForFileUpload` route stages names for the
open-panel path. The direct `setFilesForInputFileUpload` route was changed by the
November 13 grant repair. Identifying the shipped driver's actual route would
help select the relevant source path. It would not establish a successful grant
or the installed Safari revision.

This first observation records structure only. It uses the existing isolated
three-mode native File transport session. It adds no session, selection, file
consumer, application request, installer, retry or permission action. The
six methods, assertions, capabilities and timeouts remain byte unchanged. The
runner gains only an optional boolean logging constructor argument with its
original default of false.

The transport's default factory requests `enable_diagnostic_logging=True`.
That passes the supported `Service(enable_logging=True)` option for this
instance only. The observer checks the owned `Popen` argument array and live
PID. `PANELREPLY_SAFARI_TRACE_METADATA=1` enables metadata collection only in
the transport diagnostic step.
The original product reports and earlier diagnostic artifacts remain frozen.

The earlier `SE_DEBUG` proposal was withdrawn before execution. Pinned
`selenium.webdriver.__init__` enables a DEBUG logger and console handler when
that variable is nonempty. `RemoteConnection` logs command parameters at that
level. The revised implementation does not set or suppress client logging.
It refuses the diagnostic before any native or sink construction if an
inherited `SE_DEBUG` is nonempty. The optional constructor flag is the reviewed
exception to the earlier no-runner-byte-change scope.

## Association before reading

The observer opens the documented `Library/Logs` parent beneath the existing
home directory without following symlinks. It takes a bounded metadata snapshot
of `com.apple.WebDriver` before the native session starts. An absent final
directory is allowed. No old file content is read.

Before the existing session close, one ordinary-user command inspects file
descriptors of that still-live child. It uses a fixed argument array, no shell,
DEVNULL input and the existing bounded pipe capture:

```text
/usr/sbin/lsof -nP -a -p OWNED_PID -d 0-255 -F0pfaDint
```

NUL fields must identify the same PID and exactly one writable regular file
descriptor matching a new directory entry's path, device and inode. The path
comparison stays in memory. The file must belong to the current user and have
one link. Missing fields, permission errors, multiple matches, truncated output
or an exited child leave association unavailable. No file content is read
before association. Post-open identity checks reject a replaced candidate
before reading its content.

After the existing native close, an observed child exit and the same named
directory entry beneath the retained parent are required. The
associated file is opened with no-follow checks through the retained directory
descriptor. Its object identity must match. Metadata and size must remain
stable through the read. Every acquired observer descriptor receives a close
attempt. Uncertain close results stay explicit and are not retried after native
code could reuse a descriptor number. No log is removed.

This proves an observed process-open association only. It does not prove
creation, exclusive writing or which session produced a physical line.

## Structural receipt

The receipt retains fixed marker labels, line counts, line-ending counts,
physical indexes, bounded prefix token classes and allowlisted JSON field/type
shapes. Unknown strings, filenames, paths, scripts, session tokens, HTTP values
and file contents are never retained. A bounded parsed suffix can report an
exact known method literal or exact fixture/session literal comparison. These
remain lexical/schema observations.

The following fields always remain explicit:

- `recordFraming=UNESTABLISHED`
- `ownSessionCorrelation=UNESTABLISHED`
- `selectionCommandConclusion=null`

A marker inside a script or HTTP record is not a recognized command. A matching
session literal is not a record/session binding. Unknown framing cannot imply
that a method was absent. The native log format must be observed before any
later semantic parser can be reviewed.

A SHA-256 with `COMPLETE_ASSOCIATED_FILE` scope is recorded only after a complete,
stable read. An unavailable read does not export a hash represented as complete.
Raw native logs and raw `lsof` output are excluded from artifact paths.

## Bounds and finalization

| Item | Bound |
| --- | --- |
| Entries per directory snapshot | 64 |
| `lsof` invocations | One, owned PID only |
| `lsof` capture | 2 seconds and 64 KiB combined output |
| Owned `lsof` cleanup | Existing 1-second TERM wait and 1-second KILL wait |
| Associated files read | One |
| File bytes retained | 1 MiB |
| File bytes read including overflow sentinel | At most 1 MiB plus one byte |
| File read and structural parse budget checks | 2 seconds each |
| Physical lines | 4,096 |
| Bytes per physical line | 64 KiB |
| Structural samples | 24 distinct shapes |
| Prefix analysis | 256 bytes and 48 token classes |

Safari exposes logging on/off, with no configured output-size or verbosity
control. The observer byte cap limits reads. It does not cap bytes written by
the native logger. The existing diagnostic session and workflow deadlines stay
unchanged.

Filesystem and parse budgets are cooperative checks before calls or records.
They cannot interrupt a blocked filesystem syscall. Byte, line and sample caps
still bound retained data.

Trace metadata is appended after computing the transport result. Any observer
exception, unavailable association, unsupported structure or cleanup uncertainty
changes only the trace metadata. It cannot replace the transport result or
original product exit decision. Both the transport and trace controls run after
the original product evidence uploads. They carry zero product credit.

## Source basis and limits

- [Pinned Selenium service](https://github.com/SeleniumHQ/selenium/blob/f37502c8fdb53be1f4d171443249390222ac5b88/py/selenium/webdriver/safari/service.py) establishes the service-only logging option. The [pinned Python initializer](https://github.com/SeleniumHQ/selenium/blob/f37502c8fdb53be1f4d171443249390222ac5b88/py/selenium/webdriver/__init__.py) and [RemoteConnection](https://github.com/SeleniumHQ/selenium/blob/f37502c8fdb53be1f4d171443249390222ac5b88/py/selenium/webdriver/remote/remote_connection.py) explain why generic `SE_DEBUG` was rejected before execution.
- [Official Selenium Safari logging](https://www.selenium.dev/documentation/webdriver/browsers/safari/#logging) documents the fixed log directory and logging restrictions. It does not define filename or record framing.
- [Apple-published lsof manual](https://github.com/apple-oss-distributions/lsof/blob/7a8a1b2a3c0f35c30a5fcd0927f31d441c3e5255/lsof/lsof.8) documents PID selection, AND selection and NUL fields. Returned fields must still validate on the installed binary.
- [WebKit report 322937](https://bugs.webkit.org/show_bug.cgi?id=322937) includes a firsthand `AutomationProtocol: SEND` excerpt on another Safari build with an iOS target. It is not a format contract for this host.
- [Pinned logger integration test](https://github.com/titusfortner/selenium-logger/blob/0e39610041ca8efc5579ceee5fc937671294dd30/src/test/java/com/titusfortner/logging/SafariDriverLoggerTest.java) checks marker presence. It does not establish framing or session correlation.
- [Pinned upstream SessionHost](https://github.com/WebKit/WebKit/blob/862e1827a0d4bac1c761e9d44abd96fc11062f8f/Source/WebDriver/SessionHost.cpp) emits an `id`/`method`/`params` object and a different `SEND inspector` log shape. Its source is not transplanted into a Safari log parser.
- [Apple's WebDriver page](https://developer.apple.com/documentation/webkit/about-webdriver-for-safari.md) describes one active session at a time. That is a concurrency rule, not a log ownership rule.
- [The direct-setter grant change](https://github.com/WebKit/WebKit/commit/f57a3e54829575e8b25869bdb40c86ad8f90124a) is a source lead. No installed-version, fix or causality claim follows from it.

Native logging, file association and structural observations remain pending the
next source-bound CI artifact. Local controls exercise temporary files and
process/session doubles only.
