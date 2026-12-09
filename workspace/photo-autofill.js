(function (root, factory) {
  'use strict';
  const api = factory();
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (root && typeof root === 'object') root.PanelReplyPhotoAutofill = api;
})(typeof window === 'object' ? window : null, function () {
  'use strict';
  function normalized(value) {
    return String(value || '').normalize('NFKC').trim().replace(/\s+/g, ' ').toUpperCase();
  }
  const fields = ['partNumber', 'manufacturer', 'description'];
  function validatedCandidate(value) {
    if (!value || typeof value !== 'object' || Array.isArray(value)
      || fields.some(key => typeof value[key] !== 'string' || value[key].length > (key === 'description' ? 1000 : 128))) {
      throw new Error('The extracted part candidate is invalid.');
    }
    return { partNumber: value.partNumber.trim(), manufacturer: value.manufacturer.trim(),
      description: value.description.trim() };
  }
  function validMatch(value, pn) {
    return value && typeof value === 'object'
      && fields.every(key => typeof value[key] === 'string' && value[key].length <= (key === 'description' ? 1000 : 128))
      && normalized(value.partNumber) === normalized(pn)
      && typeof value.vendor === 'string' && value.vendor.length > 0 && value.vendor.length <= 120
      && value.sourceType === 'owner-uploaded'
      && ['part_and_manufacturer', 'part_number_only'].includes(value.match);
  }
  function propose(candidate, lookup) {
    const fromOcr = validatedCandidate(candidate);
    const base = { ...fromOcr, quantity: 1, reviewStatus: 'unreviewed',
      sourceImageId: candidate.sourceImageId || null, notes: '' };
    if (!fromOcr.partNumber || !lookup) {
      return { status: 'ocr_only', row: base, matched: 0,
        explanation: 'OCR draft. Confirm each field with the saved image.' };
    }
    if (!Array.isArray(lookup.candidates) || !Number.isSafeInteger(lookup.total) || lookup.total < 0
      || lookup.candidates.length > 30 || lookup.total < lookup.candidates.length) {
      throw new Error('The product lookup response is invalid.');
    }
    const entries = lookup.candidates.filter(item => validMatch(item, fromOcr.partNumber));
    const supported = entries.filter(item => !fromOcr.manufacturer
      || normalized(item.manufacturer) === normalized(fromOcr.manufacturer));
    // If the OCR already recognized a manufacturer, never switch it to another
    // manufacturer's product merely because a part number collides.
    if (!supported.length) {
      return { status: lookup.total ? 'manufacturer_mismatch' : 'not_found', row: base,
        matched: entries.length, explanation: 'No safely attributable catalog match. Review the source image.' };
    }
    // Distinct identities and differing descriptions are ambiguous even if
    // multiple distributors list an identical MPN. Truncated results are
    // ambiguous: the catalog could contain a conflicting next page.
    const identity = new Map();
    for (const product of supported) {
      const key = [product.partNumber, product.manufacturer, product.description].map(normalized).join('\u0000');
      if (!identity.has(key)) identity.set(key, product);
    }
    if (identity.size !== 1 || lookup.total > lookup.candidates.length) {
      return { status: 'ambiguous', row: base, matched: supported.length,
        explanation: 'Multiple possible catalog records. Review the image and choose a product manually.' };
    }
    const record = supported[0];
    const entry = {
      ...base,
      manufacturer: fromOcr.manufacturer || record.manufacturer,
      // Preserve any legible OCR description that differs from the catalog.
      description: fromOcr.description || record.description,
      notes: ('Owner-uploaded catalog suggestion: ' + record.vendor + '. Unverified; confirm against source image.').slice(0, 1000)
    };
    return { status: 'catalog_suggestion', row: entry, matched: supported.length,
      explanation: 'One product identity matched an owner-uploaded catalog. Draft remains unreviewed and unsaved.' };
  }
  return Object.freeze({ propose, normalized });
});
