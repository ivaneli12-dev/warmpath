# WarmHiring (`warmhiring.com`) — North Star, Project Rules & Agent Handoff

Use this file to stay 100% aligned across model switches (Gemini ↔ Claude) and new sessions.

## 0. North Star & Anti-Drift Guardrail (Read First!)
- **North Star:** Help real job seekers turn real human relationships into warm interviews—in under 10 minutes, with zero privacy compromise.
- **North Star Metric:** Weekly job seekers who copy & send at least **3 warm intro messages** to people they genuinely know.
- **Current Phase:** **Beta Validation — Job Seekers Only** (Get 10 real job seekers through the live flow before building V2 features).
- **The 3-Question Feature Gate:** Before building *any* new feature, confirm it answers **YES** to at least one of these—otherwise push back politely and place it in the Parking Lot below:
  1. Does it help a job seeker **upload & match faster**?
  2. Does it **improve the accuracy** of matched jobs or contacts?
  3. Does it help them **actually send more warm intro messages**?
- **The "10 Real Users First" Rule:** Prioritize fixing friction real beta users hit (like Jeff's demo) over adding speculative features.
- **Explicit Parking Lot (Do NOT build yet — revisit after 10+ validated job seekers):**
  - B2B Sales / Lead-Gen Mode (documented in Google Drive for future V2)
  - Pricing page / Stripe billing / subscriptions
  - User accounts, logins, or server-side user databases
  - Multi-language / Spanish localization

## 1. Product & Hosting Overview
- **Live Site:** `https://warmhiring.com` (custom domain via Namecheap → Render)
- **Dedicated Videos Page:** `https://warmhiring.com/videos` (supports `#video-id` deep links, e.g., `#export-apple`, `#guide-contacts`)
- **Hosting:** Render `$7/mo` Starter (always-on, Service ID `srv-dci7tti9lscs73fcte7g`, zero paid external APIs configured)
- **GitHub Repo:** `https://github.com/ivaneli12-dev/warmpath` (Render auto-deploys from `main`)
- **Local Repo:** `/Users/temp/Documents/warmpath-app`
- **Stack:** Python (`aiohttp`, `pypdf`, `sqlite3`) + vanilla HTML/CSS/JS (no build step, no frontend framework)

## 2. Hard Product, Privacy & Security Rules (Never Break These)
- **Dark Mode Only:** `web/index.html` and `web/videos.html` are locked to `data-theme="dark"` with no Light Mode toggle. Never re-add Light Mode.
- **Privacy Promise (Zero User Database):** Never store user resumes, contact lists, or PII on the server. All uploaded files are validated in memory (`core/security.py`), parsed in RAM, and discarded. User preferences, parsed profile prefs, `Know personally` checkboxes, outreach statuses/Passed state, and scan checkpoints live strictly in browser `localStorage` and are wiped by **"Clear my browser data"**.
- **No User API Keys:** Never ask users to paste Gemini, Serper, or other API keys into the UI.
- **Zero LinkedIn Scraping / Automation:** Never ask for LinkedIn passwords or auto-send LinkedIn messages. Only use official exports, Google/Outlook/Apple Contacts, Quick-Add, or 1-click LinkedIn search links (`See my 1st-degree at [Company]`).
- **Strict Security Baseline:**
  - Keep strict `Content-Security-Policy` (no `'unsafe-inline'` in `script-src` — never add inline `<script>` blocks to HTML files!), `HSTS`, `Permissions-Policy`, `X-Content-Type-Options`, and `X-Frame-Options` in `server.py`.
  - Keep per-IP rate limiters (`upload_limiter`, `scan_limiter`, `quickadd_limiter`) and `MAX_CONCURRENT_SCANS` active in `server.py`.
  - Always sanitize external URLs (`sanitize_http_url` in `core/security.py` + `safeHttpUrl` in `web/app.js`) so only `http://` and `https://` links render.
- **LinkedIn Export Reality (Dec 20, 2026+):** LinkedIn removed the standalone Connections checkbox (users must select **"Download larger data archive"** for `Connections.csv` & `Skills.csv`), and exports after Dec 20, 2026 omit Company/Title. Keep **Resume-Only Industry Packs**, **Quick-Add**, and **Google/Outlook/Apple Contacts** (including multi-file merging) front-and-center.
- **Strict US / Remote US Guardrails:** Keep `"hybrid"`, `"distributed"`, and bare `"ca"` out of `US_MARKERS` in `core/matcher.py`; keep non-US cities/countries and non-US currency cues (`SEK`, `GBP`, `EUR`, `CHF`, `AUD`, `CAD`) blocked from US/`Remote US`.
- **Never Lose Active Work:** Links to `/videos` from the homepage must open in a new tab whenever the user has uploaded a resume, selected packs/contacts, or started/finished a scan.
- **Keep Local Mac Clean:** Do not create `.venv` or leave local background preview servers running on Ivan's Mac Studio.

## 3. Key Architecture Files
- `server.py` — `aiohttp` routes (`/`, `/videos`, `/api/parse-resume`, `/api/parse-linkedin`, `/api/parse-quick-add`, `/api/company-packs`, `/api/scan` SSE stream) + security headers (`CSP`, `HSTS`, `Permissions-Policy`) + per-IP & concurrency rate limits.
- `core/security.py` — Upload magic-byte/malware/zip-bomb/XXE checks, `sanitize_http_url`, and bounded-memory `UploadRateLimiter`.
- `core/resume_parser.py` — PDF/DOCX/TXT parser, 19 job families, persona detection, industry vertical detection (`INDUSTRY_VERTICALS`), dynamic `recommendedPackIds`, and clickable `suggestedSkills`.
- `core/matcher.py` — 2-stage matching + 0–100 scoring (Skills/Keywords + Track + Seniority + Location + Market/Industry Vertical Fit with `✓ Industry Match` vs `⚠ Industry stretch` badges).
- `core/ats_fetcher.py` — 10 free live ATS JSON connectors (Greenhouse, Ashby, Lever, SmartRecruiters, Rippling, Workday CXS, Workable, BambooHR, BreezyHR, Recruitee) + 8 curated Industry Packs (including `adtech-media`).
- `core/linkedin_parser.py` — Universal parser for LinkedIn CSV, Google Contacts CSV, Outlook CSV, Apple `.vcf` vCard, work-email domain matching, and Quick-Add lines (with URL sanitization).
- `web/index.html`, `web/styles.css`, `web/app.js`, `web/videos.html`, `web/videos.js`, `web/videos-data.js` — Bump the `?v=XX` query string whenever editing frontend files (currently `?v=28`). Includes cookie-free GoatCounter (`warmhiring.goatcounter.com`), calmed-down Step 1 customization drawer, multi-source contact merging & deduplication, slim 2-video homepage bar + dedicated `/videos` library, and mobile-only (`≤ 768px`) native app tabs (`Jobs | Insights | Contacts`) + slide-up filter sheet.

## 4. Deployment Workflow (Important!)
- Ivan currently pushes updates to GitHub via the web upload UI.
- Always list modified files grouped by their exact GitHub folder with direct upload links so files never land in the wrong folder:
  - Root (`/`): `https://github.com/ivaneli12-dev/warmpath/upload/main`
  - `core/`: `https://github.com/ivaneli12-dev/warmpath/upload/main/core`
  - `web/`: `https://github.com/ivaneli12-dev/warmpath/upload/main/web`
- Always verify Python syntax (`py_compile`), JS syntax (`jsc`), and unit tests before committing locally.
