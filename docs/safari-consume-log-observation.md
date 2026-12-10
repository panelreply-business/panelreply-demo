# Safari sandbox-extension consumption observation

## Source gap

Run 116 retained two original spreadsheet ERROR outcomes with Selenium TimeoutException after each selected File.arrayBuffer rejected NotReadableError/code 0. Neither original upload reached the application. The separate raw File and FormData comparisons delivered no fixture bytes. Their overall result remains INCONCLUSIVE. [Native evidence](evidence/run116-safari-verification.json).

The pinned upstream [WebPage.cpp](https://github.com/WebKit/WebKit/blob/a46cac825f122ffd3b19b27e6f8ab79515c74142/Source/WebKit/WebProcess/WebPage/WebPage.cpp) function WebPage::extendSandboxForFilesFromOpenPanel calls SandboxExtension::consumePermanently. When it returns false, the function logs one fixed statement and does not return a failure response. This supports looking for a consumption-failure event. Successful selection or trusted input events alone do not attest to a consumed access grant. This source is not a mapping to Safari 26.6 or 27.2.

## Narrow change

The existing read-only log query now includes exact equality for the fixed statement from com.apple.WebKit.WebContent. The classifier uses the same process and message equality and emits SANDBOX_EXTENSION_CONSUME_FAILURE. Other processes, altered capitalization, prefixes, suffixes and path-added variants do not match the new category.

The retained event uses the existing classification, process, timestamp and ownedFixtureMatch fields. The source message contains no file path. Its event therefore keeps ownedFixtureMatch=false. Even an event inside the original upload interval cannot establish that the failed extension belongs to the fixture or identify the lower cause.

The original log command flags, exact interval filtering, enclosing-second query boundaries, output/event limits, parser and unknown/incomplete-capture behavior remain unchanged. No logging preference, browser setting, permission, native action, original case, retry, delay or upload read is added. The broader internal driver trace remains a separate proposal and is not enabled by this change.

## Verification

Two added controls cover exact positive and negative matches, absent fixture attribution, privacy, interval boundaries, unknown records and partial captures. One combined run passed all 119 controls on Linux x86_64 with Python 3.12.14 and Node v24.22.3 in 4.671 seconds. Root independently checked the saved log: all original 117 IDs appear once and the two added IDs are distinct.

Root and independent source review verified exact candidate hashes and preserved existing helper/harness ASTs outside the documented additions. The product module, six methods, workflow, release runner, provisioning, transport probe and accounting remain unchanged. No native browser or installer ran locally. Zero product or release credit is added.

- [Source-bound verification](evidence/safari-consume-log-verification-2026-11-28.json)
- [Complete control log](evidence/safari-consume-log-harness119-2026-11-28.log)
- [Independent source review](evidence/consume-log-independent-source-review.json)
- [Root integration review](evidence/safari-consume-log-root-review-2026-11-28.json)

Native occurrence remains pending. A missing match cannot establish that no access denial occurred. Historical Run 116 results remain unchanged.
