# Manual Callback license and insurance verification

Business answer checkboxes mean **Enabled in chat**. They do not verify a business
or its qualifications. Existing saved checkbox values remain unchanged.

The Callback Business Profile links to **Manage license and insurance checks**.
The owner submits each credential's named holder, number, issuer, jurisdiction,
scope, expiry and one supporting PDF, PNG or JPEG (up to 2 MB). Each submission
starts Pending manual review. Updating any submitted details replaces the document,
increments its revision, and removes the old verification.

## Reviewer procedure

Only the trusted operator with access to the Callback service's private data directory
can record decisions in this first version. There is no owner-accessible review API.
The operator must not award a check merely because the owner uploaded a document.

1. Inspect the pending details and evidence.
2. For a license, use the actual issuing authority's registry or direct contact.
   Match the holder to this business and confirm current status, jurisdiction and
   permitted electrical work. A registration alone is not necessarily an electrical license.
3. For insurance, contact the insurer or authorized agent using independently obtained
   contact details. Confirm the named business, coverage type, dates and relevant scope.
4. Record the source, reviewer identity, actual check date, result and notes. Verification
   requires explicit holder/scope confirmations. Set a next-check date within 90 days
   of the check. Checks must have been performed in the last seven days.
5. Recheck on a reported change, before the next-check date, and when replacing evidence.
   Reject unverifiable evidence or revoke an existing check when warranted.

Reviewer identity is operator-supplied and recorded in history; this version has no
separate reviewer login. Limit service-shell access to authorized PanelReply staff.
Jurisdiction-specific verification must be completed by a person who understands
the relevant license classification. No specific jurisdiction is presumed.

## Commands

Run from the deployed application directory as the non-root service user. Use the
existing product-bound Callback data directory. These commands never initialize
an owner, change passwords, or adopt an unbound/Spreadsheet directory.

Inspect current revisions (does not print password hashes or document bytes):

    node scripts/review-credentials.cjs inspect --data-dir /var/data/callback --username OWNER

Export evidence into a new file in an existing owner-only private directory.
Use a PDF/JPEG/PNG extension matching the inspected MIME type. Treat documents as
untrusted files; they are downloaded rather than rendered inside PanelReply.

    node scripts/review-credentials.cjs evidence --data-dir /var/data/callback --username OWNER --kind license --output /private/review/license.pdf

Record a decision for the exact inspected revision. Supply JSON through stdin from
an owner-only local review file. Replace the illustrative dates before use:

    node scripts/review-credentials.cjs review --data-dir /var/data/callback --username OWNER --kind license --version 1 < /private/review/decision.json

Example review document (this is not an actual verification):

~~~json
{
  "decision": "verified",
  "reviewer": "Reviewer name or staff identifier",
  "checkedOn": "2026-12-09",
  "recheckOn": "2027-01-09",
  "source": "Actual issuing authority registry or independently contacted insurer/agent",
  "publicSourceUrl": "https://issuing-authority.example/record",
  "note": "Record exactly how holder, current status and scope were confirmed.",
  "holderMatched": true,
  "scopeConfirmed": true
}
~~~

Use an empty publicSourceUrl when there is no safe public registry link. Never put
tokens, private document links, policy documents or personal contact details in that
field. It is only displayed for verified licenses. Insurance numbers, documents,
reviewer identity, internal notes and contact sources are excluded from the customer
summary. Use decision rejected or revoked to withhold/withdraw verification; a next
check may then be empty. No decision may target a stale revision.

## Display, expiry and privacy

The customer preview displays separate **Electrical license** and **Insurance**
results, with expandable holder, scope, jurisdiction, check date, expiry and next
check. It makes no business-identity, workmanship, safety or job-specific coverage
guarantee. Unverified items make no positive claim. This owner-test application
still has no public customer profile; the summary is shown in the authenticated
customer preview, not published to the internet.

Status is recomputed on every server read. An expired credential, overdue recheck,
backwards clock or changed business name removes the verified status. Dates use UTC;
an expiry date is inclusive, while the next-check date requires a recheck that day.
Open summaries refresh every minute and on visibility changes, clearing stale claims
before requesting current status. Availability errors show no verification.

Evidence and append-only decision history live in the same SQLite database, not in
companion files. Schema 5 adds two tables and retains schemas 1–4 for migration and
recovery. Encrypted backups include both tables and evidence. Restoring an archive
changes previously verified records to Recheck required so an old snapshot cannot
revive a subsequently revoked check. The original decision history remains intact.
Replacing evidence retains its earlier details and SHA-256 in history, not a second document copy.

## Validation and rollout

Portable tests use real in-memory SQLite. Linux CI additionally exercises the real
HTTP authentication/CSRF/product boundaries, reviewer command, schema migration,
encrypted backup/restore and a Chromium owner journey. Linux integration is explicitly
skipped on Windows because the existing workspace enforces POSIX private paths.

Do not deploy based on portable results alone. Review the targeted Linux CI and
browser artifact, then separately authorize deployment. Schema 5 is not readable by
older app versions; a rollback must account for the migrated database and must not
replace or merge the separate product stores.
