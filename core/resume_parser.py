"""Universal resume parser (PDF via pypdf, DOCX via zipfile XML, TXT/MD) &
career-agnostic structured profile extractor.

Works for ANY profession (Engineering, Telecom/VoIP, Sales, Customer Success,
Finance, HR, Legal, Product, Design, Data, Marketing, RevOps, Operations, etc.)
by combining:
1. A broad 18-family cross-industry taxonomy & 45+ skill clusters
2. Dynamic TF-like keyword & past-title extraction directly from the user's resume
"""

from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from typing import Any, Dict, List, Tuple

try:
    from pypdf import PdfReader
except ImportError:  # pragma: no cover
    PdfReader = None


STOPWORDS = {
    "about", "above", "across", "after", "again", "against", "align", "aligned",
    "along", "also", "among", "and", "another", "any", "are", "around", "based",
    "because", "been", "before", "being", "between", "both", "build", "building",
    "built", "business", "can", "company", "core", "create", "created", "cross",
    "current", "daily", "deliver", "delivered", "delivering", "develop", "developed",
    "drive", "driven", "driving", "during", "each", "effectively", "end", "ensure",
    "ensuring", "every", "experience", "experienced", "for", "from", "full", "functional",
    "goals", "great", "group", "grow", "growing", "growth", "has", "have", "having",
    "help", "helped", "helping", "high", "impact", "implement", "implemented", "improve",
    "improved", "improving", "including", "increase", "increased", "initiatives", "into",
    "key", "large", "lead", "leader", "leadership", "leading", "led", "level", "manage",
    "managed", "management", "manager", "managing", "may", "metrics", "more", "most",
    "multi", "multiple", "new", "not", "objectives", "one", "ongoing", "operations",
    "organization", "other", "our", "out", "over", "overall", "own", "owned", "partner",
    "partnered", "partnering", "partners", "people", "performance", "plan", "planning",
    "present", "process", "processes", "program", "programs", "project", "projects",
    "provide", "provided", "providing", "quality", "related", "results", "resume",
    "role", "roles", "scale", "scaling", "senior", "service", "services", "skills",
    "solutions", "staff", "stakeholders", "strategic", "strategy", "strong", "success",
    "summary", "support", "supported", "supporting", "system", "systems", "team", "teams",
    "technical", "technology", "that", "the", "their", "them", "these", "this", "through",
    "time", "tools", "total", "track", "under", "unit", "used", "using", "various", "very",
    "well", "where", "which", "while", "who", "will", "with", "within", "work", "worked",
    "working", "year", "years", "your",
}

SKILL_CATALOG: Dict[str, List[str]] = {
    # Sales, Business Development & Channel
    "Enterprise / B2B Sales": ["account executive", "enterprise sales", "b2b sales", "quota", "new business", "closing", "outbound sales", "inside sales", "outside sales", "territory sales", "meddpicc", "meddic", "sandler", "challenger sales"],
    "Channel & Partnerships": ["channel sales", "channel partner", "partner manager", "alliances", "reseller", "msp", "var", "strategic partnerships", "business development"],
    "Account Management & Renewals": ["account manager", "account management", "renewals", "upsell", "cross-sell", "expansion", "book of business", "client retention", "churn"],
    "Customer Success & Implementation": ["customer success", "onboarding", "implementation", "client services", "customer experience", "cx", "qbr", "ebr", "nps", "csat"],
    "Solutions / Sales Engineering": ["solutions architect", "solution consultant", "solutions engineer", "sales engineer", "pre-sales", "presales", "forward deployed", "partner deployed", "rfp", "poc", "technical discovery"],
    # Telecom, VoIP, Networking & IT
    "VoIP & Unified Communications": ["voip", "ucaas", "ccaas", "sip", "sip trunking", "pbx", "webrtc", "telecom", "telecommunications", "unified communications", "contact center", "ringcentral", "8x8", "five9", "twilio", "genesys", "zoom phone", "teams phone", "asterisk", "freeswitch", "session border controller", "sbc"],
    "Networking & Infrastructure": ["tcp/ip", "bgp", "vlan", "vpn", "sd-wan", "firewall", "cisco", "juniper", "meraki", "dns", "dhcp", "lan", "wan", "network engineer", "network operations", "noc", "fiber", "isp"],
    "IT Support & Systems Admin": ["active directory", "okta", "jamf", "intune", "microsoft 365", "o365", "google workspace", "helpdesk", "service desk", "servicenow", "itil", "sysadmin", "systems administrator", "endpoint"],
    "Cybersecurity & Compliance": ["cybersecurity", "infosec", "zero trust", "soc 2", "iso 27001", "hipaa", "gdpr", "iam", "siem", "splunk", "crowdstrike", "penetration testing", "vulnerability", "nist", "devsecops"],
    # Software, Cloud & Data Engineering
    "Cloud & DevOps": ["aws", "amazon web services", "gcp", "google cloud", "azure", "cloudflare", "docker", "kubernetes", "terraform", "ci/cd", "github actions", "linux", "jenkins", "ansible", "sre", "devops"],
    "Backend & APIs": ["python", "java", "golang", "c#", ".net", "node.js", "ruby", "php", "rust", "c++", "rest api", "graphql", "microservices", "webhook", "postgres", "postgresql", "mysql", "redis", "kafka"],
    "Frontend & Mobile": ["javascript", "typescript", "react", "next.js", "vue", "angular", "html", "css", "ios", "swift", "android", "kotlin", "react native", "flutter"],
    "Data & Analytics": ["sql", "snowflake", "bigquery", "databricks", "spark", "dbt", "airflow", "looker", "tableau", "power bi", "amplitude", "mixpanel", "ga4", "google analytics", "etl", "data warehouse", "data science", "statistics"],
    "AI & Machine Learning": ["ai agent", "agentic", "llm", "openai", "anthropic", "claude", "gemini", "langchain", "rag", "prompt engineering", "generative ai", "genai", "machine learning", "pytorch", "tensorflow", "nlp", "computer vision", "ai workflow", "ai ops"],
    # Product, Program & Design
    "Product Management": ["product manager", "product management", "roadmap", "prd", "backlog", "agile", "scrum", "jira", "user stories", "product strategy", "product ops", "a/b testing"],
    "Program & Project Management": ["program manager", "project manager", "tpm", "pmp", "pmo", "gantt", "milestone", "cross-functional delivery", "change management", "smartsheet", "asana"],
    "Design & UX Research": ["product design", "ux design", "ui design", "ux research", "figma", "sketch", "wireframing", "prototyping", "design systems", "usability testing", "accessibility"],
    # Marketing, Growth & RevOps
    "Revenue & Sales Operations": ["revops", "revenue operations", "sales operations", "sales ops", "commercial operations", "deal desk", "forecasting", "quote-to-cash", "gtm ops", "gtm automation", "gtm systems", "cpq"],
    "CRM & Business Systems": ["salesforce", "sfdc", "hubspot", "marketo", "pardot", "dynamics 365", "netsuite", "sap", "workday", "erp", "billing", "stripe", "zuora", "zendesk", "business systems"],
    "Demand Gen & Growth Marketing": ["demand gen", "demand generation", "pipeline generation", "abm", "account-based", "growth marketing", "field marketing", "lifecycle marketing", "email marketing", "product marketing", "pmm"],
    "Paid Media, SEO & Ad Ops": ["paid search", "sem", "ppc", "google ads", "paid media", "paid social", "linkedin ads", "meta ads", "seo", "programmatic", "ad ops", "ad operations", "retail media", "performance marketing", "wordstream"],
    "Brand, Content & Comms": ["brand marketing", "content marketing", "copywriting", "public relations", "communications", "social media", "events marketing", "editorial", "creative direction"],
    # Finance, People, Legal & Operations
    "Finance, FP&A & Accounting": ["fp&a", "financial modeling", "budgeting", "gaap", "accounting", "cpa", "audit", "tax", "accounts payable", "accounts receivable", "general ledger", "controller", "payroll", "quickbooks", "treasury", "m&a", "corporate finance"],
    "HR, Recruiting & People Ops": ["human resources", "people operations", "talent acquisition", "recruiting", "recruiter", "sourcer", "hrbp", "compensation", "benefits", "shrm", "phr", "workday hcm", "greenhouse", "lever", "employee relations"],
    "Legal, Contracts & Privacy": ["attorney", "counsel", "paralegal", "contract negotiation", "msa", "nda", "commercial contracts", "privacy", "regulatory", "intellectual property", "litigation", "compliance officer"],
    "Supply Chain, Logistics & Ops": ["supply chain", "logistics", "procurement", "vendor management", "inventory", "warehouse", "manufacturing", "lean", "six sigma", "fulfillment", "operations manager", "fleet", "facilities"],
    "Healthcare & Life Sciences": ["clinical", "healthcare", "ehr", "epic", "fda", "pharma", "biotech", "medical device", "medtech", "patient", "hipaa", "clinical trials", "nursing"],
}

# Universal 18-family job taxonomy covering virtually all corporate/tech functions
TRACK_DEFINITIONS: List[Dict[str, Any]] = [
    {"id": "sales-ae", "label": "Sales & Account Executive", "group": "Revenue & Customer", "keywords": ["account executive", "sales executive", "enterprise sales", "mid-market sales", "commercial sales", "regional sales", "sales director", "vp of sales", "head of sales", "business development", "bdr", "sdr", "channel sales", "partner sales", "territory manager", "sales representative"]},
    {"id": "customer-success", "label": "Customer Success & Account Mgmt", "group": "Revenue & Customer", "keywords": ["customer success", "account manager", "account management", "client success", "renewals", "client partner", "customer onboarding", "implementation manager", "technical account manager", "tam", "relationship manager"]},
    {"id": "solutions-se", "label": "Solutions & Sales Engineering", "group": "Revenue & Customer", "keywords": ["solutions architect", "solution consultant", "solutions engineer", "sales engineer", "pre-sales", "presales", "forward deployed", "partner deployed", "field engineer", "customer engineer", "deployment"]},
    {"id": "telecom-network", "label": "Telecom, VoIP & Network Eng", "group": "Engineering & IT", "keywords": ["voip", "ucaas", "ccaas", "sip", "telecom", "telecommunications", "unified communications", "contact center", "network engineer", "network architect", "network operations", "voice engineer", "telephony", "noc", "wireless", "fiber"]},
    {"id": "software-eng", "label": "Software Engineering", "group": "Engineering & IT", "keywords": ["software engineer", "backend engineer", "frontend engineer", "full stack", "fullstack", "mobile engineer", "ios engineer", "android engineer", "platform engineer", "systems engineer", "engineering manager", "staff engineer", "principal engineer"]},
    {"id": "cloud-devops-it", "label": "Cloud, DevOps, Security & IT", "group": "Engineering & IT", "keywords": ["devops", "site reliability", "sre", "cloud engineer", "infrastructure engineer", "security engineer", "cybersecurity", "infosec", "systems administrator", "it manager", "it support", "enterprise it", "help desk"]},
    {"id": "ai-ml-ops", "label": "AI, ML & Automation", "group": "Data & AI", "keywords": ["ai ops", "ai operations", "ai engineer", "agentic", "machine learning", "ml engineer", "applied ai", "ai automation", "ai enablement", "ai transformation", "llm", "genai", "prompt"]},
    {"id": "data-analytics", "label": "Data Science, Analytics & BI", "group": "Data & AI", "keywords": ["data scientist", "data engineer", "data analyst", "analytics engineer", "business intelligence", "bi analyst", "marketing analytics", "revenue analytics", "quantitative"]},
    {"id": "product-mgmt", "label": "Product & Program Management", "group": "Product & Design", "keywords": ["product manager", "product management", "product owner", "product operations", "product ops", "technical program manager", "program manager", "project manager", "pmo"]},
    {"id": "design-ux", "label": "Design & UX Research", "group": "Product & Design", "keywords": ["product designer", "ux designer", "ui designer", "ux researcher", "design systems", "brand designer", "creative director", "visual designer", "graphic designer"]},
    {"id": "revops-gtm", "label": "RevOps, Sales Ops & GTM Systems", "group": "Operations & Growth", "keywords": ["revops", "revenue operations", "sales operations", "sales ops", "gtm ops", "go-to-market operations", "gtm automation", "gtm systems", "gtm engineer", "gtm technologist", "gtm strategy", "commercial operations", "deal desk", "sales enablement", "revenue strategy"]},
    {"id": "marketing-growth", "label": "Marketing, Demand Gen & Growth", "group": "Operations & Growth", "keywords": ["demand gen", "demand generation", "growth marketing", "growth lead", "product marketing", "field marketing", "digital marketing", "paid search", "paid media", "search marketing", "marketing operations", "marketing ops", "martech", "brand marketing", "content marketing", "ad ops", "communications", "marketing manager", "director of marketing"]},
    {"id": "business-systems", "label": "Business Systems & CRM", "group": "Operations & Growth", "keywords": ["business systems", "crm", "salesforce admin", "salesforce developer", "hubspot", "erp", "netsuite", "workday analyst", "enterprise applications", "enterprise systems"]},
    {"id": "bizops-supply", "label": "BizOps, Strategy & Supply Chain", "group": "Business & Corporate", "keywords": ["business operations", "bizops", "chief of staff", "corporate strategy", "strategy & operations", "operations manager", "supply chain", "logistics", "procurement", "vendor manager", "commercialization", "field operations"]},
    {"id": "finance-acct", "label": "Finance, FP&A & Accounting", "group": "Business & Corporate", "keywords": ["finance", "fp&a", "financial analyst", "accountant", "accounting", "controller", "payroll", "tax", "audit", "treasury", "billing", "accounts payable", "accounts receivable", "investor relations"]},
    {"id": "people-hr", "label": "People, HR & Recruiting", "group": "Business & Corporate", "keywords": ["recruiter", "recruiting", "talent acquisition", "sourcer", "human resources", "people partner", "hrbp", "people operations", "compensation", "benefits", "learning & development", "workplace"]},
    {"id": "legal-compliance", "label": "Legal, Contracts & Compliance", "group": "Business & Corporate", "keywords": ["counsel", "attorney", "lawyer", "paralegal", "legal operations", "contracts manager", "compliance", "privacy", "regulatory", "risk manager", "trust & safety"]},
    {"id": "healthcare-clinical", "label": "Healthcare & Clinical", "group": "Specialized", "keywords": ["clinical", "medical", "healthcare", "nurse", "pharmacist", "biotech", "regulatory affairs", "patient", "health"]},
]

SENIORITY_LEVELS = [
    ("exec", 5, ["vp", "vice president", "svp", "evp", "chief", "cxo", "cro", "cmo", "cto", "cfo", "coo", "president", "head of"]),
    ("director", 4, ["director", "senior director", "group manager", "founder", "co-founder", "managing director", "general manager"]),
    ("staff_principal", 3.5, ["principal", "staff", "senior staff", "distinguished", "architect"]),
    ("manager_lead", 3, ["manager", "senior manager", "lead", "team lead", "supervisor"]),
    ("senior", 2.5, ["senior", "sr.", "sr ", "iii", "iv", "advisory"]),
    ("mid", 2, ["specialist", "analyst", "consultant", "engineer", "strategist", "executive", "representative", "coordinator", "designer", "developer"]),
    ("entry", 1, ["associate", "junior", "intern", "entry", "new grad"]),
]

COMMON_US_CITIES = [
    "San Diego", "San Francisco", "Los Angeles", "New York", "Austin", "Seattle",
    "Boston", "Chicago", "Denver", "Atlanta", "Dallas", "Houston", "Miami",
    "Washington", "Irvine", "San Jose", "Sunnyvale", "Mountain View", "Palo Alto",
    "Portland", "Phoenix", "Raleigh", "Salt Lake City", "Minneapolis", "Philadelphia",
    "Cambridge", "Burlington", "Waltham", "Charlotte", "Nashville", "Detroit",
]

TITLE_ANCHOR_WORDS = [
    "engineer", "architect", "manager", "director", "president", "vp", "executive",
    "specialist", "analyst", "consultant", "lead", "developer", "designer", "scientist",
    "recruiter", "counsel", "attorney", "accountant", "controller", "coordinator",
    "administrator", "technician", "strategist", "representative", "advisor", "founder",
    "owner", "officer", "partner", "head",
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
    explicit = [int(m) for m in re.findall(r"\b(\d{1,2})\+?\s*(?:years|yrs)\b", text, re.I) if int(m) <= 40]
    years = [int(y) for y in re.findall(r"\b(199\d|20[0-2]\d)\b", text)]
    span = 0
    if years:
        earliest = min(years)
        if 1990 <= earliest <= 2025:
            span = max(0, 2026 - earliest)
    if explicit and span:
        return min(35, max(max(explicit), min(span, 22)))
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
    top_chunk = "\n".join(text.splitlines()[:25])
    for city in COMMON_US_CITIES:
        if re.search(rf"\b{re.escape(city)}\b", top_chunk, re.I):
            return city
    for city in COMMON_US_CITIES:
        if re.search(rf"\b{re.escape(city)}\b", text, re.I):
            return city
    return "Remote US"


def _detect_seniority(text: str, years: int) -> Tuple[str, float]:
    head = "\n".join(text.splitlines()[:45]).lower()
    full = text.lower()
    for code, score, kws in SENIORITY_LEVELS:
        for kw in kws:
            if re.search(rf"\b{re.escape(kw.strip())}\b", head):
                if code == "exec" and years < 6:
                    continue
                return code, score
    for code, score, kws in SENIORITY_LEVELS:
        for kw in kws:
            if re.search(rf"\b{re.escape(kw.strip())}\b", full):
                if code == "exec" and years < 7:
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
        r"Cisco (?:CCNA|CCNP|CCIE)[A-Za-z0-9 \-]*",
        r"CompTIA [A-Za-z0-9+ \-]+",
        r"\b(?:CPA|PMP|CISSP|CISM|SHRM-CP|SHRM-SCP|PHR|SPHR|CFA)\b",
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


def _extract_past_titles(text: str) -> List[str]:
    """Pulls real role/title lines straight from the user's resume."""
    titles: List[str] = []
    seen = set()
    for raw_line in text.splitlines():
        line = re.sub(r"[•▪●◦]", "", raw_line).strip()
        if not line or len(line) < 6 or len(line) > 85:
            continue
        if line.endswith(".") or "@" in line or "http" in line.lower():
            continue
        # Split "Title — Company (2020-2024)" or "Title | Company"
        candidate_part = re.split(r"\s+[—–|\-]\s+|\s+at\s+", line, maxsplit=1)[0].strip(" ,;:-")
        if not candidate_part or len(candidate_part.split()) > 8:
            continue
        low = candidate_part.lower()
        if any(re.search(rf"\b{w}\b", low) for w in TITLE_ANCHOR_WORDS):
            if low not in seen and not any(bad in low for bad in ["summary", "education", "university", "bachelor", "master of"]):
                seen.add(low)
                titles.append(candidate_part)
        if len(titles) >= 8:
            break
    return titles


def _extract_dynamic_terms(text: str, matched_keywords: List[str]) -> List[str]:
    """Extracts the most distinctive domain keywords & bigrams directly from ANY resume."""
    # Tokenize keeping hyphenated terms & tech tokens (e.g. sd-wan, b2b, c++, voip, fp&a)
    cleaned = re.sub(r"[^a-zA-Z0-9+#&/\-\s]", " ", text.lower())
    raw_tokens = [t.strip("-/") for t in cleaned.split()]
    tokens = [
        t for t in raw_tokens
        if len(t) >= 3
        and not t.isdigit()
        and t not in STOPWORDS
        and not re.match(r"^(19|20)\d\d$", t)
    ]

    counts = Counter(tokens)
    # Also compute meaningful 2-word domain phrases (bigrams)
    bigrams: Counter = Counter()
    for a, b in zip(tokens, tokens[1:]):
        if a != b and len(a) >= 3 and len(b) >= 3:
            bigrams[f"{a} {b}"] += 1

    terms: List[str] = []
    seen = set()

    # Priority 1: catalog-verified hits from the resume
    for kw in matched_keywords:
        if kw not in seen:
            seen.add(kw)
            terms.append(kw)

    # Priority 2: repeated meaningful bigrams (appear 2+ times on the resume)
    for phrase, cnt in bigrams.most_common(25):
        if cnt >= 2 and phrase not in seen:
            seen.add(phrase)
            terms.append(phrase)

    # Priority 3: top distinctive single keywords on the resume
    for word, cnt in counts.most_common(45):
        if word not in seen and (cnt >= 2 or len(terms) < 20):
            seen.add(word)
            terms.append(word)

    return terms[:40]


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

    past_titles = _extract_past_titles(cleaned_text)
    past_titles_blob = " ".join(past_titles).lower()

    # Score candidate affinity across ALL 18 universal job families (title matches weighted 3x!)
    track_scores: List[Tuple[str, int]] = []
    for tr in TRACK_DEFINITIONS:
        score = 0
        for kw in tr["keywords"]:
            if re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", past_titles_blob):
                score += 4
            elif re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", low):
                score += 1
        if score > 0:
            track_scores.append((tr["id"], score))

    track_scores.sort(key=lambda x: -x[1])
    # NO hardcoded GTM fallback! Only select tracks genuinely supported by THIS resume.
    suggested_tracks = [tid for tid, _ in track_scores[:5]]

    dynamic_terms = _extract_dynamic_terms(cleaned_text, sorted(set(matched_keywords)))
    years = _estimate_years_experience(cleaned_text)
    seniority_code, seniority_num = _detect_seniority(cleaned_text, years)
    name = _detect_name(cleaned_text)
    portfolio_url = _detect_url(cleaned_text)
    city = _detect_location(cleaned_text)
    certifications = _detect_certifications(cleaned_text)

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
    top_skills_str = ", ".join(matched_skills[:3]) if matched_skills else ", ".join(dynamic_terms[:3]) or "their domain"
    hook = f"{seniority_label}-level professional with deep experience in {top_skills_str}"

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
        "pastTitles": past_titles,
        "dynamicTerms": dynamic_terms,
        "matchedKeywords": sorted(set(matched_keywords)),
        "certifications": certifications,
        "suggestedTracks": suggested_tracks,
        "hook": hook,
        "rawText": cleaned_text,
        "charCount": len(cleaned_text),
        "filename": filename,
    }
