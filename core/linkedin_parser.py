"""Universal 1st-degree contacts parser supporting:
1. LinkedIn Connections.csv / TSV (both full pre-Dec-21 AND graceful stripped post-Dec-21 exports)
2. Google Contacts CSV (Organization Name / Title + corporate email domain extraction)
3. Outlook / Microsoft 365 Contacts CSV
4. Apple Contacts / iPhone vCard (.vcf)
5. Quick-Add plain-text company & contact lists
"""

from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

from core.security import sanitize_http_url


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

PERSONAL_EMAIL_DOMAINS = {
    "gmail.com", "googlemail.com", "yahoo.com", "ymail.com", "icloud.com", "me.com", "mac.com",
    "outlook.com", "hotmail.com", "live.com", "msn.com", "aol.com", "protonmail.com", "proton.me",
    "pm.me", "comcast.net", "verizon.net", "att.net", "sbcglobal.net", "cox.net", "charter.net",
    "earthlink.net", "fastmail.com", "hey.com", "zoho.com", "gmx.com", "mail.com", "qq.com",
    "naver.com", "btinternet.com", "sky.com", "shaw.ca", "rogers.com", "bell.net", "optusnet.com.au",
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
    c = re.sub(r"\b(inc\.?|llc\.?|ltd\.?|corp\.?|corporation|company|co\.?|plc|group|holdings?)\b", "", c)
    c = re.sub(r"[^a-z0-9]+", " ", c).strip()
    return c


def company_from_email(email: str) -> str:
    """Derive a clean company name from a corporate work email (skipping consumer webmail)."""
    em = (email or "").strip().lower()
    if "@" not in em:
        return ""
    domain = em.split("@", 1)[1].strip(" >;")
    if not domain or domain in PERSONAL_EMAIL_DOMAINS:
        return ""
    # Skip .edu / .gov personal/school generic subdomains when clearly non-company
    parts = domain.split(".")
    if len(parts) < 2:
        return ""
    # Handle co.uk / com.au
    root = parts[-3] if len(parts) >= 3 and parts[-2] in ("co", "com", "org", "net") else parts[-2]
    root = re.sub(r"[^a-z0-9\-]+", "", root)
    if len(root) < 2 or root in ("mail", "email", "inbox", "noreply", "postmaster"):
        return ""
    return root.replace("-", " ").title()


def classify_contact(company: str, position: str) -> Tuple[str, int, str]:
    """Returns (contact_type, warm_weight, note)."""
    combo = f"{company} {position}".lower()
    pos_low = (position or "").lower()

    if any(k in pos_low for k in ["student recruitment", "enrollment", "admissions"]):
        return "other", 1, "University student enrollment/admissions (not corporate hiring)"

    if any(kw in combo for kw in AGENCY_KEYWORDS):
        return "agency", 3, "External recruiting / executive search firm"

    if any(kw in pos_low for kw in RECRUITER_TITLE_KEYWORDS):
        return "recruiter", 10, "In-house recruiter / talent acquisition"

    if any(re.search(rf"\b{re.escape(kw)}\b", pos_low) for kw in HIRING_LEADER_KEYWORDS):
        return "hiring_leader", 8, "Hiring leader / executive (strong referral or hiring manager path)"

    return "peer", 5, "1st-degree contact (internal referral path)"


def _finalize_network(
    raw_entries: List[Dict[str, str]],
    source_format: str = "linkedin_csv",
    unmapped_contacts: Optional[List[Dict[str, Any]]] = None,
    is_stripped_linkedin: bool = False,
) -> Dict[str, Any]:
    contacts: List[Dict[str, Any]] = []
    company_groups: Dict[str, Dict[str, Any]] = {}
    rebrand_notes: List[str] = []

    for row_num, entry in enumerate(raw_entries, start=1):
        full_name = clean_mojibake(entry.get("name", ""))
        company_raw = clean_mojibake(entry.get("company", ""))
        position = clean_mojibake(entry.get("position", ""))
        url = sanitize_http_url(clean_mojibake(entry.get("url", "")))
        email = clean_mojibake(entry.get("email", ""))
        connected_on = clean_mojibake(entry.get("connectedOn", ""))
        first = clean_mojibake(entry.get("first", ""))

        if not company_raw and email:
            company_raw = company_from_email(email)
        if not company_raw:
            continue

        company_display = company_raw
        rebrand_note = ""
        rebrand = COMPANY_REBRANDS.get(company_raw.lower())
        if rebrand:
            company_display, rebrand_note = rebrand
            if rebrand_note not in rebrand_notes:
                rebrand_notes.append(rebrand_note)

        company_key = normalize_company_key(company_display) or company_display.lower()

        if company_key not in company_groups:
            company_groups[company_key] = {
                "companyKey": company_key,
                "companyName": company_display,
                "isAgency": False,
                "contacts": [],
                "recruiterCount": 0,
                "leaderCount": 0,
                "peerCount": 0,
                "totalContacts": 0,
                "warmScore": 0,
                "rebrandNote": rebrand_note,
            }
        grp = company_groups[company_key]

        if full_name:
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
            grp["contacts"].append(contact)
            grp["totalContacts"] += 1
            if contact_type == "recruiter":
                grp["recruiterCount"] += 1
            elif contact_type == "hiring_leader":
                grp["leaderCount"] += 1
            elif contact_type == "peer":
                grp["peerCount"] += 1
            if contact_type == "agency" and grp["totalContacts"] == 1:
                grp["isAgency"] = True
            elif contact_type != "agency":
                grp["isAgency"] = False
            grp["warmScore"] += weight
        else:
            # Target company added without a specific contact name yet (Resume-Only / Quick-Add)
            grp["warmScore"] = max(grp["warmScore"], 1)

    companies = list(company_groups.values())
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
        "sourceFormat": source_format,
        "isStrippedLinkedIn": is_stripped_linkedin,
        "unmappedContacts": (unmapped_contacts or [])[:250],
        "totalContacts": len(contacts),
        "totalCompanies": len(companies),
        "employerCompanies": sum(1 for c in companies if not c["isAgency"]),
        "agencyCompanies": sum(1 for c in companies if c["isAgency"]),
        "contactTypeCounts": dict(type_counts),
        "rebrandNotes": rebrand_notes,
        "contacts": contacts,
        "companies": companies,
    }


def parse_vcard_vcf(raw_text: str) -> Dict[str, Any]:
    """Parses Apple Contacts / iPhone / Outlook .vcf vCard exports."""
    # Unfold folded vCard continuation lines (CRLF/LF followed by space or tab)
    unfolded = re.sub(r"\r?\n[ \t]", "", raw_text.lstrip("\ufeff"))
    blocks = re.split(r"(?i)BEGIN:VCARD", unfolded)
    entries: List[Dict[str, str]] = []

    for block in blocks[1:]:
        fn, first, org, title, email, url = "", "", "", "", "", ""
        for raw_line in block.splitlines():
            line = raw_line.strip()
            if not line or line.upper() == "END:VCARD" or ":" not in line:
                continue
            prop, val = line.split(":", 1)
            prop_key = prop.split(";", 1)[0].upper()
            val = val.replace(r"\,", ",").replace(r"\;", ";").strip()
            if prop_key == "FN" and not fn:
                fn = val
            elif prop_key == "N" and not first:
                n_parts = val.split(";")
                if len(n_parts) >= 2 and n_parts[1].strip():
                    first = n_parts[1].strip()
                if not fn and len(n_parts) >= 2:
                    fn = f"{n_parts[1].strip()} {n_parts[0].strip()}".strip()
            elif prop_key == "ORG" and not org:
                org = val.split(";", 1)[0].strip()
            elif prop_key == "TITLE" and not title:
                title = val
            elif prop_key == "EMAIL":
                # Prefer corporate email over personal webmail if contact has multiple emails
                if not email or (company_from_email(val) and not company_from_email(email)):
                    email = val
            elif prop_key == "URL" and "linkedin.com" in val.lower():
                url = val

        company = org or company_from_email(email)
        if fn and company:
            entries.append({
                "name": fn,
                "first": first or fn,
                "company": company,
                "position": title,
                "email": email,
                "url": url,
                "connectedOn": "",
            })

    if not entries:
        raise ValueError("No contacts with a company name or work email were found in that vCard (.vcf) file.")
    return _finalize_network(entries, source_format="apple_vcard")


def _find_header_index(lines: List[str]) -> Tuple[int, str]:
    """Handles LinkedIn Notes preamble as well as Google/Outlook CSV headers."""
    for i, line in enumerate(lines[:15]):
        low = line.lower()
        if any(k in low for k in ["first name", "given name", "full name", "name"]) and any(
            k in low for k in ["company", "organization", "position", "title", "url", "e-mail", "email", "connected on"]
        ):
            delimiter = "\t" if "\t" in line else ","
            return i, delimiter
    delimiter = "\t" if lines and "\t" in lines[0] else ","
    return 0, delimiter


def parse_linkedin_csv(raw_text: str) -> Dict[str, Any]:
    """Parses LinkedIn (full OR post-Dec-21 stripped), Google Contacts, and Outlook CSV/TSV."""
    text = raw_text.lstrip("\ufeff").strip()
    if "BEGIN:VCARD" in text[:1000].upper():
        return parse_vcard_vcf(text)

    lines = text.splitlines()
    if len(lines) < 2:
        raise ValueError("Contact file must include a header row and at least one contact row.")

    header_idx, delimiter = _find_header_index(lines)
    body_text = "\n".join(lines[header_idx:])

    reader = csv.reader(io.StringIO(body_text), delimiter=delimiter)
    rows = [r for r in reader if any(cell.strip() for cell in r)]
    if len(rows) < 2:
        raise ValueError("No contact rows found after the header row.")

    headers = [h.strip().lower() for h in rows[0]]

    def find_col(*needles: str) -> int:
        for needle in needles:
            for idx, h in enumerate(headers):
                if h == needle:
                    return idx
        for needle in needles:
            for idx, h in enumerate(headers):
                if needle in h:
                    return idx
        return -1

    def find_all_cols(*needles: str) -> List[int]:
        out = []
        for idx, h in enumerate(headers):
            if any(n in h for n in needles):
                out.append(idx)
        return out

    idx_first = find_col("first name", "given name", "first")
    idx_last = find_col("last name", "family name", "last")
    idx_name = find_col("full name", "name", "recruiter") if idx_first == -1 else -1
    idx_url = find_col("url", "linkedin", "website 1 - value", "profile")
    email_cols = find_all_cols("e-mail 1 - value", "e-mail address", "email address", "e-mail", "email")
    idx_company = find_col("company", "organization name", "organization 1 - name", "organization", "employer")
    idx_pos = find_col("position", "organization title", "organization 1 - title", "job title", "title", "role")
    idx_connected = find_col("connected on", "connected")

    is_google = any("organization 1" in h or "given name" in h or "e-mail 1" in h for h in headers)
    is_outlook = any("job title" in h and "e-mail address" in h for h in headers)
    source_format = "google_csv" if is_google else ("outlook_csv" if is_outlook else "linkedin_csv")

    # Detect LinkedIn's post-Dec-21 stripped CSV (Name + URL + Connected On, NO Company/Position)
    has_company_or_email = (idx_company != -1) or bool(email_cols)
    entries: List[Dict[str, str]] = []
    unmapped: List[Dict[str, Any]] = []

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
        url = sanitize_http_url(cell(idx_url))
        connected_on = cell(idx_connected)

        # Pick best work email across all email columns
        email = ""
        for ec in email_cols:
            cand = cell(ec)
            if cand and "@" in cand:
                if not email or (company_from_email(cand) and not company_from_email(email)):
                    email = cand

        if not company_raw and email:
            company_raw = company_from_email(email)

        if company_raw:
            entries.append({
                "name": full_name,
                "first": first or full_name,
                "company": company_raw,
                "position": position,
                "email": email,
                "url": url,
                "connectedOn": connected_on,
            })
        else:
            unmapped.append({
                "id": f"u-{row_num:04d}",
                "name": full_name,
                "firstName": clean_first_name(first or full_name),
                "linkedinUrl": url,
                "connectedOn": connected_on,
            })

    # If zero companies were found, check if this is LinkedIn's post-Dec-21 stripped export!
    if not entries:
        if unmapped and (not has_company_or_email or source_format == "linkedin_csv"):
            return _finalize_network(
                [],
                source_format="linkedin_stripped_csv",
                unmapped_contacts=unmapped,
                is_stripped_linkedin=True,
            )
        raise ValueError(
            "No contacts with a company name or work email were found. "
            "Try Resume-Only Mode, Quick-Add Companies, or a Google/Apple Contacts export."
        )

    return _finalize_network(entries, source_format=source_format, unmapped_contacts=unmapped, is_stripped_linkedin=False)


def parse_contacts_file(filename: str, raw_text: str) -> Dict[str, Any]:
    if (filename or "").lower().endswith(".vcf") or "BEGIN:VCARD" in (raw_text or "")[:1000].upper():
        return parse_vcard_vcf(raw_text)
    return parse_linkedin_csv(raw_text)


def parse_quick_add_lines(raw_text: str) -> Dict[str, Any]:
    """Parses quick-add lines like:
      CrowdStrike
      Cloudflare - Matt Languis (GTM Recruiting)
      Salesforce | Sarah Chen | VP Sales
    """
    entries: List[Dict[str, str]] = []
    for raw_line in (raw_text or "").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        # Support "Company - Contact Name (Title)" or "Company | Contact | Title" or just "Company"
        company, name, title = line, "", ""
        if "|" in line:
            parts = [p.strip() for p in line.split("|")]
            company = parts[0]
            name = parts[1] if len(parts) > 1 else ""
            title = parts[2] if len(parts) > 2 else ""
        elif " - " in line or " — " in line:
            parts = re.split(r"\s+[-—]\s+", line, maxsplit=1)
            company = parts[0].strip()
            rest = parts[1].strip()
            m = re.match(r"^([^(]+?)\s*\(([^)]+)\)\s*$", rest)
            if m:
                name, title = m.group(1).strip(), m.group(2).strip()
            else:
                name = rest
        elif "," in line:
            parts = [p.strip() for p in line.split(",")]
            company = parts[0]
            name = parts[1] if len(parts) > 1 else ""
            title = parts[2] if len(parts) > 2 else ""

        if company:
            entries.append({
                "name": name,
                "first": name.split()[0] if name else "",
                "company": company,
                "position": title,
                "email": "",
                "url": "",
                "connectedOn": "",
            })

    if not entries:
        raise ValueError("Enter at least one company name (one per line).")
    return _finalize_network(entries, source_format="quick_add")
