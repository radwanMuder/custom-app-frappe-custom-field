import frappe


@frappe.whitelist(allow_guest=True)
def get_session_state():
    """Return current session information without requiring authentication."""
    user = frappe.session.user

    if not user or user == "Guest":
        return {"authenticated": False, "user": None}

    user_doc = None
    try:
        user_doc = frappe.get_doc("User", user)
    except frappe.DoesNotExistError:
        user_doc = None

    payload = {
        "authenticated": True,
        "user": {
            "name": user,
        },
    }

    if user_doc:
        payload["user"].update(
            {
                "full_name": user_doc.full_name,
                "email": user_doc.email,
                "user_image": user_doc.user_image,
                "language": getattr(user_doc, "language", None),
                "time_zone": getattr(user_doc, "time_zone", None),
                "roles": [role.role for role in getattr(user_doc, "roles", [])],
            }
        )

    return payload
