from __future__ import annotations

import json
import frappe


WORKSPACE_LABEL = "Company Dashboard"


def _workspace_content() -> str:
    """Return minimal workspace blocks JSON (as string) with useful shortcuts."""
    blocks = [
        {"id": "hdr-1", "type": "header", "data": {"text": "<span class=\"h4\"><b>Company Dashboard</b></span>", "col": 12}},
        {"id": "sc-1", "type": "shortcut", "data": {"shortcut_name": "Company", "col": 3}},
        {"id": "sc-2", "type": "shortcut", "data": {"shortcut_name": "Employee", "col": 3}},
        {"id": "sc-3", "type": "shortcut", "data": {"shortcut_name": "Job Opening", "col": 3}},
        {"id": "sc-4", "type": "shortcut", "data": {"shortcut_name": "Job Applicant", "col": 3}},
        {"id": "sc-5", "type": "shortcut", "data": {"shortcut_name": "Department", "col": 3}},
        {"id": "sc-6", "type": "shortcut", "data": {"shortcut_name": "Attendance", "col": 3}},
        {"id": "sc-7", "type": "shortcut", "data": {"shortcut_name": "Leave Application", "col": 3}},
        {"id": "sc-8", "type": "shortcut", "data": {"shortcut_name": "Project", "col": 3}},
    ]
    return json.dumps(blocks)


def ensure_company_workspace() -> str:
    """Create or fix the Company Dashboard workspace with visible content.

    Ensures content blocks and matching shortcuts child rows exist
    so the blocks render on the page.
    """
    shortcuts = [
        {"label": "Company", "type": "DocType", "link_to": "Company"},
        {"label": "Employee", "type": "DocType", "link_to": "Employee"},
        {"label": "Job Opening", "type": "DocType", "link_to": "Job Opening"},
        {"label": "Job Applicant", "type": "DocType", "link_to": "Job Applicant"},
        {"label": "Department", "type": "DocType", "link_to": "Department"},
        {"label": "Attendance", "type": "DocType", "link_to": "Attendance"},
        {"label": "Leave Application", "type": "DocType", "link_to": "Leave Application"},
        {"label": "Project", "type": "DocType", "link_to": "Project"},
    ]

    if not frappe.db.exists("Workspace", WORKSPACE_LABEL):
        doc = frappe.get_doc(
            {
                "doctype": "Workspace",
                "title": WORKSPACE_LABEL,
                "label": WORKSPACE_LABEL,
                "icon": "briefcase",
                "content": _workspace_content(),
                "is_hidden": 0,
                "hide_custom": 0,
                "public": 1,
                "for_user": "",
                "links": [],
                "charts": [],
                "custom_blocks": [],
                "shortcuts": shortcuts,
            }
        )
        doc.insert(ignore_permissions=True)
        frappe.db.commit()
    else:
        # Ensure existing workspace has content and shortcuts
        ws = frappe.get_doc("Workspace", WORKSPACE_LABEL)
        changed = False
        if not ws.content:
            ws.content = _workspace_content()
            changed = True
        if not getattr(ws, "shortcuts", None):
            ws.set("shortcuts", shortcuts)
            changed = True
        if changed:
            ws.save(ignore_permissions=True)
            frappe.db.commit()

    return WORKSPACE_LABEL


def _get_employee_company(user: str) -> str | None:
    emp = frappe.db.get_value(
        "Employee",
        {"user_id": user},
        ["company"],
        as_dict=True,
    )
    return emp.company if emp and emp.company else None


def on_session_creation(login_manager):
    """Hook called after successful login/session creation.

    - If user is an Employee, set their default Company and default Workspace.
    - Ensure the Company Dashboard workspace exists.
    """
    user = frappe.session.user
    if not user or user == "Guest":
        return

    # Ensure dashboard exists
    ws_label = ensure_company_workspace()

    # If user is linked to an Employee, set defaults
    company = _get_employee_company(user)
    try:
        if company:
            # Set user default for company (affects filters across desk)
            frappe.defaults.set_user_default("company", company)

        # Set default workspace for this user
        # Do so if empty or different
        current_ws = frappe.db.get_value("User", user, "default_workspace")
        if current_ws != ws_label:
            frappe.db.set_value("User", user, "default_workspace", ws_label)
            frappe.db.commit()
    except Exception:
        # Avoid blocking login; log and continue
        frappe.log_error(frappe.get_traceback(), "on_session_creation: set defaults failed")
