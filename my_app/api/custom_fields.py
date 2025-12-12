import frappe


JOB_CUSTOM_FIELDS = [
    {
        "fieldname": "custom_job_type",
        "label": "Job Type (Portal)",
        "fieldtype": "Data",
        "insert_after": "employment_type",
        "read_only": 0,
        "translatable": 1,
    },
    {
        "fieldname": "custom_salary_min",
        "label": "Minimum Salary (Portal)",
        "fieldtype": "Currency",
        "insert_after": "lower_range",
    },
    {
        "fieldname": "custom_salary_max",
        "label": "Maximum Salary (Portal)",
        "fieldtype": "Currency",
        "insert_after": "upper_range",
    },
    {
        "fieldname": "custom_salary_currency",
        "label": "Salary Currency (Portal)",
        "fieldtype": "Link",
        "options": "Currency",
        "insert_after": "currency",
    },
    {
        "fieldname": "custom_remote_option",
        "label": "Remote Option (Portal)",
        "fieldtype": "Data",
        "insert_after": "publish_salary_range",
    },
    {
        "fieldname": "custom_hybrid_option",
        "label": "Hybrid Option (Portal)",
        "fieldtype": "Data",
        "insert_after": "custom_remote_option",
    },
]

COMPANY_CUSTOM_FIELDS = [
    {
        "fieldname": "geolocation",
        "label": "Geolocation",
        "fieldtype": "Geolocation",
        "insert_after": "website",
    },
    {
        "fieldname": "geolocation_json",
        "label": "Geolocation JSON",
        "fieldtype": "Small Text",
        "insert_after": "geolocation",
    },
    {
        "fieldname": "custom_geolocation",
        "label": "Geolocation JSON (Portal)",
        "fieldtype": "Small Text",
        "insert_after": "geolocation_json",
    },
    {
        "fieldname": "custom_geolocation_json",
        "label": "Geolocation JSON (Alias)",
        "fieldtype": "Small Text",
        "insert_after": "custom_geolocation",
    },
]


def _ensure_fields(doctype: str, definitions: list[dict]) -> None:
    meta = frappe.get_meta(doctype)
    existing = {field.fieldname for field in meta.fields}
    for definition in definitions:
        if definition["fieldname"] in existing:
            continue
        if frappe.db.exists("Custom Field", {"dt": doctype, "fieldname": definition["fieldname"]}):
            continue
        field_def = {
            "doctype": "Custom Field",
            "dt": doctype,
            **definition,
        }
        frappe.get_doc(field_def).insert(ignore_permissions=True)


@frappe.whitelist()
def ensure_portal_fields() -> dict:
    """Create missing custom fields required by the front-end."""
    _ensure_fields("Job Opening", JOB_CUSTOM_FIELDS)
    _ensure_fields("Company", COMPANY_CUSTOM_FIELDS)
    frappe.db.commit()
    return {"status": "ok"}
