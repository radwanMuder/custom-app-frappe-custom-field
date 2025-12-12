frappe.ui.form.on('Company', {
  refresh(frm) {
    // If geolocation exists but JSON mirror empty, backfill on load
    sync_geo_to_json(frm);
  },
  geolocation(frm) {
    // Whenever user picks a point on the map, mirror it into Small Text JSON
    sync_geo_to_json(frm);
  },
});

function sync_geo_to_json(frm) {
  try {
    const raw = frm.doc.geolocation;
    if (!raw) {
      safe_set(frm, 'custom_geolocation', '');
      return;
    }
    let obj = raw;
    if (typeof obj === 'string') {
      try { obj = JSON.parse(obj); } catch (e) { /* ignore */ }
    }
    let lat = undefined, lng = undefined;
    if (obj && typeof obj === 'object') {
      if (obj.lat !== undefined && obj.lng !== undefined) {
        lat = parseFloat(obj.lat);
        lng = parseFloat(obj.lng);
      } else if (Array.isArray(obj.coordinates) && obj.coordinates.length >= 2) {
        lat = parseFloat(obj.coordinates[0]);
        lng = parseFloat(obj.coordinates[1]);
      }
    }
    const payload = (lat !== undefined && lng !== undefined)
      ? { lat, lng, googleMapsUrl: `https://maps.google.com/?q=${lat},${lng}` }
      : (obj || raw);

    const text = JSON.stringify(payload);
    // Write into available aliases used by frontend queries (guarded: only if field exists)
    safe_set(frm, 'geolocation_json', text);
    safe_set(frm, 'custom_geolocation', text);
    safe_set(frm, 'custom_geolocation_json', text);
  } catch (err) {
    // Do not block user interaction; log for debugging
    console && console.warn && console.warn('Failed to mirror geolocation', err);
  }
}

// set_value only if the field exists on the form to avoid “Field ... not found” alerts
function safe_set(frm, fieldname, value) {
  try {
    const exists = !!(frm && typeof frm.get_field === 'function' && frm.get_field(fieldname));
    if (!exists) return;
    frm.set_value(fieldname, value);
  } catch (e) {
    // swallow to keep UX clean; this is a best-effort mirror
    if (console && console.debug) console.debug('Skipped setting field', fieldname, e);
  }
}
