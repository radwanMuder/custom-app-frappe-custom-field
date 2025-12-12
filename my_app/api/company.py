from __future__ import annotations

from typing import Any

import frappe
import json


def _assert_portal_user() -> None:
    user = frappe.session.user
    if not user or user == "Guest":
        frappe.throw("Not permitted", frappe.PermissionError)


@frappe.whitelist()
def list_companies_public(search: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
    """Return a public list of companies for portal usage.

    - Ignores per-user "User Permission" restrictions to avoid users seeing only one company
      when they have a Company user-permission record.
    - Returns minimal, non-sensitive fields.
    """
    _assert_portal_user()

    or_filters = []
    if search:
        like = f"%{search}%"
        or_filters = [
            {"name": ["like", like]},
            {"company_name": ["like", like]},
            {"abbr": ["like", like]},
        ]

    rows = frappe.get_all(
        "Company",
        filters={},
        or_filters=or_filters,
        fields=["name", "company_name", "abbr", "website", "default_currency", "geolocation", "custom_primary_location"],
        limit=limit or 50,
        order_by="company_name asc",
        ignore_permissions=True,  # intentionally bypass user-permission narrowing
    )
    return rows


@frappe.whitelist()
def debug_user_permissions_for_company(user: str | None = None) -> list[dict[str, Any]]:
    """List any User Permission rows that restrict Company for a user.

    Helps diagnose why some users see only one company.
    """
    _assert_portal_user()
    target = user or frappe.session.user
    return frappe.get_all(
        "User Permission",
        filters={"user": target, "allow": "Company"},
        fields=["name", "user", "allow", "for_value", "applicable_for", "apply_for_all_roles"],
        order_by="creation asc",
        ignore_permissions=True,
    )

@frappe.whitelist()
def backfill_company_geolocation_json(limit: int | None = None) -> dict:
    """Backfill geolocation_json/custom_geolocation(_json) from Geolocation field.

    Run once after adding fields so list views and public APIs have values
    without opening each Company form manually.
    """
    _assert_portal_user()

    companies = frappe.get_all(
        "Company",
        fields=["name", "geolocation"],
        limit=limit or 0,
        order_by="modified desc",
        ignore_permissions=True,
    )
    updated = 0
    for row in companies:
        raw = row.get("geolocation")
        if not raw:
            continue
        try:
            obj = json.loads(raw) if isinstance(raw, str) else raw
        except Exception:
            obj = raw

        lat, lng = None, None
        if isinstance(obj, dict):
            if obj.get("lat") is not None and obj.get("lng") is not None:
                lat, lng = obj.get("lat"), obj.get("lng")
            elif isinstance(obj.get("coordinates"), list) and len(obj["coordinates"]) >= 2:
                lat, lng = obj["coordinates"][0], obj["coordinates"][1]

        payload = {"lat": float(lat), "lng": float(lng), "googleMapsUrl": f"https://maps.google.com/?q={lat},{lng}"} if lat is not None and lng is not None else (obj or raw)
        text = json.dumps(payload)

        frappe.db.set_value("Company", row.name, {
            "geolocation_json": text,
            "custom_geolocation": text,
            "custom_geolocation_json": text,
        }, update_modified=False)
        updated += 1

    frappe.db.commit()
    return {"updated": updated}
