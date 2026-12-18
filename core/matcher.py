"""Universal Two-Stage Matching Engine (Career-Agnostic & Resume-First):
Stage 1: Resume-First + Criteria Discovery
  - Matches jobs against the candidate's ACTUAL resume (past titles, dynamic resume
    keywords, and skill clusters) OR any selected job families / custom keywords,
    filtered by US/location preferences.
Stage 2: Resume Qualification Scorer (0-100%)
  - Scores each matched job on:
      * Dynamic Resume Term + Skill Overlap (45 pts)
      * Title & Career-Family Alignment (25 pts)
      * Seniority & Experience Alignment (20 pts)
      * Location / Remote Alignment (10 pts)
  - Produces matched strengths, potential gaps, and tailored <=300-char outreach drafts.
"""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

if TYPE_CHECKING:
    import aiohttp

from .resume_parser import INDUSTRY_VERTICALS, SENIORITY_LEVELS, SKILL_CATALOG, STOPWORDS, TRACK_DEFINITIONS

TRACK_BY_ID = {t["id"]: t for t in TRACK_DEFINITIONS}
INDUSTRY_BY_ID = {v["id"]: v for v in INDUSTRY_VERTICALS}

# Known employer -> primary market/industry vertical for high-accuracy Market Fit detection
COMPANY_INDUSTRY_MAP: Dict[str, str] = {
    # Fintech & Financial Services
    "stripe": "fintech", "plaid": "fintech", "ramp": "fintech", "brex": "fintech",
    "coinbase": "fintech", "robinhood": "fintech", "chime": "fintech", "sofi": "fintech",
    "affirm": "fintech", "mercury": "fintech", "adyen": "fintech", "wise": "fintech",
    "carta": "fintech", "ripple": "fintech", "paypal": "fintech", "visa": "fintech",
    "mastercard": "fintech", "capital one": "fintech", "wells fargo": "fintech",
    "citi": "fintech", "citibank": "fintech", "blackrock": "fintech", "pnc": "fintech",
    "state street": "fintech", "us bank": "fintech", "truist": "fintech",
    "travelers": "fintech", "allstate": "fintech", "experian": "fintech",
    # Cybersecurity & MSSP
    "crowdstrike": "cybersecurity", "cloudflare": "cybersecurity", "zscaler": "cybersecurity",
    "sentinelone": "cybersecurity", "wiz": "cybersecurity", "snyk": "cybersecurity",
    "okta": "cybersecurity", "huntress": "cybersecurity", "expel": "cybersecurity",
    "arctic wolf": "cybersecurity", "abnormal security": "cybersecurity", "rapid7": "cybersecurity",
    "rubrik": "cybersecurity", "netskope": "cybersecurity", "proofpoint": "cybersecurity",
    "tanium": "cybersecurity", "vanta": "cybersecurity", "drata": "cybersecurity",
    "esentire": "cybersecurity", "cyera": "cybersecurity", "chainguard": "cybersecurity",
    "island": "cybersecurity", "sublime security": "cybersecurity", "orca security": "cybersecurity",
    "torq": "cybersecurity", "pentera": "cybersecurity", "sophos": "cybersecurity",
    "connectwise": "cybersecurity", "kaseya": "cybersecurity", "jumpcloud": "cybersecurity",
    "tailscale": "cybersecurity", "cribl": "cybersecurity", "palo alto networks": "cybersecurity",
    # Telecom, UCaaS & Managed IT
    "cisco": "telecom-it", "genesys": "telecom-it", "ringcentral": "telecom-it",
    "five9": "telecom-it", "dialpad": "telecom-it", "nextiva": "telecom-it",
    "zoom": "telecom-it", "bandwidth": "telecom-it", "telnyx": "telecom-it",
    "aircall": "telecom-it", "appdirect": "telecom-it", "pax8": "telecom-it",
    "telarus": "telecom-it", "cato networks": "telecom-it", "aryaka": "telecom-it",
    "auvik": "telecom-it", "ninjaone": "telecom-it", "n-able": "telecom-it",
    "equinix": "telecom-it", "akamai": "telecom-it", "comcast": "telecom-it",
    # AdTech, MarTech & Digital Media
    "the trade desk": "adtech-marketing", "applovin": "adtech-marketing",
    "doubleverify": "adtech-marketing", "integral ad science": "adtech-marketing",
    "taboola": "adtech-marketing", "pubmatic": "adtech-marketing", "magnite": "adtech-marketing",
    "liveramp": "adtech-marketing", "stackadapt": "adtech-marketing", "moloco": "adtech-marketing",
    "criteo": "adtech-marketing", "attentive": "adtech-marketing", "iterable": "adtech-marketing",
    "sprout social": "adtech-marketing", "6sense": "adtech-marketing", "demandbase": "adtech-marketing",
    "klaviyo": "adtech-marketing", "braze": "adtech-marketing", "hubspot": "adtech-marketing",
    "amplitude": "adtech-marketing", "reddit": "adtech-marketing", "pinterest": "adtech-marketing",
    "roku": "adtech-marketing", "vox media": "adtech-marketing", "new york times": "adtech-marketing",
    "nbcuniversal": "adtech-marketing", "spotify": "adtech-marketing", "netflix": "adtech-marketing",
    "twitch": "adtech-marketing",
    # Healthcare & Biotech
    "pfizer": "healthcare", "merck": "healthcare", "moderna": "healthcare",
    "medtronic": "healthcare", "cigna": "healthcare", "veeva": "healthcare",
    "oscar health": "healthcare", "zocdoc": "healthcare", "recursion": "healthcare",
    "ginkgo bioworks": "healthcare",
    # Retail, E-Commerce & Consumer
    "walmart": "retail-ecommerce", "target": "retail-ecommerce", "nike": "retail-ecommerce",
    "unilever": "retail-ecommerce", "airbnb": "retail-ecommerce", "instacart": "retail-ecommerce",
    "toast": "retail-ecommerce", "carvana": "retail-ecommerce", "peloton": "retail-ecommerce",
    # Aerospace, Robotics & Hardware
    "spacex": "industrial-hardware", "anduril": "industrial-hardware", "boeing": "industrial-hardware",
    "rtx": "industrial-hardware", "general motors": "industrial-hardware", "3m": "industrial-hardware",
    "lucid motors": "industrial-hardware", "waymo": "industrial-hardware", "zoox": "industrial-hardware",
    "serve robotics": "industrial-hardware", "samsara": "industrial-hardware", "verkada": "industrial-hardware",
    "analog devices": "industrial-hardware", "bosch": "industrial-hardware", "flexport": "industrial-hardware",
}

SPECIALIZED_VERTICALS = {
    "fintech", "cybersecurity", "healthcare", "telecom-it", "adtech-marketing", "industrial-hardware"
}

NON_US_MARKERS = [
    # Europe & UK
    "united kingdom", "uk", "england", "scotland", "wales", "london", "manchester", "edinburgh", "belfast",
    "ireland", "dublin", "cork", "sweden", "stockholm", "gothenburg", "malmo",
    "switzerland", "zurich", "zürich", "geneva", "basel", "denmark", "copenhagen",
    "norway", "oslo", "finland", "helsinki", "germany", "berlin", "munich", "frankfurt", "hamburg",
    "france", "paris", "lyon", "spain", "madrid", "barcelona", "portugal", "lisbon", "porto",
    "italy", "milan", "rome", "belgium", "brussels", "antwerp", "netherlands", "amsterdam", "rotterdam",
    "austria", "vienna", "poland", "warsaw", "krakow", "kraków", "wroclaw", "czech", "czechia", "prague",
    "romania", "bucharest", "cluj", "hungary", "budapest", "greece", "athens", "luxembourg",
    "estonia", "tallinn", "lithuania", "vilnius", "latvia", "riga", "bulgaria", "sofia", "ukraine", "kyiv",
    "emea", "europe", "european union", "eu", "nordics", "dach", "benelux",
    # Americas (non-US)
    "canada", "toronto", "vancouver", "montreal", "montréal", "ottawa", "calgary", "edmonton", "waterloo",
    "ontario", "quebec", "british columbia", "alberta", "mexico", "mexico city", "guadalajara", "monterrey",
    "brazil", "sao paulo", "são paulo", "rio de janeiro", "argentina", "buenos aires",
    "colombia", "bogota", "bogotá", "medellin", "chile", "santiago", "peru", "lima", "costa rica", "uruguay",
    "latam", "latin america",
    # APAC & MEA
    "singapore", "australia", "sydney", "melbourne", "brisbane", "perth", "new zealand", "auckland", "wellington",
    "india", "bangalore", "bengaluru", "hyderabad", "mumbai", "pune", "gurgaon", "gurugram", "delhi", "noida", "chennai",
    "japan", "tokyo", "osaka", "korea", "south korea", "seoul", "china", "beijing", "shanghai", "shenzhen",
    "hong kong", "taiwan", "taipei", "philippines", "manila", "vietnam", "thailand", "bangkok",
    "indonesia", "jakarta", "malaysia", "kuala lumpur", "israel", "tel aviv",
    "uae", "united arab emirates", "dubai", "abu dhabi", "saudi arabia", "riyadh",
    "south africa", "cape town", "johannesburg", "egypt", "cairo", "nigeria", "lagos", "kenya", "nairobi",
    "turkey", "istanbul", "apac", "anz", "mena", "middle east", "africa",
]

US_MARKERS = [
    "united states", "usa", "u.s.", "u.s.a.", "remote us", "us remote", "remote - us", "remote (us)",
    "us-remote", "us only", "americas - us",
    "san diego", "san francisco", "new york", "nyc", "austin", "seattle", "boston", "chicago",
    "los angeles", "denver", "atlanta", "dallas", "houston", "miami", "phoenix", "philadelphia",
    "washington dc", "washington, dc", "washington, d.c.", "portland", "minneapolis", "raleigh",
    "charlotte", "nashville", "salt lake city", "detroit", "pittsburgh", "columbus", "indianapolis",
    "san jose", "palo alto", "mountain view", "sunnyvale", "irvine", "cambridge", "waltham",
    "california", "texas", "washington", "massachusetts", "colorado", "illinois", "virginia",
    "north carolina", "georgia", "florida", "new jersey", "pennsylvania", "ohio", "michigan",
    "arizona", "oregon", "utah", "minnesota", "tennessee", "maryland", "connecticut", "nevada",
    "wisconsin", "indiana", "missouri", "south carolina", "alabama", "louisiana", "kentucky",
]

US_STATE_ABBREV_RE = re.compile(
    r",\s*(?:AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC)\b"
)

NON_US_CURRENCY_RE = re.compile(
    r"(?:\b(?:SEK|GBP|EUR|CHF|AUD|CAD|JPY|INR|SGD|NZD|BRL|MXN|PLN|DKK|NOK|ZAR|AED|ILS)\b|[£€]\s*\d)"
)

GENERIC_TITLE_WORDS = {
    "senior", "staff", "principal", "lead", "junior", "associate", "head", "chief",
    "vice", "president", "director", "manager", "specialist", "analyst", "consultant",
    "representative", "coordinator", "united", "states", "remote", "hybrid", "global",
    "regional", "americas", "north", "america", "us", "usa", "iii", "iv", "ii",
}


def _detect_work_mode(loc_str: str, title: str = "", description: str = "") -> str:
    """Classify a role as 'remote', 'hybrid', or 'onsite'."""
    loc_low = (loc_str or "").lower()
    head_low = f"{loc_low} {(title or '').lower()} {(description or '')[:500].lower()}"
    if any(tok in loc_low for tok in ["hybrid"]) or re.search(r"\bhybrid\b|\bdays?\s*(?:a|per)\s*week\s*in\s*office\b", head_low):
        return "hybrid"
    if any(tok in loc_low for tok in ["remote", "distributed", "virtual", "anywhere", "work from home", "wfh"]):
        return "remote"
    if re.search(r"\b(?:fully\s+remote|100%\s+remote|remote\s*[-–—]\s*us|remote\s+us)\b", head_low):
        return "remote"
    return "onsite"


def _classify_location(
    loc_str: str,
    preferred_locations: List[str],
    work_modes: Optional[List[str]] = None,
    title: str = "",
    description: str = "",
) -> Tuple[str, bool, bool, str]:
    low = (loc_str or "").lower()
    pref_lows = [p.lower().strip() for p in preferred_locations if p.strip()]
    wants_remote = any("remote" in p for p in pref_lows)
    pref_cities = [p for p in pref_lows if "remote" not in p]
    # Also allow matching just the city name if user typed "Boston, MA"
    expanded_cities: List[str] = []
    for c in pref_cities:
        expanded_cities.append(c)
        if "," in c:
            city_only = c.split(",", 1)[0].strip()
            if len(city_only) >= 3 and city_only not in expanded_cities:
                expanded_cities.append(city_only)

    loc_raw = loc_str or ""
    has_us_marker = any(re.search(rf"(?<![a-z]){re.escape(m)}(?![a-z])", low) for m in US_MARKERS)
    has_non_us = any(re.search(rf"(?<![a-z]){re.escape(m)}(?![a-z])", low) for m in NON_US_MARKERS)
    # Match ", CA" / ", NY" etc. only when the location doesn't mention Canada
    has_us_state = bool(US_STATE_ABBREV_RE.search(loc_raw)) and "canada" not in low
    has_us = has_us_marker or has_us_state

    # Check non-US currency cues (e.g. "SEK 2,300,000" or "£95,000") when no US location is present
    desc_head = (description or "")[:2500]
    has_non_us_currency = bool(NON_US_CURRENCY_RE.search(f"{title} {desc_head}")) and not has_us
    if has_non_us_currency:
        has_non_us = True

    is_us_compatible = not (has_non_us and not has_us)

    work_mode = _detect_work_mode(loc_str, title, description)
    is_remote = work_mode == "remote"
    matches_city = any(c in low for c in expanded_cities)

    if work_modes:
        modes = {m.lower().strip() for m in work_modes if m}
        wants_remote = "remote" in modes
        mode_allowed = work_mode in modes
        if not mode_allowed:
            bucket = "remote_us" if (is_remote and is_us_compatible) else ("local" if matches_city else "other")
            return bucket, is_us_compatible, False, work_mode
        # For Hybrid or On-site when the user entered a target city, require that city!
        if work_mode in ("hybrid", "onsite") and expanded_cities and not matches_city:
            return "other", is_us_compatible, False, work_mode

    if matches_city and is_us_compatible:
        return "local", is_us_compatible, True, work_mode
    if is_remote and is_us_compatible:
        return "remote_us", True, wants_remote or not expanded_cities, work_mode
    return "other", is_us_compatible, (not expanded_cities), work_mode


def _job_persona(title: str) -> str:
    """Determines whether a job TITLE is a hands-on technical/coding role vs commercial/channel/sales vs corporate G&A."""
    t = (title or "").lower()
    if any(k in t for k in [
        "channel", "partner manager", "partner account", "partner sales", "partner enablement",
        "alliances", "account executive", "sales executive", "sales director", "sales manager",
        "business development", "account manager", "customer success", "renewals", "territory",
        "marketing", "demand gen", "revops", "revenue operations", "sales operations", "sales enablement",
    ]):
        return "commercial"
    if any(k in t for k in [
        "solutions engineer", "sales engineer", "solutions architect", "solution consultant",
        "forward deployed", "partner deployed", "customer engineer", "field ciso", "security advisor",
        "technology advisor", "pre-sales", "presales",
    ]):
        return "hybrid"
    if any(k in t for k in [
        "software engineer", "backend", "frontend", "full stack", "fullstack", "devops", "sre",
        "site reliability", "security engineer", "soc analyst", "security analyst", "penetration",
        "network engineer", "systems engineer", "systems administrator", "help desk", "helpdesk",
        "it support", "data engineer", "data scientist", "ml engineer", "ai engineer",
        "firmware", "hardware engineer", "qa engineer", "test engineer", "developer", "designer",
    ]):
        return "technical"
    if any(k in t for k in [
        "accountant", "accounting", "controller", "payroll", "tax ", "auditor", "attorney",
        "counsel", "paralegal", "recruiter", "recruiting", "talent acquisition", "hrbp",
        "human resources", "nurse", "pharmacist",
    ]):
        return "business"
    return "hybrid"


def classify_job_track(title: str, department: str, description: str) -> Optional[Dict[str, Any]]:
    title_low = (title or "").lower()
    dept_low = (department or "").lower()

    best_track = None
    best_score = 0
    for tr in TRACK_DEFINITIONS:
        score = 0
        for kw in tr["keywords"]:
            if kw in title_low:
                score += 6
            elif kw in dept_low:
                score += 2
        if score > best_score:
            best_score = score
            best_track = tr

    # Require at least a strong title or department signal — never misclassify solely from body boilerplate!
    if best_score >= 4:
        return best_track
    return None


def _detect_job_seniority(title: str, description: str) -> Tuple[str, float, Optional[int]]:
    t = (title or "").lower()
    for code, score, kws in SENIORITY_LEVELS:
        for kw in kws:
            if re.search(rf"(?<![a-z]){re.escape(kw.strip())}(?![a-z])", t):
                return code, score, _extract_min_years(description)
    return "mid", 2.0, _extract_min_years(description)


def _extract_min_years(description: str) -> Optional[int]:
    matches = [int(m) for m in re.findall(r"\b(\d{1,2})\+?\s*(?:years|yrs)\b", description or "", re.I) if 1 <= int(m) <= 20]
    return min(matches) if matches else None


def _extract_jd_skills(title: str, description: str) -> List[str]:
    blob = f"{title} {description}".lower()
    found: List[str] = []
    for skill_name, keywords in SKILL_CATALOG.items():
        if any(re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", blob) for kw in keywords):
            found.append(skill_name)
    return found


def _resume_title_tokens(profile: Dict[str, Any]) -> set:
    """Extracts meaningful domain words from the candidate's past titles (e.g. voip, telecom, sales, finance, cloud)."""
    blob = " ".join(profile.get("pastTitles") or []).lower()
    words = re.findall(r"[a-z0-9+#&\-]{3,}", blob)
    return {w for w in words if w not in GENERIC_TITLE_WORDS and w not in STOPWORDS}


def _dynamic_resume_affinity(job: Dict[str, Any], profile: Dict[str, Any]) -> Tuple[int, List[str]]:
    """Checks direct overlap between the user's OWN resume terms/titles and this job's title + JD."""
    title_low = (job.get("title") or "").lower()
    dept_low = (job.get("department") or "").lower()
    jd_low = f"{title_low} {dept_low} {(job.get('description') or '')[:3000].lower()}"

    resume_terms = profile.get("dynamicTerms") or []
    title_tokens = _resume_title_tokens(profile)

    score = 0
    hits: List[str] = []
    seen = set()

    for tok in title_tokens:
        if re.search(rf"(?<![a-z0-9]){re.escape(tok)}(?![a-z0-9])", title_low):
            score += 4
            if tok not in seen:
                seen.add(tok)
                hits.append(tok)

    for term in resume_terms:
        if len(term) < 3:
            continue
        pat = rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])"
        if re.search(pat, title_low):
            score += 4
            if term not in seen:
                seen.add(term)
                hits.append(term)
        elif re.search(pat, dept_low):
            score += 2
            if term not in seen:
                seen.add(term)
                hits.append(term)
        elif re.search(pat, jd_low):
            score += 1
            if term not in seen:
                seen.add(term)
                hits.append(term)

    return score, hits


def matches_criteria(
    job: Dict[str, Any],
    selected_tracks: List[str],
    preferred_locations: List[str],
    include_international: bool = False,
    custom_keywords: Optional[List[str]] = None,
    profile: Optional[Dict[str, Any]] = None,
    precision_mode: str = "strict",
    work_modes: Optional[List[str]] = None,
) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """Stage 1: Precision-First Resume + Criteria Discovery.
    Enforces Persona Guardrails and Work Mode (Remote / Hybrid / On-site) + City filters.
    """
    loc_bucket, is_us_compat, loc_ok, work_mode = _classify_location(
        job.get("location", ""),
        preferred_locations,
        work_modes=work_modes,
        title=job.get("title", ""),
        description=job.get("description", ""),
    )
    job["workMode"] = work_mode
    if not include_international and not is_us_compat:
        return False, None, loc_bucket
    if work_modes and not loc_ok:
        return False, None, loc_bucket

    title = job.get("title", "")
    title_low = title.lower()
    dept_low = (job.get("department") or "").lower()

    # Persona guardrail (huge precision win!)
    cand_persona = (profile or {}).get("persona") or "hybrid"
    job_p = _job_persona(title)
    if precision_mode == "strict":
        if cand_persona == "commercial" and job_p in ("technical", "business"):
            return False, None, loc_bucket
        if cand_persona == "technical" and job_p in ("commercial", "business"):
            return False, None, loc_bucket
        if cand_persona == "business" and job_p in ("technical", "commercial"):
            return False, None, loc_bucket

        # Also skip clearly mismatched entry-level SDR/BDR/Intern roles for Director/VP/10+ yr candidates
        cand_sen = float((profile or {}).get("seniorityScore") or 2.5)
        if cand_sen >= 3.5 and any(re.search(rf"\b{k}\b", title_low) for k in ["intern", "internship", "new grad", "sdr", "bdr", "sales development representative", "business development representative", "coordinator"]):
            return False, None, loc_bucket

    track = classify_job_track(title, job.get("department", ""), job.get("description", ""))
    blob = f"{title_low} {dept_low}"

    custom_hit = bool(custom_keywords and any(kw.lower().strip() in blob for kw in custom_keywords if kw.strip()))
    track_hit = bool(selected_tracks and track is not None and track["id"] in selected_tracks)

    # Direct resume match (requires title-level relevance in strict mode so boilerplate JDs don't leak in)
    resume_hit = False
    if profile:
        aff_score, _ = _dynamic_resume_affinity(job, profile)
        title_tokens = _resume_title_tokens(profile)
        title_overlap = sum(1 for tok in title_tokens if re.search(rf"(?<![a-z0-9]){re.escape(tok)}(?![a-z0-9])", title_low))
        if precision_mode == "strict":
            resume_hit = (title_overlap >= 1 and aff_score >= 6) or (not selected_tracks and title_overlap >= 1 and aff_score >= 4)
        else:
            resume_hit = aff_score >= (6 if selected_tracks else 4)

    if track_hit or custom_hit or resume_hit:
        if track is None:
            dept = (job.get("department") or "").strip()
            track = {
                "id": "resume-direct",
                "label": dept[:32] if dept else "Direct Resume Match",
                "group": "Matched to Your Resume",
            }
        return True, track, loc_bucket

    return False, None, loc_bucket


def _detect_job_industry(company_name: str, title: str, description: str) -> Optional[Dict[str, Any]]:
    """Identify the primary industry/market vertical of a job from its employer + JD."""
    comp_key = re.sub(r"\s+", " ", (company_name or "").lower()).strip()
    mapped_id = COMPANY_INDUSTRY_MAP.get(comp_key)
    if mapped_id and mapped_id in INDUSTRY_BY_ID:
        return INDUSTRY_BY_ID[mapped_id]

    blob = f"{comp_key} {(title or '').lower()} {(description or '')[:2200].lower()}"
    best_vert = None
    best_hits = 0
    for vert in INDUSTRY_VERTICALS:
        hits = sum(
            1 for kw in vert["keywords"]
            if re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", blob)
        )
        if hits > best_hits:
            best_hits = hits
            best_vert = vert
    if best_vert and best_hits >= 2:
        return best_vert
    return None


def _evaluate_industry_fit(
    job: Dict[str, Any],
    profile: Dict[str, Any],
    company_name: str = "",
) -> Tuple[str, str, str, int]:
    """Compare the job's market vertical against the candidate's resume industry verticals.

    Returns (status: 'match'|'stretch'|'neutral', short_label, badge_text, score_delta).
    """
    comp = company_name or job.get("companyName") or ""
    job_ind = _detect_job_industry(comp, job.get("title", ""), job.get("description", ""))
    if not job_ind:
        return "neutral", "", "", 0

    cand_inds = profile.get("detectedIndustries") or []
    cand_ids = {c.get("id") for c in cand_inds if isinstance(c, dict) and c.get("id")}
    # Also allow custom/added skills to satisfy an industry vertical
    extra_blob = " ".join(
        list(profile.get("skills") or []) + list(profile.get("dynamicTerms") or [])
    ).lower()
    for vert in INDUSTRY_VERTICALS:
        if any(re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", extra_blob) for kw in vert["keywords"][:8]):
            cand_ids.add(vert["id"])

    short = job_ind.get("shortLabel") or job_ind["label"]
    if job_ind["id"] in cand_ids:
        return "match", short, f"Industry Match: {short}", 4
    if job_ind["id"] in SPECIALIZED_VERTICALS and cand_ids:
        return "stretch", short, f"Industry stretch: {short} (not on resume)", -8
    return "neutral", short, "", 0


def score_job_fit(
    job: Dict[str, Any],
    track: Optional[Dict[str, Any]],
    loc_bucket: str,
    profile: Dict[str, Any],
    company_name: str = "",
) -> Dict[str, Any]:
    """Stage 2: Career-agnostic 0-100 Resume Qualification Scorer."""
    cand_skills = set(profile.get("skills") or [])
    cand_tracks = profile.get("suggestedTracks") or []
    cand_seniority = float(profile.get("seniorityScore") or 2.5)
    cand_years = int(profile.get("yearsExperience") or 5)

    jd_skills = _extract_jd_skills(job.get("title", ""), job.get("description", ""))
    matched_skills = [s for s in jd_skills if s in cand_skills]
    missing_skills = [s for s in jd_skills if s not in cand_skills]

    aff_score, dynamic_hits = _dynamic_resume_affinity(job, profile)

    # 1. Combined Skill Cluster + Direct Resume Keyword Overlap (0 - 44 pts)
    if jd_skills:
        cluster_ratio = len(matched_skills) / len(jd_skills)
        breadth_bonus = min(0.18, len(matched_skills) * 0.045)
        cluster_pts = min(1.0, cluster_ratio + breadth_bonus) * 30
    else:
        cluster_pts = 12

    dynamic_pts = min(14, aff_score * 1.4)
    skill_pts = round(min(44, cluster_pts + dynamic_pts))

    # 2. Title & Job-Family Affinity (0 - 26 pts)
    title_low = (job.get("title") or "").lower()
    title_tokens = _resume_title_tokens(profile)
    direct_title_hits = sum(1 for tok in title_tokens if re.search(rf"(?<![a-z0-9]){re.escape(tok)}(?![a-z0-9])", title_low))

    track_pts = 10
    if track and track["id"] in cand_tracks[:2]:
        track_pts = 24
    elif track and track["id"] in cand_tracks[:4]:
        track_pts = 20
    elif track and track["id"] in cand_tracks:
        track_pts = 16
    elif direct_title_hits >= 2:
        track_pts = 24
    elif direct_title_hits == 1:
        track_pts = 18

    if direct_title_hits >= 1:
        track_pts = min(26, track_pts + 2)

    # 3. Seniority & Years Alignment (0 - 20 pts)
    jd_sen_code, jd_sen_score, jd_min_years = _detect_job_seniority(job.get("title", ""), job.get("description", ""))
    diff = abs(cand_seniority - jd_sen_score)
    if diff <= 0.75:
        sen_pts = 20
    elif diff <= 1.5:
        sen_pts = 16
    elif diff <= 2.25:
        sen_pts = 11
    else:
        sen_pts = 6

    years_gap_note = None
    if jd_min_years is not None:
        if cand_years >= jd_min_years:
            sen_pts = min(20, sen_pts + 2)
        elif jd_min_years - cand_years <= 2:
            sen_pts = max(8, sen_pts - 2)
        else:
            sen_pts = max(4, sen_pts - 6)
            years_gap_note = f"Asks for {jd_min_years}+ yrs (resume ~{cand_years} yrs)"

    # 4. Location Alignment (0 - 10 pts)
    loc_pts = 10 if loc_bucket in ("local", "remote_us") else 6

    # 5. Market / Industry Vertical Alignment (-8 to +4 pts)
    ind_fit, ind_label, ind_badge, ind_delta = _evaluate_industry_fit(job, profile, company_name=company_name)

    total_score = max(15, min(99, skill_pts + track_pts + sen_pts + loc_pts + ind_delta))

    if total_score >= 76:
        fit_tier, fit_label = "strong", "Strong Fit"
    elif total_score >= 58:
        fit_tier, fit_label = "stretch", "Stretch Fit"
    else:
        fit_tier, fit_label = "low", "Low Fit"

    # Surface matched skills + distinctive resume terms so niche professions see THEIR exact strengths
    display_matches = list(matched_skills[:5])
    for term in dynamic_hits:
        pretty = term.upper() if len(term) <= 4 else term.title()
        if len(display_matches) < 6 and all(term.lower() not in m.lower() for m in display_matches):
            display_matches.append(pretty)

    gaps = list(missing_skills[:4])
    if ind_fit == "stretch" and ind_label:
        gaps.insert(0, f"{ind_label} industry background")
    if years_gap_note:
        gaps.append(years_gap_note)

    reasons: List[str] = []
    if display_matches:
        reasons.append(f"Matches {', '.join(display_matches[:3])}" + (f" (+{len(display_matches)-3} more)" if len(display_matches) > 3 else ""))
    if ind_fit == "match" and ind_label:
        reasons.append(f"{ind_label} vertical match")
    elif ind_fit == "stretch" and ind_label:
        reasons.append(f"New vertical ({ind_label}) — referral helps bridge")
    if track:
        reasons.append(track["label"])
    if loc_bucket == "local":
        reasons.append("Local city match")
    elif loc_bucket == "remote_us":
        reasons.append("Remote US")
    if jd_min_years and cand_years >= jd_min_years:
        reasons.append(f"Meets {jd_min_years}+ yrs bar")
    elif years_gap_note:
        reasons.append(years_gap_note)

    return {
        "fitScore": total_score,
        "fitTier": fit_tier,
        "fitLabel": fit_label,
        "qualified": fit_tier in ("strong", "stretch"),
        "matchedSkills": display_matches[:6],
        "missingSkills": gaps[:4],
        "industryFit": ind_fit,
        "industryLabel": ind_label,
        "industryBadge": ind_badge,
        "rationale": " · ".join(reasons) if reasons else "Matches your resume background and location criteria.",
        "breakdown": {
            "skills": skill_pts,
            "track": track_pts,
            "seniority": sen_pts,
            "location": loc_pts,
            "industry": ind_delta,
        },
        "jdSeniority": jd_sen_code,
    }


def _truncate_300(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= 300:
        return text
    return text[:297].rstrip() + "..."


def generate_outreach_draft(
    contact: Dict[str, Any],
    profile: Dict[str, Any],
    top_role: Optional[Dict[str, Any]] = None,
) -> Dict[str, str]:
    first = contact.get("firstName") or "there"
    company = contact.get("company") or "your team"
    ctype = contact.get("contactType") or "peer"

    cand_name = profile.get("candidateName") or "I"
    cand_url = profile.get("portfolioUrl") or ""
    url_tag = f" ({cand_url})" if cand_url else ""

    # Use role-specific matched skills first so drafts always reflect the user's real background!
    role_matches = (top_role or {}).get("matchedSkills") or []
    skills = role_matches or profile.get("skills") or profile.get("dynamicTerms") or []
    skill_snippet = ", ".join(skills[:2]) if skills else "my domain"
    role_title = top_role["title"] if top_role else ""

    if top_role:
        if ctype == "recruiter":
            direct = (
                f"Hi {first}—saw {company}'s {role_title} opening. My background aligns strongly on "
                f"{skill_snippet}{url_tag}. Would love to connect if you're supporting this search or could point me to the right recruiter!"
            )
            warm = (
                f"Hi {first}—wanted to flag {cand_name}{url_tag} for {company}'s {role_title} role. "
                f"Strong overlap on {skill_snippet} ({top_role.get('fitScore', 80)}% resume match). Worth a quick look!"
            )
        elif ctype == "hiring_leader":
            direct = (
                f"Hi {first}—noticed {company} is hiring for {role_title}. I bring deep hands-on experience in "
                f"{skill_snippet}{url_tag} and would love to connect if this sits near your org!"
            )
            warm = (
                f"Hi {first}—introducing {cand_name}{url_tag} for {company}'s {role_title} opening. "
                f"Directly relevant {skill_snippet} track record—happy to connect you two if helpful."
            )
        else:
            direct = (
                f"Hi {first}—hope you're doing well at {company}! I spotted the {role_title} opening and my "
                f"{skill_snippet} background is a tight fit{url_tag}. Would you be open to a quick chat or internal referral?"
            )
            warm = (
                f"Hi {first}—any chance you know the team hiring for {role_title} at {company}? "
                f"My colleague {cand_name}{url_tag} is a strong {skill_snippet} match and would love a warm intro."
            )
    else:
        if ctype == "agency":
            direct = (
                f"Hi {first}—exploring my next role across {skill_snippet}{url_tag}. "
                f"Would love to be on {company}'s radar if any of your clients are hiring in this space!"
            )
            warm = (
                f"Hi {first}—putting {cand_name}{url_tag} on your radar for {company}'s client searches "
                f"across {skill_snippet}. Strong operator with hands-on execution."
            )
        else:
            direct = (
                f"Hi {first}—hope all is well at {company}! I'm exploring new roles across {skill_snippet}{url_tag} "
                f"and would love to reconnect if anything relevant opens on your team."
            )
            warm = (
                f"Hi {first}—keeping {cand_name}{url_tag} on your radar at {company} for upcoming "
                f"{skill_snippet} openings. Happy to share more details anytime."
            )

    return {
        "directDraft": _truncate_300(direct),
        "warmIntroDraft": _truncate_300(warm),
    }


async def optional_gemini_refine(
    session: Any,
    api_key: str,
    profile: Dict[str, Any],
    top_jobs: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    import aiohttp
    if not api_key or not top_jobs:
        return top_jobs

    subset = top_jobs[:12]
    prompt_payload = {
        "candidate": {
            "name": profile.get("candidateName"),
            "seniority": profile.get("seniorityLabel"),
            "yearsExperience": profile.get("yearsExperience"),
            "pastTitles": profile.get("pastTitles", [])[:6],
            "skills": profile.get("skills", [])[:12],
            "certifications": profile.get("certifications", []),
            "resumeExcerpt": (profile.get("rawText") or "")[:2400],
        },
        "jobs": [
            {
                "id": j["id"],
                "company": j["companyName"],
                "title": j["title"],
                "location": j["location"],
                "descriptionExcerpt": (j.get("description") or "")[:1200],
            }
            for j in subset
        ],
    }

    instruction = (
        "You are an expert technical and executive recruiter. Score each job (0-100) for how well the candidate qualifies "
        "based strictly on their resume. Return ONLY a JSON array of objects with keys: "
        "id (string), fitScore (integer 0-100), rationale (concise 1-sentence reason <= 140 chars), "
        "missingSkills (array of up to 3 short strings)."
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    body = {
        "contents": [{"parts": [{"text": f"{instruction}\n\n{json.dumps(prompt_payload)}"}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
    }

    try:
        async with session.post(url, json=body, timeout=aiohttp.ClientTimeout(total=18)) as resp:
            if resp.status != 200:
                return top_jobs
            data = await resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
            if not isinstance(parsed, list):
                return top_jobs
            by_id = {str(item.get("id")): item for item in parsed if isinstance(item, dict)}
            for j in subset:
                upd = by_id.get(j["id"])
                if not upd:
                    continue
                score = max(10, min(99, int(upd.get("fitScore", j["fitScore"]))))
                j["fitScore"] = score
                j["fitTier"] = "strong" if score >= 76 else ("stretch" if score >= 58 else "low")
                j["fitLabel"] = "Strong Fit" if score >= 76 else ("Stretch Fit" if score >= 58 else "Low Fit")
                j["qualified"] = j["fitTier"] in ("strong", "stretch")
                if upd.get("rationale"):
                    j["rationale"] = str(upd["rationale"])[:180]
                if isinstance(upd.get("missingSkills"), list):
                    j["missingSkills"] = [str(x)[:40] for x in upd["missingSkills"][:3]]
                j["scoredBy"] = "gemini-2.5-flash"
    except Exception:
        return top_jobs

    return top_jobs
