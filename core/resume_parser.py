"""Resume parser (PDF via pypdf, DOCX via zipfile XML, TXT/MD) & structured profile extractor."""

from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile
from typing import Any, Dict, List, Tuple

try:
    from pypdf import PdfReader
except ImportError:  # pragma: no cover
    PdfReader = None


SKILL_CATALOG: Dict[str, List[str]] = {
    # AI & Automation
    "AI Agents / Workflows": ["ai agent", "agentic", "ai workflow", "llm", "openai", "anthropic", "claude", "gemini", "langchain", "rag", "prompt engineering", "generative ai", "genai", "machine learning"],
    "AI Operations": ["ai ops", "ai operations", "ai enablement", "ai governance", "ai transformation", "automation architect"],
    # RevOps & GTM
    "Revenue Operations (RevOps)": ["revops", "revenue operations", "revenue architecture", "gtm ops", "go-to-market operations", "gtm automation", "gtm systems", "gtm engineering"],
    "Sales Operations": ["sales operations", "sales ops", "commercial operations", "deal desk", "territory", "forecasting", "quote-to-cash", "enablement"],
    "CRM Architecture": ["hubspot", "salesforce", "sfdc", "crm", "marketo", "pardot", "dynamics 365", "lifecycle automation"],
    "Marketing Operations / MarTech": ["marketing operations", "marketing ops", "martech", "mops", "attribution", "lead routing", "lead scoring", "marketing automation", "cdp", "segment", "braze", "iterable"],
    # Growth & Acquisition
    "Demand Generation": ["demand gen", "demand generation", "pipeline generation", "abm", "account-based", "growth marketing", "funnel optimization", "b2b growth"],
    "Paid Search / Paid Media": ["paid search", "sem", "ppc", "google ads", "paid media", "paid social", "linkedin ads", "meta ads", "user acquisition", "performance marketing", "wordstream"],
    "Ad Ops / Digital Media": ["ad ops", "ad operations", "programmatic", "retail media", "publisher", "digital media", "monetization"],
    "SEO / Content & Organic": ["seo", "organic growth", "geo", "content strategy", "cro", "conversion rate"],
    # Technical & Data
    "Python": ["python", "pandas", "fastapi", "flask", "django"],
    "SQL & Analytics": ["sql", "snowflake", "bigquery", "dbt", "looker", "tableau", "power bi", "amplitude", "mixpanel", "ga4", "google analytics", "data analytics"],
    "APIs & Webhooks": ["rest api", "apis", "webhook", "graphql", "integration", "zapier", "make.com", "n8n", "workato", "tray.io"],
    "Cloud & Infrastructure": ["aws", "amazon web services", "cloudflare", "gcp", "google cloud", "azure", "docker", "kubernetes", "terraform", "ci/cd"],
    "Software Engineering": ["javascript", "typescript", "react", "node.js", "golang", "java", "c++", "full stack", "backend", "frontend", "microservices"],
    "Product Management": ["product manager", "product management", "roadmap", "product strategy", "product ops", "product operations", "go-to-market"],
    "Customer Success / Solutions": ["customer success", "solutions architect", "solution consultant", "forward deployed", "pre-sales", "presales", "implementation", "onboarding"],
    "Business Systems": ["business systems", "erp", "netsuite", "billing", "stripe", "data governance", "master data"],
    "Security & Compliance": ["cybersecurity", "zero trust", "soc 2", "gdpr", "iam", "security"],
    "Design & Research": ["ux research", "product design", "figma", "design systems"],
}

TRACK_DEFINITIONS: List[Dict[str, Any]] = [
    {"id": "ai-ops", "label": "AI Ops & Automation", "group": "AI & Technical GTM", "keywords": ["ai ops", "ai operations", "ai automation", "agentic", "ai enablement", "ai transformation", "ai workflow", "llm", "genai", "ai business operations"]},
    {"id": "revops-gtm", "label": "RevOps & GTM Systems", "group": "AI & Technical GTM", "keywords": ["revops", "revenue operations", "gtm ops", "go-to-market operations", "gtm automation", "gtm systems", "gtm engineer", "gtm technologist", "gtm strategy", "revenue strategy"]},
    {"id": "fde-solutions", "label": "Forward-Deployed & Solutions", "group": "AI & Technical GTM", "keywords": ["forward deployed", "partner deployed", "solutions architect", "solution consultant", "solutions engineer", "field engineer", "deployment"]},
    {"id": "ai-engineering", "label": "AI & Platform Engineering", "group": "AI & Technical GTM", "keywords": ["ai engineer", "agentic engineer", "ml engineer", "machine learning", "ai platform", "applied ai", "software engineer"]},
    {"id": "demand-growth", "label": "Demand Gen & Growth", "group": "Growth, Ops & Media", "keywords": ["demand gen", "demand generation", "growth marketing", "growth lead", "field marketing", "product marketing", "lifecycle marketing", "pipeline"]},
    {"id": "paid-acquisition", "label": "Paid Search & Acquisition", "group": "Growth, Ops & Media", "keywords": ["paid search", "paid media", "search marketing", "sem", "ppc", "paid social", "performance marketing", "user acquisition"]},
    {"id": "marketing-ops", "label": "Marketing Ops & MarTech", "group": "Growth, Ops & Media", "keywords": ["marketing operations", "marketing ops", "martech", "marketing analytics", "marketing technology", "attribution"]},
    {"id": "sales-commercial-ops", "label": "Sales & Commercial Ops", "group": "Growth, Ops & Media", "keywords": ["sales operations", "sales ops", "commercial operations", "commercial enablement", "sales enablement", "deal desk", "commercialization"]},
    {"id": "business-systems", "label": "Business Systems & CRM", "group": "Growth, Ops & Media", "keywords": ["business systems", "crm", "hubspot", "salesforce administrator", "enterprise systems", "revenue systems"]},
    {"id": "ad-ops-media", "label": "Ad Ops & Digital Media", "group": "Growth, Ops & Media", "keywords": ["ad ops", "ad operations", "advertising", "retail media", "programmatic", "media operations"]},
    {"id": "product-ops", "label": "Product & Product Ops", "group": "Product & Strategy", "keywords": ["product manager", "product operations", "product ops", "technical program manager", "business operations"]},
]

SENIORITY_LEVELS = [
    ("exec", 5, ["vp", "vice president", "svp", "evp", "chief", "cxo", "cro", "cmo", "cto", "head of"]),
    ("director", 4, ["director", "senior director", "group manager", "founder", "principal systems architect"]),
    ("staff_principal", 3.5, ["principal", "staff", "senior staff", "distinguished", "architect"]),
    ("manager_lead", 3, ["manager", "senior manager", "lead", "team lead"]),
    ("senior", 2.5, ["senior", "sr.", "sr ", "iii", "iv", "advisory"]),
    ("mid", 2, ["specialist", "analyst", "consultant", "engineer", "strategist", "coordinator"]),
    ("entry", 1, ["associate", "junior", "intern", "entry", "new grad", "i "]),
]

COMMON_US_CITIES = [
    "San Diego", "San Francisco", "Los Angeles", "New York", "Austin", "Seattle",
    "Boston", "Chicago", "Denver", "Atlanta", "Dallas", "Houston", "Miami",
    "Washington", "Irvine", "San Jose", "Sunnyvale", "Mountain View", "Palo Alto",
    "Portland", "Phoenix", "Raleigh", "Salt Lake City", "Minneapolis", "Philadelphia",
]


def extract_text_from_bytes(filename: str, content: bytes) -> str:
    lower = (filename or "").lower()
    if lower.endswith(".pdf") or content[:4] == b"%PDF":
        return _extract_pdf_text(content)
    if lower.endswith(".docx") or content[:2] == b"PK":
        try:
            return _extract_docx_text(content)
        except Exception:
            pass
    return content.decode("utf-8", errors="replace")


def _extract_pdf_text(content: bytes) -> str:
    if PdfReader is not None:
        reader = PdfReader(io.BytesIO(content))
        parts: List[str] = []
        for page in reader.pages:
            txt = page.extract_text() or ""
            if txt.strip():
                parts.append(txt)
        joined = "\n\n".join(parts).strip()
        if joined:
            return joined
    # Fallback plain ASCII extraction for simple PDFs if pypdf didn't pull text
    decoded = content.decode("latin-1", errors="ignore")
    chunks = re.findall(r"\(([^()]{3,})\)", decoded)
    return "\n".join(chunks[:500]).strip()


def _extract_docx_text(content: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    paragraphs: List[str] = []
    for p in root.iter():
        if p.tag.endswith("}p"):
            texts = [el.text for el in p.iter() if el.tag.endswith("}t") and el.text]
            if texts:
                paragraphs.append("".join(texts))
    return "\n".join(paragraphs).strip()


def _estimate_years_experience(text: str) -> int:
    # Check explicit "X+ years" mentions
    explicit = [int(m) for m in re.findall(r"\b(\d{1,2})\+?\s*(?:years|yrs)\b", text, re.I) if int(m) <= 35]
    # Check work history year ranges (e.g. 2014 - 2026 or 2016 - Present)
    years = [int(y) for y in re.findall(r"\b(199\d|20[0-2]\d)\b", text)]
    span = 0
    if years:
        earliest = min(years)
        if 1995 <= earliest <= 2025:
            span = max(0, 2026 - earliest)
    if explicit and span:
        return min(30, max(max(explicit), min(span, 20)))
    if explicit:
        return max(explicit)
    return min(span, 25) if span else 5


def _detect_name(text: str) -> str:
    for line in text.splitlines()[:8]:
        cleaned = re.sub(r"[|•·]", " ", line).strip()
        cleaned = re.sub(r"\s+", " ", cleaned)
        if not cleaned or len(cleaned) > 55:
            continue
        if any(tok in cleaned.lower() for tok in ["http", "@", "resume", "curriculum", "summary", "experience", "phone"]):
            continue
        words = cleaned.split()
        if 2 <= len(words) <= 4 and all(re.match(r"^[A-Za-zÀ-ÿ.'-]+$", w) for w in words):
            return cleaned
    return "Candidate"


def _detect_url(text: str) -> str:
    # Prefer personal portfolio URL over linkedin/github if present
    urls = re.findall(r"(?:https?://)?(?:www\.)?([a-zA-Z0-9-]+\.(?:com|io|dev|ai|co|org|me|net)(?:/[^\s,;|)<>]*)?)", text)
    filtered = []
    for u in urls:
        low = u.lower().rstrip(".,)")
        if any(skip in low for skip in ["gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "icloud.com", "w3.org"]):
            continue
        filtered.append(low)
    for u in filtered:
        if "linkedin.com" not in u and "github.com" not in u:
            return u
    return filtered[0] if filtered else ""


def _detect_location(text: str) -> str:
    top_chunk = "\n".join(text.splitlines()[:20])
    for city in COMMON_US_CITIES:
        if re.search(rf"\b{re.escape(city)}\b", top_chunk, re.I):
            return city
    for city in COMMON_US_CITIES:
        if re.search(rf"\b{re.escape(city)}\b", text, re.I):
            return city
    return "Remote US"


def _detect_seniority(text: str, years: int) -> Tuple[str, float]:
    # Weight the top portion & title lines higher
    head = "\n".join(text.splitlines()[:40]).lower()
    full = text.lower()
    for code, score, kws in SENIORITY_LEVELS:
        for kw in kws:
            if re.search(rf"\b{re.escape(kw.strip())}\b", head):
                if code == "exec" and years < 7:
                    continue
                return code, score
    for code, score, kws in SENIORITY_LEVELS:
        for kw in kws:
            if re.search(rf"\b{re.escape(kw.strip())}\b", full):
                if code == "exec" and years < 8:
                    continue
                return code, score
    if years >= 10:
        return "director", 4.0
    if years >= 6:
        return "senior", 2.5
    return "mid", 2.0


def _detect_certifications(text: str) -> List[str]:
    patterns = [
        r"AWS Certified [A-Za-z0-9 \-]+",
        r"HubSpot [A-Za-z0-9 \-]+Certif[A-Za-z]+",
        r"Salesforce Certified [A-Za-z0-9 \-]+",
        r"Google Cloud Certified [A-Za-z0-9 \-]+",
        r"Google Ads [A-Za-z0-9 \-]+Certif[A-Za-z]+",
        r"PMP\b",
        r"SHRM-[A-Z]+",
    ]
    found: List[str] = []
    seen = set()
    for pat in patterns:
        for m in re.findall(pat, text, re.I):
            val = re.sub(r"\s+", " ", m).strip(" ,.;:-")[:65]
            if val.lower() not in seen:
                seen.add(val.lower())
                found.append(val)
    return found[:8]


def parse_resume_profile(filename: str, content: bytes) -> Dict[str, Any]:
    raw_text = extract_text_from_bytes(filename, content)
    cleaned_text = re.sub(r"[ \t]+", " ", raw_text)
    cleaned_text = re.sub(r"\n{3,}", "\n\n", cleaned_text).strip()
    low = cleaned_text.lower()

    matched_skills: List[str] = []
    matched_keywords: List[str] = []
    for skill_name, keywords in SKILL_CATALOG.items():
        hits = [kw for kw in keywords if re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", low)]
        if hits:
            matched_skills.append(skill_name)
            matched_keywords.extend(hits)

    # Score candidate affinity per track
    track_scores: List[Tuple[str, int]] = []
    for tr in TRACK_DEFINITIONS:
        score = sum(1 for kw in tr["keywords"] if kw in low)
        if score > 0:
            track_scores.append((tr["id"], score))
    track_scores.sort(key=lambda x: -x[1])
    suggested_tracks = [tid for tid, _ in track_scores[:6]] or ["revops-gtm", "ai-ops", "demand-growth"]

    years = _estimate_years_experience(cleaned_text)
    seniority_code, seniority_num = _detect_seniority(cleaned_text, years)
    name = _detect_name(cleaned_text)
    portfolio_url = _detect_url(cleaned_text)
    city = _detect_location(cleaned_text)
    certifications = _detect_certifications(cleaned_text)

    # Build a crisp 1-line positioning hook
    top_skills_str = ", ".join(matched_skills[:3]) if matched_skills else "GTM, Operations & Technology"
    seniority_label_map = {
        "exec": "Executive / VP",
        "director": "Director / Head",
        "staff_principal": "Staff / Principal",
        "manager_lead": "Manager / Lead",
        "senior": "Senior IC",
        "mid": "Mid-Level",
        "entry": "Associate / Entry",
    }
    seniority_label = seniority_label_map.get(seniority_code, "Senior")
    hook = f"{seniority_label}-level builder specializing in {top_skills_str}"

    preferred_locations = ["Remote US"]
    if city and city != "Remote US":
        preferred_locations.insert(0, city)

    return {
        "candidateName": name,
        "portfolioUrl": portfolio_url,
        "location": city,
        "preferredLocations": preferred_locations,
        "yearsExperience": years,
        "seniority": seniority_code,
        "seniorityLabel": seniority_label,
        "seniorityScore": seniority_num,
        "skills": matched_skills,
        "matchedKeywords": sorted(set(matched_keywords)),
        "certifications": certifications,
        "suggestedTracks": suggested_tracks,
        "hook": hook,
        "rawText": cleaned_text,
        "charCount": len(cleaned_text),
        "filename": filename,
    }
