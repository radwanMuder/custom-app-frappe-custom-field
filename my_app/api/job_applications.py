import frappe

ALLOWED_STATUS = [''???'', ''??'', ''?????'', ''????'', ''?????'']
STATUS_FALLBACKS = {
    'submitted': '???',
    'applied': '???',
    'open': '???',
    'pending': '????',
    'awaiting': '????',
    'hold': '????',
    'responded': '??',
    'answered': '??',
    'accepted': '?????',
    'hired': '?????',
    'offer': '?????',
    'rejected': '?????',
    'closed': '?????',
    'cancelled': '?????',
}


def _normalize_status(value):
    if not value:
        return ALLOWED_STATUS[0]
    normalized = frappe.utils.cstr(value).strip().lower()
    mapped = STATUS_FALLBACKS.get(normalized) or STATUS_FALLBACKS.get(normalized.replace(' ', '_'))
    if mapped:
        return mapped
    if value in ALLOWED_STATUS:
        return value
    return ALLOWED_STATUS[0]


@frappe.whitelist()
def submit(job_id, applicant_name=None, email=None, cover_letter=None, notes=None, status=None, user_id=None, company_id=None):
    if frappe.session.user == 'Guest':
        frappe.throw('Please log in to apply', frappe.PermissionError)

    user = frappe.get_doc('User', frappe.session.user)
    email = email or user.email or f"{user.name}@pending.local"
    applicant_name = applicant_name or user.full_name or user.first_name or user.name

    doc = frappe.new_doc('Job Applicant')
    doc.applicant_name = applicant_name
    doc.email_id = email
    doc.status = _normalize_status(status)
    doc.cover_letter = cover_letter or ''
    doc.notes = notes or ''

    if job_id and frappe.db.exists('Job Opening', job_id):
        doc.job_opening = job_id
        doc.job_title = job_id
    else:
        doc.job_title = job_id

    if user_id:
        doc.custom_user_id = user_id
    if company_id:
        doc.custom_company = company_id

    doc.insert(ignore_permissions=True)
    frappe.db.commit()

    return {
        'name': doc.name,
        'status': doc.status,
        'job_opening': doc.job_opening,
        'job_title': doc.job_title,
        'cover_letter': doc.cover_letter,
        'notes': doc.notes,
        'creation': doc.creation,
        'custom_user_id': doc.get('custom_user_id'),
        'email_id': doc.email_id,
    }
