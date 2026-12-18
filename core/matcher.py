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

from .resume_parser import SENIORITY_LEVELS, SKILL_CATALOG, STOPWORDS, TRACK_DEFINITIONS

TRACK_BY_ID = {t["id"]: t for t in TRACK_DEFINITIONS}

NON_US_MARKERS = [
    "united kingdom", "london", "emea", "apac", "europe", "singapore", "sydney",
    "melbourne", "australia", "india", "bangalore", "bengaluru", "hyderabad",
    "dublin", "ireland", "germany", "berlin", "munich", "france", "paris",
    "spain", "madrid", "lisbon", "portugal", "tokyo", "japan", "canada",
    "toronto", "vancouver", "mexico", "brazil", "sao paulo", "israel", "tel aviv",
    "poland", "warsaw", "krakow", "netherlands", "amsterdam", "latam", "uk",
]

US_MARKERS = [
    "united states", "usa", "u.s.", "remote us", "us remote", "distributed",
    "hybrid", "san diego", "san francisco", "new york", "austin", "seattle",
    "boston", "chicago", "los angeles", "denver", "atlanta", "dallas", "houston",
    "miami", "california", "texas", "washington", "massachusetts", "colorado",
    "illinois", "virginia", "north carolina", "georgia", "florida", "ca", "ny", "tx", "ma",
]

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

    has_us = any(re.search(rf"(?<![a-z]){re.escape(m)}(?![a-z])", low) for m in US_MARKERS)
    has_non_us = any(re.search(rf"(?<![a-z]){re.escape(m)}(?![a-z])", low) for m in NON_US_MARKERS)
    is_us_compatible = not (has_non_us and not has_us)

    work_mode = _detect_work_mode(loc_str, title, description)
    is_remote = work_mode == "remote"
    matches_city = any(c in low for c in expanded_cities)

    if work_modes:
        modes = {m.lower().strip() for m in work_modes if m}
        wants_remote = "remote" in modes
        mode_allowed = work_mode in modes
        if not mode_allowed:
            return ("remote_us" if is_remote else ("local" if matches_city else "other")), is_us_compatible, False, work_mode
        # For Hybrid or On-site when the user entered a target city, require that city!
        if work_mode in ("hybrid", "onsite") and expanded_cities and not matches_city:
            return "other", is_us_compatible, False, work_mode

    if matches_city:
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


def score_job_fit(
    job: Dict[str, Any],
    track: Optional[Dict[str, Any]],
    loc_bucket: str,
    profile: Dict[str, Any],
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

    total_score = max(15, min(99, skill_pts + track_pts + sen_pts + loc_pts))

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
    if years_gap_note:
        gaps.append(years_gap_note)

    reasons: List[str] = []
    if display_matches:
        reasons.append(f"Matches {', '.join(display_matches[:3])}" + (f" (+{len(display_matches)-3} more)" if len(display_matches) > 3 else ""))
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
        "rationale": " · ".join(reasons) if reasons else "Matches your resume background and location criteria.",
        "breakdown": {
            "skills": skill_pts,
            "track": track_pts,
            "seniority": sen_pts,
            "location": loc_pts,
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
