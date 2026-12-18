"""Async multi-ATS live job fetcher with 12-hour SQLite caching.

Supports direct, real-time JSON APIs for:
- Greenhouse (boards-api.greenhouse.io)
- Ashby (api.ashbyhq.com)
- Lever (api.lever.co)
- SmartRecruiters (api.smartrecruiters.com)
- Rippling ATS (ats.rippling.com)

Returns exact direct individual job-description URLs + full JD plain text
so the qualification engine can score against real requirements.
"""

from __future__ import annotations

import asyncio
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
    "datadog": ("greenhouse", "datadog"),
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
    "proofpoint": ("greenhouse", "proofpoint"),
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
    "ringcentral": ("greenhouse", "ringcentral"),
    "bandwidth": ("greenhouse", "bandwidth"),
    "telnyx": ("greenhouse", "telnyx"),
    "aircall": ("lever", "aircall"),
    "five9": ("greenhouse", "five9"),
    "zoom": ("greenhouse", "zoom"),
}

# Companies known to run gated/custom portals (Workday/Eightfold/custom auth)
KNOWN_PORTAL_URLS: Dict[str, str] = {
    "crowdstrike": "https://crowdstrike.wd5.myworkdayjobs.com/crowdstrikecareers",
    "palo alto networks": "https://jobs.paloaltonetworks.com/en/jobs/",
    "zscaler": "https://www.zscaler.com/careers",
    "cisco": "https://jobs.cisco.com/",
    "fortinet": "https://www.fortinet.com/corporate/careers",
    "genesys": "https://genesys.wd1.myworkdayjobs.com/Genesys",
    "8x8": "https://www.8x8.com/about/careers",
    "vonage": "https://www.vonage.com/about-us/careers/",
    "cdw": "https://www.cdwjobs.com/",
    "optiv": "https://www.optiv.com/careers",
    "presidio": "https://www.presidio.com/careers/",
    "dataprise": "https://www.dataprise.com/about/careers/",
    "sandler partners": "https://www.sandlerpartners.com/careers/",
    "telarus": "https://www.telarus.com/careers/",
    "avant": "https://goavant.net/careers/",
    "td synnex": "https://careers.tdsynnex.com/",
    "ingram micro": "https://www.ingrammicro.com/en-us/company/careers",
    "intuit": "https://jobs.intuit.com/search-jobs",
    "google": "https://www.google.com/about/careers/applications/jobs/results/",
    "amazon": "https://www.amazon.jobs/en/",
    "salesforce": "https://careers.salesforce.com/en/jobs/",
    "meta": "https://www.metacareers.com/jobs",
    "gartner": "https://jobs.gartner.com/jobs/",
    "hearst newspapers": "https://careers.hearst.com/",
    "chewy": "https://careers.chewy.com/us/en",
    "target": "https://corporate.target.com/careers",
    "bd": "https://jobs.bd.com/",
    "intuitive surgical": "https://careers.intuitive.com/",
    "johnson & johnson": "https://www.careers.jnj.com/en/jobs/",
    "johnson johnson": "https://www.careers.jnj.com/en/jobs/",
    "liberty mutual insurance": "https://jobs.libertymutualgroup.com/",
    "7-eleven": "https://careers.7-eleven.com/",
    "7 eleven": "https://careers.7-eleven.com/",
    "opentext": "https://careers.opentext.com/us/en",
    "comcast advertising / effectv": "https://jobs.comcast.com/",
    "autodesk": "https://autodesk.wd1.myworkdayjobs.com/Ext",
    "rivian": "https://careers.rivian.com/",
    "analog devices": "https://analogdevices.wd1.myworkdayjobs.com/External",
    "the clorox": "https://clorox.wd5.myworkdayjobs.com/Clorox_Careers",
    "clorox": "https://clorox.wd5.myworkdayjobs.com/Clorox_Careers",
    "accenture": "https://www.accenture.com/us-en/careers/jobsearch",
    "micron technology": "https://careers.micron.com/careers",
    "citizens": "https://jobs.citizensbank.com/",
    "henkel": "https://www.henkel.com/careers/jobs-and-application",
}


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


async def _fetch_greenhouse(session: aiohttp.ClientSession, slug: str) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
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


async def _fetch_ashby(session: aiohttp.ClientSession, slug: str) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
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


async def _fetch_lever(session: aiohttp.ClientSession, slug: str) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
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


async def _fetch_smartrecruiters(session: aiohttp.ClientSession, slug: str) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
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


async def _fetch_rippling(session: aiohttp.ClientSession, slug: str) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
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


FETCHERS = {
    "greenhouse": _fetch_greenhouse,
    "ashby": _fetch_ashby,
    "lever": _fetch_lever,
    "smartrecruiters": _fetch_smartrecruiters,
    "rippling": _fetch_rippling,
}


def has_known_ats(company_key: str) -> Optional[str]:
    entry = KNOWN_ATS_BOARDS.get(company_key)
    return entry[0] if entry else None


async def fetch_company_jobs(
    session: aiohttp.ClientSession,
    cache: LocalSQLiteCache,
    company_key: str,
    company_name: str,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    if not force_refresh:
        cached = cache.get_company_jobs(company_key)
        if cached is not None:
            return cached

    # 1. Try curated known ATS board first
    known = KNOWN_ATS_BOARDS.get(company_key)
    if known:
        ats_type, slug = known
        result = await FETCHERS[ats_type](session, slug)
        if result is not None:
            board_url, jobs = result
            cache.set_company_jobs(company_key, company_name, ats_type, slug, board_url, "ok", jobs)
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

    # 2. If known gated portal (Workday/Eightfold/Custom), return transparent status without hammering random slugs
    if company_key in KNOWN_PORTAL_URLS:
        portal_url = KNOWN_PORTAL_URLS[company_key]
        cache.set_company_jobs(company_key, company_name, "gated_portal", None, portal_url, "gated", [])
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

    # 3. Auto-discover public ATS board via lightweight concurrent slug probing
    slugs = _slug_candidates(company_name, company_key)
    probe_order = ["greenhouse", "ashby", "lever", "smartrecruiters"]
    for slug in slugs[:3]:
        tasks = [FETCHERS[ats](session, slug) for ats in probe_order]
        outcomes = await asyncio.gather(*tasks, return_exceptions=True)
        for ats, res in zip(probe_order, outcomes):
            if isinstance(res, tuple):
                board_url, jobs = res
                if len(jobs) > 0:
                    cache.set_company_jobs(company_key, company_name, ats, slug, board_url, "ok", jobs)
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

    # Not found on public ATS APIs
    search_fallback = f"https://www.google.com/search?q={company_name.replace(' ', '+')}+careers+jobs"
    cache.set_company_jobs(company_key, company_name, None, None, search_fallback, "unsupported", [])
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
            "User-Agent": "WarmPath/1.0 (+https://warmpath.app; job-board-sync)",
            "Accept": "application/json, text/plain, */*",
        },
    )
