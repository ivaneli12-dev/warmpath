"""WarmHiring — Hosted-ready async web server (aiohttp) + Local Mode.

Run locally:
    python3 server.py

Deploy to Cloud (Fly.io / Render / Railway / Cloud Run):
    PORT=8080 python3 server.py
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Any, Dict, List

from aiohttp import web

from core.ats_fetcher import create_http_session, fetch_company_jobs, get_curated_company_packs, has_known_ats
from core.demo_data import DEMO_LINKEDIN_CSV, DEMO_RESUME_TEXT
from core.linkedin_parser import parse_contacts_file, parse_linkedin_csv, parse_quick_add_lines
from core.matcher import (
    generate_outreach_draft,
    matches_criteria,
    optional_gemini_refine,
    score_job_fit,
)
from core.resume_parser import TRACK_DEFINITIONS, parse_resume_profile
from core.security import UploadRateLimiter, UploadSecurityError, validate_csv_upload, validate_resume_upload
from core.storage import create_cache

ROOT_DIR = Path(__file__).resolve().parent
WEB_DIR = ROOT_DIR / "web"
MAX_COMPANIES_PER_SCAN = int(os.getenv("MAX_COMPANIES_PER_SCAN", "60"))
MAX_CONCURRENT_SCANS = int(os.getenv("MAX_CONCURRENT_SCANS", "6"))

cache = create_cache()
upload_limiter = UploadRateLimiter(max_requests=25, window_seconds=300)
scan_limiter = UploadRateLimiter(max_requests=20, window_seconds=600)
quickadd_limiter = UploadRateLimiter(max_requests=40, window_seconds=300)
_active_scans = 0


def _client_ip(request: web.Request) -> str:
    xff = (request.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
    return xff or (request.remote or "unknown")


async def handle_index(_request: web.Request) -> web.FileResponse:
    return web.FileResponse(WEB_DIR / "index.html")


async def handle_videos(_request: web.Request) -> web.FileResponse:
    return web.FileResponse(WEB_DIR / "videos.html")


async def handle_health(_request: web.Request) -> web.Response:
    return web.json_response({
        "status": "ok",
        "app": "WarmHiring",
        "version": "1.2.0",
        "supportedAtsEngines": 10,
        "cache": cache.stats(),
        "llmConfigured": bool(os.getenv("GEMINI_API_KEY")),
        "serperConfigured": bool(os.getenv("SERPER_API_KEY")),
        "maxCompaniesPerBatch": MAX_COMPANIES_PER_SCAN,
    })


async def handle_tracks(_request: web.Request) -> web.Response:
    return web.json_response({"tracks": TRACK_DEFINITIONS})


async def handle_company_packs(_request: web.Request) -> web.Response:
    return web.json_response({"packs": get_curated_company_packs()})


async def handle_parse_quick_add(request: web.Request) -> web.Response:
    retry_after = quickadd_limiter.check(_client_ip(request))
    if retry_after is not None:
        return web.json_response(
            {"error": f"Too many requests — please wait {retry_after}s and try again."},
            status=429,
        )
    try:
        payload = await request.json()
        raw_text = payload.get("text") or ""
        parsed = parse_quick_add_lines(raw_text)
        for comp in parsed["companies"]:
            comp["knownAts"] = has_known_ats(comp["companyKey"])
        return web.json_response(parsed)
    except Exception as exc:
        return web.json_response({"error": str(exc)}, status=400)


async def handle_parse_resume(request: web.Request) -> web.Response:
    retry_after = upload_limiter.check(_client_ip(request))
    if retry_after is not None:
        return web.json_response(
            {"error": f"Too many uploads — please wait {retry_after}s and try again."},
            status=429,
        )

    content_type = request.content_type or ""
    filename = "resume.pdf"
    raw_bytes = b""

    if not content_type.startswith("multipart/"):
        return web.json_response({"error": "Please upload a PDF or DOCX resume file."}, status=400)

    reader = await request.multipart()
    while True:
        part = await reader.next()
        if part is None:
            break
        if part.name in ("file", "resume"):
            filename = part.filename or "resume.pdf"
            raw_bytes = await part.read(decode=False)
            break

    try:
        validate_resume_upload(filename, raw_bytes)
        profile = parse_resume_profile(filename, raw_bytes)
        if not profile.get("rawText"):
            return web.json_response(
                {"error": "Could not extract text from that file (it may be a scanned image PDF). Please export a text-selectable PDF or DOCX."},
                status=422,
            )
        return web.json_response({"profile": profile})
    except UploadSecurityError as exc:
        return web.json_response({"error": str(exc)}, status=400)
    except Exception as exc:
        return web.json_response({"error": f"Resume parse error: {exc}"}, status=400)


async def handle_parse_linkedin(request: web.Request) -> web.Response:
    retry_after = upload_limiter.check(_client_ip(request))
    if retry_after is not None:
        return web.json_response(
            {"error": f"Too many uploads — please wait {retry_after}s and try again."},
            status=429,
        )

    content_type = request.content_type or ""
    filename = "Connections.csv"
    raw_bytes = b""

    if content_type.startswith("multipart/"):
        reader = await request.multipart()
        while True:
            part = await reader.next()
            if part is None:
                break
            if part.name in ("file", "csv", "connections"):
                filename = part.filename or "Connections.csv"
                raw_bytes = await part.read(decode=False)
                break
    else:
        payload = await request.json()
        raw_bytes = (payload.get("text") or "").encode("utf-8")

    try:
        validate_csv_upload(filename, raw_bytes)
        raw_text = raw_bytes.decode("utf-8-sig", errors="replace")
        parsed = parse_contacts_file(filename, raw_text)
        # Annotate each company with known ATS badge so the company picker can highlight instant-scan targets
        for comp in parsed["companies"]:
            comp["knownAts"] = has_known_ats(comp["companyKey"])
        return web.json_response(parsed)
    except UploadSecurityError as exc:
        return web.json_response({"error": str(exc)}, status=400)
    except Exception as exc:
        return web.json_response({"error": f"CSV parse error: {exc}"}, status=400)


async def handle_demo_inputs(_request: web.Request) -> web.Response:
    profile = parse_resume_profile("Sample_Resume_Alex_Morgan.txt", DEMO_RESUME_TEXT.encode("utf-8"))
    network = parse_linkedin_csv(DEMO_LINKEDIN_CSV)
    for comp in network["companies"]:
        comp["knownAts"] = has_known_ats(comp["companyKey"])
    return web.json_response({"profile": profile, "network": network})


async def _send_sse(resp: web.StreamResponse, event: str, data: Dict[str, Any]) -> None:
    chunk = f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
    await resp.write(chunk.encode("utf-8"))


async def handle_scan_stream(request: web.Request) -> web.StreamResponse:
    """Streams real-time ATS scanning progress via SSE and finishes with complete qualification analytics."""
    global _active_scans

    retry_after = scan_limiter.check(_client_ip(request))
    if retry_after is not None:
        return web.json_response(
            {"error": f"Too many live scans right now — please wait {retry_after}s and try again."},
            status=429,
        )

    if _active_scans >= MAX_CONCURRENT_SCANS:
        return web.json_response(
            {"error": "WarmHiring is currently handling several live scans. Please retry in a few seconds."},
            status=503,
        )

    try:
        payload = await request.json()
    except Exception:
        return web.json_response({"error": "Invalid JSON body"}, status=400)

    profile: Dict[str, Any] = payload.get("profile") or {}
    companies: List[Dict[str, Any]] = payload.get("companies") or []
    criteria: Dict[str, Any] = payload.get("criteria") or {}
    force_refresh = bool(payload.get("forceRefresh", False))
    gemini_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    serper_key = (os.getenv("SERPER_API_KEY") or "").strip()
    role_hints = (profile.get("pastTitles") or [])[:4]

    if not companies:
        return web.json_response({"error": "Select at least one company to scan."}, status=400)

    # Cap per scan to protect public server resources
    target_companies = [c for c in companies if not c.get("isAgency")][:MAX_COMPANIES_PER_SCAN]
    agency_companies = [c for c in companies if c.get("isAgency")]

    selected_tracks = criteria["tracks"] if "tracks" in criteria else (profile.get("suggestedTracks") or [])
    preferred_locations = criteria.get("locations") if "locations" in criteria else (profile.get("preferredLocations") or [])
    work_modes = criteria.get("workModes") or ["remote", "hybrid", "onsite"]
    include_intl = bool(criteria.get("includeInternational", False))
    precision_mode = criteria.get("precisionMode") or "strict"
    custom_keywords = criteria.get("customKeywords") or []

    _active_scans += 1
    try:
        resp = web.StreamResponse(
            status=200,
            reason="OK",
            headers={
                "Content-Type": "text/event-stream",
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )
        await resp.prepare(request)

        total_to_scan = len(target_companies)
        await _send_sse(resp, "scan_start", {
            "totalCompanies": total_to_scan,
            "agencyCount": len(agency_companies),
        })

        matched_jobs: List[Dict[str, Any]] = []
        company_summaries: List[Dict[str, Any]] = []
        gated_companies: List[Dict[str, Any]] = []
        total_open_roles_scanned = 0
        completed = 0

        sem = asyncio.Semaphore(8)

        async with create_http_session() as session:
            async def scan_one(comp: Dict[str, Any]) -> Dict[str, Any]:
                async with sem:
                    ats_res = await fetch_company_jobs(
                        session=session,
                        cache=cache,
                        company_key=comp["companyKey"],
                        company_name=comp["companyName"],
                        force_refresh=force_refresh,
                        serper_api_key=serper_key,
                        role_hints=role_hints,
                    )
                    return {"company": comp, "ats": ats_res}

            tasks = [asyncio.create_task(scan_one(c)) for c in target_companies]

            for fut in asyncio.as_completed(tasks):
                item = await fut
                comp = item["company"]
                ats = item["ats"]
                completed += 1

                raw_jobs = ats.get("jobs") or []
                total_open_roles_scanned += len(raw_jobs)
                company_criteria_jobs: List[Dict[str, Any]] = []

                for raw_job in raw_jobs:
                    is_match, track, loc_bucket = matches_criteria(
                        job=raw_job,
                        selected_tracks=selected_tracks,
                        preferred_locations=preferred_locations,
                        include_international=include_intl,
                        custom_keywords=custom_keywords,
                        profile=profile,
                        precision_mode=precision_mode,
                        work_modes=work_modes,
                    )
                    if not is_match:
                        continue

                    fit = score_job_fit(raw_job, track, loc_bucket, profile, company_name=comp["companyName"])
                    # Sort company's contacts so Recruiters & Hiring Leaders surface first
                    contacts = sorted(
                        comp.get("contacts") or [],
                        key=lambda c: (-int(c.get("warmWeight", 0)), c.get("name", "")),
                    )
                    primary_contact = contacts[0] if contacts else None

                    job_record = {
                        "id": raw_job["id"],
                        "title": raw_job["title"],
                        "url": raw_job["url"],
                        "location": raw_job["location"],
                        "locationBucket": loc_bucket,
                        "workMode": raw_job.get("workMode", "onsite"),
                        "department": raw_job.get("department", ""),
                        "atsType": raw_job.get("atsType", ats.get("atsType")),
                        "companyKey": comp["companyKey"],
                        "companyName": comp["companyName"],
                        "trackId": track["id"] if track else "other",
                        "trackLabel": track["label"] if track else "Custom Keyword Match",
                        "trackGroup": track["group"] if track else "Other",
                        "description": raw_job.get("description", "")[:1400],
                        "contacts": contacts,
                        "primaryContact": primary_contact,
                        "hasRecruiter": any(c.get("contactType") == "recruiter" for c in contacts),
                        "hasLeader": any(c.get("contactType") == "hiring_leader" for c in contacts),
                        "hasPeer": any(c.get("contactType") == "peer" for c in contacts),
                        "scoredBy": "rubric",
                        **fit,
                    }
                    if primary_contact:
                        job_record["outreach"] = generate_outreach_draft(primary_contact, profile, job_record)
                    else:
                        job_record["outreach"] = generate_outreach_draft(
                            {"firstName": "[Name]", "name": "[Name]", "contactType": "peer", "company": comp["companyName"]},
                            profile,
                            job_record,
                        )

                    company_criteria_jobs.append(job_record)

                matched_jobs.extend(company_criteria_jobs)

                summary = {
                    "companyKey": comp["companyKey"],
                    "companyName": comp["companyName"],
                    "atsType": ats.get("atsType"),
                    "boardUrl": ats.get("boardUrl"),
                    "status": ats.get("status"),
                    "cached": ats.get("cached", False),
                    "totalOpenRoles": len(raw_jobs),
                    "criteriaMatchedCount": len(company_criteria_jobs),
                    "strongFitCount": sum(1 for j in company_criteria_jobs if j["fitTier"] == "strong"),
                    "stretchFitCount": sum(1 for j in company_criteria_jobs if j["fitTier"] == "stretch"),
                    "contacts": comp.get("contacts") or [],
                    "recruiterCount": comp.get("recruiterCount", 0),
                    "leaderCount": comp.get("leaderCount", 0),
                    "peerCount": comp.get("peerCount", 0),
                    "rebrandNote": comp.get("rebrandNote", ""),
                }
                company_summaries.append(summary)

                if ats.get("status") != "ok":
                    gated_companies.append(summary)

                await _send_sse(resp, "company_done", {
                    "completed": completed,
                    "total": total_to_scan,
                    "companyKey": comp["companyKey"],
                    "companyName": comp["companyName"],
                    "atsType": ats.get("atsType"),
                    "status": ats.get("status"),
                    "openRoles": len(raw_jobs),
                    "criteriaMatched": len(company_criteria_jobs),
                    "qualifiedMatched": sum(1 for j in company_criteria_jobs if j["qualified"]),
                    "jobs": company_criteria_jobs,
                    "companySummary": summary,
                    "runningTotals": {
                        "totalOpenRoles": total_open_roles_scanned,
                        "criteriaMatched": len(matched_jobs),
                        "strongFit": sum(1 for j in matched_jobs if j["fitTier"] == "strong"),
                        "stretchFit": sum(1 for j in matched_jobs if j["fitTier"] == "stretch"),
                    },
                })

            # Sort matched jobs by fitScore descending
            matched_jobs.sort(key=lambda j: (-j["fitScore"], -int(j["hasRecruiter"]), j["companyName"]))

            # Optional Gemini refinement for top matches if API key provided
            if gemini_key and matched_jobs:
                await _send_sse(resp, "llm_refining", {"count": min(12, len(matched_jobs))})
                await optional_gemini_refine(session, gemini_key, profile, matched_jobs)
                matched_jobs.sort(key=lambda j: (-j["fitScore"], -int(j["hasRecruiter"]), j["companyName"]))

        # Build Contacts-First view (all contacts from scanned companies + agencies, paired with their company's top matched roles)
        jobs_by_company: Dict[str, List[Dict[str, Any]]] = {}
        for j in matched_jobs:
            jobs_by_company.setdefault(j["companyKey"], []).append(j)

        contact_rows: List[Dict[str, Any]] = []
        for comp in target_companies + agency_companies:
            c_jobs = jobs_by_company.get(comp["companyKey"], [])
            top_job = c_jobs[0] if c_jobs else None
            for contact in comp.get("contacts") or []:
                drafts = generate_outreach_draft(contact, profile, top_job)
                contact_rows.append({
                    **contact,
                    "matchedRoles": [
                        {
                            "id": j["id"],
                            "title": j["title"],
                            "url": j["url"],
                            "location": j["location"],
                            "locationBucket": j["locationBucket"],
                            "trackLabel": j["trackLabel"],
                            "fitScore": j["fitScore"],
                            "fitTier": j["fitTier"],
                            "fitLabel": j["fitLabel"],
                        }
                        for j in c_jobs[:8]
                    ],
                    "matchedRoleCount": len(c_jobs),
                    "bestFitScore": top_job["fitScore"] if top_job else 0,
                    "bestFitTier": top_job["fitTier"] if top_job else "none",
                    **drafts,
                })

        contact_rows.sort(
            key=lambda c: (
                -c["bestFitScore"],
                -int(c.get("warmWeight", 0)),
                -c["matchedRoleCount"],
                c.get("name", ""),
            )
        )

        # Compute funnel metrics
        supported_companies = [s for s in company_summaries if s["status"] == "ok"]
        companies_with_criteria_roles = sum(1 for s in company_summaries if s["criteriaMatchedCount"] > 0)
        companies_with_qualified_roles = sum(1 for s in company_summaries if (s["strongFitCount"] + s["stretchFitCount"]) > 0)

        strong_count = sum(1 for j in matched_jobs if j["fitTier"] == "strong")
        stretch_count = sum(1 for j in matched_jobs if j["fitTier"] == "stretch")
        low_count = sum(1 for j in matched_jobs if j["fitTier"] == "low")
        qualified_count = strong_count + stretch_count
        criteria_count = len(matched_jobs)
        qual_rate = round((qualified_count / criteria_count) * 100) if criteria_count else 0

        # Strip raw long descriptions before sending final JSON payload to keep browser snappy
        for j in matched_jobs:
            j.pop("description", None)

        final_payload = {
            "funnel": {
                "companiesScanned": total_to_scan,
                "supportedAtsCompanies": len(supported_companies),
                "gatedOrUnsupportedCompanies": len(gated_companies),
                "agencyCompanies": len(agency_companies),
                "companiesWithCriteriaRoles": companies_with_criteria_roles,
                "companiesWithQualifiedRoles": companies_with_qualified_roles,
                "totalOpenRolesChecked": total_open_roles_scanned,
                "criteriaMatchedRoles": criteria_count,
                "qualifiedRoles": qualified_count,
                "strongFitRoles": strong_count,
                "stretchFitRoles": stretch_count,
                "lowFitRoles": low_count,
                "qualificationRatePct": qual_rate,
                "warmRecruiterJobs": sum(1 for j in matched_jobs if j["qualified"] and j["hasRecruiter"]),
                "warmLeaderJobs": sum(1 for j in matched_jobs if j["qualified"] and j["hasLeader"]),
                "warmPeerJobs": sum(1 for j in matched_jobs if j["qualified"] and j["hasPeer"]),
                "localQualifiedRoles": sum(1 for j in matched_jobs if j["qualified"] and j["locationBucket"] == "local"),
                "remoteQualifiedRoles": sum(1 for j in matched_jobs if j["qualified"] and j["locationBucket"] == "remote_us"),
            },
            "jobs": matched_jobs,
            "contacts": contact_rows,
            "companies": company_summaries,
            "gatedCompanies": gated_companies,
            "tracks": TRACK_DEFINITIONS,
            "llmUsed": bool(gemini_key and matched_jobs),
        }

        await _send_sse(resp, "scan_complete", final_payload)
        await resp.write_eof()
        return resp
    finally:
        _active_scans = max(0, _active_scans - 1)


@web.middleware
async def no_cache_static_middleware(request: web.Request, handler):
    resp = await handler(request)
    if request.path in ("/", "/index.html", "/videos", "/videos.html", "/site-config.js", "/videos-data.js", "/videos.js", "/app.js", "/styles.css", "/favicon.svg"):
        resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "SAMEORIGIN"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' https://gc.zgo.at; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "media-src 'self'; "
        "connect-src 'self' https://warmhiring.goatcounter.com https://gc.zgo.at; "
        "font-src 'self'; "
        "frame-ancestors 'self'; "
        "base-uri 'self'; "
        "form-action 'self'; "
        "object-src 'none'"
    )
    return resp


def create_app() -> web.Application:
    app = web.Application(
        client_max_size=15 * 1024 * 1024,  # 15 MB upload limit
        middlewares=[no_cache_static_middleware],
    )
    app.router.add_get("/", handle_index)
    app.router.add_get("/videos", handle_videos)
    app.router.add_get("/videos/", handle_videos)
    app.router.add_get("/api/health", handle_health)
    app.router.add_get("/api/tracks", handle_tracks)
    app.router.add_get("/api/company-packs", handle_company_packs)
    app.router.add_get("/api/demo-inputs", handle_demo_inputs)
    app.router.add_post("/api/parse-resume", handle_parse_resume)
    app.router.add_post("/api/parse-linkedin", handle_parse_linkedin)
    app.router.add_post("/api/parse-quick-add", handle_parse_quick_add)
    app.router.add_post("/api/scan", handle_scan_stream)
    app.router.add_static("/", WEB_DIR, show_index=False)
    return app


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8787"))
    host = os.getenv("HOST", "0.0.0.0")
    print(f"WarmHiring server running on http://localhost:{port}")
    web.run_app(create_app(), host=host, port=port, print=None)
