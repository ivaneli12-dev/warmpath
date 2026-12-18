"""Two-stage matching engine:
Stage 1: Criteria Filter (all open roles at 1st-degree companies matching target tracks & location)
Stage 2: Resume Qualification Scorer (0-100 fit score, Strong / Stretch / Low Fit, matched skills, gaps)
Plus contact-type-aware <=300-character LinkedIn outreach & referral draft generator.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import aiohttp

from .resume_parser import SENIORITY_LEVELS, SKILL_CATALOG, TRACK_DEFINITIONS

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
    "illinois", "virginia", "north carolina", "georgia", "florida", "ca", "ny", "tx",
]


def _classify_location(loc_str: str, preferred_locations: List[str]) -> Tuple[str, bool, bool]:
    """Returns (location_bucket, is_us_compatible, matches_preferred)."""
    low = (loc_str or "").lower()
    pref_lows = [p.lower().strip() for p in preferred_locations if p.strip()]
    wants_remote = any("remote" in p for p in pref_lows)
    pref_cities = [p for p in pref_lows if "remote" not in p]

    has_us = any(re.search(rf"(?<![a-z]){re.escape(m)}(?![a-z])", low) for m in US_MARKERS)
    has_non_us = any(re.search(rf"(?<![a-z]){re.escape(m)}(?![a-z])", low) for m in NON_US_MARKERS)

    # Purely international posting (e.g., "London, UK" or "Bangalore, India")
    is_us_compatible = not (has_non_us and not has_us)

    is_remote = any(tok in low for tok in ["remote", "distributed", "virtual", "anywhere"])
    matches_city = any(c in low for c in pref_cities)

    if matches_city:
        return "local", is_us_compatible, True
    if is_remote and is_us_compatible:
        return "remote_us", True, wants_remote or not pref_cities
    return "other", is_us_compatible, False


def classify_job_track(title: str, department: str, description: str) -> Optional[Dict[str, Any]]:
    title_low = (title or "").lower()
    dept_low = (department or "").lower()
    desc_low = (description or "")[:1500].lower()

    best_track = None
    best_score = 0
    for tr in TRACK_DEFINITIONS:
        score = 0
        for kw in tr["keywords"]:
            if kw in title_low:
                score += 5
            elif kw in dept_low:
                score += 2
            elif kw in desc_low:
                score += 1
        if score > best_score:
            best_score = score
            best_track = tr

    if best_score >= 3:
        return best_track
    return None


def _detect_job_seniority(title: str, description: str) -> Tuple[str, float, Optional[int]]:
    t = (title or "").lower()
    for code, score, kws in SENIORITY_LEVELS:
        for kw in kws:
            if re.search(rf"(?<![a-z]){re.escape(kw.strip())}(?![a-z])", t):
                min_yrs = _extract_min_years(description)
                return code, score, min_yrs
    return "mid", 2.0, _extract_min_years(description)


def _extract_min_years(description: str) -> Optional[int]:
    matches = [int(m) for m in re.findall(r"\b(\d{1,2})\+?\s*(?:years|yrs)\b", description or "", re.I) if 1 <= int(m) <= 20]
    if not matches:
        return None
    # Usually the lowest stated requirement is the minimum bar (e.g. "5+ years")
    return min(matches)


def _extract_jd_skills(title: str, description: str) -> List[str]:
    blob = f"{title} {description}".lower()
    found: List[str] = []
    for skill_name, keywords in SKILL_CATALOG.items():
        if any(re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", blob) for kw in keywords):
            found.append(skill_name)
    return found


def matches_criteria(
    job: Dict[str, Any],
    selected_tracks: List[str],
    preferred_locations: List[str],
    include_international: bool = False,
    custom_keywords: Optional[List[str]] = None,
) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """Stage 1: Does this job meet the user's explicit search criteria?"""
    loc_bucket, is_us_compat, _ = _classify_location(job.get("location", ""), preferred_locations)
    if not include_international and not is_us_compat:
        return False, None, loc_bucket

    track = classify_job_track(job.get("title", ""), job.get("department", ""), job.get("description", ""))
    blob = f"{job.get('title', '')} {job.get('department', '')}".lower()

    # Check custom keywords if provided
    custom_hit = False
    if custom_keywords:
        custom_hit = any(kw.lower().strip() in blob for kw in custom_keywords if kw.strip())

    if selected_tracks:
        track_hit = track is not None and track["id"] in selected_tracks
        if not track_hit and not custom_hit:
            return False, track, loc_bucket
    else:
        if track is None and not custom_hit:
            return False, None, loc_bucket

    return True, track, loc_bucket


def score_job_fit(
    job: Dict[str, Any],
    track: Optional[Dict[str, Any]],
    loc_bucket: str,
    profile: Dict[str, Any],
) -> Dict[str, Any]:
    """Stage 2: Score how well the candidate qualifies for this specific JD (0-100)."""
    cand_skills = set(profile.get("skills") or [])
    cand_tracks = profile.get("suggestedTracks") or []
    cand_seniority = float(profile.get("seniorityScore") or 2.5)
    cand_years = int(profile.get("yearsExperience") or 5)
    cand_text_low = (profile.get("rawText") or "").lower()

    jd_skills = _extract_jd_skills(job.get("title", ""), job.get("description", ""))
    matched_skills = [s for s in jd_skills if s in cand_skills]
    missing_skills = [s for s in jd_skills if s not in cand_skills]

    # 1. Skill & Stack Overlap (0 - 42 pts)
    if jd_skills:
        overlap_ratio = len(matched_skills) / len(jd_skills)
        # Bonus for absolute breadth of matches (having 4+ matching core skills is huge)
        breadth_bonus = min(0.18, len(matched_skills) * 0.04)
        skill_pts = round(min(1.0, overlap_ratio + breadth_bonus) * 42)
    else:
        # Fallback keyword overlap on title tokens when JD text is brief
        title_words = [w for w in re.findall(r"[a-z]{4,}", job.get("title", "").lower()) if w not in {"senior", "staff", "manager", "lead", "director", "united", "states"}]
        hits = sum(1 for w in title_words if w in cand_text_low)
        skill_pts = round((hits / max(1, len(title_words))) * 34) + 8

    # 2. Track & Title Affinity (0 - 28 pts)
    track_pts = 14
    if track:
        if track["id"] in cand_tracks[:2]:
            track_pts = 28
        elif track["id"] in cand_tracks[:4]:
            track_pts = 23
        elif track["id"] in cand_tracks:
            track_pts = 19
        else:
            track_pts = 12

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
    if loc_bucket == "local":
        loc_pts = 10
    elif loc_bucket == "remote_us":
        loc_pts = 10
    else:
        loc_pts = 6

    total_score = max(15, min(99, skill_pts + track_pts + sen_pts + loc_pts))

    if total_score >= 76:
        fit_tier = "strong"
        fit_label = "Strong Fit"
    elif total_score >= 58:
        fit_tier = "stretch"
        fit_label = "Stretch Fit"
    else:
        fit_tier = "low"
        fit_label = "Low Fit"

    gaps = list(missing_skills[:4])
    if years_gap_note:
        gaps.append(years_gap_note)

    # Human-readable rationale
    reasons: List[str] = []
    if matched_skills:
        reasons.append(f"Matches {', '.join(matched_skills[:3])}" + (f" (+{len(matched_skills)-3} more)" if len(matched_skills) > 3 else ""))
    if track:
        reasons.append(f"{track['label']} lane")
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
        "matchedSkills": matched_skills[:6],
        "missingSkills": gaps[:4],
        "rationale": " · ".join(reasons) if reasons else "Matches selected track and location criteria.",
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
    """Generates strictly <=300-char Direct + Warm Intro drafts tailored to contact type (Recruiter vs Leader vs Peer)."""
    first = contact.get("firstName") or "there"
    company = contact.get("company") or "your team"
    ctype = contact.get("contactType") or "peer"

    cand_name = profile.get("candidateName") or "I"
    cand_url = profile.get("portfolioUrl") or ""
    url_tag = f" ({cand_url})" if cand_url else ""
    skills = profile.get("skills") or []
    skill_snippet = ", ".join(skills[:2]) if skills else "GTM & operations"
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
            # 1st-degree peer internal referral ask!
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
    session: aiohttp.ClientSession,
    api_key: str,
    profile: Dict[str, Any],
    top_jobs: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Optional Gemini 2.5 Flash refinement for top jobs when GEMINI_API_KEY is supplied."""
    if not api_key or not top_jobs:
        return top_jobs

    subset = top_jobs[:12]
    prompt_payload = {
        "candidate": {
            "name": profile.get("candidateName"),
            "seniority": profile.get("seniorityLabel"),
            "yearsExperience": profile.get("yearsExperience"),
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
        "You are an expert technical recruiter. Score each job (0-100) for how well the candidate qualifies "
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
                score = int(upd.get("fitScore", j["fitScore"]))
                score = max(10, min(99, score))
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
