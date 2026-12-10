# Installable owner-test apps: Callback and Spreadsheet

Prepared December 8, 2026 America/Detroit.

## Scope

This change packages the existing two separate HTTPS PanelReply owner-test sites as **installable progressive web apps (PWAs)**. It does not create App Store or Play Store packages or change the two products' data models. Each installed app uses its existing Render URL, private account, separate disk and current backend workflows.

| App | Website | Installed name | Home screen label | Start |
| --- | --- | --- | --- | --- |
| Callback | https://panelreply-callback-owner-test-yfs8.onrender.com | PanelReply Callback | PR Callback | `/` |
| Spreadsheet | https://panelreply-spreadsheet-owner-test-yfs8.onrender.com | PanelReply Spreadsheets | PR Sheets | `/panels` |

The app identities are fixed server-side by `productInfo.id`. Both apps serve their own `/app.webmanifest`, distinct PNG icons in 180x180, 192x192 and 512x512 sizes, a network-only service worker, and an install helper shown on the public login screen. The same route names exist at separate origins, so neither product can open the other's records.

## Test on iPhone or iPad

1. In Safari, open the corresponding HTTPS login link.
2. Tap Share then **Add to Home Screen**.
3. Enable **Open as Web App** and tap Add.
4. Tap the newly installed icon and sign in using the existing private owner credentials.
5. Callback: customer preview -> save request -> inbox -> schedule/reschedule -> follow-up -> refresh.
6. Spreadsheet: save project -> select or capture label photo -> save image -> review extracted PN/MAN/DES or manually enter values -> save/reopen -> CSV/XLSX export.

These are **two separate home-screen apps** because they use different HTTPS origins, install identities and icon images.

## Test on Android or desktop

1. In Chrome or Edge, open the corresponding HTTPS login link.
2. If the page offers **Install app**, select it. Otherwise use the browser menu > **Install app** or **Add to Home screen**.
3. Open the new app icon and sign in; records use the same origin and private backend as the website. Browser-controlled cookie/session behavior still applies.
4. Test both application workflows independently. Opening the installed Callback app must not give access to Spreadsheet records.

## Boundaries and privacy

- Neither app works offline. The service worker does not create Cache Storage entries, intercept form/API mutations, store user documents or enable background sync. Navigations always use a fresh network response.
- No passwords, session tokens, customer requests, label images, exported workbooks or supplier catalogs are intentionally stored by the PWA installer. Existing browser/platform caching behavior outside the PWA service worker is not redefined by this statement.
- Each app retains the existing Secure, HttpOnly, SameSite product cookie, Host and Origin checks, CSRF, private route allowlist and per-product database.
- Service worker is served under `/service-worker.js` with root scope and no special extended scope grant.
- Application manifests, icons and installer script are public, but contain only fixed product branding and no private records.
- Old public demos remain suspended. The source is committed to draft PR #8 without merging main.
- No new provider, scheduled message, AI model, payment process, camera permission by default, push notifications, background job, offline record sync or production customer access is activated.

## Acceptance evidence required

- The deployed source commit must equal the commit containing this PWA implementation on each owner test service. Automatic deploy and Blueprint sync remain off.
- `GET /app.webmanifest` on each URL returns valid JSON with the correct name, identity, icons and start page. Check `Content-Type: application/manifest+json`, no-store header and success on HEAD. Manifests differ between products.
- `/app-icon-192.png`, `/app-icon-512.png`, `/apple-touch-icon.png` all return valid product-specific PNG bytes with correct size and content type.
- `/service-worker.js` and `/assets/pwa-install.js` are served and do not cache business data. Wrong product routes remain denied.
- Authenticated login and save/reopen must still work when launched from the home screen, including after closing/reopening.
- Test installation on a physical iPhone Safari and Android Chrome and on a supported desktop. Actual device installability cannot be proven from source or Render deploy logs alone.
- Prior native Safari photo picker failure, hosted OCR sandbox verification, CSV/XLSX correctness, phone/notification features and other release requirements retain their independent NO-GO states until passing source-bound evidence exists.

## Files

`workspace/pwa.cjs`, `workspace/pwa-install.js`, `workspace/pwa-service-worker.js`, `design-preview/pwa-{callback,spreadsheet}-{180,192,512}.png`, plus route/template/container changes, focused tests `tests/pwa-portable.test.cjs` and `tests/pwa-hosted.test.cjs`.

## References

- https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable
- https://support.apple.com/guide/iphone/turn-a-website-into-an-app-iphea86e5236/ios
- https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/
