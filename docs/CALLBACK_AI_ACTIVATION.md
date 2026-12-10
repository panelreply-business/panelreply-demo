# Callback AI activation

This adds an explicit startup path for the existing authenticated Callback
assistant. Normal `callback-server.cjs`, `hosted-callback-server.cjs` and all
Spreadsheet entrypoints remain deterministic. An API key alone does not turn AI on.

The initial profile selects `gpt-6.2-astra`, OpenAI's currently most capable
general-purpose model, with `low` reasoning for interactive intake. This is model
selection, not a special type of API key. Standard reasoning/processing, no tools,
`store:false`, a 2,048-token output limit and a 15-second timeout are explicit.
The orchestration timeout now follows the approved provider configuration; it no
longer cuts a 15-second adapter request off after the old six-second default.
The bounded live test below verifies two intake cases with actual model responses.
Broader output quality, hosted activation and production operation remain unverified.

## What the AI can do

It proposes request fields and recognizes business-answer topics. The application
validates proposals against the customer's words and supplies answers only from
facts the contractor enabled. STOP, hazards, consent, account isolation, stale
sessions, review and explicit Save remain enforced by application code. A model
cannot send messages or create calendar events. Calendar booking is still an
owner-reviewed, separate action. This does not publish a customer chat endpoint.

## Server configuration

Keep secrets in an ignored local env file or the host's secret settings. Do not
copy a developer's key into Git or the browser. Before external use, the owner
must approve the intended data transfer and the test allowance. This code change
does not authorize billing or a deployment.

The dedicated entrypoint requires all of:

- `CALLBACK_AI_ENABLED=true`
- `CALLBACK_AI_SPEND_APPROVED=true`
- `CALLBACK_AI_DATA_TRANSFER_APPROVED=true`
- `OPENAI_API_KEY` containing the server-side credential
- `CALLBACK_AI_USAGE_POLICY` containing the complete policy below

`OPENAI_MODEL=gpt-6.2-astra` and `OPENAI_REASONING_EFFORT=low` are the profile
defaults; other values are rejected until their cost/response profile is reviewed.
No arbitrary endpoint, tools, pro mode or fast processing can be selected here.

Example policy for a **separately approved** five-attempt synthetic test:

```json
{"perMinute":5,"perDay":5,"lifetimeAttempts":5,"globalConcurrent":1,"businessConcurrent":1,"perAttemptReserveMicros":2000000,"dailyReserveLimitMicros":10000000,"lifetimeReserveLimitMicros":10000000}
```

Amounts are millionths of one US dollar. This example reserves USD 2 per attempt
and stops at five attempts / USD 10 of conservative reserved allowance **per
business**. These amounts are not measured charges. Attempts, including failed or
cancelled attempts, retain their reservation across restarts. A lower approved
attempt allowance can be used; no allowance is selected automatically.

The reservation assumes the fixed model, Standard tier, the adapter's 128 KiB
wire-request cap, its output cap and current published rates. On December 9, 2026,
Standard rates are USD 8 per million input tokens and USD 40 per million output
tokens, including reasoning tokens; cache writes have separate rates. Actual
charges depend on usage. Revalidate the profile if prices or request limits change.
The ledger is not an OpenAI account-wide dollar ceiling; other apps and businesses
can use the same account. `store:false` is not a zero-retention guarantee.

Validate without network calls, database initialization or listening:

```sh
node --env-file=.env.local callback-ai-server.cjs --local --check
# Or, with the normal hosted Callback environment:
node callback-ai-server.cjs --hosted --check
```

The check prints only safe configuration metadata and `liveVerified:false`.
It does not prove that the key is valid, credits exist or the model is available.

After authorized testing/setup, startup is explicitly one of:

```sh
node --env-file=.env.local callback-ai-server.cjs --local
node callback-ai-server.cjs --hosted
```

For the existing owner-test Docker image, explicitly select
`/usr/local/bin/panelreply-owner-start callback-ai` as the service's Docker command.
This retains the fixed Callback disk preparation, privilege drop and required OCR
isolation, then passes `--hosted` to the assisted entrypoint. The original
`callback` and `spreadsheet` commands remain deterministic. The paused provisioning
Blueprint keeps those original defaults; this owner-test AI command and its
approved allowance are managed explicitly on the existing Callback service.

Local mode retains loopback-only binding and the normal `CALLBACK_*` origin/data
settings. Hosted mode reuses exact HTTPS origin validation, fixed Callback identity,
private persistent storage and the existing one-owner binding. It reports
`owner-assisted-test`; the original `owner-test` runtime still refuses external
assistance. Startup preserves initialized owners and never rotates passwords.
Optional calendar settings use the separate [calendar configuration](CALENDAR_BOOKING.md).

## Evidence and remaining work

All automated transports use synthetic fixtures. Tests cover approval/configuration
failure, secret redaction, the selected Responses wire request, authentication,
CSRF, STOP bypass, durable allowance exhaustion, timeout propagation, hosted-mode
guards and the browser review/save/reload journey. Existing AI safety, tenant and
session regressions are retained.

On December 9, 2026, five separately authorized synthetic Responses attempts were
completed: one credit-balance rejection, two completed responses rejected by the
old application validator, and two accepted responses after the punctuation fix
at `72b1020`. The correction response established that copied ending punctuation
was being rejected. Regression tests preserve clause boundaries and allow exact
sentence evidence, including its punctuation.

The fixed application accepted all six intake fields in about 5.3 seconds and a
phone correction in about 3.0 seconds. The correction passed its automated check.
The intake's exact-string fixture still reports a mismatch: the model copied
"an EV charger installed in my garage" instead of "EV charger installed in my
garage". Review confirmed the source wording and all six field values; the
original automated mismatch is preserved. These two examples do not establish
general extraction quality or a latency guarantee. Application replies stated
that no appointment was booked or message sent.

The allowance is exhausted. Pricing, conflicting ZIPs and adversarial requests
still need separate live evaluation; automated versions use simulated responses.
Real calendar-provider operations and hosted AI activation also remain unverified.
Deployment requires separate authorization and secure host configuration. The
locally provisioned key has not been copied to Render. No customer data was used
and no production rollout was performed.

References:

- [GPT-6.2 Astra](https://developers.openai.com/api/docs/models/gpt-6.2-astra)
- [Reasoning and output-token limits](https://developers.openai.com/api/docs/guides/reasoning)
- [API pricing](https://developers.openai.com/api/docs/pricing)
- [Earlier assistant design and historical evidence](AI_PRELAUNCH.md)
