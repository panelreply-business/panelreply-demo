# Photo-to-parts auto-fill and licensed manufacturer catalogs

Date: December 8, 2026 America/Detroit.

## Owner goal

Photograph an electrical product or label, read the part number and manufacturer, find a product in an approved electrical catalog, fill the Spreadsheet PN/MAN/DES row automatically, review and save/export it. Product and technician data cannot be invented.

## What this implementation does

1. Spreadsheet has separate **Choose a label image** and **Or take a photo** controls. Mobile devices that support `capture="environment"` may open their rear camera; desktop and browser capability varies.
2. Taking a photo through the camera control keeps the existing idempotent upload semantics and attempts local text extraction automatically **only if required-isolation OCR is available**. Selecting a saved image or dragging a file keeps the manual **Extract text** workflow; the user can also choose **Auto-fill part draft** after saving that source. If OCR is unavailable, the image remains saved for manual entry. No weakened isolation or unconfined fallback.
3. A successfully extracted labelled candidate from camera auto-fill (or the explicit Auto-fill button) becomes an **unreviewed unsaved draft row**. The photo/source-image association is retained; it is not automatically saved, exported or marked verified.
4. For a recognized part number, the app queries the signed-in business's **owner-uploaded product catalog** via the existing CSRF-protected `POST /api/vendor-catalog/match` endpoint. A single unambiguous identity can fill missing manufacturer/description. OCR description text remains authoritative when present. A manufacturer mismatch or ambiguous catalog identity never overwrites the original OCR data.
5. Re-running the same image and recognized part-number combination does not silently append a duplicate. A manual **Extract text** and **Add candidates to parts** path remains available, as does a separate **Auto-fill part draft** button for saved images.
6. The user confirms the source and part, corrects fields, marks reviewed, saves the project and exports CSV/XLSX through existing routes. No AI provider, external supplier feed, telephone call or purchasing is triggered by this change.

## Exact limits

- The previously imported owner file lists 315 companies (265 manufacturers/product brands, 50 suppliers) but includes **no manufacturer part-number records**. Directory names are not product identities. Do not label that directory as a complete product catalog.
- The current owner-uploaded product matcher has limited capacity: up to 40 vendor catalogs, 25,000 products total and 1,500 per import. Its records are owner-supplied and not manufacturer-verified. This is not production-scale coverage of every electrical SKU. The companion JSON catalog currently has no separate encrypted backup integration.
- Existing OCR parses explicit PN/manufacturer/description labels. It is not a general image recognition model able to identify every physical item merely by appearance.
- The hosted Spreadsheet worker requires native OCR isolation. If unavailable, it cannot auto-fill from the image. Do not silently call a general-purpose model or disable the security boundary.
- The current native macOS Safari automated file-picker failure remains an independent release blocker.

## Vendor catalog acquisition strategy

**IDEA Connector** (https://idea4industry.com/connector/) distributes structured electrical item information, with arrangements governing access and use. This is the first general catalog feed to evaluate for manufacturer-authorized SKU coverage.

**Schneider Electric Product Catalog API** (https://api-explorer.se.com/en/api/product-catalog-v2) explicitly supports product data retrieval with OAuth, supplier/customer IDs and partner scope; these credentials and access are not present.

**Eaton Online Catalog Download Center** offers registered downloads in BMEcat and Excel formats; access and redistribution conditions must be confirmed before importing bulk items.

**ETIM** is a classification model, not an SKU database. ETIM xChange is a product data exchange specification.

Do not bulk scrape arbitrary vendor websites or claim permanent access to their entire inventory. A manufacturer can have thousands or millions of SKUs; product lists and distribution rights change. Feed onboarding requires rights, auth, transfer format, source timestamps, revisions, deletions, aliases, field mapping, product provenance and reconciliation of duplicates. Pricing and stock require separate authorized current-data feeds.

## Verification matrix

- Pure part-matching helper: isolated test with 14 checks for exact matches, manufacturer mismatch, ambiguous and truncated results, missing data, conflicting descriptions, leading zeros and source association. The checked output remained unreviewed.
- Added seven Node tests in `tests/photo-autofill.test.cjs`, including camera and auto-fill client contract. Added to `--portable` source-bound test runner.
- Script and allowlist changes were syntax checked, but the full Node24/browser/physical iPhone end-to-end test and hosted OCR gate are not yet completed.
- New source requires actual GitHub Actions CI and a separately verified owner-preview deployment before a live PASS can be claimed. Existing CI failures (native Safari, OCR host coverage, etc.) do not disappear because this feature was added.

## Future AI-assisted image recognition

A model can interpret unlabelled components, damaged photos or complex packaging only after enabling a specifically approved image input provider with secure credentials, bounded usage, data-retention policies, image-size limits, adversarial controls and a measured recognition benchmark. The model must return evidence-backed candidate identities and uncertainty, never invent a matching SKU. Prefer a verified catalog-grounded candidate over free-text generation. Provider output cannot automatically mark parts reviewed or make compatibility/ordering decisions.
