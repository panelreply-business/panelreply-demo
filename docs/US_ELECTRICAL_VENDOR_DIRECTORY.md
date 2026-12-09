# United States electrical vendor directory

Owner source: `PanelReply-US-Electrical-Vendors.csv`, supplied from ChatGPT Library on December 8, 2026 (America/Detroit). Source CSV SHA-256: `aef42ce3c4edf57ac4879714b4a03520297ffec017dd475d0747476f11407487`.

## Scope and exact source accounting

The file contains **315 unique names**: **265 manufacturers/product brands** and **50 suppliers** across **21 example categories or sales channels**. Each record includes the original name, role, category and source URL. There are **no part-number records, product descriptions, prices, stock data or verified product catalogs** in this file. All 315 normalized JSON entries were individually compared against the original 315 CSV rows and matched in order and data fields.

Data is available to the authenticated Spreadsheet app in `workspace/us-electrical-vendors.json`. It is a fixed reference directory, not a dynamic supplier feed, not a validated current legal-entity registry and not proof that the linked source is the brand's official product database. Some links lead to line cards and industry listings.

## User workflow

1. Open the Spreadsheet owner test app and create or reopen a project.
2. In **Parts to review**, create a row and optionally type a part number from the image.
3. Scroll to **Electrical vendor directory**, search by company name or category, and filter by **manufacturer/product brand** or **supplier**. All 315 entries are available; the list shows 24 at a time, with a **Show more vendors** control.
4. Manufacturer names also appear as optional autocomplete suggestions in the existing **Manufacturer** row field.
5. Choose an editable part row, then select **Use as manufacturer** from a reference card. It updates only the MAN draft field. The original part number and description stay unchanged, the row becomes unreviewed, and the user must check it against the image and save.
6. For a supplier, select **Add supplier to row notes**. This appends a provenance note but does not mislabel the supplier as the product manufacturer or claim SKU availability. The row becomes unreviewed.
7. **Source reference** opens the original source URL in a separate browser tab.
8. Save, reopen and export CSV/XLSX using the pre-existing project workflow. Only saved row values are exported.

The separate existing **Vendor product matching** section still requires authorized CSV/JSON SKU imports before it can find exact part-number matches. Directory entries do not appear as product matches automatically. No external AI provider or paid data source is activated.

## Security and verification

- `GET /api/vendor-directory` requires the existing authenticated session and is allowed only on Spreadsheet. Callback receives 404 before reading session/body, and the dedicated JavaScript asset is also denied.
- No unauthenticated public JSON listing endpoint was added. The static JSON file is not in the public asset allowlist.
- The browser never builds markup from HTML strings or executes external source content. Vendor names and categories are rendered through `textContent`, and source links require HTTPS.
- The new source file does not change existing tenant data, OCR extraction, callback processes, permissions, price tracking or app database schema.
- Initial source checks: 315/315 exact records, 265/50 role counts, 21 category values, no duplicate company names. The new portable source/route/UI tests are included in `scripts/run-release-node.cjs` and separate native API integration tests are in `tests/vendor-directory-api.test.cjs`.
- Required completion evidence: matching CI green status, Render deployment of the tested commit, authenticated load on computer and phone, searching for a known manufacturer and supplier, applying manufacturer to an unreviewed row, saving/reopening, CSV/XLSX value readback and separate Callback route refusal. Browser screenshots and real devices must not be called passing until actually exercised.
- Historical native Safari upload tests and OCR isolation issues remain independent requirements; do not claim repaired from the directory change.

## Later work

This is reference coverage for every entry in the supplied list. Full product catalog coverage still requires licensed vendor/manufacturer SKU feeds, agreement verification, source refresh, canonical manufacturer versus product-brand identity handling, updates/deletions and tests. Supplier websites are not automatically scraped or linked to third-party accounts.
