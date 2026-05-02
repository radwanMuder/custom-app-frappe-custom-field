from __future__ import annotations

import base64
from typing import Dict, Iterable, List, Optional, Set

import frappe
from frappe import _
from frappe.utils import get_url
from frappe.utils.data import cint
from frappe.utils.file_manager import save_file


ERP_STATUS_TO_NORMALIZED = {
    "Open": "submitted",
    "Pending": "submitted",
    "Replied": "reviewed",
    "Shortlisted": "reviewed",
    "Interview Scheduled": "interview",
    "Selected": "offer",
    "Accepted": "offer",
    "Offer": "offer",
    "Rejected": "rejected",
    "Withdrawn": "withdrawn",
}

NORMALIZED_TO_ERP_STATUS = {
    "submitted": "Open",
    "reviewed": "Replied",
    "interview": "Interview Scheduled",
    "offer": "Accepted",
    "rejected": "Rejected",
    "withdrawn": "Withdrawn",
}

EMPLOYER_ROLES = {
    "employer",
    "hr manager",
    "hr user",
    "recruiter",
    "system manager",
    "administrator",
}


@frappe.whitelist(allow_guest=True)
def get_public_stats():
    """Return public stats for total job applications.

    - If `applications_total_override` is set in site config, returns it.
    - Otherwise, tries common DocType names and returns their count.
    - Falls back to 0 if none found.
    """
    # Optional site override, e.g. in site_config.json
    try:
        override = getattr(frappe.local, "conf", {}).get("applications_total_override")
    except Exception:  # noqa: BLE001
        override = None

    if isinstance(override, int) and override >= 0:
        return {"total": override}

    candidates = ["Job Application", "Job Applicant"]
    for doctype in candidates:
        try:
            count = frappe.db.count(doctype)
            if isinstance(count, int) and count >= 0:
                return {"total": count}
        except Exception:  # noqa: BLE001
            continue
    return {"total": 0}


def _normalize_status(value: Optional[str]) -> str:
    if not value:
        return "submitted"
    return ERP_STATUS_TO_NORMALIZED.get(value, value.lower())


def _is_employer(user: str) -> bool:
    roles: Set[str] = {role.lower() for role in frappe.get_roles(user)}
    return any(role in EMPLOYER_ROLES for role in roles)


def _set_if_field(doc, fieldname: str, value) -> None:
    if value in (None, "", []):
        return
    if doc.meta.has_field(fieldname):
        doc.set(fieldname, value)


def _decode_resume(resume: Optional[Dict]) -> Optional[Dict]:
    if not resume:
        return None
    if isinstance(resume, str):
        try:
            resume = frappe.parse_json(resume)
        except Exception:  # noqa: BLE001
            return None
    if not isinstance(resume, dict):
        return None

    file_name = resume.get("filename") or resume.get("file_name")
    data = resume.get("data")
    if not file_name or not data:
        return None

    if isinstance(data, str) and "," in data:
        data = data.split(",", 1)[1]

    try:
        file_bytes = base64.b64decode(data)
    except Exception:  # noqa: BLE001
        return None

    return {"file_name": file_name, "content": file_bytes}


def _collect_attachments(applicant_name: str) -> List[Dict]:
    attachments = frappe.get_all(
        "File",
        filters={
            "attached_to_doctype": "Job Applicant",
            "attached_to_name": applicant_name,
        },
        fields=["name", "file_name", "file_url", "is_private"],
        order_by="creation asc",
    )
    results = []
    for entry in attachments:
        results.append(
            {
                "id": entry.name,
                "fileName": entry.file_name,
                "fileUrl": get_url(entry.file_url) if entry.file_url else "",
                "isPrivate": bool(cint(entry.is_private)),
            }
        )
    return results


def _get_job_details(job_ids: Iterable[str]) -> Dict[str, Dict]:
    job_ids = [job_id for job_id in job_ids if job_id]
    if not job_ids:
        return {}

    unique_ids = list(dict.fromkeys(job_ids))
    jobs = frappe.get_all(
        "Job Opening",
        filters={"name": ["in", unique_ids]},
        fields=["name", "job_title", "designation", "company", "location"],
    )
    return {job.name: job for job in jobs}


def _get_company_details(company_ids: Iterable[str]) -> Dict[str, Dict]:
    company_ids = [company_id for company_id in company_ids if company_id]
    if not company_ids:
        return {}

    unique_ids = list(dict.fromkeys(company_ids))
    companies = frappe.get_all(
        "Company",
        filters={"name": ["in", unique_ids]},
        fields=["name", "company_name", "custom_primary_location", "geolocation", "website"],
    )
    return {company.name: company for company in companies}


def _serialize_geolocation(raw) -> Optional[Dict]:
    if not raw:
        return None
    if isinstance(raw, str):
        try:
            raw = frappe.parse_json(raw)
        except Exception:  # noqa: BLE001
            return None

    if isinstance(raw, dict):
        lat = raw.get("lat")
        lng = raw.get("lng")
        if lat is None and isinstance(raw.get("coordinates"), list):
            coords = raw["coordinates"]
            if len(coords) >= 2:
                lat, lng = coords[0], coords[1]
        if lat is None or lng is None:
            return None
        return {
            "lat": float(lat),
            "lng": float(lng),
            "googleMapsUrl": f"https://maps.google.com/?q={lat},{lng}",
        }
    return None


def _serialize_application(record, job_lookup: Dict[str, Dict], company_lookup: Dict[str, Dict]) -> Dict:
    job_identifier = (
        record.get("job_opening")
        or record.get("job_name")
        or record.get("job_title")
    )
    job_info = job_lookup.get(job_identifier) if job_lookup else None

    company_identifier = (
        record.get("company")
        or record.get("custom_company")
        or (job_info.company if job_info else None)
    )
    company_info = company_lookup.get(company_identifier) if company_lookup else None

    resume_url = (
        record.get("resume_attachment")
        or record.get("resume_attachment_link")
        or record.get("resume_link")
        or ""
    )
    resume_absolute_url = get_url(resume_url) if resume_url else ""
    attachments = _collect_attachments(record.name)

    resume_entry = None
    if resume_absolute_url:
        resume_entry = next(
            (item for item in attachments if item["fileUrl"] == resume_absolute_url),
            None,
        )

    return {
        "id": record.name,
        "jobId": job_identifier or "",
        "jobTitle": (
            record.get("custom_job_title_display")
            or (job_info.job_title if job_info else None)
            or record.get("job_title")
            or ""
        ),
        "companyId": company_identifier or "",
        "companyName": (
            (company_info.company_name or company_info.name)
            if company_info
            else (record.get("custom_company") or record.get("company") or "")
        ),
        "status": _normalize_status(record.status),
        "rawStatus": record.status,
        "appliedAt": record.creation.isoformat() if hasattr(record.creation, "isoformat") else str(record.creation),
        "coverLetter": record.cover_letter or "",
        "notes": record.notes or "",
        "linkedinUrl": record.get("linkedin_profile") or "",
        "websiteUrl": getattr(record, "applicant_website", None) or "",
        "phone": record.phone_number or "",
        "email": record.email_id or "",
        "attachments": attachments,
        "resume": resume_entry
        or (
            {
                "id": None,
                "fileName": "",
                "fileUrl": resume_absolute_url,
                "isPrivate": True,
            }
            if resume_absolute_url
            else None
        ),
        "job": {
            "id": job_identifier or "",
            "title": (
                record.get("custom_job_title_display")
                or (job_info.job_title if job_info else None)
                or record.get("job_title")
                or ""
            ),
            "designation": job_info.designation if job_info else (record.get("designation") or ""),
            "company": {
                "id": company_identifier or "",
                "name": (
                    (company_info.company_name or company_info.name)
                    if company_info
                    else (record.get("custom_company") or record.get("company") or "")
                ),
                "location": (
                    company_info.custom_primary_location
                    if company_info and company_info.custom_primary_location
                    else (job_info.location if job_info else "")
                ),
                "website": company_info.website if company_info else "",
                "geolocation": _serialize_geolocation(company_info.geolocation) if company_info else None,
            }
            if (job_info or company_info or job_identifier)
            else None,
        },
    }


def _prepare_filters(user: str, status: Optional[str], company_id: Optional[str]) -> Dict:
    filters: Dict = {}
    if status:
        normalized = status.lower()
        if normalized in {"submitted", "pending"}:
            filters["status"] = ["in", ["Open", "Pending"]]
        else:
            filters["status"] = NORMALIZED_TO_ERP_STATUS.get(normalized, status)

    if _is_employer(user):
        company_field: Optional[str] = None
        if frappe.db.has_column("User", "custom_company"):
            company_field = "custom_company"
        elif frappe.db.has_column("User", "company"):
            company_field = "company"

        target_company = company_id
        if not target_company and company_field:
            target_company = frappe.db.get_value("User", user, company_field)

        if target_company:
            filters["custom_company"] = target_company
        return filters

    user_doc = frappe.get_doc("User", user)
    candidate_email = user_doc.email or user_doc.username or user_doc.name
    if not candidate_email:
        frappe.throw(_("Unable to determine user email for filtering applications"))
    filters["email_id"] = candidate_email
    return filters


@frappe.whitelist()
def list_applications(status: Optional[str] = None, company_id: Optional[str] = None) -> Dict:
    if frappe.session.user == "Guest":
        frappe.throw(_("You must be logged in to view applications"), frappe.PermissionError)

    filters = _prepare_filters(frappe.session.user, status, company_id)

    job_applicant_meta = frappe.get_meta("Job Applicant")
    base_fields = [
        "name",
        "applicant_name",
        "email_id",
        "phone_number",
        "status",
        "notes",
        "cover_letter",
        "resume_attachment",
        "creation",
    ]
    optional_fields = [
        "job_title",
        "custom_job_title_display",
        "designation",
        "custom_company",
        "job_opening",
        "job_name",
        "resume_attachment_link",
        "resume_link",
        "linkedin_profile",
        "applicant_website",
    ]
    fields = [
        field
        for field in base_fields + optional_fields
        if field in {"name", "creation"} or job_applicant_meta.has_field(field)
    ]

    records = frappe.get_all(
        "Job Applicant",
        filters=filters,
        fields=fields,
        order_by="creation desc",
    )

    job_lookup = _get_job_details(
        [
            record.get("job_opening")
            or record.get("job_name")
            or record.get("job_title")
            for record in records
        ]
    )
    company_lookup = _get_company_details(
        [
            record.get("company")
            or record.get("custom_company")
            or job_lookup.get(
                record.get("job_opening") or record.get("job_name") or record.get("job_title"), {}
            ).get("company")
            for record in records
        ]
    )

    items = [
        _serialize_application(record, job_lookup, company_lookup)
        for record in records
    ]
    return {"items": items, "total": len(items)}


@frappe.whitelist()
def submit_application(
    job_id: str,
    cover_letter: Optional[str] = None,
    linkedin_url: Optional[str] = None,
    website_url: Optional[str] = None,
    resume: Optional[str] = None,
    notes: Optional[str] = None,
) -> Dict:
    if frappe.session.user == "Guest":
        frappe.throw(_("Please sign in before applying to a job"), frappe.PermissionError)

    job_id = (job_id or "").strip()
    if not job_id:
        frappe.throw(_("Job identifier is required"))

    if not frappe.db.exists("Job Opening", job_id):
        frappe.throw(_("Job Opening {0} was not found").format(job_id))

    job_doc = frappe.get_doc("Job Opening", job_id)
    user_doc = frappe.get_doc("User", frappe.session.user)

    applicant = frappe.new_doc("Job Applicant")

    _set_if_field(applicant, "applicant_name", user_doc.full_name or user_doc.first_name or user_doc.email)
    _set_if_field(applicant, "email_id", user_doc.email or user_doc.username or user_doc.name)
    _set_if_field(applicant, "phone_number", user_doc.phone)
    _set_if_field(applicant, "status", "Open")
    _set_if_field(applicant, "cover_letter", cover_letter)
    _set_if_field(applicant, "notes", notes)
    _set_if_field(applicant, "linkedin_profile", linkedin_url)
    _set_if_field(applicant, "applicant_website", website_url)
    _set_if_field(applicant, "designation", getattr(job_doc, "designation", None))
    _set_if_field(applicant, "company", getattr(job_doc, "company", None))
    _set_if_field(applicant, "custom_company", getattr(job_doc, "company", None))
    _set_if_field(applicant, "job_title", job_doc.name)
    _set_if_field(applicant, "custom_job_title_display", getattr(job_doc, "job_title", None))
    _set_if_field(applicant, "job_name", job_doc.name)
    _set_if_field(applicant, "job_opening", job_doc.name)

    applicant.insert(ignore_permissions=True)

    resume_payload = _decode_resume(resume)
    if resume_payload:
        file_doc = save_file(
            resume_payload["file_name"],
            resume_payload["content"],
            "Job Applicant",
            applicant.name,
            is_private=1,
        )
        _set_if_field(applicant, "resume_attachment", file_doc.file_url)
        _set_if_field(applicant, "resume_attachment_link", file_doc.file_url)
        applicant.db_update()

    applicant.reload()

    job_lookup = _get_job_details([job_doc.name])
    company_lookup = _get_company_details([job_doc.company])

    return _serialize_application(applicant, job_lookup, company_lookup)


@frappe.whitelist()
def update_application_status(application_id: str, status: str) -> Dict:
    if frappe.session.user == "Guest":
        frappe.throw(_("You must be logged in to update application status"), frappe.PermissionError)

    if not _is_employer(frappe.session.user):
        frappe.throw(_("You do not have permission to update applications"), frappe.PermissionError)

    application_id = (application_id or "").strip()
    status = (status or "").strip().lower()
    if not application_id or not status:
        frappe.throw(_("Application id and status are required"))

    erp_status = NORMALIZED_TO_ERP_STATUS.get(status, None)
    if not erp_status:
        frappe.throw(_("Unsupported status: {0}").format(status))

    doc = frappe.get_doc("Job Applicant", application_id)
    _set_if_field(doc, "status", erp_status)
    doc.save(ignore_permissions=True)
    doc.reload()

    job_reference = (
        doc.get("job_opening")
        or doc.get("job_name")
        or doc.get("job_title")
    )
    job_lookup = _get_job_details([job_reference])
    company_lookup = _get_company_details(
        [
            doc.get("company")
            or doc.get("custom_company")
            or job_lookup.get(job_reference, {}).get("company")
        ]
    )

    return _serialize_application(doc, job_lookup, company_lookup)
