# Native Safari callback username observation

## Observed problem and scope

[Run 115](https://github.com/panelreply-business/panelreply-demo/actions/runs/46188403518) ran all six original methods on installed Safari 27.2. Three callback methods failed before password entry or submit because the original username value assertion received 29 of the expected 30 synthetic characters. One lost the second character and two lost the first. The screenshots agree with the reported values. There was no contemporaneous typing or focus trace. The cause remains unconfirmed. [Native evidence](evidence/run115-safari-verification.json).

This observer wraps only the first original username fill in each of those three callback methods. It requires the existing fixture username and exact selector. The original visible/enabled lookup, clear, send_keys, get_property and exact assertion retain their receiver, arguments, order, return values and exceptions. Every other field and all spreadsheet methods use the original path. The observer adds no focus action, value assignment, synthetic event, sleep, retry, deadline change or product case.

## What is retained

The temporary command hook observes serialized HTTP request calls and returns for the owned element's clear, send-keys and value-property routes. It recognizes only the pinned client's exact value-property fallback script. It retains fixed boundary labels, lengths and comparisons against the known synthetic fixture. An HTTP return does not prove that Selenium's later error handler or the high-level action succeeded. The original fill body outcome is recorded separately.

A complete command observation requires the coherent original sequence. Missing, unsupported, partial or truncated capture stays INCOMPLETE. Unavailable body/property comparisons are null and UNOBSERVED. False is reserved for an inspected mismatch. The hook checks character length before UTF-8 encoding and inspects at most 4096 bytes.

Passive listeners record only username-target focus, key, beforeinput, input and change event types, trust/default-prevention flags, whether that field is active, bounded lengths/selection ranges and fixture/prefix comparisons. No raw key, code, input data, value, URL, request body or password enters the new record. A limit of 160 DOM events and 16 HTTP boundaries applies to each fill. Value and selection lengths are bounded at 120. Overflow and observer errors remain visible.

Python boundaries use a monotonic relative clock. DOM listener observations use a separate performance clock. Both retained offsets have a 120000-ms bound. Their clocks are not shared, and neither supplies an OS keystroke-generation time or a native assertion deadline. Instrumentation itself can affect timing.

The command hook disables observation before restoration and before the cleanup RPC. DOM cleanup stops recording before removing listeners. Unknown cleanup remains explicit. The scope ends before password fill. Diagnostic errors cannot replace the original result or exception. A passing observation provides no repair credit.

## Source and verification

The installed Run 115 client is Selenium 4.54.0. Its pinned [element implementation](https://github.com/SeleniumHQ/selenium/blob/f37502c8fdb53be1f4d171443249390222ac5b88/py/selenium/webdriver/remote/webelement.py) and [remote connection](https://github.com/SeleniumHQ/selenium/blob/f37502c8fdb53be1f4d171443249390222ac5b88/py/selenium/webdriver/remote/remote_connection.py) define the serialized request and fallback shapes used here. These client sources do not identify the installed browser's internal key-delivery implementation.

All 117 controls passed through the existing combined entrypoint on Linux x86_64 with Python 3.12.14 and Node v24.22.3. This includes every original 107 control and ten observer controls. The retained log is complete. Independent and root reviews verified all 39 original class methods after unwrapping the one context. Root also normalized and compared the entire product module. Exact candidate bytes were integrated. No Apple installer or native Safari ran during local verification.

- [Local verification](evidence/safari-username-observer-verification-2026-11-28.json)
- [Combined control log](evidence/safari-username-harness117-2026-11-28.log)
- [Independent source review](evidence/username-observer-independent-source-review.json)
- [Root integration review](evidence/safari-username-observer-root-review-2026-11-28.json)

Native observation remains pending on the runtime recorded by the next changed-source run. This change does not renew the one-shot Safari installer or adopt durable 27.2 provisioning. It contributes zero product or release credit and leaves the original case outcomes authoritative.

## Run 116 native observation

The first native observation used stock Safari 26.6 / 20624.4.5.18.1 on Intel macOS 15.7.9. All three original callback methods passed. Each first username fill had a complete six-boundary command record, matching 30-character request and property values, 129 bounded events and 30 trusted focused input events with matching prefixes from length one through 30. Each also had one untrusted change event while empty. Original fill RETURNED, wrapper restoration and DOM listener removal were confirmed. No character loss was observed. [Independent native receipt](evidence/run116-username-independent-verification.json).

The published observer differs from the reviewed source by exactly one removed trailing empty line. Root verified identical Python AST and recorded both hashes in the combined integration receipt. The other three candidate files matched exactly. All 117 controls passed on the actual Mac. No test was rerun for that formatting change.

Run 115's missing characters occurred on provisioned Safari 27.2. Runtime and instrumentation both differ, so the Run 116 pass is not a repair or a causal explanation. The original six-case gate still failed on the two spreadsheet file reads.
