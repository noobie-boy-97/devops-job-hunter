"""Mandatory filters deciding whether a job appears in the main results / gets notified."""
from __future__ import annotations

import re

from storage.models import Classification, Job

EXCLUDED_TYPE_PATTERNS = {
    "internship": re.compile(r"\b(?:intern|internship|trainee)\b", re.I),
    "unpaid": re.compile(r"\bunpaid\b", re.I),
    "freelance-only bidding": re.compile(r"\b(?:bid on|upwork|fiverr)\b", re.I),
}


FREELANCE_OK = {Classification.EMAIL_APPLICATION_CONFIRMED.value, Classification.LINKEDIN_DIRECT_APPLICATION.value,
                Classification.EMAIL_CONTACT_FOUND_NOT_APPLICATION_CONFIRMED.value, Classification.NO_EMAIL_FOUND.value}


def primary_decision(job: Job, search_config: dict | None = None) -> tuple[bool, list[str]]:
    cfg = search_config or {}
    reasons = []
    if job.engagement == "freelance":
        # freelance: email OR LinkedIn DM OR WhatsApp, but never Easy Apply / ATS-only / expired
        if job.classification not in FREELANCE_OK:
            reasons.append(f"classification {job.classification}")
        if not (job.contact or {}).get("method"):
            reasons.append("no contact method (email, LinkedIn DM or WhatsApp) in the post")
    else:
        if job.classification != Classification.EMAIL_APPLICATION_CONFIRMED.value:
            reasons.append(f"classification {job.classification}")
        if not job.recruiter_email:
            reasons.append("no verified recruiter email")
        if not job.evidence.get("excerpt"):
            reasons.append("no saved evidence sentence")
    min_score = cfg.get("min_match_score", 60)
    if job.match.get("score", 0) < min_score:
        reasons.append(f"match score {job.match.get('score', 0)} < {min_score}")
    blocked = {c.lower() for c in cfg.get("blocked_companies", [])}
    if job.company and job.company.lower() in blocked:
        reasons.append("company is blocked in config")
    excluded = {e.lower() for e in cfg.get("excluded_job_types", [])}
    for name, rx in EXCLUDED_TYPE_PATTERNS.items():
        if name in excluded and rx.search(job.title or ""):
            reasons.append(f"excluded job type: {name}")
    return (not reasons), reasons


# ---------------------------------------------------------------- apply-link jobs (job boards, no email)
# Kishan asked (27 Dec) for jobs from every source, not only LinkedIn email posts. Board jobs almost never
# give an email, so good matches open to India / worldwide are listed separately with their apply link.
APPLY_LINK_CLASSES = {Classification.EXTERNAL_ATS_ONLY.value, Classification.NO_EMAIL_FOUND.value}
_OPEN_TO_INDIA = re.compile(r"\b(india|bengaluru|bangalore|hyderabad|pune|chennai|mumbai|gurgaon|gurugram|noida|delhi|"
                            r"kolkata|ahmedabad|jaipur|asia|apac|worldwide|anywhere|global|emea\s*&\s*apac)\b", re.I)


def apply_link_decision(job: Job, min_score: int = 70) -> bool:
    if job.engagement == "freelance" or (job.source or "").startswith("linkedin"):
        return False
    if job.classification not in APPLY_LINK_CLASSES or job.match.get("score", 0) < min_score:
        return False
    if not (job.original_url or "").startswith("https://"):
        return False
    return bool(_OPEN_TO_INDIA.search(job.location or ""))
