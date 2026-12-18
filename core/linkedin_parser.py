"""LinkedIn Connections.csv / TSV parser with preamble stripping, mojibake repair,
company normalization, and 1st-degree contact classification.
"""

from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from typing import Any, Dict, List, Tuple


COMPANY_REBRANDS: Dict[str, Tuple[str, str]] = {
    "micro focus": ("OpenText", "OpenText acquired Micro Focus in 2023"),
    "comcast spotlight": ("Comcast Advertising / Effectv", "Comcast Spotlight rebranded to Effectv / Comcast Advertising"),
    "facebook": ("Meta", "Facebook rebranded to Meta"),
    "twitter": ("X", "Twitter rebranded to X"),
    "square": ("Block", "Square rebranded corporate parent to Block"),
    "g suite": ("Google", "Google Cloud / Workspace"),
    "aws": ("Amazon", "Amazon Web Services"),
    "amazon web services": ("Amazon", "Amazon Web Services"),
    "amazon web services (aws)": ("Amazon", "Amazon Web Services"),
}

AGENCY_KEYWORDS = [
    "staffing", "executive search", "search firm", "recruiting group", "recruiting partners",
    "recruitment", "talent partner", "headhunt", "andiamo", "jobot", "insight global",
    "nesco", "incendia", "humans doing", "astrica", "nclusion", "cyberjin", "power-4",
    "distinct north america", "contract recruiter", "self-employed", "independent recruiter",
    "best technical", "the beach", "cordova", "vista staffing", "hawthorne executive",
    "spot on talent", "searchworks", "balance staffing", "media staffing", "media recruiting",
    "executive levels", "randstad", "robert half", "kforce", "aerotek", "tek systems",
    "teksystems", "korn ferry", "heidrick", "spencer stuart", "russell reynolds", "egon zehnder",
]

RECRUITER_TITLE_KEYWORDS = [
    "recruiter", "recruiting", "talent acquisition", "talent partner", "sourcer",
    "recruitment", "staffing", "executive search", "people partner",
]

HIRING_LEADER_KEYWORDS = [
    "vp", "vice president", "svp", "evp", "chief", "cro", "cmo", "cto", "coo", "ceo",
    "head of", "director", "senior director", "manager", "group manager", "founder", "partner",
]


def clean_mojibake(text: str) -> str:
    s = str(text or "")
    s = s.replace("üá∫üá∏", "🇺🇸").replace("‚òÅÔ∏è", "☁️")
    s = s.replace("â€™", "'").replace("â€“", "–").replace("â€”", "—")
    return re.sub(r"\s+", " ", s).strip()


def clean_first_name(first: str) -> str:
    s = re.sub(r"\s*\(.*?\)\s*", " ", first or "")
    s = re.sub(r",.*$", "", s).strip()
    return s.split()[0] if s else "there"


def normalize_company_key(company: str) -> str:
    c = clean_mojibake(company).lower()
    # Strip common legal suffixes for grouping
    c = re.sub(r"\b(inc\.?|llc\.?|ltd\.?|corp\.?|corporation|company|co\.?|plc|group|holdings?)\b", "", c)
    c = re.sub(r"[^a-z0-9]+", " ", c).strip()
    return c


def classify_contact(company: str, position: str) -> Tuple[str, int, str]:
    """Returns (contact_type, warm_weight, note)."""
    combo = f"{company} {position}".lower()
    pos_low = position.lower()

    # Catch non-talent "recruitment" false positives (e.g. university student enrollment)
    if any(k in pos_low for k in ["student recruitment", "enrollment", "admissions"]):
        return "other", 1, "University student enrollment/admissions (not corporate hiring)"

    if any(kw in combo for kw in AGENCY_KEYWORDS):
        return "agency", 3, "External recruiting / executive search firm"

    if any(kw in pos_low for kw in RECRUITER_TITLE_KEYWORDS):
        return "recruiter", 10, "In-house recruiter / talent acquisition"

    if any(re.search(rf"\b{re.escape(kw)}\b", pos_low) for kw in HIRING_LEADER_KEYWORDS):
        return "hiring_leader", 8, "Hiring leader / executive (strong referral or hiring manager path)"

    return "peer", 5, "1st-degree employee (internal referral path)"


def _find_header_index(lines: List[str]) -> Tuple[int, str]:
    """Handles real LinkedIn Connections.csv exports that start with a 3-line Notes preamble."""
    for i, line in enumerate(lines[:15]):
        low = line.lower()
        if ("first name" in low or "full name" in low or "name" in low) and (
            "company" in low or "position" in low or "url" in low
        ):
            delimiter = "\t" if "\t" in line else ","
            return i, delimiter
    delimiter = "\t" if lines and "\t" in lines[0] else ","
    return 0, delimiter


def parse_linkedin_csv(raw_text: str) -> Dict[str, Any]:
    text = raw_text.lstrip("\ufeff").strip()
    lines = text.splitlines()
    if len(lines) < 2:
        raise ValueError("CSV/TSV must include a header row and at least one contact row.")

    header_idx, delimiter = _find_header_index(lines)
    body_text = "\n".join(lines[header_idx:])

    reader = csv.reader(io.StringIO(body_text), delimiter=delimiter)
    rows = [r for r in reader if any(cell.strip() for cell in r)]
    if len(rows) < 2:
        raise ValueError("No contact rows found after the header row.")

    headers = [h.strip().lower() for h in rows[0]]

    def find_col(*needles: str) -> int:
        for idx, h in enumerate(headers):
            if any(n in h for n in needles):
                return idx
        return -1

    idx_first = find_col("first name", "first")
    idx_last = find_col("last name", "last")
    idx_name = find_col("full name", "recruiter", "name") if idx_first == -1 else -1
    idx_url = find_col("url", "linkedin", "profile")
    idx_email = find_col("email")
    idx_company = find_col("company", "organization", "employer")
    idx_pos = find_col("position", "title", "role")
    idx_connected = find_col("connected on", "connected")

    if idx_company == -1 and idx_pos == -1:
        raise ValueError("Could not find Company or Position columns. Expected LinkedIn Connections.csv format.")

    contacts: List[Dict[str, Any]] = []
    company_groups: Dict[str, Dict[str, Any]] = {}
    rebrand_notes: List[str] = []

    for row_num, cols in enumerate(rows[1:], start=1):
        def cell(i: int) -> str:
            return clean_mojibake(cols[i]) if 0 <= i < len(cols) else ""

        first = cell(idx_first)
        last = cell(idx_last)
        full_name = cell(idx_name) if idx_name >= 0 else f"{first} {last}".strip()
        if not full_name:
            continue
        company_raw = cell(idx_company)
        position = cell(idx_pos)
        url = cell(idx_url)
        email = cell(idx_email)
        connected_on = cell(idx_connected)

        if not company_raw:
            continue

        # Normalize known rebrands/acquisitions
        company_display = company_raw
        rebrand_note = ""
        rebrand = COMPANY_REBRANDS.get(company_raw.lower())
        if rebrand:
            company_display, rebrand_note = rebrand
            if rebrand_note not in rebrand_notes:
                rebrand_notes.append(rebrand_note)

        company_key = normalize_company_key(company_display) or company_display.lower()
        contact_type, weight, type_note = classify_contact(company_display, position)

        contact = {
            "id": f"c-{row_num:04d}",
            "firstName": clean_first_name(first or full_name),
            "name": full_name,
            "linkedinUrl": url,
            "email": email,
            "company": company_display,
            "rawCompany": company_raw,
            "companyKey": company_key,
            "position": position,
            "connectedOn": connected_on,
            "contactType": contact_type,
            "warmWeight": weight,
            "typeNote": rebrand_note or type_note,
        }
        contacts.append(contact)

        if company_key not in company_groups:
            company_groups[company_key] = {
                "companyKey": company_key,
                "companyName": company_display,
                "isAgency": contact_type == "agency",
                "contacts": [],
                "recruiterCount": 0,
                "leaderCount": 0,
                "peerCount": 0,
                "totalContacts": 0,
                "warmScore": 0,
                "rebrandNote": rebrand_note,
            }
        grp = company_groups[company_key]
        grp["contacts"].append(contact)
        grp["totalContacts"] += 1
        if contact_type == "recruiter":
            grp["recruiterCount"] += 1
        elif contact_type == "hiring_leader":
            grp["leaderCount"] += 1
        elif contact_type == "peer":
            grp["peerCount"] += 1
        if contact_type != "agency":
            grp["isAgency"] = False
        grp["warmScore"] += weight

    companies = list(company_groups.values())
    # Sort: non-agency companies with recruiters/leaders first, then by warmScore & contact count
    companies.sort(
        key=lambda g: (
            1 if g["isAgency"] else 0,
            -g["recruiterCount"],
            -g["leaderCount"],
            -g["warmScore"],
            g["companyName"].lower(),
        )
    )

    type_counts = defaultdict(int)
    for c in contacts:
        type_counts[c["contactType"]] += 1

    return {
        "totalContacts": len(contacts),
        "totalCompanies": len(companies),
        "employerCompanies": sum(1 for c in companies if not c["isAgency"]),
        "agencyCompanies": sum(1 for c in companies if c["isAgency"]),
        "contactTypeCounts": dict(type_counts),
        "rebrandNotes": rebrand_notes,
        "contacts": contacts,
        "companies": companies,
    }
