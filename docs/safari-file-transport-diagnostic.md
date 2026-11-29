# Native File transport diagnostic

## Scope

This candidate adds one uncredited loopback comparison after the original six
native Safari methods and all existing diagnostic/upload steps have finished.
It does not replace a product method or change its assertions, outcome, report,
native file selection, source upload or request retry protocol.

Run 115 confirmed the one offered Safari 27.2 installation. Its original six
methods produced one PASS, three FAIL and two ERROR. Both original selected
File.arrayBuffer calls still rejected with NotReadableError. The host read the
same 26,973-byte fixture before and after each upload with stable metadata.
This run retained no matching in-interval native denial event. Its log schema
remained inconclusive, so it cannot establish that no denial occurred.

The previous native comparisons varied disabled timing and the exact returned
strictFileInteractability capability around arrayBuffer. The failure observer
also tried FileReader. No native File request body or FormData request body
has been observed. File.stream and object-URL fetch were source-reviewed only.

## Source rationale

These links pin upstream WebKit revision
`862e1827a0d4bac1c761e9d44abd96fc11062f8f`. They do not identify the source shipped
in the installed Safari 26.6 or 27.2 binaries.

- [Blob.cpp](https://github.com/WebKit/WebKit/blob/862e1827a0d4bac1c761e9d44abd96fc11062f8f/Source/WebCore/fileapi/Blob.cpp), arrayBuffer at 331–335 and stream from 358, uses FileReaderLoader.
- [FileReaderLoader.cpp](https://github.com/WebKit/WebKit/blob/862e1827a0d4bac1c761e9d44abd96fc11062f8f/Source/WebCore/fileapi/FileReaderLoader.cpp), 88–130, registers a temporary blob URL and loads a GET.
- [BlobResourceHandleBase.cpp](https://github.com/WebKit/WebKit/blob/862e1827a0d4bac1c761e9d44abd96fc11062f8f/Source/WebCore/platform/network/BlobResourceHandleBase.cpp), 195–202 and 309–327, checks metadata and reads with AsyncFileStream.
- [FetchBody.cpp](https://github.com/WebKit/WebKit/blob/862e1827a0d4bac1c761e9d44abd96fc11062f8f/Source/WebCore/Modules/fetch/FetchBody.cpp), 61–70 and 268–284, carries File/Blob or DOM FormData as HTTP-body data without first reading a page ArrayBuffer.
- [FormData.cpp](https://github.com/WebKit/WebKit/blob/862e1827a0d4bac1c761e9d44abd96fc11062f8f/Source/WebCore/platform/network/FormData.cpp), 228–249 and 331–396, carries a nonempty File as a blob reference and later resolves file ranges.
- [NetworkConnectionToWebProcess.cpp](https://github.com/WebKit/WebKit/blob/862e1827a0d4bac1c761e9d44abd96fc11062f8f/Source/WebKit/NetworkProcess/NetworkConnectionToWebProcess.cpp), 598–617, resolves those body references. [NetworkResourceLoader.cpp](https://github.com/WebKit/WebKit/blob/862e1827a0d4bac1c761e9d44abd96fc11062f8f/Source/WebKit/NetworkProcess/NetworkResourceLoader.cpp), 2739–2753, prepares their access.
- [FormDataStreamCFNet.mm](https://github.com/WebKit/WebKit/blob/862e1827a0d4bac1c761e9d44abd96fc11062f8f/Source/WebCore/platform/network/cf/FormDataStreamCFNet.mm), 152–168 and 197–209, reads HTTP-body file elements with CFReadStreamCreateWithFile and CFReadStreamOpen.
- [BlobDataFileReferenceWithSandboxExtension.cpp](https://github.com/WebKit/WebKit/blob/862e1827a0d4bac1c761e9d44abd96fc11062f8f/Source/WebKit/Shared/BlobDataFileReferenceWithSandboxExtension.cpp), 41–50, consumes and revokes the existing extension. Both paths share this access machinery.

The different consumers justify a diagnostic comparison. They do not establish
an independent grant or predict that either HTTP-body route will work.

An upstream [November 13 grant change](https://github.com/WebKit/WebKit/commit/f57a3e54829575e8b25869bdb40c86ad8f90124a)
adds approved paths, read-only extensions and NetworkProcess allowance before
setFilesForInputFileUpload. Its reported web-process termination differs from
the surviving-session NotReadableError observed here. The [November 19 BiDi
change](https://github.com/WebKit/WebKit/commit/a46cac825f122ffd3b19b27e6f8ab79515c74142)
factors this through grantFilesToProcess and realPath handling. These are source
leads, not confirmed causes, shipped-version mappings or authority for another
installer or security change.

## Comparison and limits

One separate native session loads three fresh, identical loopback pages. Each
mode selects the existing fixture through native send_keys on an enabled input.
The fixed order is one arrayBuffer read, one POST with the selected File, then
one POST with FormData containing that mode's selected File. No File/Blob is
constructed, sliced or copied. No host bytes enter JavaScript. No fixture bytes
are served back to the page. Each operation is attempted once.

The sink binds only 127.0.0.1 on an ephemeral port. It accepts fixed routes and
requires the same-origin header and per-session token for body requests. It
records only fixed classifications, counts and hashes. It compares actual file
payload bytes with the existing fixture's size and SHA-256. Multipart framing
does not count as file data. An empty body, malformed body or HTTP 200 without
matching payload cannot become a successful file delivery.

The arrayBuffer result and its later SHA-256 calculation have separate
observations. A resolved read followed by a failed digest stays inconclusive.
Missing byte or hash observations cannot be reported as a payload mismatch.

| Bound | Limit |
| --- | --- |
| Modes / diagnostic sessions | 3 / 1 |
| POST requests per body mode | 1 |
| Header bytes / lines / line bytes | 8,192 / 32 / 2,048 |
| Received body bytes / multipart parts | 65,536 / 1 |
| Handled requests | 12 |
| Whole request deadline, including send | 5 seconds |
| JavaScript operation / driver script | 4 / 5 seconds |
| Page load | 5 seconds |
| Sink lifetime / thread join | 120 / 2 seconds |
| Isolated control step / diagnostic step | 2 / 6 minutes |

An explicit completion event prevents advancing while the sink still owns the
preceding connection. Cleanup closes an active socket, listener and thread.
An incomplete raw request retains its observed byte count and stays
inconclusive. The sink pauses before accepting another connection. The next
mode may proceed only after the browser fetch rejected, page cleanup removed
the input, the owned connection closed and the sink became idle. A timeout,
pending operation, lost session, unknown cleanup or global bound stops the
remaining modes. A skipped mode is retained as NOT_RUN.
The separate native instance uses the existing bounded WebDriver client and
its own close path. Timeout or incomplete cleanup remains inconclusive. An
aborted JavaScript wait does not prove a File read was cancelled.

Admission checks the finalized six method IDs/outcomes, unchanged source,
baseline/session cleanup, existing diagnostics, uploaded artifacts, current
native identity and unchanged fixture. It requires an actual failed synthetic
upload and refuses a provisioning-enabled job. It also reads the prior PTY
record and verifies its process cleanup. Inventory parsing is unrelated to file
access, so an inconclusive inventory grammar does not block the comparison when
source, identity and owned-process cleanup are confirmed. If the prior PTY
helper stopped at its persisted precheck with neither command attempted, that
exact no-attempt state is recorded. An attempted command without confirmed
cleanup still blocks. No original inventory result is changed or counted as a
successful observation by this admission. Checkpoints precede diagnostic work.
Final observations recheck the source, original report bytes, prior PTY record,
fixture and native installation. The helper never writes an original report.

The new controls run in their own step after the baseline uploads and prior PTY
artifact. The comparison requires those controls to pass. They do not join or
change the required native evidence harness and cannot prevent the original
six methods from running.

The output is a separate `diagnostic-native-safari-file-transport-*` artifact,
outside release aggregation. Installer and diagnostic work receive zero product
credit. Unknown setup, timeout, schema, request, identity or cleanup stays
visible. The stock installed runtime may supply the next observation. No durable
27.2 provisioning policy is introduced.

If a request body delivers matching file bytes while arrayBuffer rejects, it
establishes that route on the recorded runtime and isolated context. It does
not repair the product's JSON/base64 request freezing and retry contract. If
all routes work, origin, input layout, session and timing still differ from the
original product. If all fail, the lower-level cause remains unresolved.

## Run 116 native result

The first comparison ran on stock Safari 26.6 / 20624.4.5.18.1 on Intel macOS 15.7.9. All 15 isolated controls passed on that Mac. Three fresh selections, the original source/fixture/baseline hashes, upload ordering and closed owned resources were independently verified. [Native receipt](evidence/run116-safari-verification.json).

The arrayBuffer read rejected NotReadableError. The raw File fetch rejected TypeError after declaring 26,973 bytes while delivering zero bytes to the sink. The incomplete request stayed inconclusive and closed before the recorded continuation decision. FormData rejected TypeError, declared zero and delivered an empty body that could not form its multipart envelope. Neither route produced a payload hash or a matching file body. Overall status remains INCONCLUSIVE with process exit one. The optional CI step's success conclusion does not override that artifact result.

This result does not justify changing the production upload format. It leaves the native grant/read cause unresolved. It also does not map an upstream WebKit fix to this shipped binary. The original two spreadsheet errors remain authoritative.
