# PanelReply owner app UI simplification — December 8, 2026

## Intent
Keep the complete existing Callback and Spreadsheet engines and features. Simplify visual hierarchy for iPhone first, while preserving desktop functionality, authentication, existing record workflows, safeguards and audit fields. This is a presentation and navigation change, not a rebuild or release of new AI functionality.

## Callback owner app
- Existing four primary navigation destinations remain (Inbox, Callback queue, Business profile, Customer preview).
- A prominent **New customer request** action opens the existing customer preview through the same dirty-draft navigation guard as the original link.
- A **View callbacks** action invokes the existing guarded callback queue navigation. No second scheduling backend or duplicate queue was created.
- Shorter header description and denser primary screen remove visual overhead.
- On small screens, the existing main navigation becomes four compact tabs, and all four status cards remain interactive but their explanatory footers are visually reduced. The search, status filter, JSON export, request editing, callback history, opt-out protections, business settings, sign-out and record deletion remain in the DOM.

## Spreadsheet owner app
- The original page title stays in place for compatibility. A new task-oriented navigation shows **Projects → Scan → Review parts → Export**, with a separate optional **Supplier tools** destination.
- All project creation, saved project list, source image upload, camera capture, OCR extraction, review, CSV/XLSX export, project deletion and session guards remain accessible.
- Scan section keeps image/camera picker, file validation, OCR messages, saved image viewer and photo-to-unreviewed-draft behavior.
- Export is moved immediately before the optional supplier tools, so the common workflow stays in view.
- The 315-entry vendor directory, authorized catalog uploads and SKU matching remain present and functional under a native `<details>` disclosure titled **Supplier tools**, collapsed by default. Users can expand it on demand or navigate directly via `#advanced-tools`, `#electrical-vendor-directory` or `#vendor-catalog`; the existing hash-change handler opens that section automatically.
- Lengthy photo processing notes move under **How photo scanning works**; all limitations and manual review requirements are retained.

## Safeguards and compatibility
- Existing HTTP APIs, session cookies, CSRF checks, product separation, database schema, saved records, third-party feed boundaries, deletion gates, native OCR isolation and owner test passwords are unchanged.
- Callback and Spreadsheet remain separate PWAs under their existing Render origins and home-screen icons. No App Store package, new cloud service, live model, external AI provider, notifications or booking capability is introduced.
- All 138 original Callback page IDs and all 96 original Spreadsheet IDs were checked against the new templates and preserved exactly. The new controls use distinct IDs. Browser event handlers for existing actions remain intact.
- Responsive CSS preserves focus outlines and keyboard access to the optional sections. No user record is cached offline.

## Verification
- Focused static source checks verify unchanged original IDs, new navigation guards, independent app identities, optional catalog content, available OCR/camera/export/delete controls, and responsive presentation.
- Added `tests/simplified-owner-ui.test.cjs` to the portable source-bound Node runner. CI and real browser testing are required before declaring acceptance.
- In particular, on a physical iPhone test the new quick action links, unsaved-draft guard, callback queue, saved request updates, photo/camera selection, automatic OCR availability, correction/reopen, CSV/XLSX export, and supplier tools disclosure.
- Preserve existing unresolved Safari native file-picker tests and standalone OCR host limitations. Render startup alone does not demonstrate full workflow readiness.
