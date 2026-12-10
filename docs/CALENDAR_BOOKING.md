# Contractor-selected calendars

Callback exposes Calendar booking from Business profile. Each business chooses its
own provider and destination calendar. Spreadsheet has no calendar routes or UI.

| Choice | Implemented behavior | Limits |
| --- | --- | --- |
| Google Calendar | OAuth account connection, writable-calendar selection, free/busy checks, event creation, event inspection and cancellation | Requires a configured Google OAuth application and user consent; checks the selected calendar only |
| Outlook / Microsoft 365 | OAuth account connection, writable-calendar selection, calendar-view availability, event creation, inspection and cancellation | Requires a configured Microsoft application and user consent; very large calendars fail closed; uncertain creates without an event ID need manual investigation |
| Apple Calendar / another app | Download a standards-based `.ics` file with a stable UID and tentative status | The calendar app must support import. No live availability, automatic confirmation, synchronization or remote cancellation is claimed |

This is an owner-operated booking page. It does not yet publish a customer booking
page, let the AI create appointments, support CalDAV, send invitations or make calls
or texts. Appointment titles are typed by the owner and are not linked to an intake
request. Rescheduling uses explicit cancellation followed by a new booking.

## Booking behavior

Owners save a time zone, working days/hours, duration, buffer, minimum notice and
booking horizon. These rules are authoritative; business-profile prose does not
implicitly become availability. Times are represented as UTC instants and displayed
with their selected time zone. Spring-forward gaps produce no impossible times;
autumn repeated local times retain distinct offsets and instants.

Connected booking checks provider availability again immediately before creation.
A local transaction reserves the interval first. Duplicate operation identifiers
return the existing operation; an uncertain provider write is never retried
automatically. Confirmation requires a returned event ID, matching time range and
the application's booking identity. Other applications can still change a calendar
between checking and creating: these APIs do not offer an atomic free/busy-and-book
transaction. Use a dedicated destination calendar and review conflicts operationally.

Timeouts, interrupted creations/cancellations and mismatched provider responses stay
visible and block overlapping bookings. Check provider status before a new action.
Unresolved operations require operator investigation in the original calendar;
never delete an uncertain local record just to retry creation. Refresh can recover
a Google creation by its deterministic event ID. This version cannot automatically
find an Outlook creation if the response was lost before its event ID was recorded.

Removing a file-export draft only removes local tracking. An imported copy must be
removed in its calendar app. Disconnecting a provider removes stored access and
marks external appointments for review; it does not cancel external events or
revoke the grant in the provider's account portal.
If attendees were added to an event in another app, cancellation must happen in
that calendar app so the owner can review the resulting notifications.

## Operator setup (not performed by this change)

Register OAuth applications with the providers. For a deployed Callback origin,
register the exact redirect URI `https://CALLBACK-HOST/calendar/oauth/callback`.
Configure the Microsoft application for the personal/work/school account types you
intend to support. Provider consent, testing-user restrictions and verification
requirements must be completed before a wider customer rollout.

Server-only environment variables:

- `CALLBACK_CALENDAR_ENABLED=true`
- `CALLBACK_CALENDAR_ENCRYPTION_KEY`: a separately generated 32-byte key encoded
  as 64 lowercase hexadecimal characters; keep it in the hosting secret store.
- `CALLBACK_GOOGLE_CLIENT_ID` and `CALLBACK_GOOGLE_CLIENT_SECRET`, for Google.
- `CALLBACK_MICROSOFT_CLIENT_ID` and `CALLBACK_MICROSOFT_CLIENT_SECRET`, for Microsoft.

Only configure the providers being offered. A missing provider remains visible as
requiring operator setup; it cannot initiate OAuth. Calendar-file export needs no
external credentials. Do not place these secrets in Git, browser settings or chat.
No registration, secret creation, deployment or paid API call is performed here.

Google scopes are calendar events, read-only calendar list, and free/busy.
Microsoft uses delegated Calendars.ReadWrite and offline_access. OAuth uses PKCE,
short-lived single-use state, and the original owner session. Existing Strict
SameSite session cookies are preserved; a fixed callback landing page completes
the exchange through a same-origin, session-pinned, CSRF-protected POST. Callback
query values are removed from browser history before completion. Provider tokens
never reach browser responses or exports.

## Storage and recovery

Schema 6 adds calendar accounts, OAuth states and appointment operation records.
Credentials are encrypted with AES-GCM bound to the business and provider; verifier
material uses a separate context. The encrypted SQLite archive includes this state.
Restore removes tokens and OAuth states and marks external appointments for review,
preventing old backups from restoring access or replaying writes. The encryption
key is not part of a database backup. Reconnect and reconcile external state after
recovery. Older app versions cannot read schema 6; rollout and rollback must account
for the migration and preserve separate Callback/Spreadsheet stores.

Business JSON export includes calendar settings and appointment records when that
business has configured a calendar, without tokens or authorization state. Records
are bounded to 2,000 per business. There is no automatic archival or deletion of
external calendar events.

## Evidence limits

Node tests use real SQLite and synthetic provider transports. Linux additionally
checks HTTP authentication, CSRF, product separation, export and encrypted recovery.
Chromium verifies provider choices, settings, booking-file creation, download,
reload and responsive layouts. Actual Google/Microsoft OAuth accounts, actual
provider writes, native calendar import, Safari and public customer booking still
need their own authorized verification. AI activation remains separate.

Provider contracts consulted:

- [Google web-server OAuth](https://developers.google.com/identity/protocols/oauth2/web-server)
- [Google calendar list](https://developers.google.com/workspace/calendar/api/v3/reference/calendarList/list)
- [Google free/busy](https://developers.google.com/workspace/calendar/api/v3/reference/freebusy/query)
- [Google event creation](https://developers.google.com/workspace/calendar/api/v3/reference/events/insert)
- [Microsoft authorization code flow](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-auth-code-flow)
- [Microsoft calendar view](https://learn.microsoft.com/en-us/graph/api/calendar-list-calendarview?view=graph-rest-1.0)
- [Microsoft event creation](https://learn.microsoft.com/en-us/graph/api/calendar-post-events?view=graph-rest-1.0)
- [iCalendar format](https://www.rfc-editor.org/rfc/rfc5545)
