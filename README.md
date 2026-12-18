# WarmHiring — Resume-to-Network Job Matcher

Upload your PDF/DOCX resume and your LinkedIn `Connections.csv` to compare **open roles meeting your criteria** across your 1st-degree network against **jobs you actually qualify for based on your resume**—complete with direct job-description links, skill match/gap breakdowns, and tailored ≤300-character LinkedIn outreach & peer-referral drafts.

## Features
- **Privacy-first upload:** Resumes and LinkedIn CSVs are parsed in memory and never stored permanently. Only public company ATS job boards are cached (12h SQLite cache, swappable to Postgres/Redis).
- **Real LinkedIn `Connections.csv` parser:** Automatically strips LinkedIn's 3-line `Notes:` header preamble, repairs mojibake, resolves acquisitions/rebrands, and tags every 1st-degree contact as **Recruiter**, **Hiring Leader**, **Peer Referrer**, or **Agency**.
- **Live multi-ATS fetcher:** Queries public JSON feeds for **Greenhouse**, **Ashby**, **Lever**, **Rippling ATS**, and **SmartRecruiters** asynchronously with real-time Server-Sent Events (SSE) progress streaming.
- **Two-stage Qualification Funnel:**
  1. *Criteria Match:* All open roles at 1st-degree companies matching your target tracks and location/remote criteria.
  2. *Resume Fit Score (0–100%):* Scores each job against your parsed resume skills, track affinity, seniority/years, and location (**Strong Fit 76%+**, **Stretch Fit 58–75%**, **Low Fit <58%**)—with optional Gemini 2.5 Flash BYOK or server-side deep scoring.
- **Dual-Mode Dashboard:** Switch between **Jobs View** (role-first with circular score gauges, direct JD links, skill matches/gaps, and expandable outreach drawers) and **Contacts View** (1st-degree contact-first).

## Run Locally (Option 1)
```bash
pip3 install -r requirements.txt
python3 server.py
# Open http://localhost:8787
```

## Deploy Hosted (Option 2)
- **Render:** Connect this repository — `render.yaml` is preconfigured.
- **Fly.io:** Run `fly launch --no-deploy && fly deploy` using `fly.toml` and `Dockerfile`.
- **Railway / Cloud Run:** Deploy directly from `Dockerfile` (listens on `$PORT`).
