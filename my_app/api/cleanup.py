from __future__ import annotations

import frappe


def _unset_default_workspace_for_users(workspace_names: list[str], user: str | None = None) -> int:
    total = 0
    for ws in workspace_names:
        filters = {"default_workspace": ws}
        if user:
            filters["name"] = user
        for u in frappe.get_all("User", filters=filters, pluck="name"):
            frappe.db.set_value("User", u, "default_workspace", "")
            total += 1
    return total


def remove_company_dashboard(user: str | None = None) -> dict:
    """Remove Company workspaces and related blocks from DB.

    - Unset default_workspace for affected users (optionally a specific user)
    - Delete Workspace(s): "Company Dashboard", "Company Workspace"
    - Delete Custom HTML Block: "Company Dashboard Block"
    """
    workspaces = ["Company Dashboard", "Company Workspace"]
    block = "Company Dashboard Block"

    unset_count = _unset_default_workspace_for_users(workspaces, user)

    for ws in workspaces:
        if frappe.db.exists("Workspace", ws):
            frappe.delete_doc("Workspace", ws, ignore_permissions=True, force=1)

    if frappe.db.exists("Custom HTML Block", block):
        frappe.delete_doc("Custom HTML Block", block, ignore_permissions=True, force=1)

    frappe.db.commit()
    return {"removed_workspaces": workspaces, "removed_block": True, "unset_users": unset_count}
