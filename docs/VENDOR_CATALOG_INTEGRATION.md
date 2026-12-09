# Spreadsheet vendor catalog integration — first implementation

Date: December 8, 2026 America/Detroit.

## Goal

Support many electrical manufacturers and distributors without pretending to own or license every supplier's full product catalogue. ETIM provides industry classification terms, not actual manufacturer SKUs. Product content must come from authorized vendor feeds, owner-supplied files, or verified public sources with permitted reuse.

This first change adds an **owner-uploaded vendor matching** layer. It is not live AI, automated supplier scraping, a complete product universe, a purchase ordering integration, or a model-backed product identification result.

## Operator workflow

1. Open the **Spreadsheet** product and sign in.
2. Open **Vendor product matching** below image extraction.
3. Enter a supplier/distributor name; optionally provide the HTTPS provenance URL.
4. Import a `.csv` (headers `PN,MAN,DES`) or `.json` file with those fields. One import supports 1–1,500 products. Reimporting the same vendor replaces only that vendor's records after an exact revision check.
5. Open a saved project or enter a manual part row. Use **Find catalog matches**, select a row, and inspect candidate manufacturer/part number/description plus vendor origin.
6. Explicitly choose **Apply to this draft**. The part-number column is unchanged, the manufacturer and description become a *draft suggestion*, review status returns to `unreviewed`, and a provenance note is added only if the notes field was previously empty.
7. Compare the record to its image, correct it as necessary, mark reviewed, save and reopen the project, and export the saved CSV/XLSX.

Unknown parts return no match. Identical part numbers from two manufacturers remain two choices. No guessed description, SKU or confidence is invented. Import source is labeled `owner-uploaded`, not `manufacturer-verified`.

A fictional import fixture for the acceptance walkthrough is `tests/fixtures/vendor-catalog-synthetic.csv`, containing `DEMO-1001` and `00123`. Neither item represents a product available for ordering.

## Storage, limits and operating controls

- Routes: authenticated `GET /api/vendor-catalog`, CSRF-protected `POST /api/vendor-catalog/import` and `POST /api/vendor-catalog/match`.
- All catalog routes and the JS asset are denied in Callback before reading a request body.
- Files are stored in the product-bound private directory, partitioned by authenticated business UUID, as owner-only `0600` JSON. Atomic temporary replacement, same-directory fsync and exact revision checks protect updates.
- Limit: 40 vendor catalogs per business, 25,000 products total, 1,500 products per upload, 12 MB catalog file. Catalog files are not connected to the existing encrypted backup/restore archive yet, so restoring the SQLite database alone does not restore this new catalog. This is a release blocker for catalog durability beyond the owner pilot.
- No automatic calls to vendors, AI providers, marketplaces, ordering systems, phones, SMS or email.
- The existing native OCR isolation requirement and Safari file-picker failures remain unchanged.
- Do not make an automatic match a reviewed row or export unsaved suggestions.

## Tests and acceptance

New tests cover private persistent file, leading-zero SKU, duplicate/ambiguous vendor entries, unknown PN, business isolation, invalid import, revision conflicts, exact Host/Origin/CSRF, anonymous refusal, and Callback route exclusion.

Required next live checks on the exact deployed commit: owner CSV import, matching `DEMO-1001`, checking draft change, saving and reopening, CSV/XLSX readback of corrected field, cross-program isolation, same-disk service restart, browser mobile layout and the separate OCR/Safari gates.

## Future manufacturer-scale integration

1. Obtain explicit legal/catalog access for manufacturer and distributor feeds. Track permissions, SKU counts, source revision timestamps and update/delete semantics per supplier.
2. Add scheduled import connectors with durable provenance, identity keys and feed validation. Vendors are not the same as manufacturers; a distributor can sell several manufacturers' products.
3. Use ETIM or other authorized electrical taxonomy to normalize product category and characteristics, without treating a class as an actual SKU.
4. Add an optional model-backed resolver that searches only the authorized indexed catalog, cites source documents, returns multiple candidates when ambiguous and never overwrites the source row. Models require a provider credential, capped usage budget and independent accuracy/safety tests.
5. Add product catalog lifecycle to the separate product-bound encrypted backup and restore workflows before broad rollout.

Callback already has an isolated model-provider interface. Enabling a real provider for Callback is another separately gated task: verified API credentials, usage limits, synthetic end-to-end tests and preserved STOP/opt-out/safety-hold behavior. No AI model is activated by this catalog import change.
