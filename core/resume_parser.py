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
    # Sales, Channel, Partnerships & Business Development
    "Channel & Partner Sales": ["channel manager", "channel sales", "channel partner", "partner manager", "partner account manager", "partner enablement", "alliances", "strategic alliances", "reseller", "msp", "mssp", "tsd", "technology solutions distributor", "var", "indirect sales", "partner ecosystem", "avant", "telarus", "sandler partners", "appdirect", "pax8"],
    "Enterprise / B2B Sales": ["account executive", "enterprise sales", "b2b sales", "quota", "new business", "closing", "outbound sales", "inside sales", "outside sales", "territory sales", "meddpicc", "meddic", "sandler", "challenger sales", "president's club", "technology advisor", "executive advisory", "c-suite consultation"],
    "Account Management & Renewals": ["account manager", "account management", "renewals", "upsell", "cross-sell", "expansion", "book of business", "client retention", "churn"],
    "Customer Success & Implementation": ["customer success", "onboarding", "implementation", "client services", "customer experience", "cx", "qbr", "ebr", "nps", "csat"],
    "Solutions / Pre-Sales Advisory": ["solutions architect", "solution consultant", "solutions engineer", "sales engineer", "pre-sales", "presales", "forward deployed", "partner deployed", "rfp", "poc", "technical discovery", "technical scoping", "sow alignment", "professional services"],
    # Telecom, VoIP, Networking & IT
    "VoIP, UCaaS & Telecom": ["voip", "ucaas", "ccaas", "sip", "sip trunking", "pbx", "webrtc", "telecom", "telecommunications", "unified communications", "contact center", "ringcentral", "8x8", "five9", "twilio", "genesys", "zoom phone", "teams phone", "asterisk", "freeswitch", "pots replacement", "dedicated fiber", "carrier"],
    "Networking & Infrastructure": ["tcp/ip", "bgp", "vlan", "vpn", "sd-wan", "firewall", "cisco", "juniper", "meraki", "dns", "dhcp", "lan", "wan", "network engineer", "network operations", "noc", "fiber", "isp", "disaster recovery", "business continuity", "bc/dr"],
    "Managed IT & Systems Admin": ["managed service provider", "managed it", "active directory", "okta", "jamf", "intune", "microsoft 365", "o365", "google workspace", "helpdesk", "service desk", "servicenow", "itil", "sysadmin", "systems administrator", "endpoint", "patch management"],
    "Cybersecurity, MSSP & GRC": ["cybersecurity", "mssp", "managed security", "edr", "xdr", "soc", "soc-as-a-service", "infosec", "zero trust", "soc 2", "iso 27001", "hipaa", "gdpr", "iam", "siem", "splunk", "crowdstrike", "penetration testing", "vulnerability", "nist", "tprm", "third-party risk", "devsecops", "incident readiness"],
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
    "Performance Marketing & Lead Gen": ["performance marketing", "lead generation", "lead gen", "paid acquisition", "customer acquisition", "affiliate marketing", "cpl", "cpa", "roas", "digital advertising", "ad sales", "media sales", "agency sales", "publisher", "adtech", "martech", "media buying"],
    "Paid Media, SEO & Ad Ops": ["paid search", "sem", "ppc", "google ads", "paid media", "paid social", "linkedin ads", "meta ads", "seo", "programmatic", "ad ops", "ad operations", "retail media", "wordstream"],
    "Brand, Content & Comms": ["brand marketing", "content marketing", "copywriting", "public relations", "communications", "social media", "events marketing", "editorial", "creative direction"],
    # Finance, People, Legal & Operations
    "Finance, FP&A & Accounting": ["fp&a", "financial modeling", "budgeting", "gaap", "accounting", "cpa", "audit", "tax", "accounts payable", "accounts receivable", "general ledger", "controller", "payroll", "quickbooks", "treasury", "m&a", "corporate finance"],
    "HR, Recruiting & People Ops": ["human resources", "people operations", "talent acquisition", "recruiting", "recruiter", "sourcer", "hrbp", "compensation", "benefits", "shrm", "phr", "workday hcm", "greenhouse", "lever", "employee relations"],
    "Legal, Contracts & Privacy": ["attorney", "counsel", "paralegal", "contract negotiation", "msa", "nda", "commercial contracts", "privacy", "regulatory", "intellectual property", "litigation", "compliance officer"],
    "Supply Chain, Logistics & Ops": ["supply chain", "logistics", "procurement", "vendor management", "inventory", "warehouse", "manufacturing", "lean", "six sigma", "fulfillment", "operations manager", "fleet", "facilities"],
    "Healthcare & Life Sciences": ["clinical", "healthcare", "ehr", "epic", "fda", "pharma", "biotech", "medical device", "medtech", "patient", "hipaa", "clinical trials", "nursing"],
}

# Universal 19-family job taxonomy with dedicated Channel & Partnerships track
TRACK_DEFINITIONS: List[Dict[str, Any]] = [
    {"id": "channel-partners", "label": "Channel, Partnerships & Alliances", "group": "Revenue & Customer", "persona": "commercial", "keywords": ["channel manager", "channel account manager", "channel sales", "channel director", "partner manager", "partner account manager", "partner sales", "partner enablement", "strategic alliances", "alliances manager", "alliances director", "partnerships manager", "strategic partnerships", "ecosystem partner", "indirect sales", "msp sales", "mssp", "reseller", "channel development", "partner development", "tsd"]},
    {"id": "sales-ae", "label": "Enterprise & B2B Sales", "group": "Revenue & Customer", "persona": "commercial", "keywords": ["account executive", "sales executive", "enterprise sales", "mid-market sales", "commercial sales", "regional sales", "sales director", "vp of sales", "head of sales", "business development", "territory manager", "sales manager", "technology advisor", "managed services sales", "security sales", "cybersecurity sales", "telecom sales"]},
    {"id": "customer-success", "label": "Customer Success & Account Mgmt", "group": "Revenue & Customer", "persona": "commercial", "keywords": ["customer success", "account manager", "account management", "client success", "renewals", "client partner", "customer onboarding", "implementation manager", "technical account manager", "relationship manager", "client director"]},
    {"id": "solutions-se", "label": "Solutions & Pre-Sales Advisory", "group": "Revenue & Customer", "persona": "hybrid", "keywords": ["solutions architect", "solution consultant", "solutions engineer", "sales engineer", "pre-sales", "presales", "forward deployed", "partner deployed", "field engineer", "customer engineer", "advisory consultant", "security advisor", "field ciso"]},
    {"id": "telecom-network", "label": "Telecom, VoIP & Network Eng", "group": "Engineering & IT", "persona": "technical", "keywords": ["network engineer", "network architect", "network operations", "voice engineer", "voip engineer", "telephony engineer", "noc engineer", "telecom engineer", "wireless engineer", "fiber engineer", "unified communications engineer"]},
    {"id": "software-eng", "label": "Software Engineering", "group": "Engineering & IT", "persona": "technical", "keywords": ["software engineer", "backend engineer", "frontend engineer", "full stack", "fullstack", "mobile engineer", "ios engineer", "android engineer", "platform engineer", "systems engineer", "engineering manager", "staff engineer", "principal engineer", "firmware engineer", "developer"]},
    {"id": "cloud-devops-it", "label": "Cloud, DevOps, Security & IT Eng", "group": "Engineering & IT", "persona": "technical", "keywords": ["devops", "site reliability", "sre", "cloud engineer", "infrastructure engineer", "security engineer", "soc analyst", "security analyst", "penetration tester", "systems administrator", "it manager", "it support", "enterprise it", "help desk", "cybersecurity engineer"]},
    {"id": "ai-ml-ops", "label": "AI, ML & Automation", "group": "Data & AI", "persona": "hybrid", "keywords": ["ai ops", "ai operations", "ai engineer", "agentic", "machine learning", "ml engineer", "applied ai", "ai automation", "ai enablement", "ai transformation", "llm", "genai"]},
    {"id": "data-analytics", "label": "Data Science, Analytics & BI", "group": "Data & AI", "persona": "technical", "keywords": ["data scientist", "data engineer", "data analyst", "analytics engineer", "business intelligence", "bi analyst", "marketing analytics", "revenue analytics"]},
    {"id": "product-mgmt", "label": "Product & Program Management", "group": "Product & Design", "persona": "hybrid", "keywords": ["product manager", "product management", "product owner", "product operations", "product ops", "technical program manager", "program manager", "project manager", "pmo"]},
    {"id": "design-ux", "label": "Design & UX Research", "group": "Product & Design", "persona": "technical", "keywords": ["product designer", "ux designer", "ui designer", "ux researcher", "design systems", "brand designer", "creative director", "visual designer"]},
    {"id": "revops-gtm", "label": "RevOps, Sales Ops & GTM Systems", "group": "Operations & Growth", "persona": "commercial", "keywords": ["revops", "revenue operations", "sales operations", "sales ops", "gtm ops", "go-to-market operations", "gtm automation", "gtm systems", "gtm engineer", "gtm technologist", "gtm strategy", "commercial operations", "deal desk", "sales enablement", "revenue strategy"]},
    {"id": "marketing-growth", "label": "Marketing, Demand Gen & Growth", "group": "Operations & Growth", "persona": "commercial", "keywords": ["demand gen", "demand generation", "growth marketing", "growth lead", "product marketing", "field marketing", "digital marketing", "paid search", "paid media", "search marketing", "marketing operations", "marketing ops", "martech", "brand marketing", "content marketing", "ad ops", "communications", "marketing manager", "director of marketing"]},
    {"id": "business-systems", "label": "Business Systems & CRM", "group": "Operations & Growth", "persona": "hybrid", "keywords": ["business systems", "crm", "salesforce admin", "salesforce developer", "hubspot", "erp", "netsuite", "workday analyst", "enterprise applications"]},
    {"id": "bizops-supply", "label": "BizOps, Strategy & Supply Chain", "group": "Business & Corporate", "persona": "business", "keywords": ["business operations", "bizops", "chief of staff", "corporate strategy", "strategy & operations", "operations manager", "supply chain", "logistics", "procurement", "vendor manager", "commercialization", "field operations"]},
    {"id": "finance-acct", "label": "Finance, FP&A & Accounting", "group": "Business & Corporate", "persona": "business", "keywords": ["finance", "fp&a", "financial analyst", "accountant", "accounting", "controller", "payroll", "tax", "audit", "treasury", "billing", "accounts payable", "accounts receivable", "investor relations"]},
    {"id": "people-hr", "label": "People, HR & Recruiting", "group": "Business & Corporate", "persona": "business", "keywords": ["recruiter", "recruiting", "talent acquisition", "sourcer", "human resources", "people partner", "hrbp", "people operations", "compensation", "benefits", "learning & development"]},
    {"id": "legal-compliance", "label": "Legal, Contracts & Compliance", "group": "Business & Corporate", "persona": "business", "keywords": ["counsel", "attorney", "lawyer", "paralegal", "legal operations", "contracts manager", "compliance manager", "privacy counsel", "regulatory", "risk manager", "third-party risk", "grc"]},
    {"id": "healthcare-clinical", "label": "Healthcare & Clinical", "group": "Specialized", "persona": "business", "keywords": ["clinical", "medical", "healthcare", "nurse", "pharmacist", "biotech", "regulatory affairs", "patient"]},
]

# Market / Industry Verticals for Industry-Fit alignment & dynamic pack recommendations
INDUSTRY_VERTICALS: List[Dict[str, Any]] = [
    {
        "id": "adtech-marketing",
        "label": "AdTech, MarTech & Performance Marketing",
        "shortLabel": "AdTech / Marketing",
        "packIds": ["adtech-media", "consumer-media", "enterprise-saas"],
        "keywords": [
            "adtech", "martech", "performance marketing", "lead generation", "lead gen",
            "paid search", "paid media", "programmatic", "digital advertising", "media sales",
            "ad sales", "retail media", "digital media", "affiliate marketing", "cpl", "cpa",
            "roas", "dsp", "ssp", "ad network", "demand gen", "agency sales", "brand partnerships",
            "wordstream", "valassis", "google ads", "meta ads", "seo", "sem", "ppc", "advertising",
            "publisher", "digital solutions", "media technologies",
        ],
    },
    {
        "id": "cybersecurity",
        "label": "Cybersecurity & MSSP",
        "shortLabel": "Cybersecurity",
        "packIds": ["cybersecurity", "telecom-channel", "enterprise-saas"],
        "keywords": [
            "cybersecurity", "mssp", "managed security", "soc-as-a-service", "edr", "xdr", "siem",
            "infosec", "zero trust", "threat detection", "vulnerability", "nist", "penetration testing",
            "crowdstrike", "palo alto", "sentinelone", "zscaler", "cloudflare", "endpoint security",
            "cloud security", "grc", "third-party risk", "tprm", "identity security", "devsecops",
        ],
    },
    {
        "id": "telecom-it",
        "label": "Telecom, UCaaS & Managed IT",
        "shortLabel": "Telecom / Managed IT",
        "packIds": ["telecom-channel", "cybersecurity", "enterprise-saas"],
        "keywords": [
            "telecom", "telecommunications", "ucaas", "ccaas", "voip", "sip", "contact center",
            "sd-wan", "managed service provider", "msp", "dedicated fiber", "pots", "unified communications",
            "ringcentral", "genesys", "five9", "telarus", "sandler partners", "avant", "appdirect",
            "pax8", "tsd", "carrier", "broadband", "network resilience",
        ],
    },
    {
        "id": "fintech",
        "label": "Fintech, Payments & Banking",
        "shortLabel": "Fintech / Payments",
        "packIds": ["finance-fintech", "enterprise-saas"],
        "keywords": [
            "fintech", "payments", "payment processing", "banking", "financial services",
            "card issuing", "merchant acquiring", "lending", "credit", "wealth management",
            "insurance", "insurtech", "crypto", "blockchain", "treasury", "capital markets",
            "stripe", "plaid", "visa", "mastercard", "kyc", "aml", "underwriting", "brokerage",
        ],
    },
    {
        "id": "enterprise-saas",
        "label": "Enterprise SaaS, Cloud & AI",
        "shortLabel": "Enterprise SaaS / Cloud",
        "packIds": ["enterprise-saas", "cybersecurity", "finance-fintech"],
        "keywords": [
            "saas", "b2b saas", "enterprise software", "cloud platform", "developer tools",
            "devtools", "data platform", "observability", "crm", "erp", "workflow automation",
            "ai platform", "llm", "generative ai", "salesforce", "hubspot", "snowflake",
            "databricks", "servicenow", "workday", "cloud migration",
        ],
    },
    {
        "id": "healthcare",
        "label": "Healthcare, Pharma & Biotech",
        "shortLabel": "Healthcare / Biotech",
        "packIds": ["healthcare-biotech", "enterprise-saas"],
        "keywords": [
            "healthcare", "healthtech", "health tech", "medtech", "pharma", "pharmaceutical",
            "biotech", "clinical", "ehr", "emr", "hospital", "payer", "life sciences",
            "medical device", "hipaa", "fda", "patient", "therapeutics",
        ],
    },
    {
        "id": "retail-ecommerce",
        "label": "Retail, E-Commerce & Consumer",
        "shortLabel": "Retail / E-Commerce",
        "packIds": ["consumer-media", "adtech-media"],
        "keywords": [
            "retail", "e-commerce", "ecommerce", "cpg", "consumer goods", "direct-to-consumer",
            "dtc", "omnichannel", "marketplace", "merchandising", "hospitality", "travel",
            "restaurant", "point of sale", "consumer brand",
        ],
    },
    {
        "id": "industrial-hardware",
        "label": "Aerospace, Robotics & Industrial",
        "shortLabel": "Hardware / Industrial",
        "packIds": ["aero-hardware", "enterprise-saas"],
        "keywords": [
            "aerospace", "defense", "robotics", "autonomous", "manufacturing", "semiconductor",
            "hardware", "iot", "automotive", "supply chain", "logistics", "fleet", "construction",
        ],
    },
]

SUGGESTED_SKILLS_BY_TRACK: Dict[str, List[str]] = {
    "sales-ae": ["SaaS", "Enterprise Sales", "B2B Sales", "Mid-Market Sales", "Outbound Sales", "MEDDPICC", "Account Executive", "Strategic Accounts", "Business Development", "Salesforce"],
    "channel-partners": ["Channel Sales", "Partner Enablement", "Strategic Alliances", "MSP / MSSP", "Indirect Sales", "Ecosystem Partnerships", "Co-Selling", "Reseller Management", "TSD / VAR"],
    "marketing-growth": ["Performance Marketing", "Lead Generation", "Demand Generation", "Paid Media", "AdTech", "MarTech", "Digital Media", "ABM", "Growth Marketing", "Media Sales"],
    "customer-success": ["Account Management", "Customer Success", "Renewals", "Expansion", "Executive Advisory", "QBR / EBR", "Client Retention", "Onboarding"],
    "solutions-se": ["Solutions Architecture", "Pre-Sales", "Technical Discovery", "RFP / POC", "Cloud Migrations", "Security Scoping", "Sales Engineering"],
    "revops-gtm": ["RevOps", "Sales Operations", "GTM Systems", "Salesforce", "HubSpot", "Deal Desk", "Forecasting", "Sales Enablement"],
    "software-eng": ["Python", "TypeScript", "React", "AWS", "System Design", "Microservices", "REST APIs", "Kubernetes", "PostgreSQL"],
    "cloud-devops-it": ["AWS", "Azure", "GCP", "Kubernetes", "Terraform", "CI/CD", "Zero Trust", "SIEM / SOC", "Linux"],
    "data-analytics": ["SQL", "Python", "Snowflake", "BigQuery", "dbt", "Tableau", "Looker", "Analytics Engineering"],
    "ai-ml-ops": ["LLM", "AI Agents", "RAG", "Python", "Prompt Engineering", "AI Automation", "Applied AI"],
    "product-mgmt": ["Product Strategy", "Roadmapping", "A/B Testing", "Cross-Functional Leadership", "Agile", "B2B SaaS", "SQL"],
    "finance-acct": ["FP&A", "Financial Modeling", "Budgeting", "SaaS Metrics", "GAAP", "NetSuite", "Strategic Finance"],
    "people-hr": ["Talent Acquisition", "Full-Cycle Recruiting", "Executive Search", "HRBP", "People Operations", "Compensation"],
}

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
        # Cap at 20 pages to guard against abusive oversized PDFs
        for page in reader.pages[:20]:
            txt = page.extract_text() or ""
            if txt.strip():
                parts.append(txt)
        joined = "\n\n".join(parts).strip()
        if joined:
            return joined[:150000]
    decoded = content.decode("latin-1", errors="ignore")
    chunks = re.findall(r"\(([^()]{3,})\)", decoded)
    return "\n".join(chunks[:500]).strip()[:150000]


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
    """Picks the city appearing EARLIEST in the resume (header / most recent role)."""
    best_city = None
    best_pos = 10**9
    for city in COMMON_US_CITIES:
        m = re.search(rf"\b{re.escape(city)}\b", text, re.I)
        if m and m.start() < best_pos:
            best_pos = m.start()
            best_city = city
    return best_city or "Remote US"


def _detect_seniority(text: str, years: int) -> Tuple[str, float]:
    # Ignore awards like "President's Club" so they don't misclassify as C-suite President
    cleaned = re.sub(r"president'?s\s+club", "", text, flags=re.I)
    head = "\n".join(cleaned.splitlines()[:45]).lower()
    full = cleaned.lower()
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


def _detect_primary_persona(past_titles: List[str], low_text: str) -> str:
    """Distinguishes WHAT the candidate DOES (Commercial/Channel/Sales vs Hands-On Technical/Eng vs Corporate Business)
    from WHAT DOMAIN they sell or work in (e.g. Cybersecurity, Telecom, Cloud).
    """
    titles_blob = " ".join(past_titles[:6]).lower()
    if not titles_blob:
        titles_blob = low_text[:800]

    commercial_pats = [
        "channel", "partner", "alliance", "sales", "account executive", "business development",
        "account manager", "customer success", "technology advisor", "marketing", "demand gen", "revops",
    ]
    technical_pats = [
        "software engineer", "backend", "frontend", "full stack", "devops", "sre",
        "site reliability", "network engineer", "security engineer", "soc analyst",
        "data engineer", "data scientist", "ml engineer", "systems administrator", "developer",
        "architect", "programmer", "firmware",
    ]
    business_pats = [
        "controller", "accountant", "finance", "fp&a", "attorney", "counsel", "paralegal",
        "recruiter", "human resources", "hrbp", "supply chain", "procurement", "nurse", "clinical",
    ]

    c_score = sum(2 for p in commercial_pats if p in titles_blob)
    t_score = sum(2 for p in technical_pats if p in titles_blob)
    b_score = sum(2 for p in business_pats if p in titles_blob)

    # Solutions / Pre-Sales Engineers or technical founders are hybrid
    if any(p in titles_blob for p in ["solutions engineer", "sales engineer", "solutions architect", "solution consultant", "forward deployed"]):
        return "hybrid"
    if c_score > 0 and t_score > 0 and abs(c_score - t_score) <= 2:
        return "hybrid"
    if c_score >= t_score and c_score >= b_score and c_score > 0:
        return "commercial"
    if t_score > c_score and t_score >= b_score and t_score > 0:
        return "technical"
    if b_score > 0:
        return "business"
    return "hybrid"


def _detect_industries(low_text: str) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Detect the candidate's real-world industry/market verticals from their resume."""
    scored: List[Dict[str, Any]] = []
    for vert in INDUSTRY_VERTICALS:
        hits: List[str] = []
        for kw in vert["keywords"]:
            if re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", low_text):
                hits.append(kw)
        if len(hits) >= 2 or (len(hits) == 1 and len(hits[0]) >= 7):
            scored.append({
                "id": vert["id"],
                "label": vert["label"],
                "shortLabel": vert["shortLabel"],
                "packIds": vert["packIds"],
                "score": len(hits),
                "hits": hits[:5],
            })
    scored.sort(key=lambda x: -x["score"])
    top = scored[:4]

    rec_packs: List[str] = []
    for item in top:
        for pid in item["packIds"]:
            if pid not in rec_packs:
                rec_packs.append(pid)
    return top, rec_packs


def _build_suggested_skills(
    suggested_tracks: List[str],
    detected_industries: List[Dict[str, Any]],
    existing_skills: List[str],
    dynamic_terms: List[str],
) -> List[str]:
    """Curate clickable '+ Suggested skills' tailored to the user's tracks & industries."""
    existing_low = {s.lower() for s in existing_skills} | {t.lower() for t in dynamic_terms[:12]}
    pool: List[str] = []
    for tid in suggested_tracks[:3]:
        pool.extend(SUGGESTED_SKILLS_BY_TRACK.get(tid, []))

    industry_extras: Dict[str, List[str]] = {
        "adtech-marketing": ["Performance Marketing", "Lead Generation", "AdTech", "Digital Media", "Paid Media", "Agency Sales"],
        "cybersecurity": ["Cybersecurity", "MSSP", "Zero Trust", "Cloud Security", "SOC / SIEM", "EDR / XDR"],
        "telecom-it": ["UCaaS", "CCaaS", "Managed IT", "SD-WAN", "Channel Partnerships", "Telecom"],
        "fintech": ["Fintech", "Payments", "Financial Services", "Enterprise SaaS", "Risk & Compliance"],
        "enterprise-saas": ["SaaS", "Enterprise Sales", "Cloud Platform", "AI / Automation", "Salesforce"],
        "healthcare": ["Healthcare", "HealthTech", "HIPAA", "Life Sciences", "Enterprise Sales"],
        "retail-ecommerce": ["Retail Media", "E-Commerce", "CPG", "Omnichannel", "Brand Partnerships"],
        "industrial-hardware": ["Robotics", "IoT", "Supply Chain", "Enterprise Hardware", "Manufacturing"],
    }
    for ind in detected_industries[:2]:
        pool.extend(industry_extras.get(ind["id"], []))

    if not pool:
        pool = ["SaaS", "Enterprise Sales", "Strategic Partnerships", "Account Management", "Product Strategy", "Data Analytics", "AI Automation", "Program Management"]

    out: List[str] = []
    seen = set()
    for s in pool:
        low = s.lower()
        if low in seen or any(low == ex or (len(low) >= 4 and low in ex) for ex in existing_low):
            continue
        seen.add(low)
        out.append(s)
        if len(out) >= 10:
            break
    return out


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
    recent_titles_blob = " ".join(past_titles[:3]).lower()
    all_titles_blob = " ".join(past_titles).lower()
    primary_persona = _detect_primary_persona(past_titles, low)

    # Score candidate affinity across ALL 19 universal job families
    # Heavily weight recent past titles & require persona compatibility!
    track_scores: List[Tuple[str, int]] = []
    for tr in TRACK_DEFINITIONS:
        tr_persona = tr.get("persona", "hybrid")
        # Never auto-suggest pure hands-on engineering tracks to a Commercial/Channel/Sales leader (or vice versa)
        if primary_persona == "commercial" and tr_persona == "technical":
            continue
        if primary_persona == "technical" and tr_persona == "commercial":
            continue

        score = 0
        for kw in tr["keywords"]:
            pat = rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])"
            if re.search(pat, recent_titles_blob):
                score += 8
            elif re.search(pat, all_titles_blob):
                score += 5
            elif re.search(pat, low):
                score += 1
        if score >= 3:
            track_scores.append((tr["id"], score))

    track_scores.sort(key=lambda x: -x[1])
    # Top 3-4 sharpest tracks for high-precision default targeting
    suggested_tracks = [tid for tid, _ in track_scores[:4]]

    dynamic_terms = _extract_dynamic_terms(cleaned_text, sorted(set(matched_keywords)))
    detected_industries, recommended_pack_ids = _detect_industries(low)
    suggested_skills = _build_suggested_skills(suggested_tracks, detected_industries, matched_skills, dynamic_terms)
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
    persona_label_map = {
        "commercial": "Commercial / Sales & Partnerships",
        "technical": "Engineering & Technical",
        "business": "Corporate & Operations",
        "hybrid": "Technical & Commercial Hybrid",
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
        "persona": primary_persona,
        "personaLabel": persona_label_map.get(primary_persona, "Hybrid"),
        "skills": matched_skills,
        "pastTitles": past_titles,
        "dynamicTerms": dynamic_terms,
        "matchedKeywords": sorted(set(matched_keywords)),
        "certifications": certifications,
        "suggestedTracks": suggested_tracks,
        "detectedIndustries": detected_industries,
        "recommendedPackIds": recommended_pack_ids,
        "suggestedSkills": suggested_skills,
        "hook": hook,
        "rawText": cleaned_text,
        "charCount": len(cleaned_text),
        "filename": filename,
    }
