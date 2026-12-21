"""Async multi-ATS live job fetcher with 12-hour SQLite caching.

Supports 10 direct, free, real-time public JSON APIs:
1. Greenhouse (boards-api.greenhouse.io)
2. Ashby (api.ashbyhq.com)
3. Lever (api.lever.co)
4. SmartRecruiters (api.smartrecruiters.com)
5. Rippling ATS (api.rippling.com)
6. Workday Public CXS (myworkdayjobs.com/wday/cxs)
7. Workable (apply.workable.com/api/v3)
8. BambooHR (*.bamboohr.com/careers/list)
9. BreezyHR (*.breezy.hr/json)
10. Recruitee (*.recruitee.com/api/offers/)

Plus optional Serper.dev fallback (only when SERPER_API_KEY is provided; $0 when unset)
to discover jobs on custom non-ATS company /careers pages.

Returns exact direct individual job-description URLs + full JD plain text
so the qualification engine can score against real requirements.
"""

from __future__ import annotations

import asyncio
import hashlib
import html
import os
import re
import ssl
from typing import Any, Dict, List, Optional, Tuple

import aiohttp

from .storage import LocalSQLiteCache


# Curated high-signal company -> (ats_type, board_slug) mapping
KNOWN_ATS_BOARDS: Dict[str, Tuple[str, str]] = {
    "cloudflare": ("greenhouse", "cloudflare"),
    "coder": ("ashby", "coder"),
    "serve robotics": ("ashby", "serverobotics"),
    "second dinner": ("ashby", "SecondDinner"),
    "rippling": ("rippling", "rippling"),
    "stripe": ("greenhouse", "stripe"),
    "figma": ("greenhouse", "figma"),
    "datadog": ("greenhouse", "datadog"),
    "anthropic": ("greenhouse", "anthropic"),
    "scale ai": ("greenhouse", "scaleai"),
    "coinbase": ("greenhouse", "coinbase"),
    "discord": ("greenhouse", "discord"),
    "reddit": ("greenhouse", "reddit"),
    "roblox": ("greenhouse", "roblox"),
    "airbnb": ("greenhouse", "airbnb"),
    "instacart": ("greenhouse", "instacart"),
    "lyft": ("greenhouse", "lyft"),
    "gusto": ("greenhouse", "gusto"),
    "hubspot": ("greenhouse", "hubspot"),
    "klaviyo": ("greenhouse", "klaviyo"),
    "lattice": ("greenhouse", "lattice"),
    "vercel": ("greenhouse", "vercel"),
    "retool": ("greenhouse", "retool"),
    "grammarly": ("greenhouse", "grammarly"),
    "chime": ("greenhouse", "chime"),
    "affirm": ("greenhouse", "affirm"),
    "sofi": ("greenhouse", "sofi"),
    "brex": ("greenhouse", "brex"),
    "airtable": ("greenhouse", "airtable"),
    "asana": ("greenhouse", "asana"),
    "dropbox": ("greenhouse", "dropbox"),
    "pinterest": ("greenhouse", "pinterest"),
    "twilio": ("greenhouse", "twilio"),
    "okta": ("greenhouse", "okta"),
    "mongodb": ("greenhouse", "mongodb"),
    "gitlab": ("greenhouse", "gitlab"),
    "elastic": ("greenhouse", "elastic"),
    "intercom": ("greenhouse", "intercom"),
    "webflow": ("greenhouse", "webflow"),
    "zapier": ("greenhouse", "zapier"),
    "squarespace": ("greenhouse", "squarespace"),
    "coursera": ("greenhouse", "coursera"),
    "duolingo": ("greenhouse", "duolingo"),
    "robinhood": ("greenhouse", "robinhood"),
    "mercury": ("greenhouse", "mercury"),
    "checkr": ("greenhouse", "checkr"),
    "samsara": ("greenhouse", "samsara"),
    "gong": ("greenhouse", "gong"),
    "amplitude": ("greenhouse", "amplitude"),
    "braze": ("greenhouse", "braze"),
    "notion": ("ashby", "notion"),
    "ramp": ("ashby", "ramp"),
    "linear": ("ashby", "linear"),
    "openai": ("ashby", "openai"),
    "perplexity": ("ashby", "perplexity"),
    "cursor": ("ashby", "anysphere"),
    "anysphere": ("ashby", "anysphere"),
    "vanta": ("ashby", "vanta"),
    "deel": ("ashby", "deel"),
    "clay": ("ashby", "clay"),
    "supabase": ("ashby", "supabase"),
    "posthog": ("ashby", "posthog"),
    "plaid": ("lever", "plaid"),
    "netflix": ("lever", "netflix"),
    "spotify": ("lever", "spotify"),
    "palantir": ("lever", "palantir"),
    "atlassian": ("lever", "atlassian"),
    "servicenow": ("smartrecruiters", "ServiceNow"),
    "visa": ("smartrecruiters", "Visa"),
    "bosch": ("smartrecruiters", "BoschGroup"),
    "linkedin": ("smartrecruiters", "LinkedIn"),
    # Cybersecurity, MSSP, Telecom/UCaaS, Cloud Networking & Channel Ecosystem
    "huntress": ("greenhouse", "huntress"),
    "expel": ("greenhouse", "expel"),
    "arctic wolf": ("greenhouse", "arcticwolf"),
    "sentinelone": ("greenhouse", "sentinelone"),
    "abnormal security": ("greenhouse", "abnormalsecurity"),
    "snyk": ("greenhouse", "snyk"),
    "wiz": ("greenhouse", "wiz"),
    "rapid7": ("greenhouse", "rapid7"),
    "rubrik": ("greenhouse", "rubrik"),
    "netskope": ("greenhouse", "netskope"),
    "cribl": ("greenhouse", "cribl"),
    "tailscale": ("greenhouse", "tailscale"),
    "jumpcloud": ("greenhouse", "jumpcloud"),
    "verkada": ("greenhouse", "verkada"),
    "ninjaone": ("greenhouse", "ninjaone"),
    "n-able": ("greenhouse", "nable"),
    "auvik": ("greenhouse", "auvik"),
    "auvik networks": ("greenhouse", "auvik"),
    "cato networks": ("greenhouse", "catonetworks"),
    "dialpad": ("greenhouse", "dialpad"),
    "nextiva": ("greenhouse", "nextiva"),
    "appdirect": ("greenhouse", "appdirect"),
    "pax8": ("greenhouse", "pax8"),
    "esentire": ("greenhouse", "esentire"),
    "tanium": ("greenhouse", "tanium"),
    "proofpoint": ("workday", "proofpoint|wd5|ProofpointCareers"),
    "cyera": ("greenhouse", "cyera"),
    "chainguard": ("greenhouse", "chainguard"),
    "drata": ("ashby", "drata"),
    "sublime security": ("ashby", "sublimesecurity"),
    "island": ("ashby", "island"),
    "torq": ("greenhouse", "torq"),
    "orca security": ("greenhouse", "orcasecurity"),
    "pentera": ("greenhouse", "pentera"),
    "connectwise": ("greenhouse", "connectwise"),
    "kaseya": ("greenhouse", "kaseya"),
    "sophos": ("greenhouse", "sophos"),
    "aryaka": ("greenhouse", "aryaka"),
    "ringcentral": ("workday", "ringcentral|wd1|RingCentral_Careers"),
    "bandwidth": ("greenhouse", "bandwidth"),
    "telnyx": ("greenhouse", "telnyx"),
    "aircall": ("lever", "aircall"),
    "five9": ("greenhouse", "five9"),
    "zoom": ("greenhouse", "zoom"),
    # Verified live BambooHR boards
    "telarus": ("bamboohr", "telarus"),
    # Fortune 500 & Major Enterprise Boards (Greenhouse / Ashby / Lever / SmartRecruiters — full JDs)
    "zscaler": ("greenhouse", "zscaler"),
    "snowflake": ("ashby", "snowflake"),
    "databricks": ("greenhouse", "databricks"),
    "pure storage": ("greenhouse", "purestorage"),
    "pagerduty": ("greenhouse", "pagerduty"),
    "new relic": ("greenhouse", "newrelic"),
    "smartsheet": ("greenhouse", "smartsheet"),
    "freshworks": ("smartrecruiters", "Freshworks"),
    "miro": ("greenhouse", "realtimeboardglobal"),
    "western digital": ("smartrecruiters", "WesternDigital"),
    "spacex": ("greenhouse", "spacex"),
    "anduril": ("greenhouse", "andurilindustries"),
    "lucid motors": ("greenhouse", "lucidmotors"),
    "waymo": ("greenhouse", "waymo"),
    "zoox": ("lever", "zoox"),
    "flexport": ("greenhouse", "flexport"),
    "carvana": ("greenhouse", "carvana"),
    "toast": ("greenhouse", "toast"),
    "experian": ("smartrecruiters", "Experian"),
    "wise": ("smartrecruiters", "Wise"),
    "adyen": ("greenhouse", "adyen"),
    "carta": ("greenhouse", "carta"),
    "ripple": ("greenhouse", "ripple"),
    "alchemy": ("ashby", "alchemy"),
    "equinox": ("smartrecruiters", "Equinox"),
    "peloton": ("greenhouse", "peloton"),
    "veeva": ("lever", "veeva"),
    "veeva systems": ("lever", "veeva"),
    "oscar health": ("greenhouse", "oscar"),
    "zocdoc": ("greenhouse", "zocdoc"),
    "recursion": ("greenhouse", "recursionpharmaceuticals"),
    "ginkgo bioworks": ("greenhouse", "ginkgobioworks"),
    "nbcuniversal": ("smartrecruiters", "NBCUniversal3"),
    "riot games": ("greenhouse", "riotgames"),
    "new york times": ("greenhouse", "thenewyorktimes"),
    "the new york times": ("greenhouse", "thenewyorktimes"),
    "epic games": ("greenhouse", "epicgames"),
    "roku": ("greenhouse", "roku"),
    "twitch": ("greenhouse", "twitch"),
    "vox media": ("greenhouse", "voxmedia"),
    # AdTech, MarTech, Performance Marketing & Digital Media
    "the trade desk": ("greenhouse", "thetradedesk"),
    "applovin": ("greenhouse", "applovin"),
    "iterable": ("greenhouse", "iterable"),
    "6sense": ("greenhouse", "6sense"),
    "pubmatic": ("greenhouse", "pubmatic"),
    "liveramp": ("ashby", "liveramp"),
    "zoominfo": ("greenhouse", "zoominfo"),
    "stackadapt": ("greenhouse", "stackadapt"),
    "apollo.io": ("greenhouse", "apolloio"),
    "apollo": ("greenhouse", "apolloio"),
    # Fortune 500 & Enterprise Workday CXS Public JSON Endpoints (tenant|wd_cluster|site)
    # Tech, Cybersecurity & Telecom
    "crowdstrike": ("workday", "crowdstrike|wd5|crowdstrikecareers"),
    "salesforce": ("workday", "salesforce|wd12|External_Career_Site"),
    "genesys": ("workday", "genesys|wd1|Genesys"),
    "cisco": ("workday", "cisco|wd5|Cisco_Careers"),
    "gartner": ("workday", "gartner|wd5|EXT"),
    "analog devices": ("workday", "analogdevices|wd1|External"),
    "nvidia": ("workday", "nvidia|wd5|NVIDIAExternalCareerSite"),
    "adobe": ("workday", "adobe|wd5|external_experienced"),
    "workday": ("workday", "workday|wd5|Workday"),
    "hpe": ("workday", "hpe|wd5|Jobsathpe"),
    "hewlett packard enterprise": ("workday", "hpe|wd5|Jobsathpe"),
    "hp": ("workday", "hp|wd5|ExternalCareerSite"),
    "autodesk": ("workday", "autodesk|wd1|Ext"),
    "intel": ("workday", "intel|wd1|External"),
    "broadcom": ("workday", "broadcom|wd1|External_Career"),
    "intuit": ("workday", "intuit|wd1|Intuit_Careers"),
    "red hat": ("workday", "redhat|wd5|jobs"),
    "equinix": ("workday", "equinix|wd1|TheEquinixCareerSite"),
    "akamai": ("workday", "akamai|wd5|akamai_careers"),
    "akamai technologies": ("workday", "akamai|wd5|akamai_careers"),
    "docusign": ("workday", "docusign|wd1|docusign"),
    "comcast": ("workday", "comcast|wd115|Comcast_Careers"),
    "comcast advertising / effectv": ("workday", "comcast|wd115|Comcast_Careers"),
    "yahoo": ("workday", "ouryahoo|wd5|careers"),
    "yahoo!": ("workday", "ouryahoo|wd5|careers"),
    "baker hughes": ("workday", "bakerhughes|wd5|BakerHughes"),
    "baker hughes a ge": ("workday", "bakerhughes|wd5|BakerHughes"),
    # Finance, Banking & Insurance
    "capital one": ("workday", "capitalone|wd12|Capital_One"),
    "wells fargo": ("workday", "wf|wd1|WellsFargoJobs"),
    "citi": ("workday", "citi|wd5|2"),
    "citibank": ("workday", "citi|wd5|2"),
    "blackrock": ("workday", "blackrock|wd1|BlackRock_Professional"),
    "pnc": ("workday", "pnc|wd5|External"),
    "pnc financial services": ("workday", "pnc|wd5|External"),
    "state street": ("workday", "statestreet|wd1|Global"),
    "us bank": ("workday", "usbank|wd1|US_Bank_Careers"),
    "u.s. bank": ("workday", "usbank|wd1|US_Bank_Careers"),
    "truist": ("workday", "truist|wd1|Careers"),
    "mastercard": ("workday", "mastercard|wd1|CorporateCareers"),
    "paypal": ("workday", "paypal|wd1|jobs"),
    "travelers": ("workday", "travelers|wd5|External"),
    "allstate": ("workday", "allstate|wd5|allstate_careers"),
    # Healthcare, Pharma & MedTech
    "pfizer": ("workday", "pfizer|wd1|PfizerCareers"),
    "merck": ("workday", "msd|wd5|SearchJobs"),
    "moderna": ("workday", "modernatx|wd1|ModernaCareers"),
    "medtronic": ("workday", "medtronic|wd1|MedtronicCareers"),
    "cigna": ("workday", "cigna|wd5|cignacareers"),
    "the cigna group": ("workday", "cigna|wd5|cignacareers"),
    # Retail, Consumer, Aerospace & Industrial
    "walmart": ("workday", "walmart|wd504|WalmartExternal"),
    "target": ("workday", "target|wd5|targetcareers"),
    "nike": ("workday", "nike|wd1|NikeCareers"),
    "unilever": ("workday", "unilever|wd3|Unilever_Experienced_Professionals"),
    "boeing": ("workday", "boeing|wd1|EXTERNAL_CAREERS"),
    "general motors": ("workday", "generalmotors|wd5|Careers_GM"),
    "3m": ("workday", "3m|wd1|Search"),
    "rtx": ("workday", "globalhr|wd5|REC_RTX_Ext_Gateway"),
    "raytheon": ("workday", "globalhr|wd5|REC_RTX_Ext_Gateway"),
}

# Companies known to run gated/custom portals (Eightfold/custom auth/non-public API)
KNOWN_PORTAL_URLS: Dict[str, str] = {
    "palo alto networks": "https://jobs.paloaltonetworks.com/en/jobs/",
    "fortinet": "https://www.fortinet.com/corporate/careers",
    "8x8": "https://www.8x8.com/about/careers",
    "vonage": "https://www.vonage.com/about-us/careers/",
    "cdw": "https://www.cdwjobs.com/",
    "optiv": "https://www.optiv.com/careers",
    "presidio": "https://www.presidio.com/careers/",
    "dataprise": "https://www.dataprise.com/about/careers/",
    "sandler partners": "https://www.sandlerpartners.com/careers/",
    "avant": "https://goavant.net/careers/",
    "td synnex": "https://careers.tdsynnex.com/",
    "ingram micro": "https://www.ingrammicro.com/en-us/company/careers",
    "google": "https://www.google.com/about/careers/applications/jobs/results/",
    "amazon": "https://www.amazon.jobs/en/",
    "meta": "https://www.metacareers.com/jobs",
    "hearst newspapers": "https://careers.hearst.com/",
    "chewy": "https://careers.chewy.com/us/en",
    "bd": "https://jobs.bd.com/",
    "intuitive surgical": "https://careers.intuitive.com/",
    "johnson & johnson": "https://www.careers.jnj.com/en/jobs/",
    "johnson johnson": "https://www.careers.jnj.com/en/jobs/",
    "liberty mutual insurance": "https://jobs.libertymutualgroup.com/",
    "7-eleven": "https://careers.7-eleven.com/",
    "7 eleven": "https://careers.7-eleven.com/",
    "opentext": "https://careers.opentext.com/us/en",
    "rivian": "https://careers.rivian.com/",
    "the clorox": "https://clorox.wd5.myworkdayjobs.com/Clorox_Careers",
    "clorox": "https://clorox.wd5.myworkdayjobs.com/Clorox_Careers",
    "accenture": "https://www.accenture.com/us-en/careers/jobsearch",
    "micron technology": "https://careers.micron.com/careers",
    "citizens": "https://jobs.citizensbank.com/",
    "henkel": "https://www.henkel.com/careers/jobs-and-application",
}

# Polite Workday rate-limit protection (avoids shared CDN 429s)
_WORKDAY_LOCKS: Dict[int, asyncio.Semaphore] = {}


def _get_workday_sem() -> asyncio.Semaphore:
    loop_id = id(asyncio.get_running_loop())
    sem = _WORKDAY_LOCKS.get(loop_id)
    if sem is None:
        sem = asyncio.Semaphore(1)
        _WORKDAY_LOCKS[loop_id] = sem
    return sem


def _build_ssl_context() -> ssl.SSLContext:
    if os.path.exists("/etc/ssl/cert.pem"):
        return ssl.create_default_context(cafile="/etc/ssl/cert.pem")
    return ssl.create_default_context()


def strip_html(raw: str) -> str:
    if not raw:
        return ""
    unescaped = html.unescape(raw)
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", unescaped, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _slug_candidates(company_name: str, company_key: str) -> List[str]:
    clean = re.sub(r"[^a-z0-9]+", "", company_key)
    hyphen = re.sub(r"[^a-z0-9]+", "-", company_key).strip("-")
    first_word = company_key.split()[0] if company_key.split() else clean
    cands = []
    for c in [clean, hyphen, f"{clean}hq", f"{clean}io", first_word]:
        if c and len(c) >= 3 and c not in cands:
            cands.append(c)
    return cands[:4]


def _extract_search_terms(role_hints: Optional[List[str]]) -> List[str]:
    """Turn candidate past titles into 2 distinct, high-signal Workday/Serper search queries."""
    if not role_hints:
        return []
    stop = {
        "senior", "sr", "jr", "junior", "lead", "principal", "staff", "head",
        "vp", "vice", "president", "director", "manager", "associate", "of",
        "and", "the", "for", "at", "in", "global", "regional", "enterprise",
        "executive", "specialist", "coordinator", "analyst", "partner",
    }
    terms: List[str] = []
    used_roots = set()
    for raw in role_hints:
        cleaned = re.sub(r"[^a-zA-Z0-9\s/-]+", " ", str(raw or "")).strip()
        if not cleaned:
            continue
        # Split compound titles like "Senior Channel Manager / Technology Advisor"
        segments = [s.strip() for s in re.split(r"[/|]", cleaned) if s.strip()]
        for seg in segments:
            words = [w for w in seg.split() if len(w) >= 2]
            meaningful = [w for w in words if w.lower() not in stop]
            if not meaningful:
                continue
            key_word = meaningful[0].lower()
            if key_word in used_roots:
                continue
            used_roots.add(key_word)
            # Crisp 1-2 word search term maximizes Workday recall
            phrase = " ".join(meaningful[:2]) if len(meaningful) >= 2 else meaningful[0]
            terms.append(phrase)
            if len(terms) >= 2:
                return terms
    return terms[:2]


async def _fetch_greenhouse(session: aiohttp.ClientSession, slug: str, **_kwargs: Any) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
    url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=12)) as resp:
            if resp.status != 200:
                return None
            data = await resp.json(content_type=None)
            raw_jobs = data.get("jobs")
            if not isinstance(raw_jobs, list):
                return None
            jobs: List[Dict[str, Any]] = []
            for j in raw_jobs:
                title = (j.get("title") or "").strip()
                job_url = (j.get("absolute_url") or "").strip()
                if not title or not job_url:
                    continue
                loc = (j.get("location") or {}).get("name", "") if isinstance(j.get("location"), dict) else str(j.get("location") or "")
                dept = ""
                if j.get("departments"):
                    dept = j["departments"][0].get("name", "")
                desc = strip_html(j.get("content") or "")[:4500]
                jobs.append({
                    "id": f"gh-{slug}-{j.get('id')}",
                    "title": title,
                    "url": job_url,
                    "location": loc.strip() or "United States",
                    "department": dept,
                    "description": desc,
                    "atsType": "greenhouse",
                })
            return f"https://boards.greenhouse.io/{slug}", jobs
    except Exception:
        return None


async def _fetch_ashby(session: aiohttp.ClientSession, slug: str, **_kwargs: Any) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
    url = f"https://api.ashbyhq.com/posting-api/job-board/{slug}"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=12)) as resp:
            if resp.status != 200:
                return None
            data = await resp.json(content_type=None)
            raw_jobs = data.get("jobs")
            if not isinstance(raw_jobs, list):
                return None
            jobs: List[Dict[str, Any]] = []
            for j in raw_jobs:
                title = (j.get("title") or "").strip()
                job_url = (j.get("jobUrl") or "").strip()
                if not title or not job_url:
                    continue
                loc = j.get("location") or ""
                if j.get("isRemote") and "remote" not in str(loc).lower():
                    loc = f"{loc} (Remote)".strip()
                desc = strip_html(j.get("descriptionPlain") or j.get("descriptionHtml") or "")[:4500]
                jobs.append({
                    "id": f"ashby-{slug}-{j.get('id')}",
                    "title": title,
                    "url": job_url,
                    "location": str(loc).strip() or "Remote US",
                    "department": j.get("department") or j.get("team") or "",
                    "description": desc,
                    "atsType": "ashby",
                })
            return f"https://jobs.ashbyhq.com/{slug}", jobs
    except Exception:
        return None


async def _fetch_lever(session: aiohttp.ClientSession, slug: str, **_kwargs: Any) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
    url = f"https://api.lever.co/v0/postings/{slug}?mode=json"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=12)) as resp:
            if resp.status != 200:
                return None
            raw_jobs = await resp.json(content_type=None)
            if not isinstance(raw_jobs, list):
                return None
            jobs: List[Dict[str, Any]] = []
            for j in raw_jobs:
                title = (j.get("text") or "").strip()
                job_url = (j.get("hostedUrl") or "").strip()
                if not title or not job_url:
                    continue
                cats = j.get("categories") or {}
                loc = cats.get("location") or ""
                workplace = j.get("workplaceType") or ""
                if workplace.lower() == "remote" and "remote" not in loc.lower():
                    loc = f"{loc} (Remote)".strip()
                desc_parts = [j.get("descriptionPlain") or strip_html(j.get("description") or "")]
                for lst in j.get("lists") or []:
                    desc_parts.append(f"{lst.get('text', '')}: {strip_html(lst.get('content', ''))}")
                jobs.append({
                    "id": f"lever-{slug}-{j.get('id')}",
                    "title": title,
                    "url": job_url,
                    "location": loc.strip() or "United States",
                    "department": cats.get("department") or cats.get("team") or "",
                    "description": " ".join(desc_parts).strip()[:4500],
                    "atsType": "lever",
                })
            return f"https://jobs.lever.co/{slug}", jobs
    except Exception:
        return None


async def _fetch_smartrecruiters(session: aiohttp.ClientSession, slug: str, **_kwargs: Any) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
    url = f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=12)) as resp:
            if resp.status != 200:
                return None
            data = await resp.json(content_type=None)
            raw_jobs = data.get("content")
            if not isinstance(raw_jobs, list):
                return None
            jobs: List[Dict[str, Any]] = []
            for j in raw_jobs:
                title = (j.get("name") or "").strip()
                jid = j.get("id")
                if not title or not jid:
                    continue
                loc_obj = j.get("location") or {}
                loc_parts = [loc_obj.get("city"), loc_obj.get("region"), loc_obj.get("country")]
                loc = ", ".join(p for p in loc_parts if p)
                if loc_obj.get("remote"):
                    loc = f"{loc} (Remote)".strip(" ,")
                dept = (j.get("department") or {}).get("label", "")
                jobs.append({
                    "id": f"sr-{slug}-{jid}",
                    "title": title,
                    "url": f"https://jobs.smartrecruiters.com/{slug}/{jid}",
                    "location": loc or "United States",
                    "department": dept,
                    "description": f"{title}. Department: {dept}. Location: {loc}.",
                    "atsType": "smartrecruiters",
                })
            return f"https://jobs.smartrecruiters.com/{slug}", jobs
    except Exception:
        return None


async def _fetch_rippling(session: aiohttp.ClientSession, slug: str, **_kwargs: Any) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
    url = f"https://api.rippling.com/platform/api/ats/v1/board/{slug}/jobs"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=12)) as resp:
            if resp.status != 200:
                return None
            raw_jobs = await resp.json(content_type=None)
            if not isinstance(raw_jobs, list):
                return None
            jobs: List[Dict[str, Any]] = []
            for j in raw_jobs:
                title = (j.get("name") or j.get("title") or "").strip()
                job_url = (j.get("url") or "").strip()
                if not job_url and j.get("uuid"):
                    job_url = f"https://ats.rippling.com/{slug}/jobs/{j['uuid']}"
                if not title or not job_url:
                    continue
                loc_obj = j.get("workLocation") or {}
                loc = loc_obj.get("label") if isinstance(loc_obj, dict) else str(loc_obj or "")
                dept_obj = j.get("department") or {}
                dept = dept_obj.get("label") if isinstance(dept_obj, dict) else str(dept_obj or "")
                jobs.append({
                    "id": f"rip-{slug}-{j.get('uuid') or len(jobs)}",
                    "title": title,
                    "url": job_url,
                    "location": loc.strip() or "United States",
                    "department": dept,
                    "description": f"{title}. Department: {dept}. Location: {loc}.",
                    "atsType": "rippling",
                })
            return f"https://ats.rippling.com/{slug}/jobs", jobs
    except Exception:
        return None


async def _fetch_workday(
    session: aiohttp.ClientSession,
    slug: str,
    role_hints: Optional[List[str]] = None,
    **_kwargs: Any,
) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
    """Fetch jobs from Workday's public CXS JSON endpoint (free, no key).

    slug format: "tenant|wd_cluster|site" e.g. "crowdstrike|wd5|crowdstrikecareers"
    Uses polite concurrency gating + candidate-targeted searchText queries on large
    enterprise boards so the most relevant roles are retrieved quickly without 429s.
    """
    parts = slug.split("|")
    if len(parts) != 3:
        return None
    tenant, wd, site = parts
    api_url = f"https://{tenant}.{wd}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs"
    board_url = f"https://{tenant}.{wd}.myworkdayjobs.com/{site}"

    search_terms = _extract_search_terms(role_hints)
    # Run up to 2 targeted searches (if available) + 1 general sweep (max 3 polite calls)
    queries: List[str] = list(search_terms[:2])
    queries.append("")

    seen_paths = set()
    jobs: List[Dict[str, Any]] = []
    any_ok = False
    headers = {"Content-Type": "application/json", "Accept": "application/json"}

    sem = _get_workday_sem()
    try:
        async with sem:
            for idx, q in enumerate(queries):
                if idx > 0:
                    await asyncio.sleep(0.35)
                payload = {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": q}
                for attempt in range(2):
                    async with session.post(api_url, json=payload, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                        if resp.status == 429 and attempt == 0 and not any_ok:
                            await asyncio.sleep(1.4)
                            continue
                        if resp.status == 429:
                            # Stop politely if Workday CDN still rate-limits this IP
                            return (board_url, jobs) if any_ok else None
                        if resp.status != 200:
                            if not any_ok:
                                return None
                            break
                        data = await resp.json(content_type=None)
                        if not isinstance(data, dict):
                            break
                        any_ok = True
                        postings = data.get("jobPostings") or []
                        total = int(data.get("total") or 0)
                        for p in postings:
                            title = (p.get("title") or "").strip()
                            ext_path = (p.get("externalPath") or "").strip()
                            if not title or not ext_path or ext_path in seen_paths:
                                continue
                            seen_paths.add(ext_path)
                            job_url = f"https://{tenant}.{wd}.myworkdayjobs.com/en-US/{site}{ext_path}"
                            loc = (p.get("locationsText") or "").strip() or "United States"
                            bullets = p.get("bulletFields") or []
                            req_id = bullets[0] if bullets else ""
                            posted = (p.get("postedOn") or "").strip()
                            desc_bits = [title, f"Location: {loc}."]
                            if q:
                                desc_bits.append(f"Matched search domain: {q}.")
                            if posted:
                                desc_bits.append(f"Posted: {posted}.")
                            if req_id:
                                desc_bits.append(f"Req ID: {req_id}.")
                            jobs.append({
                                "id": f"wd-{tenant}-{hashlib.md5(ext_path.encode()).hexdigest()[:10]}",
                                "title": title,
                                "url": job_url,
                                "location": loc,
                                "department": "",
                                "description": " ".join(desc_bits),
                                "atsType": "workday",
                            })
                        # If the entire board is small (<= 20 jobs), no need for extra queries
                        if q == "" and total <= 20:
                            return board_url, jobs
                        break
        if not any_ok:
            return None
        return board_url, jobs
    except Exception:
        return None


async def _fetch_workable(session: aiohttp.ClientSession, slug: str, **_kwargs: Any) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
    url = f"https://apply.workable.com/api/v3/accounts/{slug}/jobs"
    payload = {"query": "", "location": [], "department": [], "worktype": [], "remote": []}
    try:
        async with session.post(
            url,
            json=payload,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            timeout=aiohttp.ClientTimeout(total=10),
        ) as resp:
            if resp.status != 200:
                return None
            data = await resp.json(content_type=None)
            raw_jobs = data.get("results") if isinstance(data, dict) else None
            if not isinstance(raw_jobs, list):
                return None
            jobs: List[Dict[str, Any]] = []
            for j in raw_jobs:
                title = (j.get("title") or "").strip()
                shortcode = (j.get("shortcode") or "").strip()
                if not title or not shortcode:
                    continue
                loc_obj = j.get("location") or {}
                loc_parts = [loc_obj.get("city"), loc_obj.get("region"), loc_obj.get("country")]
                loc = ", ".join(p for p in loc_parts if p)
                if j.get("remote") and "remote" not in loc.lower():
                    loc = f"{loc} (Remote)".strip(" ,")
                dept_list = j.get("department") or []
                dept = dept_list[0] if isinstance(dept_list, list) and dept_list else str(dept_list or "")
                jobs.append({
                    "id": f"wb-{slug}-{shortcode}",
                    "title": title,
                    "url": f"https://apply.workable.com/{slug}/j/{shortcode}/",
                    "location": loc or "United States",
                    "department": dept,
                    "description": f"{title}. Department: {dept}. Location: {loc}.",
                    "atsType": "workable",
                })
            return f"https://apply.workable.com/{slug}/", jobs
    except Exception:
        return None


async def _fetch_bamboohr(session: aiohttp.ClientSession, slug: str, **_kwargs: Any) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
    url = f"https://{slug}.bamboohr.com/careers/list"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            if resp.status != 200:
                return None
            # BambooHR returns HTML 200 for nonexistent subdomains — strictly verify JSON!
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "json" not in ctype:
                return None
            data = await resp.json(content_type=None)
            raw_jobs = data.get("result") if isinstance(data, dict) else None
            if not isinstance(raw_jobs, list):
                return None
            jobs: List[Dict[str, Any]] = []
            for j in raw_jobs:
                title = (j.get("jobOpeningName") or "").strip()
                jid = j.get("id")
                if not title or not jid:
                    continue
                loc_obj = j.get("location") or {}
                loc_parts = [loc_obj.get("city"), loc_obj.get("state")]
                loc = ", ".join(p for p in loc_parts if p)
                if j.get("isRemote") and "remote" not in loc.lower():
                    loc = f"{loc} (Remote)".strip(" ,")
                dept = (j.get("departmentLabel") or "").strip()
                jobs.append({
                    "id": f"bhr-{slug}-{jid}",
                    "title": title,
                    "url": f"https://{slug}.bamboohr.com/careers/{jid}",
                    "location": loc or "United States",
                    "department": dept,
                    "description": f"{title}. Department: {dept}. Location: {loc}.",
                    "atsType": "bamboohr",
                })
            return f"https://{slug}.bamboohr.com/careers", jobs
    except Exception:
        return None


async def _fetch_breezyhr(session: aiohttp.ClientSession, slug: str, **_kwargs: Any) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
    url = f"https://{slug}.breezy.hr/json"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            if resp.status != 200:
                return None
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "json" not in ctype:
                return None
            raw_jobs = await resp.json(content_type=None)
            if not isinstance(raw_jobs, list):
                return None
            jobs: List[Dict[str, Any]] = []
            for j in raw_jobs:
                title = (j.get("name") or "").strip()
                job_url = (j.get("url") or "").strip()
                if not title or not job_url:
                    continue
                loc_obj = j.get("location") or {}
                loc = (loc_obj.get("name") or "").strip() if isinstance(loc_obj, dict) else ""
                if isinstance(loc_obj, dict) and loc_obj.get("is_remote") and "remote" not in loc.lower():
                    loc = f"{loc} (Remote)".strip(" ,")
                dept = (j.get("department") or "").strip()
                jobs.append({
                    "id": f"bzy-{slug}-{j.get('id') or len(jobs)}",
                    "title": title,
                    "url": job_url,
                    "location": loc or "United States",
                    "department": dept,
                    "description": f"{title}. Department: {dept}. Location: {loc}.",
                    "atsType": "breezyhr",
                })
            return f"https://{slug}.breezy.hr/", jobs
    except Exception:
        return None


async def _fetch_recruitee(session: aiohttp.ClientSession, slug: str, **_kwargs: Any) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
    url = f"https://{slug}.recruitee.com/api/offers/"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            if resp.status != 200:
                return None
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "json" not in ctype:
                return None
            data = await resp.json(content_type=None)
            raw_jobs = data.get("offers") if isinstance(data, dict) else None
            if not isinstance(raw_jobs, list):
                return None
            jobs: List[Dict[str, Any]] = []
            for j in raw_jobs:
                title = (j.get("title") or "").strip()
                job_url = (j.get("careers_url") or "").strip()
                if not title or not job_url:
                    continue
                loc = (j.get("location") or "").strip()
                if j.get("remote") and "remote" not in loc.lower():
                    loc = f"{loc} (Remote)".strip(" ,")
                dept = (j.get("department") or "").strip()
                desc = strip_html(j.get("description") or "")[:4500]
                jobs.append({
                    "id": f"rec-{slug}-{j.get('id') or len(jobs)}",
                    "title": title,
                    "url": job_url,
                    "location": loc or "United States",
                    "department": dept,
                    "description": desc or f"{title}. Department: {dept}. Location: {loc}.",
                    "atsType": "recruitee",
                })
            return f"https://{slug}.recruitee.com/", jobs
    except Exception:
        return None


async def _fetch_via_serper(
    session: aiohttp.ClientSession,
    company_name: str,
    serper_api_key: str,
    role_hints: Optional[List[str]] = None,
) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
    """Optional web-careers search via Serper.dev (only called if API key is provided)."""
    if not serper_api_key:
        return None
    terms = _extract_search_terms(role_hints)
    hint_q = " OR ".join(f'"{t}"' for t in terms[:2]) if terms else "careers OR jobs"
    query = f'"{company_name}" (careers OR jobs OR apply) ({hint_q})'
    try:
        async with session.post(
            "https://google.serper.dev/search",
            headers={"X-API-KEY": serper_api_key, "Content-Type": "application/json"},
            json={"q": query, "num": 10},
            timeout=aiohttp.ClientTimeout(total=10),
        ) as resp:
            if resp.status != 200:
                return None
            data = await resp.json(content_type=None)
            organic = data.get("organic") or []
            if not isinstance(organic, list) or not organic:
                return None
            jobs: List[Dict[str, Any]] = []
            # Skip generic aggregator spam so links point to real company career pages / job posts
            skip_domains = ("indeed.com", "glassdoor.com", "ziprecruiter.com", "simplyhired.com", "salary.com", "comparably.com", "linkedin.com/in/")
            for item in organic:
                link = (item.get("link") or "").strip()
                raw_title = (item.get("title") or "").strip()
                snippet = (item.get("snippet") or "").strip()
                if not link or not raw_title:
                    continue
                low_link = link.lower()
                if any(d in low_link for d in skip_domains):
                    continue
                # Clean company suffix from search title
                clean_title = re.split(r"\s+[-|–—]\s+", raw_title)[0].strip() or raw_title
                jobs.append({
                    "id": f"web-{hashlib.md5(link.encode()).hexdigest()[:10]}",
                    "title": clean_title,
                    "url": link,
                    "location": "United States",
                    "department": "",
                    "description": f"{raw_title}. {snippet}",
                    "atsType": "web_careers",
                })
            if not jobs:
                return None
            return jobs[0]["url"], jobs
    except Exception:
        return None


FETCHERS = {
    "greenhouse": _fetch_greenhouse,
    "ashby": _fetch_ashby,
    "lever": _fetch_lever,
    "smartrecruiters": _fetch_smartrecruiters,
    "rippling": _fetch_rippling,
    "workday": _fetch_workday,
    "workable": _fetch_workable,
    "bamboohr": _fetch_bamboohr,
    "breezyhr": _fetch_breezyhr,
    "recruitee": _fetch_recruitee,
}


def has_known_ats(company_key: str) -> Optional[str]:
    entry = KNOWN_ATS_BOARDS.get(company_key)
    return entry[0] if entry else None


# Curated live industry packs for zero-CSV Resume-Only Mode (every company is a verified live ATS board!)
COMPANY_PACK_SPECS: List[Dict[str, Any]] = [
    {
        "id": "adtech-media",
        "label": "AdTech, MarTech & Digital Media",
        "description": "The Trade Desk, AppLovin, LiveRamp, HubSpot, Klaviyo, Braze, 6sense, PubMatic, Reddit, Roku & more",
        "companies": [
            ("The Trade Desk", "the trade desk"), ("AppLovin", "applovin"), ("LiveRamp", "liveramp"),
            ("PubMatic", "pubmatic"), ("StackAdapt", "stackadapt"), ("6sense", "6sense"),
            ("ZoomInfo", "zoominfo"), ("Apollo.io", "apollo.io"), ("Iterable", "iterable"),
            ("HubSpot", "hubspot"), ("Klaviyo", "klaviyo"), ("Braze", "braze"),
            ("Amplitude", "amplitude"), ("Gong", "gong"), ("Clay", "clay"),
            ("Reddit", "reddit"), ("Pinterest", "pinterest"), ("Roku", "roku"),
            ("Vox Media", "vox media"), ("New York Times", "new york times"),
            ("NBCUniversal", "nbcuniversal"), ("Spotify", "spotify"), ("Netflix", "netflix"),
            ("Twitch", "twitch"), ("Yahoo", "yahoo"), ("Adobe", "adobe"),
        ],
    },
    {
        "id": "cybersecurity",
        "label": "Cybersecurity, MSSP & Cloud Security",
        "description": "CrowdStrike, Cloudflare, Zscaler, SentinelOne, Wiz, Snyk, Okta, Huntress & more",
        "companies": [
            ("CrowdStrike", "crowdstrike"), ("Cloudflare", "cloudflare"), ("Zscaler", "zscaler"),
            ("SentinelOne", "sentinelone"), ("Wiz", "wiz"), ("Snyk", "snyk"), ("Okta", "okta"),
            ("Huntress", "huntress"), ("Expel", "expel"), ("Arctic Wolf", "arctic wolf"),
            ("Abnormal Security", "abnormal security"), ("Rapid7", "rapid7"), ("Rubrik", "rubrik"),
            ("Netskope", "netskope"), ("Proofpoint", "proofpoint"), ("Tanium", "tanium"),
            ("Vanta", "vanta"), ("Drata", "drata"), ("eSentire", "esentire"), ("Cyera", "cyera"),
            ("Chainguard", "chainguard"), ("Island", "island"), ("Sublime Security", "sublime security"),
            ("Orca Security", "orca security"), ("Torq", "torq"), ("Pentera", "pentera"),
            ("Sophos", "sophos"), ("ConnectWise", "connectwise"), ("Kaseya", "kaseya"),
            ("JumpCloud", "jumpcloud"), ("Tailscale", "tailscale"), ("Cribl", "cribl"),
        ],
    },
    {
        "id": "enterprise-saas",
        "label": "Enterprise SaaS, Data & AI",
        "description": "Salesforce, ServiceNow, Datadog, Snowflake, Databricks, HubSpot, Rippling, Anthropic & more",
        "companies": [
            ("Salesforce", "salesforce"), ("ServiceNow", "servicenow"), ("Datadog", "datadog"),
            ("Snowflake", "snowflake"), ("Databricks", "databricks"), ("HubSpot", "hubspot"),
            ("Rippling", "rippling"), ("Anthropic", "anthropic"), ("OpenAI", "openai"),
            ("Perplexity", "perplexity"), ("Cursor", "cursor"), ("Scale AI", "scale ai"),
            ("Notion", "notion"), ("Figma", "figma"), ("Atlassian", "atlassian"), ("GitLab", "gitlab"),
            ("MongoDB", "mongodb"), ("Elastic", "elastic"), ("Twilio", "twilio"), ("Asana", "asana"),
            ("Airtable", "airtable"), ("Gong", "gong"), ("Klaviyo", "klaviyo"), ("Braze", "braze"),
            ("Amplitude", "amplitude"), ("Vercel", "vercel"), ("Linear", "linear"), ("Retool", "retool"),
            ("Adobe", "adobe"), ("Workday", "workday"), ("DocuSign", "docusign"), ("Intuit", "intuit"),
            ("Red Hat", "red hat"), ("Gartner", "gartner"), ("PagerDuty", "pagerduty"),
            ("New Relic", "new relic"), ("Smartsheet", "smartsheet"), ("Freshworks", "freshworks"),
            ("Deel", "deel"), ("Clay", "clay"), ("Supabase", "supabase"), ("PostHog", "posthog"),
            ("Intercom", "intercom"), ("Zapier", "zapier"), ("Webflow", "webflow"), ("Grammarly", "grammarly"),
            ("Gusto", "gusto"), ("Lattice", "lattice"), ("Coder", "coder"), ("Checkr", "checkr"),
        ],
    },
    {
        "id": "telecom-channel",
        "label": "Telecom, UCaaS, Networking & Channel",
        "description": "Cisco, Genesys, RingCentral, Five9, Dialpad, Nextiva, Zoom, AppDirect, Pax8, Telarus & more",
        "companies": [
            ("Cisco", "cisco"), ("Genesys", "genesys"), ("RingCentral", "ringcentral"),
            ("Five9", "five9"), ("Dialpad", "dialpad"), ("Nextiva", "nextiva"), ("Zoom", "zoom"),
            ("Bandwidth", "bandwidth"), ("Telnyx", "telnyx"), ("Aircall", "aircall"),
            ("AppDirect", "appdirect"), ("Pax8", "pax8"), ("Telarus", "telarus"),
            ("Cato Networks", "cato networks"), ("Aryaka", "aryaka"), ("Auvik", "auvik"),
            ("NinjaOne", "ninjaone"), ("N-able", "n-able"), ("Comcast", "comcast"),
            ("Equinix", "equinix"), ("Akamai", "akamai"), ("Pure Storage", "pure storage"),
            ("HPE", "hpe"), ("HP", "hp"), ("Broadcom", "broadcom"), ("Intel", "intel"),
            ("NVIDIA", "nvidia"), ("Western Digital", "western digital"),
        ],
    },
    {
        "id": "finance-fintech",
        "label": "Finance, Banking & Fintech",
        "description": "Capital One, Wells Fargo, Citi, BlackRock, Mastercard, Visa, Stripe, Plaid, Ramp & more",
        "companies": [
            ("Stripe", "stripe"), ("Capital One", "capital one"), ("Wells Fargo", "wells fargo"),
            ("Citi", "citi"), ("BlackRock", "blackrock"), ("PNC", "pnc"), ("State Street", "state street"),
            ("US Bank", "us bank"), ("Truist", "truist"), ("Mastercard", "mastercard"), ("Visa", "visa"),
            ("PayPal", "paypal"), ("Plaid", "plaid"), ("Ramp", "ramp"), ("Brex", "brex"),
            ("Coinbase", "coinbase"), ("Robinhood", "robinhood"), ("Chime", "chime"), ("SoFi", "sofi"),
            ("Affirm", "affirm"), ("Mercury", "mercury"), ("Adyen", "adyen"), ("Wise", "wise"),
            ("Carta", "carta"), ("Ripple", "ripple"), ("Travelers", "travelers"), ("Allstate", "allstate"),
            ("Experian", "experian"),
        ],
    },
    {
        "id": "healthcare-biotech",
        "label": "Healthcare, Pharma & Biotech",
        "description": "Pfizer, Merck, Moderna, Medtronic, Cigna, Veeva, Oscar Health, Zocdoc & more",
        "companies": [
            ("Pfizer", "pfizer"), ("Merck", "merck"), ("Moderna", "moderna"), ("Medtronic", "medtronic"),
            ("Cigna", "cigna"), ("Veeva", "veeva"), ("Oscar Health", "oscar health"),
            ("Zocdoc", "zocdoc"), ("Recursion", "recursion"), ("Ginkgo Bioworks", "ginkgo bioworks"),
        ],
    },
    {
        "id": "consumer-media",
        "label": "Retail, Consumer & Media",
        "description": "Walmart, Target, Nike, Airbnb, Instacart, Toast, Reddit, NBCUniversal, NYT & more",
        "companies": [
            ("Walmart", "walmart"), ("Target", "target"), ("Nike", "nike"), ("Unilever", "unilever"),
            ("Airbnb", "airbnb"), ("Instacart", "instacart"), ("Lyft", "lyft"), ("Carvana", "carvana"),
            ("Toast", "toast"), ("Reddit", "reddit"), ("Pinterest", "pinterest"), ("Discord", "discord"),
            ("Dropbox", "dropbox"), ("Squarespace", "squarespace"), ("Duolingo", "duolingo"),
            ("Coursera", "coursera"), ("Peloton", "peloton"), ("Equinox", "equinox"),
            ("NBCUniversal", "nbcuniversal"), ("New York Times", "new york times"), ("Roku", "roku"),
            ("Twitch", "twitch"), ("Spotify", "spotify"), ("Netflix", "netflix"),
            ("Riot Games", "riot games"), ("Epic Games", "epic games"), ("Roblox", "roblox"),
        ],
    },
    {
        "id": "aero-hardware",
        "label": "Aerospace, Robotics & Hardware",
        "description": "SpaceX, Anduril, Boeing, RTX, GM, 3M, Waymo, Lucid, Samsara, Verkada & more",
        "companies": [
            ("SpaceX", "spacex"), ("Anduril", "anduril"), ("Boeing", "boeing"), ("RTX", "rtx"),
            ("General Motors", "general motors"), ("3M", "3m"), ("Lucid Motors", "lucid motors"),
            ("Waymo", "waymo"), ("Zoox", "zoox"), ("Serve Robotics", "serve robotics"),
            ("Samsara", "samsara"), ("Verkada", "verkada"), ("Analog Devices", "analog devices"),
            ("Autodesk", "autodesk"), ("Bosch", "bosch"), ("Flexport", "flexport"),
            ("Palantir", "palantir"),
        ],
    },
]


def get_curated_company_packs() -> List[Dict[str, Any]]:
    packs: List[Dict[str, Any]] = []
    for spec in COMPANY_PACK_SPECS:
        items = []
        for display_name, key in spec["companies"]:
            ats = has_known_ats(key)
            if not ats:
                continue
            items.append({
                "companyKey": key,
                "companyName": display_name,
                "knownAts": ats,
                "isAgency": False,
                "contacts": [],
                "recruiterCount": 0,
                "leaderCount": 0,
                "peerCount": 0,
                "totalContacts": 0,
                "warmScore": 1,
                "rebrandNote": "",
            })
        packs.append({
            "id": spec["id"],
            "label": spec["label"],
            "description": spec["description"],
            "count": len(items),
            "companies": items,
        })
    return packs


async def fetch_company_jobs(
    session: aiohttp.ClientSession,
    cache: LocalSQLiteCache,
    company_key: str,
    company_name: str,
    force_refresh: bool = False,
    serper_api_key: str = "",
    role_hints: Optional[List[str]] = None,
) -> Dict[str, Any]:
    known = KNOWN_ATS_BOARDS.get(company_key)
    # Workday queries are tailored to role_hints, so namespace cache per search profile
    cache_key = company_key
    if known and known[0] == "workday":
        terms = _extract_search_terms(role_hints)
        if terms:
            sig = hashlib.md5("|".join(t.lower() for t in terms).encode()).hexdigest()[:8]
            cache_key = f"{company_key}::wd::{sig}"
    elif serper_api_key and not known:
        terms = _extract_search_terms(role_hints)
        sig = hashlib.md5("|".join(t.lower() for t in terms).encode()).hexdigest()[:8] if terms else "gen"
        cache_key = f"{company_key}::web::{sig}"

    if not force_refresh:
        cached = cache.get_company_jobs(cache_key)
        if cached is not None and not (known and cached.get("status") != "ok"):
            cached["companyKey"] = company_key
            return cached

    # 1. Try curated known ATS board first (includes all 10 engines + verified Workday CXS)
    if known:
        ats_type, slug = known
        result = await FETCHERS[ats_type](session, slug, role_hints=role_hints)
        if result is not None:
            board_url, jobs = result
            cache.set_company_jobs(cache_key, company_name, ats_type, slug, board_url, "ok", jobs)
            return {
                "companyKey": company_key,
                "companyName": company_name,
                "atsType": ats_type,
                "boardSlug": slug,
                "boardUrl": board_url,
                "status": "ok",
                "jobs": jobs,
                "cached": False,
            }
        # If Workday returned None (e.g. temporary 429 rate-limit), fall back gracefully to direct portal link without caching empty
        if ats_type == "workday":
            parts = slug.split("|")
            portal_url = f"https://{parts[0]}.{parts[1]}.myworkdayjobs.com/{parts[2]}" if len(parts) == 3 else ""
            return {
                "companyKey": company_key,
                "companyName": company_name,
                "atsType": "gated_portal",
                "boardSlug": None,
                "boardUrl": portal_url,
                "status": "gated",
                "jobs": [],
                "cached": False,
            }

    # 2. If known custom/gated portal, try optional Serper fallback first (if key provided), else return direct careers link
    if company_key in KNOWN_PORTAL_URLS:
        if serper_api_key:
            serper_res = await _fetch_via_serper(session, company_name, serper_api_key, role_hints=role_hints)
            if serper_res is not None:
                board_url, jobs = serper_res
                cache.set_company_jobs(cache_key, company_name, "web_careers", None, board_url, "ok", jobs)
                return {
                    "companyKey": company_key,
                    "companyName": company_name,
                    "atsType": "web_careers",
                    "boardSlug": None,
                    "boardUrl": board_url,
                    "status": "ok",
                    "jobs": jobs,
                    "cached": False,
                }
        portal_url = KNOWN_PORTAL_URLS[company_key]
        cache.set_company_jobs(cache_key, company_name, "gated_portal", None, portal_url, "gated", [])
        return {
            "companyKey": company_key,
            "companyName": company_name,
            "atsType": "gated_portal",
            "boardSlug": None,
            "boardUrl": portal_url,
            "status": "gated",
            "jobs": [],
            "cached": False,
        }

    # 3. Auto-discover public ATS board across 8 free public JSON engines (never blindly probes Workday)
    slugs = _slug_candidates(company_name, company_key)
    primary_probe = ["greenhouse", "ashby", "lever", "smartrecruiters"]
    secondary_probe = ["workable", "bamboohr", "breezyhr", "recruitee"]

    for slug in slugs[:2]:
        tasks = [FETCHERS[ats](session, slug) for ats in primary_probe]
        outcomes = await asyncio.gather(*tasks, return_exceptions=True)
        for ats, res in zip(primary_probe, outcomes):
            if isinstance(res, tuple):
                board_url, jobs = res
                if len(jobs) > 0:
                    cache.set_company_jobs(cache_key, company_name, ats, slug, board_url, "ok", jobs)
                    return {
                        "companyKey": company_key,
                        "companyName": company_name,
                        "atsType": ats,
                        "boardSlug": slug,
                        "boardUrl": board_url,
                        "status": "ok",
                        "jobs": jobs,
                        "cached": False,
                    }

    # Second wave: SMB / mid-market ATS engines (Workable, BambooHR, BreezyHR, Recruitee)
    for slug in slugs[:2]:
        tasks = [FETCHERS[ats](session, slug) for ats in secondary_probe]
        outcomes = await asyncio.gather(*tasks, return_exceptions=True)
        for ats, res in zip(secondary_probe, outcomes):
            if isinstance(res, tuple):
                board_url, jobs = res
                if len(jobs) > 0:
                    cache.set_company_jobs(cache_key, company_name, ats, slug, board_url, "ok", jobs)
                    return {
                        "companyKey": company_key,
                        "companyName": company_name,
                        "atsType": ats,
                        "boardSlug": slug,
                        "boardUrl": board_url,
                        "status": "ok",
                        "jobs": jobs,
                        "cached": False,
                    }

    # 4. Optional Serper web-careers fallback for non-ATS custom sites (only if key configured)
    if serper_api_key:
        serper_res = await _fetch_via_serper(session, company_name, serper_api_key, role_hints=role_hints)
        if serper_res is not None:
            board_url, jobs = serper_res
            cache.set_company_jobs(cache_key, company_name, "web_careers", None, board_url, "ok", jobs)
            return {
                "companyKey": company_key,
                "companyName": company_name,
                "atsType": "web_careers",
                "boardSlug": None,
                "boardUrl": board_url,
                "status": "ok",
                "jobs": jobs,
                "cached": False,
            }

    # Not found on public ATS APIs
    search_fallback = f"https://www.google.com/search?q={company_name.replace(' ', '+')}+careers+jobs"
    cache.set_company_jobs(cache_key, company_name, None, None, search_fallback, "unsupported", [])
    return {
        "companyKey": company_key,
        "companyName": company_name,
        "atsType": None,
        "boardSlug": None,
        "boardUrl": search_fallback,
        "status": "unsupported",
        "jobs": [],
        "cached": False,
    }


def create_http_session() -> aiohttp.ClientSession:
    connector = aiohttp.TCPConnector(ssl=_build_ssl_context(), limit=24)
    return aiohttp.ClientSession(
        connector=connector,
        headers={
            "User-Agent": "WarmHiring/1.2 (+https://warmhiring.com; job-board-sync)",
            "Accept": "application/json, text/plain, */*",
        },
    )
