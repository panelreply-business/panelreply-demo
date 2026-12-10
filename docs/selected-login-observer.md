# Passive selected-product login timeline

## November 28 follow-up after Run 113

Run 113 passed the original Intel Mac Firefox spreadsheet case. A different first sign-in failed in the Intel Mac bundled WebKit callback case. Its original five-second URL assertion returned `/login` and a Signing in accessibility snapshot. The passive timeline also recorded a login POST, HTTP 200 response headers, response-body completion and workspace navigation before observation closed. The original FAIL remains intact. [Exact callback evidence](evidence/run113-callback-webkit-verification.json).

That trace did not mark the submit call or URL assertion boundaries. The follow-up adds six fixed labels around those existing Python calls: `submit_action_enter`, `submit_action_return`, `submit_action_raised`, `url_assertion_enter`, `url_assertion_return` and `url_assertion_raised`. A context wraps the original pointer/keyboard branch. Another wraps the original URL assertion. All action and assertion arguments, their order, the five-second default and original exceptions remain unchanged. No wait, request, retry or application change is added.

These markers bound Python API calls. They do not timestamp the native assertion timer, native polling or snapshot generation. Playwright Python 1.62.0 builds the assertion exception from the result returned by `_call_expect`, including its received value and accessibility snapshot. It does not take a new snapshot while formatting that exception. The locally inspected package file matches pinned upstream commit `3b7c24c3e67dc84f7b0eddd0c5fd2ca685705021` byte for byte. [Source review and limits](evidence/playwright-assertion-source-review-2026-11-28.json).

All existing privacy and size bounds remain intact. A trace with the 19 events observed in Run 113 gains four boundary events, below the unchanged 32-event cap. Observer errors cannot replace the original return value or exception. The added controls cover event order, normal returns, raised exceptions, observer faults and unknown boundary labels. [Follow-up verification](evidence/selected-login-boundaries-verification-2026-11-28.json) and [control log](evidence/selected-login-boundaries-controls-2026-11-28.log).

## Purpose and scope

Run 112 failed the initial sign-in in the Intel Mac Firefox spreadsheet restart test. The original five-second URL assertion still saw `/login` with Signing in displayed. The saved evidence does not identify whether request dispatch, routing, response delivery or navigation stalled. The failure occurs before project creation and server restart.

This candidate observes the existing selected-product login helper. It adds a decorator around the unchanged helper body and a context around the unchanged route callback body. Original browser actions, URL and body assertions, page action limits and assertion deadlines remain intact. It adds no application change, retry, request, browser script, body read, header read, timer or wait.

## Recorded events

The observer uses Playwright's request, response, requestfinished, requestfailed and main-frame navigation events. It also records entry to the existing Python route handler and whether that handler returns or raises. Only the three exact fixture targets receive fixed labels: `login_document`, `login_post` and `workspace_document`. Response status is recorded only as an integer from 100 through 599.

Playwright documents request issuance, response status/header receipt and response-body completion as separate events. A transport failure can replace completion. An HTTP error response can still finish. The observer reads no response body or header values. See the primary [Request reference](https://playwright.dev/python/docs/api/class-request) and [Page reference](https://playwright.dev/python/docs/api/class-page).

Elapsed times record when the Python client receives callbacks. They do not establish server admission, password-verification duration, JSON parsing or application validation. A returned route handler does not prove that the server received the request. Main-frame navigation records only the two allowed fixture document targets. Event absence does not establish a cause when the observation is incomplete.

## Privacy and bounds

Exported fields contain fixed event and target labels, elapsed milliseconds, numeric HTTP status and fixed incompleteness reasons. Request and response bodies, credentials, cookies, tokens, headers, raw URLs and raw exception text never enter this record. The observer does not read their properties.

| Limit | Bound |
|---|---:|
| Login observations per test case | 3 |
| Events per observation | 32 |
| Tracked request objects per observation | 16 |
| Displayed elapsed milliseconds | 60,000 |
| Decimal places in elapsed milliseconds | 3 |

The elapsed limit clamps recorded measurements and marks incompleteness. It does not create or alter a timeout. Event, request and observation limits also mark incompleteness. Clock failures and listener failures use fixed reasons without copying exception text. Repeated or sub-microsecond clock values are compared at the recorded precision.

The observer removes only its own listeners. Retained callbacks become inactive after the helper ends, including when listener removal fails. Observer setup and cleanup errors cannot replace the original helper return value or exception. Routing still invokes the original handler once and propagates its original exception.

## Evidence and verification

Records use the existing per-case `interactionEvidence` field. The shared evidence runner, aggregate implementation, production files and workflow remain unchanged. A source comparison preserved all 42 original method bodies in the selected-product file, including all 29 test methods. The login adds only its decorator. The route method wraps its original body.

All 11 focused Python controls passed. They cover metadata privacy, event order, HTTP and transport outcomes, pending requests, bounds, clock precision, listener and lifecycle failures, original exceptions and exact helper action/assertion sequences for pointer and keyboard sign-in. [Control log](evidence/selected-login-observer-controls-2026-11-28.log) and [verification receipt](evidence/selected-login-observer-verification-2026-11-28.json).

The existing evidence validator and aggregate received the actual Run 112 failed report and a copy with maximum bounded interaction metadata. Their complete aggregates were equal. The original 12 executions remained 11 PASS and one FAIL. Added product and harness credit were both zero.

These checks use Python controls and the existing saved report. No browser, server sign-in or new native case ran. The Run 112 sign-in failure remains unresolved. The next native observation must preserve its original outcome and deadline.
