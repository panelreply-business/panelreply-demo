# Cached request timings for selected-product login

## Run 118 finding

The first Intel Mac Firefox spreadsheet method failed its existing five-second URL assertion before project creation or server restart. The original result remains FAIL. The passive Python timeline recorded 4,787.344 ms between the login POST route handler returning and receipt of response headers. The assertion call lasted 5,011.251 ms. Login headers arrived 213.673 ms before its nominal deadline. The workspace response body completed with 9.286 ms remaining. The observer recorded no workspace navigation before it closed.

The twelve later successful login observations in that job had 195.668–283.017 ms between POST route return and response headers. This comparison does not isolate a cause. The existing timestamps measure Python callback receipt and API call boundaries. They do not measure server admission, password verification or browser network timing. The deadline subtraction is arithmetic on the Python timeline, not an observation of Playwright's internal assertion timer.

Source-bound evidence comes from [Run 118](https://github.com/panelreply-business/panelreply-demo/actions/runs/46196504724), published source `489d4611ec8a3d2e16fabe40fac2d2f68ab85f5c`, tested merge `6f534abde2198ed3d974bc2e0a41cc34841fc47c`, executable manifest `5c15a45c50890f50818080a87cf14f4e5868c8b8ef9c5ea64b8e7ce972355dea`. The failed method is `test_spreadsheet_data_survives_fixed_entrypoint_restart`. Its saved interaction record is complete and its original assertion still reports `/login`.

## Observation boundary

The change copies cached request timing fields at the existing `response_headers` and `request_finished` callbacks. It observes only the first login POST and the first workspace GET in each existing login observation. The existing login-document events remain unchanged. A second request for either timed target is counted as omitted and marks the timing evidence incomplete. Its timing property is not read.

There is no new browser action, RPC, request, route interception, wait, timer, body read or header read. The original login method, product methods, assertion arguments, workflow and password settings stay byte-identical. The existing observer still timestamps each event before copying timing fields. No timing observation changes a method's result or exception.

The new record is `resourceTiming` inside the existing per-case `interactionEvidence` item. It has its own capture status and incompleteness reasons. Missing timing data does not relabel the existing event timeline as incomplete. Each selected request has a bounded ordinal from the observer's existing request list and two separately copied stages, `headers` and `finished`. The ordinal identifies an observed request object within that login observation. It is not a network identifier or a server correlation token.

## Pinned source basis

The official [Request timing reference](https://playwright.dev/python/docs/api/class-request#request-timing) defines the relative timing values and when they become available. Playwright Python 1.62.0 at commit `3b7c24c3e67dc84f7b0eddd0c5fd2ca685705021` provides the implementation used to assess this read:

- [`Request.timing`](https://github.com/microsoft/playwright-python/blob/3b7c24c3e67dc84f7b0eddd0c5fd2ca685705021/playwright/_impl/_network.py) returns the existing `_timing` dictionary. It sends no channel command.
- The public synchronous [`Request.timing` wrapper](https://github.com/microsoft/playwright-python/blob/3b7c24c3e67dc84f7b0eddd0c5fd2ca685705021/playwright/sync_api/_generated.py) passes that cached result to `mapping.from_impl`. It does not call `_sync` or a channel method. The pinned [mapping implementation](https://github.com/microsoft/playwright-python/blob/3b7c24c3e67dc84f7b0eddd0c5fd2ca685705021/playwright/_impl/_impl_to_api_mapping.py) copies dictionaries and retains numeric primitives without network operations.
- The same file's `Response` constructor copies the supplied timing fields into that dictionary.
- [`BrowserContext._on_request_finished`](https://github.com/microsoft/playwright-python/blob/3b7c24c3e67dc84f7b0eddd0c5fd2ca685705021/playwright/_impl/_browser_context.py) updates `responseEnd` before emitting the existing finished callback.
- `_set_response_end_timing` also substitutes `responseEnd` for `responseStart` when `responseStart` was `-1`. Keeping both stages prevents a later dictionary update from overwriting the earlier unavailable value. A finished-stage value alone does not prove that the first-byte time was separately observed.

Both fetched upstream files matched the locally installed 1.62.0 package byte for byte. `_network.py` is 34,761 bytes, SHA-256 `53cd3d2c33ef24d77dce78c6e3d1b7da93177664378048251c3ca0f7c5b4b842`. `_browser_context.py` is 27,462 bytes, SHA-256 `90fae9b60f8bca3c5b90e20c075119bc43cd3a560f296eee7b1ee847b63c0eba`. This source check is not a package-file digest collected from the CI host.

The public wrapper file is 964,930 bytes, SHA-256 `16d1d28126d64c7198776efb1e36775d3f071f04f1f0bc96817f2e8eeb59f28f`. Its computed Git blob identity matches the pinned upstream tree entry `5ff1d70b0f1a8b9352c8c10a44fac6ce93019f0d`. The mapping file is 5,431 bytes, SHA-256 `0fbe7a5abb606bbe519b0be953a43411163bd402f748c99cf5b3f289f1355a91`, also matching upstream blob `8b3cbd75638f1f2bb440abb05b589f236308e85f`. The complete upstream tree response was not truncated.

## Fields and unknown values

Only these eight dictionary keys can enter `valuesMs`: `domainLookupStart`, `domainLookupEnd`, `connectStart`, `secureConnectionStart`, `connectEnd`, `requestStart`, `responseStart` and `responseEnd`. The epoch `startTime`, unknown key names and unknown values are never exported.

| Input | Retained representation |
|---|---|
| Finite integer or float from 0 through 60,000 | Value rounded to three decimal places |
| Exact numeric `-1` | `-1`, meaning unavailable |
| Missing allowlisted field | `null` plus its fixed name in `missingFields` |
| Boolean, other type, nonfinite value or value outside the allowed range | `null` plus its fixed name in `invalidFields` |
| Timing property raises | `UNAVAILABLE` with fixed reason `read_failed` |
| Timing property is not an ordinary dictionary | `UNAVAILABLE` with fixed reason `invalid_schema` |
| Callback stage never observed | `NOT_OBSERVED` |

`CAPTURED` means the cache snapshot passed the type and range checks. It does not mean every timing field is available. A snapshot can contain `-1` values, including an unavailable TLS stage on loopback HTTP. Missing or invalid fields produce `PARTIAL`. No unknown value becomes zero.

Order checks use the unrounded valid values. Available DNS, connect, secure-connect, request and response pairs retain `CONSISTENT` or `INCONSISTENT`. If no pair can be compared, the order is `UNESTABLISHED`. A consistent subset does not establish the missing parts of the timing sequence. Inversions remain visible and mark the timing record incomplete. The observer never sorts or repairs values. Repeated callbacks preserve the first captured stage and mark `repeated_stage`.

## Bounds and privacy

| Limit | Bound |
|---|---:|
| Existing login observations per case | 3 |
| Existing tracked request objects per observation | 16 |
| Existing event records per observation | 32 |
| Selected timing targets per observation | 2 |
| Timing stages per selected request | 2 |
| Total timing snapshots per observation | 4 |
| Allowlisted numeric fields per snapshot | 8 |
| Maximum nonnegative timing value | 60,000 ms |
| Existing serialized observation bound | Less than 6,000 bytes |
| Existing serialized case-observation bound | Less than 18,000 bytes |

The value bound governs retained metadata. It adds no deadline. Request bodies, response bodies, headers, cookies, credentials, tokens, raw URLs, error text, epoch time and raw key names remain excluded. The implementation reads each allowed cache property at most once per selected stage, copies primitives, and keeps no mutable dictionary alias. Later events cannot change a saved stage. Late callbacks after observer closure remain inactive.

## Interpretation and compatibility

When the fields are available and ordered, `responseStart - requestStart` describes the browser-reported request-to-first-byte interval. `responseEnd - responseStart` describes its response completion interval, subject to the pinned client's finish-time fallback above. Comparing these intervals with the existing Python callback intervals can expose a gap outside the measured browser interval. The clocks are not aligned by this change. Their absolute values must not be subtracted from one another.

A long browser interval still does not identify server admission, password work, scheduling or transport as its cause. A short browser interval inside a long Python interval does not identify which dispatch stage delayed observation. The unchanged asynchronous scrypt uses `N=32768`, `r=8`, `p=3`. No measured duration in Run 118 attributes the delay to it. There is no password or timeout change and no login retry.

The evidence runner already copies `interactionEvidence` as metadata. The new field does not add method rows, change their IDs or statuses, or add product credit. Review and verification must compare the validator and aggregate for the saved Run 118 report against a copy with maximum bounded timing metadata. Both must retain the original twelve executions, eleven PASS and one FAIL.

## Controls and review

Six added controls cover immutable stage copies and cache-only access, field schema and missing/unavailable distinctions, unrounded order checks, request and stage caps, original return/exception identity during observation faults, and maximum metadata within the existing size assertions. The size control fills the unchanged event cap with fractional `59999.999` ms values and maximum-width event fields. It retains both timing targets with two-digit ordinals and all four snapshots, including mixed missing/invalid fields and maximum-width numeric values. All original control bodies and assertions remain unchanged.

Source review also identified an exceptional cache-copy path that could leave an observed stage marked `NOT_OBSERVED`. The implementation now consumes the stage before calling the copy helper. An unexpected helper exception retains `UNAVAILABLE/observer_error`. The fault control repeats both callbacks and checks exactly one helper attempt per stage, with the original return or exception preserved.

All 19 observer controls passed in their first execution on the corrected reviewed source, in 0.030 seconds with exit 0. The original 13 controls and six additions each appeared once. The local runtime was Python 3.12.14 on Linux 6.18.57 x86_64. Standard output was empty. The [saved control log](evidence/selected-login-resource-timing-controls19-2026-11-28.log) preserves all 3,896 bytes of standard error, SHA-256 `9687c7d1cff2ea866ea974a4c3bb20f959f3baaf70e363440f0d04cd9ae10947`.

The existing validator and aggregate also accepted the saved Run 118 report and a copy with maximum bounded timing metadata. Their normalized method rows and complete aggregates were equal. The original twelve executions remained eleven PASS and one FAIL, with zero added product or harness credit. The synthetic maximum metadata occupied 5,832 bytes per observation and 17,502 bytes per case, below the unchanged 6,000/18,000-byte limits. These are compatibility fixtures, not native observations.

The [verification receipt](evidence/selected-login-resource-timing-verification-2026-11-28.json) binds the reviewed executable bytes, first execution, protected source comparisons, source references and saved-report comparison. No native login, browser, server, installer or CI retry occurred in this verification. Native timing availability remains pending a later approved source run. A passing observer control is not a repaired login or a product pass.
