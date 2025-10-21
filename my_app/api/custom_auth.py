import frappe
from frappe.utils.password import update_password


def _resolve_role(requested_role: str) -> str:
    """Return a role that exists so the user insert does not fail."""
    fallback_roles = [
        requested_role,
        "Website User",
        "Customer",
        "Subscriber",
    ]

    for role_name in fallback_roles:
        if role_name and frappe.db.exists("Role", role_name):
            return role_name

    return "Guest"


@frappe.whitelist(allow_guest=True)
def signup_with_password(email, full_name, password, role="Website User"):
    if frappe.db.exists("User", email):
        frappe.throw("User already exists")

    safe_role = _resolve_role(role)
    safe_full_name = (full_name or "").strip() or email.split("@")[0]

    user = frappe.get_doc(
        {
            "doctype": "User",
            "email": email,
            "first_name": safe_full_name,
            "full_name": safe_full_name,
            "send_welcome_email": 0,
            "user_type": "Website User",
            "roles": [{"role": safe_role}],
            "enabled": 1,
        }
    )
    user.insert(ignore_permissions=True)

    update_password(user.name, password)
    frappe.db.commit()

    return {"message": "Account created", "user": user.name, "role": safe_role}
