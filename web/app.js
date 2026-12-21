(() => {
  'use strict';

  const STORAGE_EDITS = 'warmpath.v1.outreachEdits';
  const STORAGE_KNOWN = 'warmpath.v1.knownContacts';
  const STORAGE_SAVED_SCAN = 'warmpath.v1.savedScan';
  const STORAGE_PROFILE_PREFS = 'warmpath.v1.profilePrefs';

  const CTYPE_LABELS = {
    recruiter: 'Recruiter',
    hiring_leader: 'Hiring Leader',
    peer: 'Peer Referrer',
    agency: 'Agency',
    other: 'Contact'
  };

  const STATUS_OPTIONS = [
    { id: 'to_review', label: 'To review' },
    { id: 'queued', label: 'Queued' },
    { id: 'sent', label: 'Intro Sent' },
    { id: 'replied', label: 'Replied' },
    { id: 'applied', label: 'Applied' },
    { id: 'interviewing', label: 'Interviewing' },
    { id: 'pass', label: 'Pass' }
  ];

  const ACTIVE_ACTIVITY_STATUSES = new Set(['sent', 'replied', 'applied', 'interviewing']);
  const WEEKLY_ACTIVITY_GOAL = 5;

  const VIDEO_GUIDES = window.WARMHIRING_VIDEOS || [];

  const state = {
    tracks: [],
    companyPacks: [],
    selectedPackIds: new Set(),
    step2Tab: 'packs',
    strippedContacts: [],
    profile: null,
    selectedTracks: new Set(),
    detectedSkillChips: [],
    selectedSkillChips: new Set(),
    suggestedSkills: [],
    customKeywords: [],
    network: null,
    selectedCompanyKeys: new Set(),
    companySearch: '',
    scanResult: null,
    viewMode: 'jobs', // 'jobs' | 'contacts'
    mobileTab: 'jobs', // 'jobs' | 'insights' | 'contacts'
    fitTab: 'all', // 'all' | 'strong' | 'stretch' | 'low'
    filterTrack: null,
    filterCompany: null,
    filterWarmPaths: new Set(), // 'recruiter' | 'leader' | 'peer'
    filterLocations: new Set(), // 'local' | 'remote_us' | 'other'
    filterStatuses: new Set(),
    hidePassed: false,
    search: '',
    sortBy: 'fit',
    openDrawers: new Set(),
    expandedContactJobs: new Set(),
    expandedGatedCompanies: new Set(),
    showAllGated: false,
    activityFilter: 'all',
    edits: loadJson(STORAGE_EDITS, {}),
    knownContacts: new Set(loadJson(STORAGE_KNOWN, []))
  };

  const els = {
    brandHome: document.getElementById('brand-home'),
    setupWorkspace: document.getElementById('setup-workspace'),
    btnToggleSetup: document.getElementById('btn-toggle-setup'),
    exportDropdown: document.getElementById('export-dropdown'),
    btnExportMenu: document.getElementById('btn-export-menu'),
    btnExportCsv: document.getElementById('btn-export-csv'),
    btnExportJson: document.getElementById('btn-export-json'),
    btnPrintPdf: document.getElementById('btn-print-pdf'),
    navOutreachBadge: document.getElementById('nav-outreach-badge'),
    demoCtaRow: document.getElementById('demo-cta-row'),
    btnLoadDemo: document.getElementById('btn-load-demo'),
    btnOpenVideoGuidesNav: document.getElementById('btn-open-video-guides-nav'),
    quickVideosGrid: document.getElementById('quick-videos-grid'),
    btnWatchVideo: document.getElementById('btn-watch-video'),
    videoModal: document.getElementById('video-modal'),
    videoModalBackdrop: document.getElementById('video-modal-backdrop'),
    videoModalTitle: document.getElementById('video-modal-title'),
    videoModalSub: document.getElementById('video-modal-sub'),
    videoQuickSteps: document.getElementById('video-quick-steps'),
    videoModalTabs: document.getElementById('video-modal-tabs'),
    videoPlaylist: document.getElementById('video-playlist'),
    btnCloseVideo: document.getElementById('btn-close-video'),
    explainerVideo: document.getElementById('explainer-video'),
    privacyModal: document.getElementById('privacy-modal'),
    privacyModalBackdrop: document.getElementById('privacy-modal-backdrop'),
    btnOpenPrivacyNav: document.getElementById('btn-open-privacy-nav'),
    btnOpenPrivacyStrip: document.getElementById('btn-open-privacy-strip'),
    btnWatchPrivacyVideo: document.getElementById('btn-watch-privacy-video'),
    btnOpenPrivacyFooter: document.getElementById('btn-open-privacy-footer'),
    btnClosePrivacy: document.getElementById('btn-close-privacy'),
    btnPrivacyDone: document.getElementById('btn-privacy-done'),
    privacyVideo: document.getElementById('privacy-video'),
    btnClearLocalModal: document.getElementById('btn-clear-local-modal'),
    btnClearLocalFooter: document.getElementById('btn-clear-local-footer'),
    resumeBanner: document.getElementById('resume-banner'),
    resumeBannerTitle: document.getElementById('resume-banner-title'),
    resumeBannerSub: document.getElementById('resume-banner-sub'),
    btnResumeScan: document.getElementById('btn-resume-scan'),
    btnViewSavedResults: document.getElementById('btn-view-saved-results'),
    btnClearSavedScan: document.getElementById('btn-clear-saved-scan'),
    dashActionBar: document.getElementById('dash-action-bar'),
    dashActionTitle: document.getElementById('dash-action-title'),
    dashActionSub: document.getElementById('dash-action-sub'),
    btnDashResume: document.getElementById('btn-dash-resume'),
    dashResumeLabel: document.getElementById('dash-resume-label'),
    btnDashNewScan: document.getElementById('btn-dash-new-scan'),

    // Step 1
    cardStep1: document.getElementById('card-step-1'),
    step1Badge: document.getElementById('step-1-badge'),
    resumeStatusTag: document.getElementById('resume-status-tag'),
    resumeDropzone: document.getElementById('resume-dropzone'),
    resumeFileInput: document.getElementById('resume-file-input'),
    btnBrowseResume: document.getElementById('btn-browse-resume'),
    resumeError: document.getElementById('resume-error'),
    profilePreview: document.getElementById('profile-preview'),
    profName: document.getElementById('prof-name'),
    profMeta: document.getElementById('prof-meta'),
    profIndustries: document.getElementById('prof-industries'),
    step1TuneSummary: document.getElementById('step1-tune-summary'),
    profSkills: document.getElementById('prof-skills'),
    skillsCsvInput: document.getElementById('skills-csv-input'),
    btnImportSkillsCsv: document.getElementById('btn-import-skills-csv'),
    suggestedSkillsWrap: document.getElementById('suggested-skills-wrap'),
    suggestedSkillsList: document.getElementById('suggested-skills-list'),
    criteriaTracks: document.getElementById('criteria-tracks'),
    criteriaLocations: document.getElementById('criteria-locations'),
    criteriaKeywords: document.getElementById('criteria-keywords'),
    btnAddKeyword: document.getElementById('btn-add-keyword'),
    keywordChipList: document.getElementById('keyword-chip-list'),
    modeRemote: document.getElementById('mode-remote'),
    modeHybrid: document.getElementById('mode-hybrid'),
    modeOnsite: document.getElementById('mode-onsite'),
    criteriaStrict: document.getElementById('criteria-strict'),
    criteriaIntl: document.getElementById('criteria-intl'),
    btnReplaceResume: document.getElementById('btn-replace-resume'),

    // Step 2
    cardStep2: document.getElementById('card-step-2'),
    step2Badge: document.getElementById('step-2-badge'),
    csvStatusTag: document.getElementById('csv-status-tag'),
    step2Tabs: document.getElementById('step2-tabs'),
    panePacks: document.getElementById('pane-packs'),
    paneUpload: document.getElementById('pane-upload'),
    paneQuickadd: document.getElementById('pane-quickadd'),
    packGrid: document.getElementById('pack-grid'),
    packReadyStatus: document.getElementById('pack-ready-status'),
    btnSelectAllPacks: document.getElementById('btn-select-all-packs'),
    btnClearPacks: document.getElementById('btn-clear-packs'),
    btnCustomizePackCompanies: document.getElementById('btn-customize-pack-companies'),
    csvDropzone: document.getElementById('csv-dropzone'),
    csvFileInput: document.getElementById('csv-file-input'),
    btnBrowseCsv: document.getElementById('btn-browse-csv'),
    btnTogglePasteCsv: document.getElementById('btn-toggle-paste-csv'),
    csvPasteBox: document.getElementById('csv-paste-box'),
    csvPasteInput: document.getElementById('csv-paste-input'),
    btnParsePastedCsv: document.getElementById('btn-parse-pasted-csv'),
    strippedPanel: document.getElementById('stripped-linkedin-panel'),
    strippedContactsList: document.getElementById('stripped-contacts-list'),
    btnApplyTaggedContacts: document.getElementById('btn-apply-tagged-contacts'),
    btnSwitchToPacks: document.getElementById('btn-switch-to-packs'),
    quickaddInput: document.getElementById('quickadd-input'),
    btnLoadQuickadd: document.getElementById('btn-load-quickadd'),
    btnFillQuickaddSample: document.getElementById('btn-fill-quickadd-sample'),
    csvError: document.getElementById('csv-error'),
    networkPreview: document.getElementById('network-preview'),
    networkStatsBar: document.getElementById('network-stats-bar'),
    companySearchInput: document.getElementById('company-search-input'),
    companyPickerList: document.getElementById('company-picker-list'),
    pickerSelectedCount: document.getElementById('picker-selected-count'),
    btnSelectAts: document.getElementById('btn-select-ats'),
    btnSelectTop25: document.getElementById('btn-select-top25'),
    btnSelectAll: document.getElementById('btn-select-all'),
    btnSelectNone: document.getElementById('btn-select-none'),
    btnAddMoreContacts: document.getElementById('btn-add-more-contacts'),
    btnReplaceCsv: document.getElementById('btn-replace-csv'),

    // Launch & Live Scan
    forceRefreshAts: document.getElementById('force-refresh-ats'),
    btnRunScan: document.getElementById('btn-run-scan'),
    runScanLabel: document.getElementById('run-scan-label'),
    scanProgressPanel: document.getElementById('scan-progress-panel'),
    btnStopScan: document.getElementById('btn-stop-scan'),
    scanStatusTitle: document.getElementById('scan-status-title'),
    scanStatusSub: document.getElementById('scan-status-sub'),
    scanPct: document.getElementById('scan-pct'),
    scanProgressFill: document.getElementById('scan-progress-fill'),
    liveOpenRoles: document.getElementById('live-open-roles'),
    liveCriteriaRoles: document.getElementById('live-criteria-roles'),
    liveStrongRoles: document.getElementById('live-strong-roles'),
    liveStretchRoles: document.getElementById('live-stretch-roles'),
    scanFeed: document.getElementById('scan-feed'),

    // Dashboard
    resultsDashboard: document.getElementById('results-dashboard'),
    mobileDashTabs: document.getElementById('mobile-dash-tabs'),
    mobileTabJobsCount: document.getElementById('mobile-tab-jobs-count'),
    mobileTabContactsCount: document.getElementById('mobile-tab-contacts-count'),
    mobileSummaryMetrics: document.getElementById('mobile-summary-metrics'),
    btnMobileNewScan: document.getElementById('btn-mobile-new-scan'),
    explorerFilterRow: document.getElementById('explorer-filter-row'),
    mobileFilterBackdrop: document.getElementById('mobile-filter-backdrop'),
    btnMobileFilters: document.getElementById('btn-mobile-filters'),
    mobileFilterBtnLabel: document.getElementById('mobile-filter-btn-label'),
    btnMobileFilterDone: document.getElementById('btn-mobile-filter-done'),
    btnMobileFilterClear: document.getElementById('btn-mobile-filter-clear'),
    funnelCandidateBadge: document.getElementById('funnel-candidate-badge'),
    funnelGrid: document.getElementById('funnel-grid'),
    funnelBarCard: document.getElementById('funnel-bar-card'),
    trackChartList: document.getElementById('track-chart-list'),
    companyChartList: document.getElementById('company-chart-list'),
    btnModeJobs: document.getElementById('btn-mode-jobs'),
    btnModeContacts: document.getElementById('btn-mode-contacts'),
    fitTabs: document.getElementById('fit-tabs'),
    warmPathPills: document.getElementById('warm-path-pills'),
    locFilterPills: document.getElementById('loc-filter-pills'),
    statusFilterPills: document.getElementById('status-filter-pills'),
    explorerSearch: document.getElementById('explorer-search'),
    explorerSort: document.getElementById('explorer-sort'),
    btnClearExplorer: document.getElementById('btn-clear-explorer'),
    btnEmptyReset: document.getElementById('btn-empty-reset'),
    explorerCount: document.getElementById('explorer-count'),
    activeChips: document.getElementById('active-chips'),
    jobsList: document.getElementById('jobs-list'),
    contactsList: document.getElementById('contacts-list'),
    explorerEmpty: document.getElementById('explorer-empty'),
    gatedSection: document.getElementById('gated-section'),
    gatedHeading: document.getElementById('gated-heading'),
    gatedSub: document.getElementById('gated-sub'),
    gatedCount: document.getElementById('gated-count'),
    gatedGrid: document.getElementById('gated-grid'),
    gatedExpandWrap: document.getElementById('gated-expand-wrap'),
    btnToggleAllGated: document.getElementById('btn-toggle-all-gated'),
    activityModal: document.getElementById('activity-modal'),
    activityModalBackdrop: document.getElementById('activity-modal-backdrop'),
    btnCloseActivity: document.getElementById('btn-close-activity'),
    btnActivityExportCsv: document.getElementById('btn-activity-export-csv'),
    btnActivityPrintPdf: document.getElementById('btn-activity-print-pdf'),
    activityMomentumTitle: document.getElementById('activity-momentum-title'),
    activityMomentumSub: document.getElementById('activity-momentum-sub'),
    activityWeekPill: document.getElementById('activity-week-pill'),
    activityMomentumFill: document.getElementById('activity-momentum-fill'),
    actKpiIntros: document.getElementById('act-kpi-intros'),
    actKpiReplies: document.getElementById('act-kpi-replies'),
    actKpiApplied: document.getElementById('act-kpi-applied'),
    actKpiInterviews: document.getElementById('act-kpi-interviews'),
    activityFilterPills: document.getElementById('activity-filter-pills'),
    btnActivityFilterScan: document.getElementById('btn-activity-filter-scan'),
    activityList: document.getElementById('activity-list'),
    activityEmpty: document.getElementById('activity-empty'),
    activityPrintSheet: document.getElementById('activity-print-sheet'),
    toast: document.getElementById('toast')
  };

  function loadJson(key, fallback) {
    try {
      const v = localStorage.getItem(key);
      return v ? JSON.parse(v) : fallback;
    } catch {
      return fallback;
    }
  }

  function saveJson(key, val) {
    try {
      localStorage.setItem(key, JSON.stringify(val));
    } catch {
      // Ignore quota errors
    }
  }

  function esc(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function safeHttpUrl(raw) {
    const text = String(raw || '').trim();
    if (!text) return '';
    try {
      const parsed = new URL(text);
      return (parsed.protocol === 'https:' || parsed.protocol === 'http:') ? parsed.href : '';
    } catch {
      return '';
    }
  }

  function contactLinkedInInfo(contact, fallbackCompany = '') {
    const direct = safeHttpUrl(contact?.linkedinUrl);
    if (direct) {
      return { url: direct, isDirect: true };
    }
    const query = `${contact?.name || ''} ${contact?.company || fallbackCompany || ''}`.trim();
    if (!query) return { url: '', isDirect: false };
    return {
      url: `https://www.linkedin.com/search/results/people/?keywords=${encodeURIComponent(query)}`,
      isDirect: false
    };
  }

  function companyFirstDegreeUrl(companyName) {
    const name = String(companyName || '').trim();
    if (!name) return 'https://www.linkedin.com/mynetwork/invite-connect/connections/';
    return `https://www.linkedin.com/search/results/people/?network=%5B%22F%22%5D&keywords=${encodeURIComponent(name)}`;
  }

  let toastTimer = null;
  function showToast(msg) {
    els.toast.textContent = msg;
    els.toast.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { els.toast.hidden = true; }, 2500);
  }

  // Cookie-free, zero-PII anonymous funnel events via GoatCounter
  function trackEvent(path, title) {
    try {
      if (window.goatcounter && typeof window.goatcounter.count === 'function') {
        window.goatcounter.count({
          path: `event/${path}`,
          title: title || path,
          event: true
        });
      }
    } catch {
      // Ignore if blocked by adblocker or offline
    }
  }

  async function copyText(str) {
    try {
      await navigator.clipboard.writeText(str);
      return true;
    } catch {
      const ta = document.createElement('textarea');
      ta.value = str;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      try {
        document.execCommand('copy');
        return true;
      } catch {
        return false;
      } finally {
        document.body.removeChild(ta);
      }
    }
  }

  function initTheme() {
    document.documentElement.setAttribute('data-theme', 'dark');
  }

  // Viewport-clamped contextual info popovers
  function alignInfoTip(tip) {
    const rect = tip.getBoundingClientRect();
    const pad = 14;
    const vw = document.documentElement.clientWidth || window.innerWidth;
    const popW = Math.min(316, vw - pad * 2);
    const center = rect.left + rect.width / 2;
    const clampedLeft = Math.max(pad, Math.min(center - popW / 2, vw - popW - pad));
    const relLeft = clampedLeft - rect.left;
    const arrowLeft = Math.max(14, Math.min(center - clampedLeft, popW - 14));
    tip.style.setProperty('--pop-left', `${Math.round(relLeft)}px`);
    tip.style.setProperty('--pop-tx', '0px');
    tip.style.setProperty('--arrow-left', `${Math.round(arrowLeft)}px`);
  }

  function initInfoTips() {
    document.querySelectorAll('.info-tip').forEach((tip) => {
      const btn = tip.querySelector('.info-btn');
      if (!btn) return;
      tip.addEventListener('mouseenter', () => alignInfoTip(tip));
      btn.addEventListener('focus', () => alignInfoTip(tip));
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        alignInfoTip(tip);
        const wasOpen = tip.classList.contains('is-open');
        document.querySelectorAll('.info-tip.is-open').forEach((el) => el.classList.remove('is-open'));
        if (!wasOpen) tip.classList.add('is-open');
      });
    });
  }

  function saveProfilePrefs() {
    if (!state.profile) return;
    try {
      const compactProfile = {
        ...state.profile,
        rawText: (state.profile.rawText || '').slice(0, 6000)
      };
      saveJson(STORAGE_PROFILE_PREFS, {
        profile: compactProfile,
        detectedSkillChips: state.detectedSkillChips,
        selectedSkillChips: Array.from(state.selectedSkillChips),
        suggestedSkills: state.suggestedSkills,
        selectedTracks: Array.from(state.selectedTracks),
        customKeywords: state.customKeywords,
        city: els.criteriaLocations?.value || '',
        modeRemote: els.modeRemote ? els.modeRemote.checked : true,
        modeHybrid: els.modeHybrid ? els.modeHybrid.checked : true,
        modeOnsite: els.modeOnsite ? els.modeOnsite.checked : false,
        strict: els.criteriaStrict ? els.criteriaStrict.checked : true,
        intl: els.criteriaIntl ? els.criteriaIntl.checked : false,
        savedAt: Date.now()
      });
    } catch {
      // Ignore storage quota errors
    }
  }

  function clearProfilePrefs() {
    localStorage.removeItem(STORAGE_PROFILE_PREFS);
  }

  function restoreProfilePrefs() {
    const saved = loadJson(STORAGE_PROFILE_PREFS, null);
    if (!saved || !saved.profile) return false;
    applyResumeProfile(saved.profile, saved);
    return true;
  }

  // Step 1: Resume state rendering
  function applyResumeProfile(profile, savedPrefs = null) {
    state.profile = profile;
    state.selectedTracks = new Set(
      savedPrefs && Array.isArray(savedPrefs.selectedTracks)
        ? savedPrefs.selectedTracks
        : (profile.suggestedTracks || [])
    );
    els.resumeError.hidden = true;
    els.resumeDropzone.hidden = true;
    els.profilePreview.hidden = false;
    els.cardStep1.classList.add('is-ready');
    els.step1Badge.textContent = '✓';
    els.resumeStatusTag.textContent = savedPrefs ? 'Restored' : 'Parsed';
    els.resumeStatusTag.classList.add('ready');

    els.profName.textContent = profile.candidateName || 'Candidate';
    const metaParts = [profile.personaLabel, profile.seniorityLabel, `${profile.yearsExperience}+ yrs`, profile.location];
    if (profile.portfolioUrl) metaParts.push(profile.portfolioUrl);
    els.profMeta.textContent = metaParts.filter(Boolean).join(' · ');

    if (els.profIndustries) {
      const inds = profile.detectedIndustries || [];
      if (inds.length) {
        els.profIndustries.innerHTML = inds.slice(0, 3).map((ind) => `<span class="industry-pill">${esc(ind.shortLabel || ind.label)}</span>`).join('');
        els.profIndustries.hidden = false;
      } else {
        els.profIndustries.hidden = true;
      }
    }

    if (savedPrefs && Array.isArray(savedPrefs.detectedSkillChips) && savedPrefs.detectedSkillChips.length) {
      state.detectedSkillChips = savedPrefs.detectedSkillChips;
      state.selectedSkillChips = new Set(savedPrefs.selectedSkillChips || savedPrefs.detectedSkillChips);
      state.suggestedSkills = Array.isArray(savedPrefs.suggestedSkills) ? savedPrefs.suggestedSkills : (profile.suggestedSkills || []);
    } else {
      const skillChips = [...(profile.skills || [])];
      for (const term of (profile.dynamicTerms || [])) {
        if (skillChips.length >= 12) break;
        const pretty = term.length <= 4 ? term.toUpperCase() : term.replace(/\b\w/g, (c) => c.toUpperCase());
        if (!skillChips.some((s) => s.toLowerCase().includes(term.toLowerCase()))) {
          skillChips.push(pretty);
        }
      }
      state.detectedSkillChips = skillChips.slice(0, 12);
      state.selectedSkillChips = new Set(state.detectedSkillChips);
      state.suggestedSkills = [...(profile.suggestedSkills || [])];
    }
    state.customKeywords = savedPrefs && Array.isArray(savedPrefs.customKeywords) ? [...savedPrefs.customKeywords] : [];

    renderSkillPicker();
    renderSuggestedSkills();
    renderKeywordChips();

    if (savedPrefs) {
      els.criteriaLocations.value = savedPrefs.city ?? '';
      if (els.modeRemote) els.modeRemote.checked = savedPrefs.modeRemote !== false;
      if (els.modeHybrid) els.modeHybrid.checked = savedPrefs.modeHybrid !== false;
      if (els.modeOnsite) els.modeOnsite.checked = Boolean(savedPrefs.modeOnsite);
      if (els.criteriaStrict) els.criteriaStrict.checked = savedPrefs.strict !== false;
      if (els.criteriaIntl) els.criteriaIntl.checked = Boolean(savedPrefs.intl);
    } else {
      const citiesOnly = (profile.preferredLocations || []).filter((p) => !/remote/i.test(p));
      els.criteriaLocations.value = citiesOnly[0] || (profile.location && !/remote|united states/i.test(profile.location) ? profile.location : '');
      saveProfilePrefs();
    }

    renderTrackPicker();
    renderCompanyPacks();
    updateStep1TuneSummary();
    updateRunButton();
  }

  function updateStep1TuneSummary() {
    if (!els.step1TuneSummary) return;
    const sk = state.selectedSkillChips.size;
    const tr = state.selectedTracks.size;
    const kw = state.customKeywords.length;
    const parts = [`${sk} skills`, `${tr} ${tr === 1 ? 'family' : 'families'}`];
    if (kw > 0) parts.push(`+${kw} kw`);
    els.step1TuneSummary.textContent = parts.join(' · ');
  }

  function renderSkillPicker() {
    if (!state.detectedSkillChips.length) {
      els.profSkills.innerHTML = '<span class="skill-chip">Resume text extracted</span>';
      updateStep1TuneSummary();
      return;
    }
    els.profSkills.innerHTML = state.detectedSkillChips.map((s) => {
      const on = state.selectedSkillChips.has(s);
      return `<button type="button" class="skill-chip skill-toggle${on ? ' selected' : ''}" data-pick-skill="${esc(s)}" aria-pressed="${on}">${on ? '✓ ' : ''}${esc(s)}</button>`;
    }).join('');
    updateStep1TuneSummary();
  }

  function renderSuggestedSkills() {
    if (!els.suggestedSkillsWrap || !els.suggestedSkillsList) return;
    const existingLow = new Set(state.detectedSkillChips.map((s) => s.toLowerCase()));
    const visible = (state.suggestedSkills || []).filter((s) => !existingLow.has(s.toLowerCase()));
    if (!visible.length) {
      els.suggestedSkillsWrap.hidden = true;
      return;
    }
    els.suggestedSkillsWrap.hidden = false;
    els.suggestedSkillsList.innerHTML = visible.map((s) => `
      <button type="button" class="skill-suggest-chip" data-add-suggested-skill="${esc(s)}">+ ${esc(s)}</button>
    `).join('');
  }

  function renderKeywordChips() {
    if (!els.keywordChipList) return;
    if (!state.customKeywords.length) {
      els.keywordChipList.hidden = true;
      els.keywordChipList.innerHTML = '';
      return;
    }
    els.keywordChipList.hidden = false;
    els.keywordChipList.innerHTML = state.customKeywords.map((kw) => `
      <button type="button" class="keyword-chip" data-remove-keyword="${esc(kw)}" title="Click to remove">${esc(kw)} <span aria-hidden="true">×</span></button>
    `).join('');
    updateStep1TuneSummary();
  }

  function addKeywordFromInput() {
    if (!els.criteriaKeywords) return;
    const raw = els.criteriaKeywords.value.trim();
    if (!raw) return;
    const parts = raw.split(',').map((s) => s.trim()).filter(Boolean);
    let added = 0;
    for (const part of parts) {
      if (!state.customKeywords.some((k) => k.toLowerCase() === part.toLowerCase())) {
        state.customKeywords.push(part);
        added++;
      }
    }
    els.criteriaKeywords.value = '';
    if (added > 0) {
      renderKeywordChips();
      saveProfilePrefs();
    }
  }

  async function importLinkedInSkillsCsv(file) {
    try {
      const text = await file.text();
      const lines = text.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
      const parsedSkills = [];
      for (const line of lines) {
        // Strip surrounding CSV quotes & skip header row
        const clean = line.replace(/^"(.*)"$/, '$1').split(',')[0].trim();
        if (!clean || clean.length < 2 || clean.length > 60) continue;
        if (/^(name|skill|skills)$/i.test(clean)) continue;
        parsedSkills.push(clean);
      }
      if (!parsedSkills.length) {
        showToast('No skills found in that CSV — upload LinkedIn\'s Skills.csv file');
        return;
      }
      let added = 0;
      const existingLow = new Set(state.detectedSkillChips.map((s) => s.toLowerCase()));
      for (const sk of parsedSkills.slice(0, 35)) {
        if (!existingLow.has(sk.toLowerCase())) {
          existingLow.add(sk.toLowerCase());
          state.detectedSkillChips.push(sk);
          state.selectedSkillChips.add(sk);
          added++;
        }
      }
      renderSkillPicker();
      renderSuggestedSkills();
      saveProfilePrefs();
      trackEvent('skills-csv-imported', 'LinkedIn Skills CSV Imported');
      showToast(`Imported ${added} new skills from ${file.name} (strictly in your browser)`);
    } catch {
      showToast('Could not read Skills CSV file');
    }
  }

  function renderTrackPicker() {
    els.criteriaTracks.innerHTML = state.tracks.map((tr) => `
      <button type="button" class="track-toggle${state.selectedTracks.has(tr.id) ? ' selected' : ''}" data-pick-track="${esc(tr.id)}">
        ${esc(tr.label)}
      </button>
    `).join('');
    updateStep1TuneSummary();
  }

  async function fetchJsonSafe(url, makeOptions, retries = 1) {
    for (let attempt = 0; attempt <= retries; attempt++) {
      const res = await fetch(url, makeOptions());
      const ctype = (res.headers.get('content-type') || '').toLowerCase();
      const rawText = await res.text();
      if (ctype.includes('application/json')) {
        let data;
        try { data = JSON.parse(rawText); } catch { data = {}; }
        if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
        return data;
      }
      // Render Free cold-start or deploy restart returns temporary HTML 502/503 page
      if ((res.status === 502 || res.status === 503 || res.status === 504 || rawText.trim().startsWith('<')) && attempt < retries) {
        showToast('Server is waking up — retrying in a moment...');
        await new Promise((r) => setTimeout(r, 2500));
        continue;
      }
      throw new Error('Server is waking up or updating. Please wait ~10 seconds and try again.');
    }
  }

  async function uploadResumeFile(file) {
    els.resumeError.hidden = true;
    els.resumeStatusTag.textContent = 'Parsing...';
    try {
      const data = await fetchJsonSafe('/api/parse-resume', () => {
        const fd = new FormData();
        fd.append('file', file);
        return { method: 'POST', body: fd };
      });
      applyResumeProfile(data.profile);
      trackEvent('resume-uploaded', 'Resume Uploaded');
      showToast(`Parsed ${file.name} (${data.profile.skills.length} skill areas detected)`);
    } catch (err) {
      els.resumeStatusTag.textContent = 'Error';
      els.resumeError.textContent = err.message;
      els.resumeError.hidden = false;
    }
  }

  // Step 2: 3-Mode Selector, Industry Packs, Universal Contacts & Quick-Add
  function setStep2Tab(tab) {
    state.step2Tab = tab;
    if (els.step2Tabs) {
      els.step2Tabs.querySelectorAll('[data-step2-tab]').forEach((btn) => {
        const active = btn.dataset.step2Tab === tab;
        btn.classList.toggle('active', active);
        btn.setAttribute('aria-selected', String(active));
      });
    }
    if (els.panePacks) els.panePacks.hidden = tab !== 'packs';
    if (els.paneUpload) els.paneUpload.hidden = tab !== 'upload';
    if (els.paneQuickadd) els.paneQuickadd.hidden = tab !== 'quickadd';
    els.csvError.hidden = true;
    updateRunButton();
  }

  function renderCompanyPacks() {
    if (!els.packGrid) return;
    if (!state.companyPacks.length) {
      els.packGrid.innerHTML = '<p class="pack-intro">Loading verified live employer packs...</p>';
      return;
    }

    const recIds = state.profile?.recommendedPackIds || [];
    const recRank = new Map(recIds.map((id, idx) => [id, idx]));
    const orderedPacks = [...state.companyPacks].sort((a, b) => {
      const ra = recRank.has(a.id) ? recRank.get(a.id) : 999;
      const rb = recRank.has(b.id) ? recRank.get(b.id) : 999;
      return ra - rb;
    });

    els.packGrid.innerHTML = orderedPacks.map((p) => {
      const sel = state.selectedPackIds.has(p.id);
      const isRec = recRank.has(p.id) && recRank.get(p.id) < 2;
      return `
        <button type="button" class="pack-card${sel ? ' selected' : ''}" data-pack-id="${esc(p.id)}">
          ${isRec ? '<span class="pack-rec-badge">Recommended for you</span>' : ''}
          <div class="pack-card-top">
            <span>${sel ? '✓ ' : ''}${esc(p.label)}</span>
            <span class="pack-count">${p.count} live</span>
          </div>
          <span class="pack-desc">${esc(p.description)}</span>
        </button>
      `;
    }).join('');

    const totalPicked = new Set(
      state.companyPacks
        .filter((p) => state.selectedPackIds.has(p.id))
        .flatMap((p) => p.companies.map((c) => c.companyKey))
    ).size;

    if (els.packReadyStatus) {
      els.packReadyStatus.classList.toggle('is-ready', totalPicked > 0);
      els.packReadyStatus.textContent = totalPicked > 0
        ? `✓ ${totalPicked} live companies ready to scan`
        : 'Select 1+ industry packs above';
    }
    if (els.btnClearPacks) els.btnClearPacks.hidden = totalPicked === 0;
    if (els.btnCustomizePackCompanies) els.btnCustomizePackCompanies.hidden = totalPicked === 0;
  }

  function syncPacksToNetwork(openPicker = false) {
    const byKey = new Map();
    for (const p of state.companyPacks) {
      if (!state.selectedPackIds.has(p.id)) continue;
      for (const comp of p.companies || []) {
        if (!byKey.has(comp.companyKey)) byKey.set(comp.companyKey, comp);
      }
    }
    const companies = Array.from(byKey.values());
    if (!companies.length) {
      if (state.network?.sourceFormat === 'industry_packs') {
        state.network = null;
        state.selectedCompanyKeys.clear();
        els.cardStep2.classList.remove('is-ready');
        els.step2Badge.textContent = '2';
        els.csvStatusTag.textContent = 'Choose mode';
        els.csvStatusTag.classList.remove('ready');
      }
      updateRunButton();
      return;
    }

    const netObj = {
      sourceFormat: 'industry_packs',
      totalContacts: 0,
      totalCompanies: companies.length,
      employerCompanies: companies.length,
      agencyCompanies: 0,
      contactTypeCounts: {},
      rebrandNotes: [],
      contacts: [],
      companies
    };

    if (openPicker) {
      applyNetworkData(netObj);
      return;
    }

    // Silently populate state.network & unlock Run Live immediately while keeping pack cards visible!
    state.network = netObj;
    state.selectedCompanyKeys = new Set(companies.map((c) => c.companyKey));
    els.csvError.hidden = true;
    els.cardStep2.classList.add('is-ready');
    els.step2Badge.textContent = '✓';
    els.csvStatusTag.textContent = `${companies.length} live`;
    els.csvStatusTag.classList.add('ready');
    updateRunButton();
  }

  function renderStrippedContactsTagger(unmapped) {
    state.strippedContacts = (unmapped || []).slice(0, 60);
    if (!els.strippedPanel || !els.strippedContactsList) return;
    els.csvDropzone.hidden = true;
    els.csvPasteBox.hidden = true;
    els.strippedPanel.hidden = false;
    els.csvStatusTag.textContent = 'Tag companies';
    els.strippedContactsList.innerHTML = state.strippedContacts.map((c, idx) => `
      <div class="stripped-row">
        <div class="stripped-name" title="${esc(c.name)}">${safeHttpUrl(c.linkedinUrl) ? `<a href="${esc(safeHttpUrl(c.linkedinUrl))}" target="_blank" rel="noopener noreferrer">${esc(c.name)} ↗</a>` : esc(c.name)}</div>
        <input type="text" class="input input-sm" data-stripped-company="${idx}" placeholder="Company (e.g. CrowdStrike)" />
      </div>
    `).join('');
  }

  async function applyTaggedContacts() {
    if (!els.strippedContactsList) return;
    const lines = [];
    els.strippedContactsList.querySelectorAll('[data-stripped-company]').forEach((inp) => {
      const comp = inp.value.trim();
      const idx = Number(inp.dataset.strippedCompany);
      const person = state.strippedContacts[idx];
      if (comp && person) {
        lines.push(`${comp} - ${person.name}`);
      }
    });
    if (!lines.length) {
      showToast('Type a company name next to at least one person you know (or use Resume-Only Mode)');
      return;
    }
    try {
      const data = await fetchJsonSafe('/api/parse-quick-add', () => ({
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: lines.join('\n') })
      }));
      els.strippedPanel.hidden = true;
      applyNetworkData(data);
      showToast(`Loaded ${data.employerCompanies} tagged ${data.employerCompanies === 1 ? 'company' : 'companies'}`);
    } catch (err) {
      els.csvError.textContent = err.message;
      els.csvError.hidden = false;
    }
  }

  async function loadQuickAddCompanies(silent = false) {
    const text = (els.quickaddInput?.value || '').trim();
    if (!text) {
      if (!silent) showToast('Enter at least one company name (one per line)');
      return false;
    }
    els.csvError.hidden = true;
    els.csvStatusTag.textContent = 'Loading...';
    try {
      const data = await fetchJsonSafe('/api/parse-quick-add', () => ({
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text })
      }));
      applyNetworkData(data);
      if (!silent) {
        showToast(`Loaded ${data.employerCompanies} target ${data.employerCompanies === 1 ? 'company' : 'companies'}`);
      }
      return true;
    } catch (err) {
      els.csvStatusTag.textContent = 'Error';
      els.csvError.textContent = err.message;
      els.csvError.hidden = false;
      return false;
    }
  }

  const SOURCE_BADGE_LABELS = {
    industry_packs: 'Resume-Only Packs',
    google_csv: 'Google Contacts',
    outlook_csv: 'Outlook Contacts',
    apple_vcard: 'Apple Contacts',
    quick_add: 'Quick-Add List',
    linkedin_csv: 'LinkedIn CSV'
  };

  function contactMatchKeys(c, companyKey) {
    const keys = [];
    const name = (c.name || '').trim().toLowerCase().replace(/\s+/g, ' ');
    if (name && name.length >= 2) keys.push(`nm::${name}::${companyKey}`);
    const url = (c.linkedinUrl || '').trim().toLowerCase().replace(/\/+$/, '');
    if (url) keys.push(`li::${url}`);
    const email = (c.email || '').trim().toLowerCase();
    if (email) keys.push(`em::${email}`);
    if (!keys.length) keys.push(`raw::${Math.random()}`);
    return keys;
  }

  function dedupeCompanyContacts(list, companyKey) {
    const unique = [];
    const keyToIdx = new Map();
    for (const c of list || []) {
      const keys = contactMatchKeys(c, companyKey);
      let foundIdx = -1;
      for (const k of keys) {
        if (keyToIdx.has(k)) {
          foundIdx = keyToIdx.get(k);
          break;
        }
      }
      if (foundIdx >= 0) {
        unique[foundIdx] = mergeTwoContacts(unique[foundIdx], c);
        for (const k of contactMatchKeys(unique[foundIdx], companyKey)) {
          keyToIdx.set(k, foundIdx);
        }
      } else {
        const idx = unique.length;
        unique.push(c);
        for (const k of keys) keyToIdx.set(k, idx);
      }
    }
    return unique;
  }

  function mergeTwoContacts(a, b) {
    const betterRole = (Number(b.warmWeight || 0) > Number(a.warmWeight || 0));
    const mergedPos = (b.position && (!a.position || a.position === 'Connection' || b.position.length > a.position.length))
      ? b.position
      : (a.position || b.position || '');
    return {
      ...a,
      linkedinUrl: a.linkedinUrl || b.linkedinUrl || '',
      email: a.email || b.email || '',
      position: mergedPos,
      contactType: betterRole ? b.contactType : a.contactType,
      warmWeight: Math.max(Number(a.warmWeight || 0), Number(b.warmWeight || 0)),
      typeNote: a.typeNote || b.typeNote || ''
    };
  }

  function mergeNetworkData(base, incoming) {
    if (!base) {
      const fmts = incoming.sourceFormats || (incoming.sourceFormat ? [incoming.sourceFormat] : []);
      return { ...incoming, sourceFormats: Array.from(new Set(fmts)) };
    }
    const baseFmts = base.sourceFormats || (base.sourceFormat ? [base.sourceFormat] : []);
    const incFmts = incoming.sourceFormats || (incoming.sourceFormat ? [incoming.sourceFormat] : []);
    const sourceFormats = Array.from(new Set([...baseFmts, ...incFmts]));

    const compMap = new Map();
    const ingestCompany = (comp) => {
      const key = comp.companyKey;
      if (!compMap.has(key)) {
        compMap.set(key, {
          ...comp,
          contacts: [...(comp.contacts || [])]
        });
        return;
      }
      const cur = compMap.get(key);
      cur.knownAts = cur.knownAts || comp.knownAts || null;
      cur.rebrandNote = cur.rebrandNote || comp.rebrandNote || '';
      cur.isAgency = Boolean(cur.isAgency && comp.isAgency);
      cur.contacts = [...(cur.contacts || []), ...(comp.contacts || [])];
    };

    for (const c of base.companies || []) ingestCompany(c);
    for (const c of incoming.companies || []) ingestCompany(c);

    const companies = [];
    const allContacts = [];
    const contactTypeCounts = {};

    for (const comp of compMap.values()) {
      const contacts = dedupeCompanyContacts(comp.contacts || [], comp.companyKey).sort(
        (a, b) => Number(b.warmWeight || 0) - Number(a.warmWeight || 0) || (a.name || '').localeCompare(b.name || '')
      );
      let rec = 0;
      let lead = 0;
      let peer = 0;
      let warmScore = 0;
      for (const c of contacts) {
        const ct = c.contactType || 'peer';
        contactTypeCounts[ct] = (contactTypeCounts[ct] || 0) + 1;
        if (ct === 'recruiter') rec++;
        else if (ct === 'hiring_leader') lead++;
        else if (ct === 'peer') peer++;
        warmScore += Number(c.warmWeight || 1);
        allContacts.push(c);
      }
      companies.push({
        ...comp,
        contacts,
        recruiterCount: rec,
        leaderCount: lead,
        peerCount: peer,
        totalContacts: contacts.length,
        warmScore: warmScore || comp.warmScore || 1
      });
    }

    companies.sort((a, b) => {
      const aLive = a.knownAts ? 1 : 0;
      const bLive = b.knownAts ? 1 : 0;
      if (bLive !== aLive) return bLive - aLive;
      return (b.warmScore || 0) - (a.warmScore || 0) || a.companyName.localeCompare(b.companyName);
    });

    const employerCompanies = companies.filter((c) => !c.isAgency).length;
    const agencyCompanies = companies.filter((c) => c.isAgency).length;

    return {
      sourceFormat: sourceFormats.length > 1 ? 'multi_source' : (sourceFormats[0] || incoming.sourceFormat),
      sourceFormats,
      totalContacts: allContacts.length,
      totalCompanies: companies.length,
      employerCompanies,
      agencyCompanies,
      contactTypeCounts,
      rebrandNotes: Array.from(new Set([...(base.rebrandNotes || []), ...(incoming.rebrandNotes || [])])),
      contacts: allContacts,
      companies
    };
  }

  function applyNetworkData(network, preserveExistingKeys = false) {
    const prevSelected = preserveExistingKeys ? new Set(state.selectedCompanyKeys) : new Set();
    state.network = network;
    const employers = (network.companies || []).filter((c) => !c.isAgency);
    const liveAtsFirst = [...employers].sort((a, b) => {
      const aLive = a.knownAts ? 1 : 0;
      const bLive = b.knownAts ? 1 : 0;
      if (bLive !== aLive) return bLive - aLive;
      return b.warmScore - a.warmScore;
    });
    if (preserveExistingKeys && prevSelected.size > 0) {
      const mergedKeys = new Set(prevSelected);
      const newlyAdded = liveAtsFirst.filter((c) => !mergedKeys.has(c.companyKey));
      const addCap = newlyAdded.length <= 60 ? newlyAdded.length : 40;
      for (const c of newlyAdded.slice(0, addCap)) mergedKeys.add(c.companyKey);
      state.selectedCompanyKeys = mergedKeys;
    } else {
      const defaultCap = employers.length <= 100 ? employers.length : 60;
      state.selectedCompanyKeys = new Set(liveAtsFirst.slice(0, defaultCap).map((c) => c.companyKey));
    }

    els.csvError.hidden = true;
    if (els.step2Tabs) els.step2Tabs.hidden = true;
    if (els.panePacks) els.panePacks.hidden = true;
    if (els.paneUpload) els.paneUpload.hidden = true;
    if (els.paneQuickadd) els.paneQuickadd.hidden = true;
    if (els.strippedPanel) els.strippedPanel.hidden = true;
    els.networkPreview.hidden = false;
    els.cardStep2.classList.add('is-ready');
    els.step2Badge.textContent = '✓';
    els.csvStatusTag.textContent = network.totalContacts > 0
      ? `${network.totalContacts} contacts`
      : `${network.employerCompanies} companies`;
    els.csvStatusTag.classList.add('ready');

    const tc = network.contactTypeCounts || {};
    const fmts = network.sourceFormats && network.sourceFormats.length
      ? network.sourceFormats
      : (network.sourceFormat ? [network.sourceFormat] : []);
    const srcLabel = fmts.map((f) => SOURCE_BADGE_LABELS[f] || f).filter(Boolean).join(' + ');
    const stats = [];
    if (srcLabel) stats.push(`<span class="net-stat"><strong>${esc(srcLabel)}</strong></span>`);
    if (network.totalContacts > 0) stats.push(`<span class="net-stat"><strong>${network.totalContacts}</strong> contacts</span>`);
    stats.push(`<span class="net-stat"><strong>${network.employerCompanies}</strong> employers</span>`);
    if (tc.recruiter) stats.push(`<span class="net-stat"><strong>${tc.recruiter}</strong> recruiters</span>`);
    if (tc.hiring_leader) stats.push(`<span class="net-stat"><strong>${tc.hiring_leader}</strong> leaders</span>`);
    if (tc.peer) stats.push(`<span class="net-stat"><strong>${tc.peer}</strong> peers</span>`);
    if (network.agencyCompanies) stats.push(`<span class="net-stat"><strong>${network.agencyCompanies}</strong> agencies</span>`);
    els.networkStatsBar.innerHTML = stats.join('');

    renderCompanyPicker();
    updateRunButton();
  }

  function renderCompanyPicker() {
    if (!state.network) return;
    const q = state.companySearch.trim().toLowerCase();
    const list = (state.network.companies || []).filter((c) => {
      if (!q) return true;
      return c.companyName.toLowerCase().includes(q) || (c.knownAts || '').includes(q);
    });

    els.companyPickerList.innerHTML = list.map((c) => {
      const checked = state.selectedCompanyKeys.has(c.companyKey);
      const contactParts = [];
      if (c.recruiterCount) contactParts.push(`${c.recruiterCount} rec`);
      if (c.leaderCount) contactParts.push(`${c.leaderCount} leader`);
      if (c.peerCount) contactParts.push(`${c.peerCount} peer`);
      if (c.isAgency) contactParts.push(`${c.totalContacts} agency`);

      let badgeHtml = '<span class="ats-tag probe">Auto-probe</span>';
      if (c.isAgency) badgeHtml = '<span class="ats-tag agency">Agency</span>';
      else if (c.knownAts) badgeHtml = `<span class="ats-tag">${esc(c.knownAts)}</span>`;

      return `
        <label class="picker-row">
          <div class="picker-row-left">
            <input type="checkbox" data-company-check="${esc(c.companyKey)}" ${checked ? 'checked' : ''} ${c.isAgency ? 'disabled' : ''} />
            <div style="min-width:0;">
              <div class="picker-comp-name">${esc(c.companyName)}</div>
              <div class="picker-comp-meta">${esc(contactParts.join(' · ') || (c.totalContacts ? `${c.totalContacts} contact` : '1-click LinkedIn lookup on results'))}</div>
            </div>
          </div>
          <div class="picker-badges">${badgeHtml}</div>
        </label>
      `;
    }).join('');

    const batchCount = Math.ceil(state.selectedCompanyKeys.size / 20);
    const batchNote = batchCount > 1 ? ` · auto-batched in ${batchCount} waves` : '';
    els.pickerSelectedCount.textContent = `${state.selectedCompanyKeys.size} of ${state.network.employerCompanies} employers selected${batchNote}`;
  }

  let appendNextContactUpload = false;

  async function uploadCsvFiles(fileList, appendMode = false) {
    const files = Array.from(fileList || []).filter(Boolean);
    if (!files.length) return;
    els.csvError.hidden = true;
    els.csvStatusTag.textContent = files.length > 1 ? `Parsing ${files.length} files...` : 'Parsing...';

    const shouldMergeExisting = Boolean(appendMode && state.network && state.network.sourceFormat !== 'industry_packs');
    let combined = shouldMergeExisting ? state.network : null;
    const prevContacts = combined ? (combined.totalContacts || 0) : 0;
    const prevEmployers = combined ? (combined.employerCompanies || 0) : 0;
    let parsedCount = 0;
    let strippedSkipped = 0;
    let lastStripped = null;
    const errors = [];

    for (const file of files) {
      try {
        const data = await fetchJsonSafe('/api/parse-linkedin', () => {
          const fd = new FormData();
          fd.append('file', file);
          return { method: 'POST', body: fd };
        });
        if (data.isStrippedLinkedIn) {
          strippedSkipped++;
          lastStripped = data;
          continue;
        }
        combined = mergeNetworkData(combined, data);
        parsedCount++;
        trackEvent(`contacts-uploaded-${data.sourceFormat || 'csv'}`, `Contacts Uploaded (${data.sourceFormat || 'csv'})`);
      } catch (err) {
        errors.push(`${file.name}: ${err.message}`);
      }
    }

    if (parsedCount === 0 && lastStripped) {
      renderStrippedContactsTagger(lastStripped.unmappedContacts || []);
      showToast('LinkedIn export had no Company column — tag people you know or upload Apple/Google/Outlook!');
      return;
    }

    if (!combined || parsedCount === 0) {
      els.csvStatusTag.textContent = 'Error';
      els.csvError.textContent = errors.join(' · ') || 'Could not parse any contacts from the selected file(s).';
      els.csvError.hidden = false;
      return;
    }

    applyNetworkData(combined, shouldMergeExisting);
    if (shouldMergeExisting) {
      const addedC = Math.max(0, combined.totalContacts - prevContacts);
      const addedE = Math.max(0, combined.employerCompanies - prevEmployers);
      trackEvent('contacts-merged-multi', 'Multi-Source Contacts Merged');
      showToast(`Merged! +${addedC} new contacts (+${addedE} new employers) · ${combined.totalContacts} total`);
    } else if (parsedCount > 1) {
      trackEvent('contacts-merged-multi', 'Multi-Source Contacts Merged');
      const skipNote = strippedSkipped ? ` (${strippedSkipped} stripped LinkedIn skipped)` : '';
      showToast(`Merged ${parsedCount} files: ${combined.totalContacts} unique contacts across ${combined.employerCompanies} employers${skipNote}`);
    } else {
      showToast(`Parsed ${combined.totalContacts} contacts across ${combined.employerCompanies} employers`);
    }

    if (errors.length) {
      els.csvError.textContent = `Some files skipped: ${errors.join(' · ')}`;
      els.csvError.hidden = false;
    }
  }

  async function parsePastedCsv() {
    const text = els.csvPasteInput.value.trim();
    if (!text) return;
    els.csvError.hidden = true;
    els.csvStatusTag.textContent = 'Parsing...';
    try {
      const data = await fetchJsonSafe('/api/parse-linkedin', () => ({
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text })
      }));
      if (data.isStrippedLinkedIn) {
        renderStrippedContactsTagger(data.unmappedContacts || []);
        return;
      }
      applyNetworkData(data);
      trackEvent(`contacts-uploaded-${data.sourceFormat || 'csv'}`, `Contacts Uploaded (${data.sourceFormat || 'csv'})`);
      showToast(`Parsed ${data.totalContacts} contacts across ${data.employerCompanies} employers`);
    } catch (err) {
      els.csvStatusTag.textContent = 'Error';
      els.csvError.textContent = err.message;
      els.csvError.hidden = false;
    }
  }

  function quickAddLinesCount() {
    if (state.step2Tab !== 'quickadd' || !els.networkPreview.hidden) return 0;
    const raw = (els.quickaddInput?.value || '').trim();
    if (!raw) return 0;
    return raw.split(/\r?\n/).map((l) => l.trim()).filter(Boolean).length;
  }

  function updateRunButton() {
    // Hide the demo CTA once the user has uploaded their own resume or CSV so they never click it by mistake
    if (els.demoCtaRow) {
      els.demoCtaRow.hidden = Boolean(state.profile || state.network);
    }
    const qaLines = quickAddLinesCount();
    const hasStep2 = Boolean((state.network && state.selectedCompanyKeys.size > 0) || qaLines > 0);
    const ready = Boolean(state.profile && hasStep2);
    els.btnRunScan.disabled = !ready;
    if (!state.profile && !hasStep2) {
      els.runScanLabel.textContent = 'Upload resume & pick companies to scan';
    } else if (!state.profile) {
      els.runScanLabel.textContent = 'Upload your resume (Step 1) to continue';
    } else if (!hasStep2) {
      els.runScanLabel.textContent = 'Select 1+ industry pack or company (Step 2) to scan';
    } else {
      const n = (state.network && state.selectedCompanyKeys.size > 0 && qaLines === 0) ? state.selectedCompanyKeys.size : qaLines;
      const who = state.profile.candidateName && state.profile.candidateName !== 'Candidate' ? ` for ${state.profile.candidateName}` : '';
      els.runScanLabel.textContent = `Run live ATS scan${who} (${n} ${n === 1 ? 'company' : 'companies'})`;
    }
  }

  // Step 3: Auto-Batched Full-CSV SSE Scan Runner (no 60-company ceiling!)
  let scanAbortController = null;
  let scanStoppedEarly = false;
  let isScanning = false;

  window.addEventListener('beforeunload', (e) => {
    if (!isScanning) return;
    e.preventDefault();
    e.returnValue = '';
  });

  function slimBatchForStorage(batch) {
    return {
      ...batch,
      jobs: (batch.jobs || []).map((j) => ({
        ...j,
        description: (j.description || '').slice(0, 260)
      }))
    };
  }

  function saveScanCheckpoint(checkpoint) {
    try {
      const compact = {
        ...checkpoint,
        profile: checkpoint.profile ? { ...checkpoint.profile, rawText: '' } : null,
        completedBatches: (checkpoint.completedBatches || []).map(slimBatchForStorage),
        savedAt: Date.now()
      };
      localStorage.setItem(STORAGE_SAVED_SCAN, JSON.stringify(compact));
    } catch {
      // Ignore quota errors gracefully if localStorage is full
    }
  }

  function loadSavedScan() {
    try {
      const raw = localStorage.getItem(STORAGE_SAVED_SCAN);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (!parsed || !Array.isArray(parsed.completedBatches) || !parsed.completedBatches.length) return null;
      return parsed;
    } catch {
      return null;
    }
  }

  function clearSavedScan() {
    localStorage.removeItem(STORAGE_SAVED_SCAN);
    if (els.resumeBanner) els.resumeBanner.hidden = true;
  }

  function renderResumeBanner() {
    if (!els.resumeBanner) return;
    const saved = loadSavedScan();
    if (!saved) {
      els.resumeBanner.hidden = true;
      return;
    }
    const done = saved.finishedOverall || 0;
    const total = saved.totalEmployers || done;
    const remaining = (saved.remainingEmployers || []).length;
    const merged = mergeBatchResults(saved.completedBatches);
    const who = saved.profile?.candidateName && saved.profile.candidateName !== 'Candidate' ? ` for ${saved.profile.candidateName}` : '';

    if (remaining > 0) {
      els.resumeBannerTitle.textContent = `Unfinished scan saved in your browser${who} (${done} of ${total} companies checked)`;
      els.resumeBannerSub.textContent = `${merged.funnel.qualifiedRoles} qualified roles found so far · Saved strictly on your device (never on our server).`;
      els.btnResumeScan.textContent = `Resume remaining (${remaining} ${remaining === 1 ? 'company' : 'companies'})`;
      els.btnResumeScan.hidden = false;
      els.btnViewSavedResults.textContent = 'View results so far';
    } else {
      els.resumeBannerTitle.textContent = `Previous scan saved in your browser${who} (${total} companies · ${merged.funnel.qualifiedRoles} qualified roles)`;
      els.resumeBannerSub.textContent = 'Saved strictly on your device so you can jump right back into your results.';
      els.btnResumeScan.hidden = true;
      els.btnViewSavedResults.textContent = 'Open previous results';
    }
    els.resumeBanner.hidden = false;
  }

  function openSavedResultsDashboard(saved) {
    if (!saved || !saved.completedBatches?.length) return;
    if (saved.profile) state.profile = saved.profile;
    const merged = mergeBatchResults(saved.completedBatches);
    state.scanResult = merged;
    resetExplorerFilters();
    setMobileTab('jobs', false);
    if (saved.criteria?.precisionMode === 'strict' && merged.funnel.strongFitRoles > 0) {
      state.fitTab = 'strong';
    }
    els.setupWorkspace.hidden = true;
    els.scanProgressPanel.hidden = true;
    els.resultsDashboard.hidden = false;
    els.btnToggleSetup.hidden = false;
    els.exportDropdown.hidden = false;
    els.navOutreachBadge.hidden = false;
    renderDashboard();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function mergeBatchResults(batches) {
    const jobsMap = new Map();
    const contactsMap = new Map();
    const companiesMap = new Map();
    const gatedMap = new Map();
    let totalOpenRolesChecked = 0;
    let companiesScanned = 0;
    let supportedAtsCompanies = 0;
    let agencyCompanies = 0;
    let llmUsed = false;

    for (const b of batches) {
      totalOpenRolesChecked += b.funnel.totalOpenRolesChecked || 0;
      companiesScanned += b.funnel.companiesScanned || 0;
      supportedAtsCompanies += b.funnel.supportedAtsCompanies || 0;
      agencyCompanies = Math.max(agencyCompanies, b.funnel.agencyCompanies || 0);
      if (b.llmUsed) llmUsed = true;

      for (const j of b.jobs || []) jobsMap.set(j.id, j);
      for (const c of b.contacts || []) contactsMap.set(c.id, c);
      for (const comp of b.companies || []) companiesMap.set(comp.companyKey, comp);
      for (const g of b.gatedCompanies || []) gatedMap.set(g.companyKey, g);
    }

    const jobs = Array.from(jobsMap.values()).sort(
      (a, b) => b.fitScore - a.fitScore || (b.hasRecruiter ? 1 : 0) - (a.hasRecruiter ? 1 : 0) || a.companyName.localeCompare(b.companyName)
    );
    const contacts = Array.from(contactsMap.values()).sort(
      (a, b) => (b.bestFitScore || 0) - (a.bestFitScore || 0) || (b.warmWeight || 0) - (a.warmWeight || 0) || (b.matchedRoleCount || 0) - (a.matchedRoleCount || 0)
    );
    const companies = Array.from(companiesMap.values());
    const gatedCompanies = Array.from(gatedMap.values());

    const strongFitRoles = jobs.filter((j) => j.fitTier === 'strong').length;
    const stretchFitRoles = jobs.filter((j) => j.fitTier === 'stretch').length;
    const lowFitRoles = jobs.filter((j) => j.fitTier === 'low').length;
    const qualifiedRoles = strongFitRoles + stretchFitRoles;
    const criteriaMatchedRoles = jobs.length;
    const qualificationRatePct = criteriaMatchedRoles ? Math.round((qualifiedRoles / criteriaMatchedRoles) * 100) : 0;

    return {
      funnel: {
        companiesScanned,
        supportedAtsCompanies,
        gatedOrUnsupportedCompanies: gatedCompanies.length,
        agencyCompanies,
        companiesWithCriteriaRoles: companies.filter((c) => (c.criteriaMatchedCount || 0) > 0).length,
        companiesWithQualifiedRoles: companies.filter((c) => ((c.strongFitCount || 0) + (c.stretchFitCount || 0)) > 0).length,
        totalOpenRolesChecked,
        criteriaMatchedRoles,
        qualifiedRoles,
        strongFitRoles,
        stretchFitRoles,
        lowFitRoles,
        qualificationRatePct,
        warmRecruiterJobs: jobs.filter((j) => j.qualified && j.hasRecruiter).length,
        warmLeaderJobs: jobs.filter((j) => j.qualified && j.hasLeader).length,
        warmPeerJobs: jobs.filter((j) => j.qualified && j.hasPeer).length,
        localQualifiedRoles: jobs.filter((j) => j.qualified && j.locationBucket === 'local').length,
        remoteQualifiedRoles: jobs.filter((j) => j.qualified && j.locationBucket === 'remote_us').length
      },
      jobs,
      contacts,
      companies,
      gatedCompanies,
      tracks: batches[0]?.tracks || state.tracks,
      llmUsed
    };
  }

  function buildPartialBatch(waveJobs, waveSummaries, agencies) {
    const jobsByComp = new Map();
    for (const j of waveJobs) {
      if (!jobsByComp.has(j.companyKey)) jobsByComp.set(j.companyKey, []);
      jobsByComp.get(j.companyKey).push(j);
    }
    const contacts = [];
    for (const comp of [...waveSummaries, ...(agencies || [])]) {
      const cJobs = (jobsByComp.get(comp.companyKey) || []).sort((a, b) => b.fitScore - a.fitScore);
      const topJob = cJobs[0] || null;
      for (const c of comp.contacts || []) {
        contacts.push({
          ...c,
          companyKey: comp.companyKey,
          companyName: comp.companyName,
          isAgency: Boolean(comp.isAgency),
          boardUrl: comp.boardUrl || '',
          atsStatus: comp.status || (comp.isAgency ? 'agency' : 'unsupported'),
          matchedRoleCount: cJobs.length,
          qualifiedRoleCount: cJobs.filter((j) => j.qualified).length,
          bestFitScore: topJob ? topJob.fitScore : 0,
          topRoles: cJobs.slice(0, 3).map((j) => ({ id: j.id, title: j.title, url: j.url, fitScore: j.fitScore, fitTier: j.fitTier })),
          outreach: topJob ? (topJob.outreach || { directDraft: '', warmIntroDraft: '' }) : { directDraft: '', warmIntroDraft: '' }
        });
      }
    }
    const gatedCompanies = waveSummaries.filter((s) => s.status !== 'ok');
    const totalOpenRolesChecked = waveSummaries.reduce((acc, s) => acc + (s.totalOpenRoles || 0), 0);
    return {
      funnel: {
        companiesScanned: waveSummaries.length,
        supportedAtsCompanies: waveSummaries.filter((s) => s.status === 'ok').length,
        gatedOrUnsupportedCompanies: gatedCompanies.length,
        agencyCompanies: (agencies || []).length,
        totalOpenRolesChecked,
        criteriaMatchedRoles: waveJobs.length,
        strongFitRoles: waveJobs.filter((j) => j.fitTier === 'strong').length,
        stretchFitRoles: waveJobs.filter((j) => j.fitTier === 'stretch').length,
        lowFitRoles: waveJobs.filter((j) => j.fitTier === 'low').length
      },
      jobs: waveJobs,
      contacts,
      companies: waveSummaries,
      gatedCompanies,
      tracks: state.tracks,
      llmUsed: false
    };
  }

  async function runLiveScan(resumeData = null) {
    let profile;
    let employers;
    let agencies;
    let criteria;
    let forceRefresh;
    let totalEmployers;
    let completedBatches;
    let finishedOverall;
    let baseOpenRoles;
    let baseCriteriaRoles;
    let baseStrongRoles;
    let baseStretchRoles;

    if (resumeData && resumeData.profile && (resumeData.remainingEmployers || []).length) {
      profile = resumeData.profile;
      state.profile = profile;
      employers = resumeData.remainingEmployers;
      agencies = [];
      criteria = resumeData.criteria || {};
      forceRefresh = false;
      totalEmployers = resumeData.totalEmployers || (employers.length + (resumeData.finishedOverall || 0));
      completedBatches = [...(resumeData.completedBatches || [])];
      finishedOverall = resumeData.finishedOverall || 0;
      const prevMerged = mergeBatchResults(completedBatches);
      baseOpenRoles = prevMerged.funnel.totalOpenRolesChecked || 0;
      baseCriteriaRoles = prevMerged.funnel.criteriaMatchedRoles || 0;
      baseStrongRoles = prevMerged.funnel.strongFitRoles || 0;
      baseStretchRoles = prevMerged.funnel.stretchFitRoles || 0;
    } else {
      if (!state.profile) return;
      // If user typed companies in Quick-Add without clicking Preview, parse them automatically!
      if (quickAddLinesCount() > 0) {
        const ok = await loadQuickAddCompanies(true);
        if (!ok) return;
      }
      if (!state.network) return;
      // Respect toggled-off skills AND include user-added suggested/LinkedIn skills!
      const activeSkills = Array.from(state.selectedSkillChips);
      const activeLower = new Set(activeSkills.map((s) => s.toLowerCase()));
      const droppedLower = new Set(
        state.detectedSkillChips
          .filter((s) => !state.selectedSkillChips.has(s))
          .map((s) => s.toLowerCase())
      );
      const baseSkills = (state.profile.skills || []).filter((s) => !droppedLower.has(s.toLowerCase()));
      const baseTerms = (state.profile.dynamicTerms || []).filter((t) => !droppedLower.has(t.toLowerCase()));
      // Any newly added skills (from + Suggested or LinkedIn Skills.csv) flow into dynamicTerms too so matcher boosts them
      for (const sk of activeSkills) {
        if (!baseSkills.some((b) => b.toLowerCase() === sk.toLowerCase())) {
          baseSkills.push(sk);
        }
        const skLow = sk.toLowerCase();
        if (!baseTerms.some((t) => t.toLowerCase() === skLow)) {
          baseTerms.push(skLow);
        }
      }
      profile = {
        ...state.profile,
        skills: baseSkills,
        dynamicTerms: baseTerms
      };
      if (activeLower.size > 0 && !profile.skills.length) {
        profile.skills = activeSkills;
      }
      employers = (state.network.companies || []).filter(
        (c) => !c.isAgency && state.selectedCompanyKeys.has(c.companyKey)
      );
      agencies = (state.network.companies || []).filter((c) => c.isAgency);
      if (!employers.length) return;

      employers.sort((a, b) => (b.knownAts ? 1 : 0) - (a.knownAts ? 1 : 0) || b.warmScore - a.warmScore);

      const rawCity = els.criteriaLocations.value.trim();
      const locations = rawCity ? [rawCity] : [];
      const workModes = [];
      if (!els.modeRemote || els.modeRemote.checked) workModes.push('remote');
      if (!els.modeHybrid || els.modeHybrid.checked) workModes.push('hybrid');
      if (els.modeOnsite && els.modeOnsite.checked) workModes.push('onsite');
      if (!workModes.length) {
        showToast('Select at least one work style (Remote, Hybrid, or On-site)');
        return;
      }
      const typedKeywords = els.criteriaKeywords.value.split(',').map((s) => s.trim()).filter(Boolean);
      const customKeywords = Array.from(new Set([...state.customKeywords, ...typedKeywords]));
      criteria = {
        tracks: Array.from(state.selectedTracks),
        locations,
        workModes,
        includeInternational: els.criteriaIntl.checked,
        precisionMode: els.criteriaStrict && els.criteriaStrict.checked ? 'strict' : 'broad',
        customKeywords
      };
      forceRefresh = els.forceRefreshAts.checked;
      totalEmployers = employers.length;
      completedBatches = [];
      finishedOverall = 0;
      baseOpenRoles = 0;
      baseCriteriaRoles = 0;
      baseStrongRoles = 0;
      baseStretchRoles = 0;
    }

    const BATCH_SIZE = 20;
    const chunks = [];
    for (let i = 0; i < employers.length; i += BATCH_SIZE) {
      chunks.push(employers.slice(i, i + BATCH_SIZE));
    }

    scanStoppedEarly = false;
    isScanning = true;
    const scanSrc = resumeData ? 'resume' : (state.network?.sourceFormat || state.step2Tab || 'packs');
    trackEvent(`scan-started-${scanSrc}`, `Live Scan Started (${scanSrc})`);
    const checkedCompanyKeys = new Set();
    let currentWaveJobs = [];
    let currentWaveSummaries = [];
    let currentWaveAgencies = [];

    const initPct = Math.max(4, Math.round((finishedOverall / Math.max(1, totalEmployers)) * 100));
    els.setupWorkspace.hidden = true;
    els.resultsDashboard.hidden = true;
    els.scanProgressPanel.hidden = false;
    els.scanPct.textContent = `${initPct}%`;
    els.scanProgressFill.style.width = `${initPct}%`;
    els.liveOpenRoles.textContent = baseOpenRoles.toLocaleString();
    els.liveCriteriaRoles.textContent = baseCriteriaRoles;
    els.liveStrongRoles.textContent = baseStrongRoles;
    els.liveStretchRoles.textContent = baseStretchRoles;
    els.scanFeed.innerHTML = '';
    els.scanStatusTitle.textContent = resumeData
      ? `Resuming scan (${finishedOverall} of ${totalEmployers} already saved)...`
      : `Scanning ${totalEmployers} companies across 10 live ATS engines...`;
    els.scanStatusSub.textContent = chunks.length > 1
      ? `Auto-batched into ${chunks.length} waves · Progress auto-saved locally after each wave`
      : 'Querying live job boards across your 1st-degree network';

    try {
      for (let bIdx = 0; bIdx < chunks.length; bIdx++) {
        if (scanStoppedEarly) break;
        const chunk = chunks[bIdx];
        const batchCompanies = (bIdx === 0 && agencies.length) ? [...chunk, ...agencies] : chunk;
        currentWaveJobs = [];
        currentWaveSummaries = [];
        currentWaveAgencies = bIdx === 0 ? agencies : [];

        const payload = {
          profile,
          companies: batchCompanies,
          criteria,
          forceRefresh
        };

        scanAbortController = new AbortController();
        const res = await fetch('/api/scan', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
          signal: scanAbortController.signal
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.error || `Batch ${bIdx + 1} failed`);
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let batchResult = null;

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });

          let idx;
          while ((idx = buffer.indexOf('\n\n')) !== -1) {
            const rawEvent = buffer.slice(0, idx);
            buffer = buffer.slice(idx + 2);
            const parsed = parseSseChunk(rawEvent);
            if (!parsed) continue;

            if (parsed.event === 'company_done') {
              const d = parsed.data;
              if (d.companyKey) checkedCompanyKeys.add(d.companyKey);
              if (Array.isArray(d.jobs) && d.jobs.length) currentWaveJobs.push(...d.jobs);
              if (d.companySummary) currentWaveSummaries.push(d.companySummary);
              const currentDone = finishedOverall + d.completed;
              const pct = Math.round((currentDone / Math.max(1, totalEmployers)) * 100);
              els.scanPct.textContent = `${pct}%`;
              els.scanProgressFill.style.width = `${Math.max(4, pct)}%`;
              const waveLabel = chunks.length > 1 ? ` · Wave ${bIdx + 1}/${chunks.length}` : '';
              els.scanStatusSub.textContent = `Checked ${currentDone} of ${totalEmployers} companies${waveLabel} · Latest: ${d.companyName}`;

              els.liveOpenRoles.textContent = (baseOpenRoles + d.runningTotals.totalOpenRoles).toLocaleString();
              els.liveCriteriaRoles.textContent = baseCriteriaRoles + d.runningTotals.criteriaMatched;
              els.liveStrongRoles.textContent = baseStrongRoles + d.runningTotals.strongFit;
              els.liveStretchRoles.textContent = baseStretchRoles + d.runningTotals.stretchFit;

              const chip = document.createElement('span');
              chip.className = `feed-chip${d.status === 'ok' ? ' ok' : ''}`;
              chip.textContent = d.status === 'ok'
                ? `✓ ${d.companyName} [${d.atsType}] (${d.openRoles} open · ${d.qualifiedMatched} qual)`
                : `⊘ ${d.companyName} (${d.status === 'gated' ? 'gated portal' : 'no public ATS'})`;
              els.scanFeed.prepend(chip);
            } else if (parsed.event === 'llm_refining') {
              els.scanStatusTitle.textContent = `Refining top ${parsed.data.count} matches with Gemini...`;
            } else if (parsed.event === 'scan_complete') {
              batchResult = parsed.data;
            }
          }
        }

        if (batchResult) {
          completedBatches.push(batchResult);
          currentWaveJobs = [];
          currentWaveSummaries = [];
          finishedOverall += chunk.length;
          baseOpenRoles += batchResult.funnel.totalOpenRolesChecked || 0;
          baseCriteriaRoles += batchResult.funnel.criteriaMatchedRoles || 0;
          baseStrongRoles += batchResult.funnel.strongFitRoles || 0;
          baseStretchRoles += batchResult.funnel.stretchFitRoles || 0;

          // Save completed wave locally in user's browser so accidental tab close never loses progress
          const remainingEmployers = chunks.slice(bIdx + 1).flat();
          saveScanCheckpoint({
            profile,
            criteria,
            totalEmployers,
            finishedOverall,
            remainingEmployers,
            completedBatches
          });
        }
      }
    } catch (err) {
      // Preserve every single company already scanned in the current interrupted wave!
      if (currentWaveSummaries.length > 0) {
        completedBatches.push(buildPartialBatch(currentWaveJobs, currentWaveSummaries, currentWaveAgencies));
        finishedOverall += currentWaveSummaries.length;
        const remainingEmployers = employers.filter((e) => !checkedCompanyKeys.has(e.companyKey));
        saveScanCheckpoint({
          profile,
          criteria,
          totalEmployers,
          finishedOverall,
          remainingEmployers,
          completedBatches
        });
      }
      if (err.name !== 'AbortError') {
        if (!completedBatches.length) {
          els.scanProgressPanel.hidden = true;
          els.setupWorkspace.hidden = false;
          showToast(`Scan error: ${err.message}`);
          return;
        }
        showToast(`Stopped on error — showing ${finishedOverall} scanned companies`);
      }
    } finally {
      scanAbortController = null;
      isScanning = false;
    }

    if (!completedBatches.length) {
      els.scanProgressPanel.hidden = true;
      els.setupWorkspace.hidden = false;
      showToast('Scan cancelled before any companies finished');
      return;
    }

    const merged = mergeBatchResults(completedBatches);
    state.scanResult = merged;
    resetExplorerFilters();
    setMobileTab('jobs', false);
    if (els.criteriaStrict && els.criteriaStrict.checked && merged.funnel.strongFitRoles > 0) {
      state.fitTab = 'strong';
    }
    els.scanProgressPanel.hidden = true;
    els.resultsDashboard.hidden = false;
    els.btnToggleSetup.hidden = false;
    els.exportDropdown.hidden = false;
    els.navOutreachBadge.hidden = false;
    renderDashboard();
    renderResumeBanner();
    trackEvent(scanStoppedEarly ? 'scan-stopped-early' : 'scan-completed', scanStoppedEarly ? 'Scan Stopped Early' : 'Scan Completed');
    window.scrollTo({ top: 0, behavior: 'smooth' });
    showToast(
      scanStoppedEarly
        ? `Stopped early — showing ${merged.funnel.qualifiedRoles} qualified roles from ${merged.funnel.companiesScanned} companies`
        : `Scanned ${merged.funnel.companiesScanned} companies · ${merged.funnel.qualifiedRoles} qualified jobs found`
    );
  }

  function parseSseChunk(rawEvent) {
    let event = 'message';
    const dataLines = [];
    for (const line of rawEvent.split('\n')) {
      if (line.startsWith('event:')) event = line.slice(6).trim();
      else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim());
    }
    if (!dataLines.length) return null;
    return { event, data: JSON.parse(dataLines.join('\n')) };
  }

  async function runDemoScan() {
    trackEvent('demo-scan', 'Sample Demo Scan Clicked');
    els.btnLoadDemo.disabled = true;
    try {
      const res = await fetch('/api/demo-inputs');
      const data = await res.json();
      applyResumeProfile(data.profile);
      applyNetworkData(data.network);
      await runLiveScan();
    } catch (err) {
      showToast(`Demo load failed: ${err.message}`);
    } finally {
      els.btnLoadDemo.disabled = false;
    }
  }

  // Outreach state helpers
  function contactKey(c) {
    if (!c) return '';
    const url = (c.linkedinUrl || '').trim().toLowerCase().replace(/\/+$/, '');
    if (url) return url;
    return `${(c.name || '').trim().toLowerCase()}::${(c.company || '').trim().toLowerCase()}`;
  }

  function isKnownContact(c) {
    return state.knownContacts.has(contactKey(c));
  }

  function jobKnownContacts(job) {
    return (job.contacts || []).filter((c) => isKnownContact(c));
  }

  function toggleKnownContact(key, checked) {
    if (!key) return;
    if (checked) state.knownContacts.add(key);
    else state.knownContacts.delete(key);
    saveJson(STORAGE_KNOWN, Array.from(state.knownContacts));
  }

  function getStatus(key) {
    return state.edits[key]?.status || 'to_review';
  }

  function getDraft(key, field, fallback) {
    const val = state.edits[key]?.[field];
    return typeof val === 'string' ? val : (fallback || '');
  }

  function buildActivityMetaFromScan(key) {
    if (!state.scanResult || !key) return null;
    const job = (state.scanResult.jobs || []).find((j) => j.id === key);
    if (job) {
      const sortedContacts = [...(job.contacts || [])].sort(
        (a, b) => (isKnownContact(b) ? 1 : 0) - (isKnownContact(a) ? 1 : 0) || (b.warmWeight || 0) - (a.warmWeight || 0)
      );
      const topC = sortedContacts[0] || job.primaryContact || null;
      const liInfo = topC ? contactLinkedInInfo(topC, job.companyName) : { url: '', isDirect: false };
      return {
        kind: 'job',
        companyName: job.companyName || '',
        jobTitle: job.title || '',
        jobUrl: safeHttpUrl(job.url),
        location: job.location || '',
        fitScore: job.fitScore || 0,
        contactName: topC?.name || '',
        contactPosition: topC?.position || '',
        contactLinkedinUrl: liInfo.url || '',
        defaultDraft: job.outreach?.directDraft || ''
      };
    }
    const contact = (state.scanResult.contacts || []).find((c) => c.id === key);
    if (contact) {
      const topRole = (contact.matchedRoles || [])[0] || null;
      const liInfo = contactLinkedInInfo(contact, contact.company);
      return {
        kind: 'contact',
        companyName: contact.company || '',
        jobTitle: topRole?.title || '',
        jobUrl: safeHttpUrl(topRole?.url),
        location: topRole?.location || '',
        fitScore: topRole?.fitScore || contact.bestFitScore || 0,
        contactName: contact.name || '',
        contactPosition: contact.position || '',
        contactLinkedinUrl: liInfo.url || '',
        defaultDraft: contact.directDraft || ''
      };
    }
    return null;
  }

  function enrichSavedActivityFromScan() {
    if (!state.scanResult) return;
    let changed = false;
    for (const [key, entry] of Object.entries(state.edits)) {
      if (!entry || typeof entry !== 'object') continue;
      if (!entry.meta || !entry.meta.companyName) {
        const meta = buildActivityMetaFromScan(key);
        if (meta) {
          entry.meta = meta;
          if (!entry.updatedAt && ACTIVE_ACTIVITY_STATUSES.has(entry.status)) {
            entry.updatedAt = new Date().toISOString();
          }
          changed = true;
        }
      }
    }
    if (changed) {
      saveJson(STORAGE_EDITS, state.edits);
    }
  }

  function saveEdit(key, patch) {
    const prev = state.edits[key] || {};
    const freshMeta = buildActivityMetaFromScan(key);
    const mergedMeta = freshMeta ? { ...(prev.meta || {}), ...freshMeta } : prev.meta;
    const nowIso = new Date().toISOString();
    const statusChanged = typeof patch.status === 'string' && patch.status !== prev.status;
    state.edits[key] = {
      ...prev,
      ...patch,
      ...(mergedMeta ? { meta: mergedMeta } : {}),
      firstTrackedAt: prev.firstTrackedAt || (statusChanged ? nowIso : prev.firstTrackedAt),
      updatedAt: statusChanged ? nowIso : (prev.updatedAt || nowIso)
    };
    saveJson(STORAGE_EDITS, state.edits);
    updateNavContacted();
  }

  function getActiveActivityItems() {
    const items = [];
    for (const [key, entry] of Object.entries(state.edits)) {
      if (!entry || !ACTIVE_ACTIVITY_STATUSES.has(entry.status)) continue;
      const meta = entry.meta || buildActivityMetaFromScan(key) || {};
      items.push({
        key,
        status: entry.status,
        updatedAt: entry.updatedAt || entry.firstTrackedAt || '',
        note: typeof entry.directDraft === 'string' ? entry.directDraft : (meta.defaultDraft || ''),
        companyName: meta.companyName || 'Saved Entry',
        jobTitle: meta.jobTitle || '',
        jobUrl: safeHttpUrl(meta.jobUrl),
        location: meta.location || '',
        fitScore: meta.fitScore || 0,
        contactName: meta.contactName || '',
        contactPosition: meta.contactPosition || '',
        contactLinkedinUrl: safeHttpUrl(meta.contactLinkedinUrl)
      });
    }
    items.sort((a, b) => String(b.updatedAt || '').localeCompare(String(a.updatedAt || '')));
    return items;
  }

  function getScanContactedCounts() {
    if (!state.scanResult) {
      return { jobCount: 0, contactCount: 0, total: 0 };
    }
    const isContacted = (id) => ACTIVE_ACTIVITY_STATUSES.has(getStatus(id));
    const jobCount = (state.scanResult.jobs || []).filter((j) => isContacted(j.id)).length;
    const contactCount = (state.scanResult.contacts || []).filter((c) => isContacted(c.id)).length;
    return { jobCount, contactCount, total: jobCount + contactCount };
  }

  function updateNavContacted() {
    if (!els.navOutreachBadge) return;
    const allActive = getActiveActivityItems();
    const total = allActive.length;
    const dashboardOpen = Boolean(state.scanResult && els.resultsDashboard && !els.resultsDashboard.hidden);
    els.navOutreachBadge.hidden = !(dashboardOpen || total > 0);
    els.navOutreachBadge.textContent = `My Activity · ${total}`;
    els.navOutreachBadge.title = total > 0
      ? `View your ${total} logged warm intros & applications (saved locally in your browser)`
      : 'Open your personal job search activity & momentum tracker';
  }

  function formatShortDate(iso) {
    if (!iso) return 'Logged';
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return 'Logged';
    return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  }

  function statusLabel(id) {
    return STATUS_OPTIONS.find((s) => s.id === id)?.label || id;
  }

  function renderActivityModal() {
    if (!els.activityModal) return;
    const items = getActiveActivityItems();
    const nowMs = Date.now();
    const weekAgoMs = nowMs - 7 * 24 * 3600 * 1000;
    const weeklyCount = items.filter((it) => {
      if (!it.updatedAt) return true;
      const t = new Date(it.updatedAt).getTime();
      return !Number.isNaN(t) && t >= weekAgoMs;
    }).length;

    const introsCount = items.filter((it) => it.status === 'sent' || it.status === 'replied' || (it.status === 'interviewing' && it.contactName)).length;
    const repliesCount = items.filter((it) => it.status === 'replied').length;
    const appliedCount = items.filter((it) => it.status === 'applied').length;
    const interviewsCount = items.filter((it) => it.status === 'interviewing').length;
    const companiesSet = new Set(items.map((it) => it.companyName).filter(Boolean));

    if (els.actKpiIntros) els.actKpiIntros.textContent = String(introsCount);
    if (els.actKpiReplies) els.actKpiReplies.textContent = String(repliesCount);
    if (els.actKpiApplied) els.actKpiApplied.textContent = String(appliedCount);
    if (els.actKpiInterviews) els.actKpiInterviews.textContent = String(interviewsCount);

    const pct = Math.min(100, Math.round((weeklyCount / WEEKLY_ACTIVITY_GOAL) * 100));
    if (els.activityMomentumFill) els.activityMomentumFill.style.width = `${pct}%`;
    if (els.activityWeekPill) els.activityWeekPill.textContent = `${weeklyCount} / ${WEEKLY_ACTIVITY_GOAL} this week`;
    if (els.activityMomentumTitle && els.activityMomentumSub) {
      if (weeklyCount === 0) {
        els.activityMomentumTitle.textContent = `Weekly Momentum Goal: 0 of ${WEEKLY_ACTIVITY_GOAL} actions`;
        els.activityMomentumSub.textContent = '5 warm intros beat 100 cold applications — log your first warm message or application today!';
      } else if (weeklyCount < WEEKLY_ACTIVITY_GOAL) {
        els.activityMomentumTitle.textContent = `Great momentum: ${weeklyCount} of ${WEEKLY_ACTIVITY_GOAL} weekly actions logged!`;
        els.activityMomentumSub.textContent = `Across ${companiesSet.size} ${companiesSet.size === 1 ? 'company' : 'companies'} so far — ${WEEKLY_ACTIVITY_GOAL - weeklyCount} more this week to hit your target.`;
      } else {
        els.activityMomentumTitle.textContent = `Weekly goal crushed — ${weeklyCount} actions logged this week!`;
        els.activityMomentumSub.textContent = `You've reached ${companiesSet.size} ${companiesSet.size === 1 ? 'company' : 'companies'}. Keep following up on your warm conversations!`;
      }
    }

    const filterTabs = [
      { id: 'all', label: `All (${items.length})` },
      { id: 'sent', label: `Intro Sent (${items.filter((i) => i.status === 'sent').length})` },
      { id: 'replied', label: `Replied (${repliesCount})` },
      { id: 'applied', label: `Applied (${appliedCount})` },
      { id: 'interviewing', label: `Interviewing (${interviewsCount})` }
    ];
    if (els.activityFilterPills) {
      els.activityFilterPills.innerHTML = filterTabs.map((t) => `
        <button type="button" class="pill${state.activityFilter === t.id ? ' active' : ''}" data-act-filter="${t.id}">${esc(t.label)}</button>
      `).join('');
    }

    if (els.btnActivityFilterScan) {
      const scanCounts = getScanContactedCounts();
      els.btnActivityFilterScan.hidden = !(state.scanResult && scanCounts.total > 0);
      if (scanCounts.total > 0) {
        els.btnActivityFilterScan.textContent = `Filter current scan to my ${scanCounts.total} active ${scanCounts.total === 1 ? 'item' : 'items'} →`;
      }
    }

    const filtered = state.activityFilter === 'all'
      ? items
      : items.filter((it) => it.status === state.activityFilter);

    if (!filtered.length) {
      if (els.activityList) els.activityList.innerHTML = '';
      if (els.activityEmpty) {
        els.activityEmpty.hidden = false;
        const tEl = els.activityEmpty.querySelector('.empty-title');
        if (tEl) {
          tEl.textContent = items.length === 0
            ? 'No outreach or applications logged yet.'
            : `No items currently marked "${statusLabel(state.activityFilter)}".`;
        }
      }
      return;
    }

    if (els.activityEmpty) els.activityEmpty.hidden = true;
    if (els.activityList) {
      els.activityList.innerHTML = filtered.map((it) => {
        const roleHtml = it.jobTitle
          ? (it.jobUrl
              ? `<a class="activity-role" href="${esc(it.jobUrl)}" target="_blank" rel="noopener noreferrer">${esc(it.jobTitle)} ↗</a>`
              : `<div class="activity-role">${esc(it.jobTitle)}</div>`)
          : '';
        const contactHtml = it.contactName
          ? `<div class="activity-contact-line">Contact: ${
              it.contactLinkedinUrl
                ? `<a class="gated-contact-link" href="${esc(it.contactLinkedinUrl)}" target="_blank" rel="noopener noreferrer">${esc(it.contactName)} ↗</a>`
                : `<strong>${esc(it.contactName)}</strong>`
            }${it.contactPosition ? ` · ${esc(it.contactPosition)}` : ''}</div>`
          : '';
        const noteTrim = (it.note || '').trim();
        return `
          <div class="activity-row">
            <div class="activity-row-main">
              <div class="activity-row-top">
                <span class="activity-company">${esc(it.companyName)}</span>
                ${it.fitScore ? `<span class="fit-pill strong">${it.fitScore}% fit</span>` : ''}
                ${it.location ? `<span class="meta-badge">${esc(it.location)}</span>` : ''}
                <span class="activity-date">${esc(formatShortDate(it.updatedAt))}</span>
              </div>
              ${roleHtml}
              ${contactHtml}
              ${noteTrim ? `<div class="activity-note">${esc(noteTrim)}</div>` : ''}
            </div>
            <div class="activity-row-controls">
              <select class="status-select" data-activity-status="${esc(it.key)}" data-status="${esc(it.status)}" aria-label="Update status">
                ${STATUS_OPTIONS.map((o) => `<option value="${o.id}"${o.id === it.status ? ' selected' : ''}>${o.label}</option>`).join('')}
              </select>
              <button type="button" class="activity-remove-btn" data-activity-remove="${esc(it.key)}" title="Remove from activity log" aria-label="Remove from activity log">×</button>
            </div>
          </div>
        `;
      }).join('');
    }
  }

  function openActivityModal() {
    if (!els.activityModal) return;
    enrichSavedActivityFromScan();
    renderActivityModal();
    els.activityModal.hidden = false;
    trackEvent('activity-tracker-opened', 'Personal Activity Tracker Opened');
  }

  function closeActivityModal() {
    if (els.activityModal) els.activityModal.hidden = true;
  }

  function exportActivityCsv() {
    const items = getActiveActivityItems();
    if (!items.length) {
      showToast('Log at least one Intro Sent or Applied role before exporting');
      return;
    }
    const header = ['Date', 'Status', 'Company', 'Role', 'Location', 'Fit %', 'Contact', 'Contact Title', 'Contact LinkedIn', 'Job URL', 'Outreach Message'];
    const lines = [header.map(csvCell).join(',')];
    for (const it of items) {
      lines.push([
        formatShortDate(it.updatedAt),
        statusLabel(it.status),
        it.companyName,
        it.jobTitle,
        it.location,
        it.fitScore ? `${it.fitScore}%` : '',
        it.contactName,
        it.contactPosition,
        it.contactLinkedinUrl,
        it.jobUrl,
        it.note
      ].map(csvCell).join(','));
    }
    const today = new Date().toISOString().slice(0, 10);
    downloadFile(`warmhiring-my-activity-${today}.csv`, lines.join('\n'), 'text/csv;charset=utf-8');
    trackEvent('activity-exported-csv', 'Exported Personal Activity CSV');
    showToast(`Exported ${items.length} logged ${items.length === 1 ? 'action' : 'actions'} to CSV`);
  }

  function printActivityPdf() {
    const items = getActiveActivityItems();
    if (!items.length) {
      showToast('Log at least one Intro Sent or Applied role before downloading a PDF report');
      return;
    }
    if (!els.activityPrintSheet) return;
    const candidate = state.profile?.candidateName || loadJson(STORAGE_PROFILE_PREFS, null)?.candidateName || '';
    const dateLabel = new Date().toLocaleDateString(undefined, { year: 'numeric', month: 'long', day: 'numeric' });
    const introsCount = items.filter((it) => it.status === 'sent' || it.status === 'replied' || (it.status === 'interviewing' && it.contactName)).length;
    const repliesCount = items.filter((it) => it.status === 'replied').length;
    const appliedCount = items.filter((it) => it.status === 'applied').length;
    const interviewsCount = items.filter((it) => it.status === 'interviewing').length;
    const companiesCount = new Set(items.map((it) => it.companyName).filter(Boolean)).size;

    els.activityPrintSheet.innerHTML = `
      <div class="ap-head">
        <div>
          <h1>WarmHiring — Job Search &amp; Warm Outreach Activity Log</h1>
          <p>${candidate ? `Prepared for ${esc(candidate)} · ` : ''}Generated locally on ${esc(dateLabel)} · warmhiring.com</p>
        </div>
      </div>
      <div class="ap-kpis">
        <div class="ap-kpi"><strong>${items.length}</strong><span>Total Actions</span></div>
        <div class="ap-kpi"><strong>${introsCount}</strong><span>Warm Intros</span></div>
        <div class="ap-kpi"><strong>${repliesCount}</strong><span>Replies</span></div>
        <div class="ap-kpi"><strong>${appliedCount}</strong><span>Jobs Applied</span></div>
        <div class="ap-kpi"><strong>${interviewsCount}</strong><span>Interviews (${companiesCount} cos)</span></div>
      </div>
      <table class="ap-table">
        <thead>
          <tr>
            <th>Date</th>
            <th>Status</th>
            <th>Company</th>
            <th>Role</th>
            <th>1st-Degree Contact</th>
            <th>Outreach Note</th>
          </tr>
        </thead>
        <tbody>
          ${items.map((it) => `
            <tr>
              <td>${esc(formatShortDate(it.updatedAt))}</td>
              <td><strong>${esc(statusLabel(it.status))}</strong></td>
              <td>${esc(it.companyName)}</td>
              <td>${esc(it.jobTitle || '—')}${it.location ? `<br><small>${esc(it.location)}</small>` : ''}</td>
              <td>${esc(it.contactName || '—')}${it.contactPosition ? `<br><small>${esc(it.contactPosition)}</small>` : ''}</td>
              <td>${esc(it.note || '—')}</td>
            </tr>
          `).join('')}
        </tbody>
      </table>
    `;

    trackEvent('activity-printed-pdf', 'Printed Personal Activity PDF');
    document.body.classList.add('printing-activity');
    const cleanup = () => {
      document.body.classList.remove('printing-activity');
      window.removeEventListener('afterprint', cleanup);
    };
    window.addEventListener('afterprint', cleanup);
    window.print();
    setTimeout(cleanup, 1200);
  }

  function renderDashboardActionBar() {
    if (!els.dashActionBar) return;
    const saved = loadSavedScan();
    const remaining = saved ? (saved.remainingEmployers || []).length : 0;
    const done = saved ? (saved.finishedOverall || 0) : (state.scanResult?.funnel?.companiesScanned || 0);
    const total = saved ? (saved.totalEmployers || done) : done;

    if (remaining > 0) {
      els.dashActionBar.classList.add('is-partial');
      els.dashActionTitle.textContent = `Scan paused · Showing results from ${done} of ${total} companies (${remaining} left)`;
      els.dashActionSub.textContent = 'Pick up right where you left off in 1 click, or tweak your filters for a fresh scan.';
      els.dashResumeLabel.textContent = `Resume remaining (${remaining} ${remaining === 1 ? 'company' : 'companies'})`;
      els.btnDashResume.hidden = false;
    } else {
      els.dashActionBar.classList.remove('is-partial');
      els.dashActionTitle.textContent = `Scan complete · ${done} ${done === 1 ? 'company' : 'companies'} checked`;
      els.dashActionSub.textContent = 'Want to pick more companies, change your target city/work style, or upload a new resume?';
      els.btnDashResume.hidden = true;
    }
  }

  function isMobileViewport() {
    return window.matchMedia('(max-width: 768px)').matches;
  }

  function setMobileTab(tab, shouldScroll = true) {
    const next = ['jobs', 'insights', 'contacts'].includes(tab) ? tab : 'jobs';
    state.mobileTab = next;
    if (els.resultsDashboard) {
      els.resultsDashboard.dataset.mobileTab = next;
    }
    if (els.mobileDashTabs) {
      els.mobileDashTabs.querySelectorAll('[data-mobile-tab-btn]').forEach((btn) => {
        const active = btn.dataset.mobileTabBtn === next;
        btn.classList.toggle('active', active);
        btn.setAttribute('aria-selected', String(active));
      });
    }
    if (next === 'jobs') state.viewMode = 'jobs';
    else if (next === 'contacts') state.viewMode = 'contacts';
    closeMobileFilters();
    if (state.scanResult) {
      renderExplorerControls();
      renderExplorerContent();
    }
    if (shouldScroll) {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }

  function openMobileFilters() {
    if (!els.explorerFilterRow) return;
    els.explorerFilterRow.classList.add('is-mobile-open');
    if (els.mobileFilterBackdrop) els.mobileFilterBackdrop.hidden = false;
    document.body.style.overflow = 'hidden';
  }

  function closeMobileFilters() {
    if (!els.explorerFilterRow) return;
    els.explorerFilterRow.classList.remove('is-mobile-open');
    if (els.mobileFilterBackdrop) els.mobileFilterBackdrop.hidden = true;
    document.body.style.overflow = '';
  }

  function renderMobileChrome() {
    if (!state.scanResult) return;
    const f = state.scanResult.funnel;
    if (els.mobileTabJobsCount) {
      els.mobileTabJobsCount.textContent = f.criteriaMatchedRoles;
    }
    if (els.mobileTabContactsCount) {
      els.mobileTabContactsCount.textContent = (state.scanResult.contacts || []).length;
    }
    if (els.mobileSummaryMetrics) {
      els.mobileSummaryMetrics.innerHTML =
        `<span class="ms-strong">${f.strongFitRoles} Strong</span>` +
        `<span>·</span>` +
        `<span class="ms-stretch">${f.stretchFitRoles} Stretch</span>` +
        `<span>·</span>` +
        `<span class="ms-rate">${f.qualificationRatePct}% match</span>`;
    }
    const activeCount =
      state.filterWarmPaths.size +
      state.filterLocations.size +
      state.filterStatuses.size +
      (state.hidePassed ? 1 : 0);
    if (els.btnMobileFilters) {
      els.btnMobileFilters.classList.toggle('has-active', activeCount > 0);
    }
    if (els.mobileFilterBtnLabel) {
      els.mobileFilterBtnLabel.textContent = activeCount > 0 ? `Filters · ${activeCount}` : 'Filters';
    }
  }

  // Dashboard Rendering
  function renderDashboard() {
    if (!state.scanResult) return;
    enrichSavedActivityFromScan();
    renderDashboardActionBar();
    renderMobileChrome();
    updateNavContacted();
    renderFunnel();
    renderCharts();
    renderExplorerControls();
    renderExplorerContent();
    renderGatedPortals();
  }

  function renderFunnel() {
    const f = state.scanResult.funnel;
    const p = state.profile || {};
    els.funnelCandidateBadge.textContent = `${p.candidateName || 'Candidate'} · ${p.seniorityLabel || ''} · ${state.scanResult.llmUsed ? 'Gemini-enhanced' : 'Instant Rubric Scorer'}`;

    const hasUploadedContacts = (state.scanResult.contacts || []).length > 0 || (f.warmRecruiterJobs + f.warmLeaderJobs + f.warmPeerJobs) > 0;
    const warmCard = hasUploadedContacts
      ? {
          kicker: 'Warm Intro Paths Ready',
          num: f.warmRecruiterJobs + f.warmLeaderJobs + f.warmPeerJobs,
          sub: `${f.warmRecruiterJobs} Recruiter · ${f.warmLeaderJobs} Leader · ${f.warmPeerJobs} Peer`,
          action: 'recruiter',
          highlight: false
        }
      : {
          kicker: '1st-Degree LinkedIn Lookup',
          num: '1-Click',
          sub: 'Click "See my 1st-degree" on any job card — or upload Contacts CSV',
          action: 'all',
          highlight: false
        };

    const cards = [
      {
        kicker: hasUploadedContacts ? '1st-Degree Network Checked' : 'Live Company Boards Checked',
        num: f.totalOpenRolesChecked.toLocaleString(),
        sub: `Across ${f.supportedAtsCompanies} live ATS boards (${f.gatedOrUnsupportedCompanies} gated)`,
        action: 'all',
        highlight: false
      },
      {
        kicker: 'Open Roles Meeting Criteria',
        num: f.criteriaMatchedRoles,
        sub: `Across ${f.companiesWithCriteriaRoles} companies matching your tracks & location`,
        action: 'all',
        highlight: false
      },
      {
        kicker: 'You Qualify For (Resume Fit)',
        num: f.qualifiedRoles,
        rate: `${f.qualificationRatePct}% match rate`,
        sub: `${f.strongFitRoles} Strong Fit (76%+) · ${f.stretchFitRoles} Stretch Fit (58–75%)`,
        action: 'strong',
        highlight: true
      },
      warmCard
    ];

    els.funnelGrid.innerHTML = cards.map((c) => `
      <button type="button" class="funnel-card${c.highlight ? ' highlight' : ''}" data-funnel-action="${c.action}">
        <div class="funnel-kicker">${esc(c.kicker)}</div>
        <div class="funnel-num-row">
          <span class="funnel-num">${c.num}</span>
          ${c.rate ? `<span class="funnel-rate">${esc(c.rate)}</span>` : ''}
        </div>
        <div class="funnel-sub">${esc(c.sub)}</div>
      </button>
    `).join('');

    const total = Math.max(1, f.criteriaMatchedRoles);
    const strongPct = (f.strongFitRoles / total) * 100;
    const stretchPct = (f.stretchFitRoles / total) * 100;
    const lowPct = (f.lowFitRoles / total) * 100;

    els.funnelBarCard.innerHTML = `
      <div class="funnel-bar-top">
        <span><strong>Qualification split</strong> of ${f.criteriaMatchedRoles} criteria-matched openings</span>
        <span>
          <strong style="color:var(--emerald)">${f.strongFitRoles} Strong</strong> ·
          <strong style="color:var(--amber)">${f.stretchFitRoles} Stretch</strong> ·
          <span style="color:var(--text-muted)">${f.lowFitRoles} Low Fit</span>
        </span>
      </div>
      <div class="stacked-bar">
        ${f.strongFitRoles ? `<span class="seg-strong" style="width:${strongPct}%"></span>` : ''}
        ${f.stretchFitRoles ? `<span class="seg-stretch" style="width:${stretchPct}%"></span>` : ''}
        ${f.lowFitRoles ? `<span class="seg-low" style="width:${lowPct}%"></span>` : ''}
      </div>
    `;
  }

  function renderCharts() {
    const jobs = state.scanResult.jobs || [];

    // 1. Track breakdown
    const trackMap = new Map();
    for (const j of jobs) {
      if (!trackMap.has(j.trackLabel)) {
        trackMap.set(j.trackLabel, { label: j.trackLabel, strong: 0, stretch: 0, low: 0, total: 0 });
      }
      const row = trackMap.get(j.trackLabel);
      row[j.fitTier]++;
      row.total++;
    }
    const trackRows = Array.from(trackMap.values()).sort((a, b) => (b.strong + b.stretch) - (a.strong + a.stretch) || b.total - a.total);
    const maxTrack = Math.max(1, ...trackRows.map((r) => r.total));

    els.trackChartList.innerHTML = trackRows.length ? trackRows.map((r) => {
      const active = state.filterTrack === r.label;
      return `
        <button type="button" class="bar-row${active ? ' active' : ''}" data-chart-track="${esc(r.label)}">
          <span class="bar-row-label">${esc(r.label)}</span>
          <span class="stacked-bar">
            ${r.strong ? `<span class="seg-strong" style="width:${(r.strong / maxTrack) * 100}%"></span>` : ''}
            ${r.stretch ? `<span class="seg-stretch" style="width:${(r.stretch / maxTrack) * 100}%"></span>` : ''}
            ${r.low ? `<span class="seg-low" style="width:${(r.low / maxTrack) * 100}%"></span>` : ''}
          </span>
          <span class="bar-row-count">${r.strong + r.stretch} / ${r.total} qual</span>
        </button>
      `;
    }).join('') : '<p class="empty-sub" style="margin:0;">No criteria-matched roles found yet.</p>';

    // 2. Company breakdown
    const compMap = new Map();
    for (const j of jobs) {
      if (!compMap.has(j.companyName)) {
        compMap.set(j.companyName, { name: j.companyName, strong: 0, stretch: 0, low: 0, total: 0 });
      }
      const row = compMap.get(j.companyName);
      row[j.fitTier]++;
      row.total++;
    }
    const compRows = Array.from(compMap.values())
      .sort((a, b) => (b.strong + b.stretch) - (a.strong + a.stretch) || b.total - a.total)
      .slice(0, 8);
    const maxComp = Math.max(1, ...compRows.map((r) => r.total));

    els.companyChartList.innerHTML = compRows.length ? compRows.map((r) => {
      const active = state.filterCompany === r.name;
      return `
        <button type="button" class="bar-row${active ? ' active' : ''}" data-chart-company="${esc(r.name)}">
          <span class="bar-row-label">${esc(r.name)}</span>
          <span class="stacked-bar">
            ${r.strong ? `<span class="seg-strong" style="width:${(r.strong / maxComp) * 100}%"></span>` : ''}
            ${r.stretch ? `<span class="seg-stretch" style="width:${(r.stretch / maxComp) * 100}%"></span>` : ''}
            ${r.low ? `<span class="seg-low" style="width:${(r.low / maxComp) * 100}%"></span>` : ''}
          </span>
          <span class="bar-row-count">${r.strong + r.stretch} / ${r.total} qual</span>
        </button>
      `;
    }).join('') : '<p class="empty-sub" style="margin:0;">No company matches found yet.</p>';
  }

  function renderExplorerControls() {
    const f = state.scanResult.funnel;
    els.btnModeJobs.classList.toggle('active', state.viewMode === 'jobs');
    els.btnModeContacts.classList.toggle('active', state.viewMode === 'contacts');

    const tabs = [
      { id: 'all', label: 'All criteria-matched', count: f.criteriaMatchedRoles },
      { id: 'strong', label: 'Strong Fit (76%+)', count: f.strongFitRoles },
      { id: 'stretch', label: 'Stretch Fit (58–75%)', count: f.stretchFitRoles },
      { id: 'low', label: 'Low Fit (<58%)', count: f.lowFitRoles }
    ];
    els.fitTabs.innerHTML = tabs.map((t) => `
      <button type="button" class="tier-tab${state.fitTab === t.id ? ' active' : ''}" data-fit-tab="${t.id}">
        ${esc(t.label)} <span class="tab-num">${t.count}</span>
      </button>
    `).join('');

    const knownJobsCount = (state.scanResult.jobs || []).filter((j) => jobKnownContacts(j).length > 0).length;
    const warmOpts = [
      { id: 'known', label: `★ Personally know (${knownJobsCount})`, extraClass: 'pill-known' },
      { id: 'recruiter', label: 'Has Recruiter' },
      { id: 'leader', label: 'Has Hiring Leader' },
      { id: 'peer', label: 'Has Peer Referrer' }
    ];
    els.warmPathPills.innerHTML = warmOpts.map((w) => `
      <button type="button" class="pill ${w.extraClass || ''}${state.filterWarmPaths.has(w.id) ? ' active' : ''}" data-warm-pill="${w.id}">${w.label}</button>
    `).join('');

    const locOpts = [
      { id: 'local', label: 'Target city' },
      { id: 'remote_us', label: 'Remote US' },
      { id: 'other', label: 'Hybrid / Onsite US' }
    ];
    els.locFilterPills.innerHTML = locOpts.map((l) => `
      <button type="button" class="pill${state.filterLocations.has(l.id) ? ' active' : ''}" data-loc-pill="${l.id}">${l.label}</button>
    `).join('');

    const passedCount = (state.scanResult.jobs || []).filter((j) => getStatus(j.id) === 'pass').length;
    els.statusFilterPills.innerHTML =
      `<button type="button" class="pill pill-hide-pass${state.hidePassed ? ' active' : ''}" data-hide-passed>${state.hidePassed ? '✓ ' : ''}Hide Passed (${passedCount})</button>` +
      STATUS_OPTIONS.map((s) => `
        <button type="button" class="pill${state.filterStatuses.has(s.id) ? ' active' : ''}" data-st-pill="${s.id}">${s.label}</button>
      `).join('');

    // Active chart cross-filter chips
    const chips = [];
    if (state.filterTrack) chips.push(`<button type="button" class="active-chip" data-clear-track>Track: ${esc(state.filterTrack)} ×</button>`);
    if (state.filterCompany) chips.push(`<button type="button" class="active-chip" data-clear-company>Company: ${esc(state.filterCompany)} ×</button>`);
    els.activeChips.innerHTML = chips.join('');
    els.activeChips.hidden = chips.length === 0;
    renderMobileChrome();
  }

  function getFilteredJobs() {
    const q = state.search.trim().toLowerCase();
    const list = (state.scanResult.jobs || []).filter((j) => {
      if (state.fitTab !== 'all' && j.fitTier !== state.fitTab) return false;
      if (state.filterTrack && j.trackLabel !== state.filterTrack) return false;
      if (state.filterCompany && j.companyName !== state.filterCompany) return false;

      if (state.filterWarmPaths.size > 0) {
        const hasKnown = jobKnownContacts(j).length > 0;
        // If "Personally know" is active, ALWAYS require at least one personally-known contact;
        // any other warm-path pills (Recruiter/Leader/Peer) act as OR among themselves.
        if (state.filterWarmPaths.has('known') && !hasKnown) return false;
        const roleFilters = ['recruiter', 'leader', 'peer'].filter((k) => state.filterWarmPaths.has(k));
        if (roleFilters.length > 0) {
          const ok =
            (state.filterWarmPaths.has('recruiter') && j.hasRecruiter) ||
            (state.filterWarmPaths.has('leader') && j.hasLeader) ||
            (state.filterWarmPaths.has('peer') && j.hasPeer);
          if (!ok) return false;
        }
      }

      if (state.filterLocations.size > 0 && !state.filterLocations.has(j.locationBucket)) return false;

      const jStatus = getStatus(j.id);
      if (state.hidePassed && !state.filterStatuses.has('pass') && jStatus === 'pass') return false;
      if (state.filterStatuses.size > 0 && !state.filterStatuses.has(jStatus)) return false;

      if (q) {
        const blob = [
          j.title, j.companyName, j.location, j.trackLabel, j.rationale,
          ...(j.matchedSkills || []),
          ...(j.contacts || []).map((c) => `${c.name} ${c.position}`)
        ].join(' ').toLowerCase();
        if (!blob.includes(q)) return false;
      }
      return true;
    });

    list.sort((a, b) => {
      if (state.sortBy === 'known') {
        const ak = jobKnownContacts(a).length > 0 ? 1 : 0;
        const bk = jobKnownContacts(b).length > 0 ? 1 : 0;
        return bk - ak || b.fitScore - a.fitScore || (b.hasRecruiter ? 1 : 0) - (a.hasRecruiter ? 1 : 0);
      }
      if (state.sortBy === 'recruiter') return (b.hasRecruiter ? 1 : 0) - (a.hasRecruiter ? 1 : 0) || b.fitScore - a.fitScore;
      if (state.sortBy === 'company') return a.companyName.localeCompare(b.companyName) || b.fitScore - a.fitScore;
      return b.fitScore - a.fitScore || (b.hasRecruiter ? 1 : 0) - (a.hasRecruiter ? 1 : 0);
    });
    return list;
  }

  function renderExplorerContent() {
    if (state.viewMode === 'jobs') {
      const jobs = getFilteredJobs();
      els.explorerCount.textContent = `Showing ${jobs.length} of ${(state.scanResult.jobs || []).length} criteria-matched roles`;
      els.contactsList.hidden = true;

      if (!jobs.length) {
        els.jobsList.hidden = true;
        els.explorerEmpty.hidden = false;
        const emptyTitle = els.explorerEmpty.querySelector('.empty-title');
        const emptySub = els.explorerEmpty.querySelector('.empty-sub');
        if (emptyTitle) emptyTitle.textContent = 'No roles match your current filters.';
        if (emptySub) emptySub.textContent = 'Try clearing a filter pill or broadening your search query.';
        if (els.btnEmptyReset) els.btnEmptyReset.hidden = false;
        return;
      }
      els.explorerEmpty.hidden = true;
      els.jobsList.hidden = false;

      els.jobsList.innerHTML = jobs.map((j) => {
        const status = getStatus(j.id);
        const drawerOpen = state.openDrawers.has(j.id);
        const directText = getDraft(j.id, 'directDraft', j.outreach?.directDraft);
        const warmText = getDraft(j.id, 'warmIntroDraft', j.outreach?.warmIntroDraft);
        const locCls = j.locationBucket === 'local' ? 'local' : (j.locationBucket === 'remote_us' ? 'remote' : '');
        const sortedContacts = [...(j.contacts || [])].sort((a, b) => (isKnownContact(b) ? 1 : 0) - (isKnownContact(a) ? 1 : 0));
        const knownHere = sortedContacts.filter((c) => isKnownContact(c));
        const showAllContacts = state.expandedContactJobs.has(j.id);
        const visibleContacts = showAllContacts ? sortedContacts : sortedContacts.slice(0, 3);
        const hiddenCount = sortedContacts.length - visibleContacts.length;

        const contactsHtml = visibleContacts.map((c) => {
          const cKey = contactKey(c);
          const known = isKnownContact(c);
          const liInfo = contactLinkedInInfo(c, j.companyName);
          const liTitle = liInfo.isDirect
            ? `Open ${c.name}'s LinkedIn profile`
            : `Find ${c.name} (${c.company || j.companyName}) on LinkedIn`;
          return `
            <div class="contact-mini${known ? ' is-known' : ''}">
              <div style="min-width:0; flex:1;">
                ${liInfo.url
                  ? `<a class="contact-mini-name contact-mini-link" href="${esc(liInfo.url)}" target="_blank" rel="noopener noreferrer" title="${esc(liTitle)}">${esc(c.name)} ↗</a>`
                  : `<div class="contact-mini-name">${esc(c.name)}</div>`}
                <div class="contact-mini-pos">${esc(c.position)}</div>
                <label class="know-check-label${known ? ' checked' : ''}" title="Mark if you personally know this contact and they would vouch for you">
                  <input type="checkbox" data-know-contact="${esc(cKey)}" ${known ? 'checked' : ''} />
                  <span>${known ? '★ Know personally' : 'Know personally'}</span>
                </label>
              </div>
              <span class="ctype-badge ctype-${esc(c.contactType)}">${esc(CTYPE_LABELS[c.contactType] || 'Contact')}</span>
            </div>
          `;
        }).join('');

        const liFirstDegUrl = companyFirstDegreeUrl(j.companyName);
        const warmPathInnerHtml = sortedContacts.length > 0
          ? `
              <div class="warm-path-head">
                <span class="warm-path-title">1st-Degree Warm Path (${sortedContacts.length})</span>
                ${knownHere.length ? `<span class="known-pill-badge">★ ${knownHere.length} known</span>` : ''}
              </div>
              ${contactsHtml}
              ${hiddenCount > 0 ? `<button type="button" class="show-more-contacts" data-expand-contacts="${esc(j.id)}">+ Show ${hiddenCount} more ${hiddenCount === 1 ? 'contact' : 'contacts'}</button>` : (showAllContacts && sortedContacts.length > 3 ? `<button type="button" class="show-more-contacts" data-expand-contacts="${esc(j.id)}">Show fewer</button>` : '')}
              <a class="li-verify-link" href="${esc(liFirstDegUrl)}" target="_blank" rel="noopener noreferrer">Verify live 1st-degree on LinkedIn ↗</a>
            `
          : `
              <div class="warm-path-head">
                <span class="warm-path-title">Find 1st-Degree Connections</span>
              </div>
              <a class="li-lookup-btn" href="${esc(liFirstDegUrl)}" target="_blank" rel="noopener noreferrer">See my 1st-degree at ${esc(j.companyName)} ↗</a>
              <div class="quick-personalize-row">
                <input type="text" data-quick-name="${esc(j.id)}" placeholder="Found someone? Type first name" aria-label="Personalize outreach with contact first name" />
                <button type="button" class="btn btn-xs btn-primary" data-apply-quick-name="${esc(j.id)}">Draft</button>
              </div>
            `;

        return `
          <article class="job-card" data-job-id="${esc(j.id)}">
            <div class="job-card-main">
              <div class="score-col">
                <div class="score-ring ${esc(j.fitTier)}" style="--pct:${j.fitScore}"><span>${j.fitScore}%</span></div>
                <span class="fit-pill ${esc(j.fitTier)}">${esc(j.fitLabel)}</span>
              </div>

              <div>
                <div class="job-top-line">
                  <span class="job-company">${esc(j.companyName)}</span>
                  <span class="ats-tag">${esc(j.atsType || 'ATS')}</span>
                  ${knownHere.length ? `<span class="known-pill-badge">★ Personally know (${knownHere.length})</span>` : ''}
                  ${j.scoredBy === 'gemini-2.5-flash' ? '<span class="meta-badge remote">Gemini AI</span>' : ''}
                </div>
                ${safeHttpUrl(j.url)
                  ? `<a class="job-title-link" href="${esc(safeHttpUrl(j.url))}" target="_blank" rel="noopener noreferrer">${esc(j.title)} ↗</a>`
                  : `<span class="job-title-link">${esc(j.title)}</span>`}
                <div class="job-meta-row">
                  <span class="meta-badge ${locCls}">${esc(j.location)}</span>
                  <span class="meta-badge">${esc(j.trackLabel)}</span>
                  ${j.industryFit === 'match' && j.industryBadge ? `<span class="meta-badge ind-match">✓ ${esc(j.industryBadge)}</span>` : ''}
                  ${j.industryFit === 'stretch' && j.industryBadge ? `<span class="meta-badge ind-stretch">⚠ ${esc(j.industryBadge)}</span>` : ''}
                </div>
                <p class="job-rationale">${esc(j.rationale)}</p>
                <div class="skills-row">
                  ${(j.matchedSkills || []).map((s) => `<span class="match-chip">✓ ${esc(s)}</span>`).join('')}
                  ${(j.missingSkills || []).map((g) => `<span class="gap-chip">Gap: ${esc(g)}</span>`).join('')}
                </div>
              </div>

              <div class="warm-path-box${knownHere.length ? ' has-known' : ''}">
                ${warmPathInnerHtml}
                <div class="warm-actions">
                  <select class="status-select" data-status-key="${esc(j.id)}" data-status="${esc(status)}" aria-label="Outreach status">
                    ${STATUS_OPTIONS.map((o) => `<option value="${o.id}"${o.id === status ? ' selected' : ''}>${o.label}</option>`).join('')}
                  </select>
                  <button type="button" class="btn btn-xs btn-outline" data-toggle-drawer="${esc(j.id)}">
                    ${drawerOpen ? 'Hide drafts' : 'Outreach drafts'}
                  </button>
                </div>
              </div>
            </div>

            <div class="outreach-drawer" ${drawerOpen ? '' : 'hidden'}>
              <div class="draft-card">
                <div class="draft-head">
                  <span>Direct message to ${esc(j.primaryContact?.firstName || 'contact')}</span>
                  <span class="char-count ${directText.length > 300 ? 'over' : directText.length >= 275 ? 'warn' : ''}" data-count="${esc(j.id)}:directDraft">${directText.length}/300 chars</span>
                </div>
                <textarea class="draft-textarea" data-draft-edit="${esc(j.id)}:directDraft">${esc(directText)}</textarea>
                <div class="draft-foot">
                  <button type="button" class="btn btn-xs btn-outline" data-copy-key="${esc(j.id)}:directDraft">Copy</button>
                  <button type="button" class="btn btn-xs btn-primary" data-copy-sent="${esc(j.id)}:directDraft">Copy + Mark Sent</button>
                </div>
              </div>

              <div class="draft-card">
                <div class="draft-head">
                  <span>Warm intro (forwardable)</span>
                  <span class="char-count ${warmText.length > 300 ? 'over' : warmText.length >= 275 ? 'warn' : ''}" data-count="${esc(j.id)}:warmIntroDraft">${warmText.length}/300 chars</span>
                </div>
                <textarea class="draft-textarea" data-draft-edit="${esc(j.id)}:warmIntroDraft">${esc(warmText)}</textarea>
                <div class="draft-foot">
                  <button type="button" class="btn btn-xs btn-outline" data-copy-key="${esc(j.id)}:warmIntroDraft">Copy</button>
                </div>
              </div>
            </div>
          </article>
        `;
      }).join('');
    } else {
      // Contacts View
      const q = state.search.trim().toLowerCase();
      const contacts = (state.scanResult.contacts || []).filter((c) => {
        if (state.filterCompany && c.company !== state.filterCompany) return false;
        if (state.fitTab !== 'all' && c.bestFitTier !== state.fitTab) return false;
        if (state.filterWarmPaths.size > 0) {
          if (state.filterWarmPaths.has('known') && !isKnownContact(c)) return false;
          const roleFilters = ['recruiter', 'leader', 'peer'].filter((k) => state.filterWarmPaths.has(k));
          if (roleFilters.length > 0) {
            const mapType = c.contactType === 'hiring_leader' ? 'leader' : c.contactType;
            if (!state.filterWarmPaths.has(mapType)) return false;
          }
        }
        const cStatus = getStatus(c.id);
        if (state.hidePassed && !state.filterStatuses.has('pass') && cStatus === 'pass') return false;
        if (state.filterStatuses.size > 0 && !state.filterStatuses.has(cStatus)) return false;
        if (q) {
          const blob = `${c.name} ${c.company} ${c.position} ${(c.matchedRoles || []).map((r) => r.title).join(' ')}`.toLowerCase();
          if (!blob.includes(q)) return false;
        }
        return true;
      });

      if (state.sortBy === 'known') {
        contacts.sort((a, b) => (isKnownContact(b) ? 1 : 0) - (isKnownContact(a) ? 1 : 0) || b.bestFitScore - a.bestFitScore);
      }

      els.explorerCount.textContent = `Showing ${contacts.length} of ${(state.scanResult.contacts || []).length} 1st-degree contacts`;
      els.jobsList.hidden = true;

      if (!contacts.length) {
        els.contactsList.hidden = true;
        els.explorerEmpty.hidden = false;
        const totalContacts = (state.scanResult.contacts || []).length;
        const emptyTitle = els.explorerEmpty.querySelector('.empty-title');
        const emptySub = els.explorerEmpty.querySelector('.empty-sub');
        if (totalContacts === 0) {
          if (emptyTitle) emptyTitle.textContent = 'No Contacts CSV uploaded for this scan.';
          if (emptySub) emptySub.textContent = 'Switch to Jobs and tap "See my 1st-degree" on any role — or start a new scan with your LinkedIn/Google/Apple contacts.';
          if (els.btnEmptyReset) els.btnEmptyReset.hidden = true;
        } else {
          if (emptyTitle) emptyTitle.textContent = 'No contacts match your current filters.';
          if (emptySub) emptySub.textContent = 'Try clearing a filter pill or broadening your search query.';
          if (els.btnEmptyReset) els.btnEmptyReset.hidden = false;
        }
        return;
      }
      els.explorerEmpty.hidden = true;
      els.contactsList.hidden = false;

      els.contactsList.innerHTML = contacts.map((c) => {
        const status = getStatus(c.id);
        const directText = getDraft(c.id, 'directDraft', c.directDraft);
        const cKey = contactKey(c);
        const known = isKnownContact(c);
        const liInfo = contactLinkedInInfo(c, c.company);
        const liFirstDegUrl = companyFirstDegreeUrl(c.company);
        const liTitle = liInfo.isDirect
          ? `Open ${c.name}'s LinkedIn profile`
          : `Find ${c.name} at ${c.company} on LinkedIn`;
        const rolesHtml = (c.matchedRoles || []).length
          ? (c.matchedRoles || []).slice(0, 4).map((r) => `
              <div class="contact-role-item">
                ${safeHttpUrl(r.url)
                  ? `<a href="${esc(safeHttpUrl(r.url))}" target="_blank" rel="noopener noreferrer" style="font-weight:600;">${esc(r.title)} ↗</a>`
                  : `<span style="font-weight:600;">${esc(r.title)}</span>`}
                <span class="fit-pill ${esc(r.fitTier)}">${r.fitScore}%</span>
              </div>
            `).join('')
          : `<p class="empty-sub" style="margin:0; font-size:12px;">${esc(c.typeNote || 'No criteria-matched open roles on public ATS today.')}</p>`;

        return `
          <article class="contact-card">
            <div class="contact-card-head">
              <div>
                ${liInfo.url
                  ? `<a class="contact-mini-name contact-mini-link" style="font-size:15px;" href="${esc(liInfo.url)}" target="_blank" rel="noopener noreferrer" title="${esc(liTitle)}">${esc(c.name)} ↗</a>`
                  : `<div class="contact-mini-name" style="font-size:15px;">${esc(c.name)}</div>`}
                <div style="font-size:13px; font-weight:600; margin-top:2px;">${esc(c.company)}</div>
                <div class="contact-mini-pos">${esc(c.position)}</div>
                <div class="contact-card-links">
                  <label class="know-check-label${known ? ' checked' : ''}">
                    <input type="checkbox" data-know-contact="${esc(cKey)}" ${known ? 'checked' : ''} />
                    <span>${known ? '★ Know personally' : 'Know personally'}</span>
                  </label>
                  <a class="li-verify-link" href="${esc(liFirstDegUrl)}" target="_blank" rel="noopener noreferrer">Verify 1st-degree at ${esc(c.company)} on LinkedIn ↗</a>
                </div>
              </div>
              <div style="display:flex; flex-direction:column; align-items:flex-end; gap:6px;">
                <span class="ctype-badge ctype-${esc(c.contactType)}">${esc(CTYPE_LABELS[c.contactType] || 'Contact')}</span>
                <select class="status-select" data-status-key="${esc(c.id)}" data-status="${esc(status)}">
                  ${STATUS_OPTIONS.map((o) => `<option value="${o.id}"${o.id === status ? ' selected' : ''}>${o.label}</option>`).join('')}
                </select>
              </div>
            </div>

            <div>
              <div class="sub-label" style="margin-bottom:4px;">Matched live roles (${c.matchedRoleCount || 0})</div>
              ${rolesHtml}
            </div>

            <div class="draft-card">
              <div class="draft-head">
                <span>Tailored LinkedIn draft</span>
                <span class="char-count ${directText.length > 300 ? 'over' : ''}" data-count="${esc(c.id)}:directDraft">${directText.length}/300 chars</span>
              </div>
              <textarea class="draft-textarea" data-draft-edit="${esc(c.id)}:directDraft">${esc(directText)}</textarea>
              <div class="draft-foot">
                <button type="button" class="btn btn-xs btn-outline" data-copy-key="${esc(c.id)}:directDraft">Copy</button>
                <button type="button" class="btn btn-xs btn-primary" data-copy-sent="${esc(c.id)}:directDraft">Copy + Mark Sent</button>
                ${liInfo.url
                  ? `<a class="btn btn-xs btn-outline contact-li-open-btn" href="${esc(liInfo.url)}" target="_blank" rel="noopener noreferrer">${liInfo.isDirect ? 'Open LinkedIn ↗' : `Find ${c.firstName ? `${esc(c.firstName)} ` : ''}on LinkedIn ↗`}</a>`
                  : ''}
              </div>
            </div>
          </article>
        `;
      }).join('');
    }
  }

  const GATED_PREVIEW_LIMIT = 9;

  function renderGatedPortals() {
    const rawGated = state.scanResult.gatedCompanies || [];
    if (!rawGated.length) {
      els.gatedSection.hidden = true;
      return;
    }
    els.gatedSection.hidden = false;

    const sortedGated = [...rawGated].sort((a, b) => {
      const aKnown = (a.contacts || []).filter((c) => isKnownContact(c)).length;
      const bKnown = (b.contacts || []).filter((c) => isKnownContact(c)).length;
      if (bKnown !== aKnown) return bKnown - aKnown;
      const aLen = (a.contacts || []).length;
      const bLen = (b.contacts || []).length;
      if (bLen !== aLen) return bLen - aLen;
      return String(a.companyName || '').localeCompare(String(b.companyName || ''));
    });

    const totalCompanies = sortedGated.length;
    const totalConnections = sortedGated.reduce((sum, g) => sum + ((g.contacts || []).length), 0);
    const compWord = totalCompanies === 1 ? 'company' : 'companies';
    const connWord = totalConnections === 1 ? 'connection' : 'connections';

    if (totalConnections > 0) {
      if (els.gatedHeading) {
        els.gatedHeading.textContent = 'Look at all these additional companies where you know people';
      }
      if (els.gatedSub) {
        els.gatedSub.innerHTML =
          `You have <strong>${totalConnections} 1st-degree ${connWord}</strong> across <strong>${totalCompanies} more ${compWord}</strong> — click any blue name to open them on LinkedIn, or tap <strong>Open board</strong> to browse open roles.`;
      }
      els.gatedCount.textContent = `${totalCompanies} ${compWord} · ${totalConnections} ${connWord}`;
    } else {
      if (els.gatedHeading) {
        els.gatedHeading.textContent = 'Additional company career portals to check';
      }
      if (els.gatedSub) {
        els.gatedSub.textContent = 'Tap "Open board" to check open roles directly, or click "See 1st-degree on LinkedIn" to check who you know there.';
      }
      els.gatedCount.textContent = `${totalCompanies} ${compWord}`;
    }

    const displayedGated = state.showAllGated ? sortedGated : sortedGated.slice(0, GATED_PREVIEW_LIMIT);
    const remainingCompanies = totalCompanies - GATED_PREVIEW_LIMIT;

    if (els.gatedExpandWrap && els.btnToggleAllGated) {
      if (totalCompanies > GATED_PREVIEW_LIMIT) {
        els.gatedExpandWrap.hidden = false;
        els.btnToggleAllGated.textContent = state.showAllGated
          ? `▴ Show fewer (top ${GATED_PREVIEW_LIMIT} companies)`
          : totalConnections > 0
            ? `▾ Show all ${totalCompanies} companies (${totalConnections} total connections)`
            : `▾ Show all ${totalCompanies} companies (+${remainingCompanies} more)`;
      } else {
        els.gatedExpandWrap.hidden = true;
      }
    }

    els.gatedGrid.innerHTML = displayedGated.map((g) => {
      const gKey = g.companyKey || g.companyName || '';
      const expanded = state.expandedGatedCompanies.has(gKey);
      const sortedContacts = [...(g.contacts || [])].sort(
        (a, b) => (isKnownContact(b) ? 1 : 0) - (isKnownContact(a) ? 1 : 0) || (b.warmWeight || 0) - (a.warmWeight || 0)
      );
      const visible = expanded ? sortedContacts : sortedContacts.slice(0, 2);
      const hiddenCount = sortedContacts.length - visible.length;

      const contactsLinksHtml = visible.map((c) => {
        const liInfo = contactLinkedInInfo(c, g.companyName);
        const label = isKnownContact(c) ? `★ ${esc(c.name)}` : esc(c.name);
        if (!liInfo.url) return `<span>${label}</span>`;
        const title = liInfo.isDirect
          ? `Open ${c.name}'s LinkedIn profile`
          : `Find ${c.name} (${g.companyName}) on LinkedIn`;
        return `<a class="gated-contact-link" href="${esc(liInfo.url)}" target="_blank" rel="noopener noreferrer" title="${esc(title)}">${label} ↗</a>`;
      }).join(', ');

      let toggleBtnHtml = '';
      if (hiddenCount > 0) {
        toggleBtnHtml = ` <button type="button" class="gated-more-btn" data-expand-gated="${esc(gKey)}">+${hiddenCount} more</button>`;
      } else if (expanded && sortedContacts.length > 2) {
        toggleBtnHtml = ` <button type="button" class="gated-more-btn" data-expand-gated="${esc(gKey)}">Show fewer</button>`;
      }

      const contactsLine = sortedContacts.length
        ? `Contacts: ${contactsLinksHtml}${toggleBtnHtml}`
        : `<a class="gated-contact-link" href="${esc(companyFirstDegreeUrl(g.companyName))}" target="_blank" rel="noopener noreferrer">See 1st-degree on LinkedIn ↗</a>`;

      return `
        <div class="gated-item${expanded ? ' is-expanded' : ''}">
          <div style="min-width:0; flex:1;">
            <div class="gated-name">${esc(g.companyName)}</div>
            <div class="gated-contacts">${contactsLine}</div>
          </div>
          ${safeHttpUrl(g.boardUrl)
            ? `<a class="btn btn-xs btn-outline" href="${esc(safeHttpUrl(g.boardUrl))}" target="_blank" rel="noopener noreferrer">Open board ↗</a>`
            : ''}
        </div>
      `;
    }).join('');
  }

  function resetExplorerFilters() {
    state.fitTab = 'all';
    state.filterTrack = null;
    state.filterCompany = null;
    state.filterWarmPaths.clear();
    state.filterLocations.clear();
    state.filterStatuses.clear();
    state.hidePassed = false;
    state.showAllGated = false;
    state.expandedGatedCompanies.clear();
    state.search = '';
    els.explorerSearch.value = '';
  }

  // Export helpers
  function downloadFile(name, content, type) {
    const blob = new Blob([content], { type });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }

  function csvCell(v) {
    let s = String(v ?? '');
    // Neutralize Excel formula injection (=, +, -, @, tab, CR)
    if (/^[=+\-@\t\r]/.test(s)) s = `'${s}`;
    return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  }

  function exportJobsCsv() {
    if (!state.scanResult) return;
    const jobs = getFilteredJobs();
    const header = ['Fit Score', 'Fit Tier', 'Industry Fit', 'Company', 'Job Title', 'Direct Job URL', 'Location', 'Track', 'Matched Skills', 'Potential Gaps', 'Personally Known Contacts', '1st-Degree Contacts', 'Outreach Status', 'Direct Outreach Draft'];
    const lines = [header.map(csvCell).join(',')];
    for (const j of jobs) {
      lines.push([
        `${j.fitScore}%`,
        j.fitLabel,
        j.industryBadge || 'General',
        j.companyName,
        j.title,
        j.url,
        j.location,
        j.trackLabel,
        (j.matchedSkills || []).join('; '),
        (j.missingSkills || []).join('; '),
        jobKnownContacts(j).map((c) => `${c.name} (${c.position})`).join(' | '),
        (j.contacts || []).map((c) => `${c.name} (${c.position})`).join(' | '),
        getStatus(j.id),
        getDraft(j.id, 'directDraft', j.outreach?.directDraft)
      ].map(csvCell).join(','));
    }
    downloadFile('warmhiring-qualified-jobs.csv', lines.join('\n'), 'text/csv;charset=utf-8');
    trackEvent('export-csv', 'Exported Qualified Jobs CSV');
    showToast(`Exported ${jobs.length} roles to CSV`);
  }

  function exportFullJson() {
    if (!state.scanResult) return;
    downloadFile('warmhiring-scan-report.json', JSON.stringify(state.scanResult, null, 2), 'application/json');
    showToast('Exported full scan report JSON');
  }

  function wireDropzone(zoneEl, inputEl, onFiles, opts = {}) {
    ['dragenter', 'dragover'].forEach((evt) => {
      zoneEl.addEventListener(evt, (e) => { e.preventDefault(); zoneEl.classList.add('dragover'); });
    });
    ['dragleave', 'drop'].forEach((evt) => {
      zoneEl.addEventListener(evt, (e) => { e.preventDefault(); zoneEl.classList.remove('dragover'); });
    });
    zoneEl.addEventListener('drop', (e) => {
      const fl = e.dataTransfer?.files;
      if (!fl || !fl.length) return;
      if (opts.multiple) onFiles(fl);
      else onFiles(fl[0]);
    });
    inputEl.addEventListener('change', (e) => {
      const fl = e.target.files;
      if (fl && fl.length) {
        if (opts.multiple) onFiles(fl);
        else onFiles(fl[0]);
      }
      inputEl.value = '';
    });
  }

  function bindEvents() {
    if (els.brandHome) {
      els.brandHome.addEventListener('click', (e) => {
        if (state.scanResult && !els.resultsDashboard.hidden) {
          e.preventDefault();
          els.setupWorkspace.hidden = false;
          renderResumeBanner();
          window.scrollTo({ top: 0, behavior: 'smooth' });
        }
      });
    }

    els.btnLoadDemo.addEventListener('click', runDemoScan);
    els.btnRunScan.addEventListener('click', () => runLiveScan(null));
    if (els.btnResumeScan) {
      els.btnResumeScan.addEventListener('click', () => {
        const saved = loadSavedScan();
        if (saved && (saved.remainingEmployers || []).length) runLiveScan(saved);
      });
    }
    if (els.btnViewSavedResults) {
      els.btnViewSavedResults.addEventListener('click', () => {
        const saved = loadSavedScan();
        if (saved) openSavedResultsDashboard(saved);
      });
    }
    if (els.btnClearSavedScan) {
      els.btnClearSavedScan.addEventListener('click', () => {
        clearSavedScan();
        showToast('Cleared saved scan progress from your browser');
      });
    }
    if (els.btnDashResume) {
      els.btnDashResume.addEventListener('click', () => {
        const saved = loadSavedScan();
        if (saved && (saved.remainingEmployers || []).length) runLiveScan(saved);
      });
    }
    if (els.btnDashNewScan) {
      els.btnDashNewScan.addEventListener('click', () => {
        els.setupWorkspace.hidden = false;
        renderResumeBanner();
        window.scrollTo({ top: 0, behavior: 'smooth' });
      });
    }
    if (els.btnStopScan) {
      els.btnStopScan.addEventListener('click', () => {
        scanStoppedEarly = true;
        if (scanAbortController) scanAbortController.abort();
      });
    }

    els.btnToggleSetup.addEventListener('click', () => {
      const showingSetup = !els.setupWorkspace.hidden;
      els.setupWorkspace.hidden = showingSetup;
      if (!showingSetup) window.scrollTo({ top: 0, behavior: 'smooth' });
    });

    els.btnExportMenu.addEventListener('click', (e) => {
      e.stopPropagation();
      const open = els.exportDropdown.classList.toggle('open');
      els.btnExportMenu.setAttribute('aria-expanded', String(open));
    });
    els.btnExportCsv.addEventListener('click', exportJobsCsv);
    els.btnExportJson.addEventListener('click', exportFullJson);
    els.btnPrintPdf.addEventListener('click', () => window.print());

    document.addEventListener('click', () => {
      els.exportDropdown.classList.remove('open');
      els.btnExportMenu.setAttribute('aria-expanded', 'false');
      document.querySelectorAll('.info-tip.is-open').forEach((el) => el.classList.remove('is-open'));
    });

    // Step 1 events
    wireDropzone(els.resumeDropzone, els.resumeFileInput, uploadResumeFile);
    els.btnBrowseResume.addEventListener('click', () => els.resumeFileInput.click());
    els.btnReplaceResume.addEventListener('click', () => {
      els.profilePreview.hidden = true;
      els.resumeDropzone.hidden = false;
      els.cardStep1.classList.remove('is-ready');
      els.step1Badge.textContent = '1';
      els.resumeStatusTag.textContent = 'Waiting';
      els.resumeStatusTag.classList.remove('ready');
      state.profile = null;
      state.detectedSkillChips = [];
      state.selectedSkillChips.clear();
      state.suggestedSkills = [];
      state.customKeywords = [];
      clearProfilePrefs();
      renderCompanyPacks();
      updateRunButton();
    });
    els.profSkills.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-pick-skill]');
      if (!btn) return;
      const skill = btn.dataset.pickSkill;
      if (state.selectedSkillChips.has(skill)) state.selectedSkillChips.delete(skill);
      else state.selectedSkillChips.add(skill);
      renderSkillPicker();
      saveProfilePrefs();
    });
    if (els.suggestedSkillsList) {
      els.suggestedSkillsList.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-add-suggested-skill]');
        if (!btn) return;
        const sk = btn.dataset.addSuggestedSkill;
        if (!state.detectedSkillChips.some((s) => s.toLowerCase() === sk.toLowerCase())) {
          state.detectedSkillChips.push(sk);
        }
        state.selectedSkillChips.add(sk);
        state.suggestedSkills = state.suggestedSkills.filter((s) => s.toLowerCase() !== sk.toLowerCase());
        renderSkillPicker();
        renderSuggestedSkills();
        saveProfilePrefs();
        showToast(`Added "${sk}" to your profile skills`);
      });
    }
    if (els.btnImportSkillsCsv && els.skillsCsvInput) {
      els.btnImportSkillsCsv.addEventListener('click', () => els.skillsCsvInput.click());
      els.skillsCsvInput.addEventListener('change', (e) => {
        const f = e.target.files?.[0];
        if (f) importLinkedInSkillsCsv(f);
        els.skillsCsvInput.value = '';
      });
    }
    if (els.criteriaKeywords) {
      els.criteriaKeywords.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ',') {
          e.preventDefault();
          addKeywordFromInput();
        }
      });
    }
    if (els.btnAddKeyword) {
      els.btnAddKeyword.addEventListener('click', addKeywordFromInput);
    }
    if (els.keywordChipList) {
      els.keywordChipList.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-remove-keyword]');
        if (!btn) return;
        const kw = btn.dataset.removeKeyword;
        state.customKeywords = state.customKeywords.filter((k) => k !== kw);
        renderKeywordChips();
        saveProfilePrefs();
      });
    }
    [els.criteriaLocations, els.modeRemote, els.modeHybrid, els.modeOnsite, els.criteriaStrict, els.criteriaIntl].forEach((el) => {
      if (!el) return;
      el.addEventListener('change', saveProfilePrefs);
    });
    els.criteriaTracks.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-pick-track]');
      if (!btn) return;
      const id = btn.dataset.pickTrack;
      if (state.selectedTracks.has(id)) state.selectedTracks.delete(id);
      else state.selectedTracks.add(id);
      renderTrackPicker();
      saveProfilePrefs();
    });

    // Step 2 events
    if (els.step2Tabs) {
      els.step2Tabs.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-step2-tab]');
        if (btn) setStep2Tab(btn.dataset.step2Tab);
      });
    }
    if (els.packGrid) {
      els.packGrid.addEventListener('click', (e) => {
        const card = e.target.closest('[data-pack-id]');
        if (!card) return;
        const pid = card.dataset.packId;
        if (state.selectedPackIds.has(pid)) state.selectedPackIds.delete(pid);
        else state.selectedPackIds.add(pid);
        renderCompanyPacks();
        syncPacksToNetwork(false);
      });
    }
    if (els.btnSelectAllPacks) {
      els.btnSelectAllPacks.addEventListener('click', () => {
        state.selectedPackIds = new Set(state.companyPacks.map((p) => p.id));
        renderCompanyPacks();
        syncPacksToNetwork(false);
      });
    }
    if (els.btnClearPacks) {
      els.btnClearPacks.addEventListener('click', () => {
        state.selectedPackIds.clear();
        renderCompanyPacks();
        syncPacksToNetwork(false);
      });
    }
    if (els.btnCustomizePackCompanies) {
      els.btnCustomizePackCompanies.addEventListener('click', () => {
        syncPacksToNetwork(true);
      });
    }
    if (els.btnApplyTaggedContacts) els.btnApplyTaggedContacts.addEventListener('click', applyTaggedContacts);
    if (els.btnSwitchToPacks) {
      els.btnSwitchToPacks.addEventListener('click', () => {
        if (els.strippedPanel) els.strippedPanel.hidden = true;
        els.csvDropzone.hidden = false;
        setStep2Tab('packs');
      });
    }
    if (els.btnLoadQuickadd) els.btnLoadQuickadd.addEventListener('click', () => loadQuickAddCompanies(false));
    if (els.quickaddInput) {
      els.quickaddInput.addEventListener('input', updateRunButton);
    }
    if (els.btnFillQuickaddSample) {
      els.btnFillQuickaddSample.addEventListener('click', () => {
        if (els.quickaddInput) {
          els.quickaddInput.value = 'CrowdStrike - Alex Rivera (Director)\nCloudflare\nSalesforce\nZscaler\nCisco';
          updateRunButton();
        }
      });
    }
    wireDropzone(
      els.csvDropzone,
      els.csvFileInput,
      (files) => {
        const shouldAppend = appendNextContactUpload;
        appendNextContactUpload = false;
        uploadCsvFiles(files, shouldAppend);
      },
      { multiple: true }
    );
    els.btnBrowseCsv.addEventListener('click', () => {
      appendNextContactUpload = false;
      els.csvFileInput.click();
    });
    if (els.btnAddMoreContacts) {
      els.btnAddMoreContacts.addEventListener('click', () => {
        appendNextContactUpload = true;
        els.csvFileInput.click();
      });
    }
    els.btnTogglePasteCsv.addEventListener('click', () => { els.csvPasteBox.hidden = !els.csvPasteBox.hidden; });
    els.btnParsePastedCsv.addEventListener('click', parsePastedCsv);
    els.btnReplaceCsv.addEventListener('click', () => {
      els.networkPreview.hidden = true;
      if (els.step2Tabs) els.step2Tabs.hidden = false;
      if (els.strippedPanel) els.strippedPanel.hidden = true;
      els.csvDropzone.hidden = false;
      setStep2Tab(state.step2Tab || 'packs');
      els.cardStep2.classList.remove('is-ready');
      els.step2Badge.textContent = '2';
      els.csvStatusTag.textContent = 'Choose mode';
      els.csvStatusTag.classList.remove('ready');
      state.network = null;
      state.selectedCompanyKeys.clear();
      state.selectedPackIds.clear();
      renderCompanyPacks();
      updateRunButton();
    });
    els.companySearchInput.addEventListener('input', (e) => {
      state.companySearch = e.target.value;
      renderCompanyPicker();
    });
    els.companyPickerList.addEventListener('change', (e) => {
      const cb = e.target.closest('[data-company-check]');
      if (!cb) return;
      const key = cb.dataset.companyCheck;
      if (cb.checked) state.selectedCompanyKeys.add(key);
      else state.selectedCompanyKeys.delete(key);
      const batchCount = Math.ceil(state.selectedCompanyKeys.size / 20);
      const batchNote = batchCount > 1 ? ` · auto-batched in ${batchCount} waves` : '';
      els.pickerSelectedCount.textContent = `${state.selectedCompanyKeys.size} of ${state.network.employerCompanies} employers selected${batchNote}`;
      updateRunButton();
    });
    els.btnSelectAts.addEventListener('click', () => {
      if (!state.network) return;
      state.selectedCompanyKeys = new Set(
        state.network.companies.filter((c) => !c.isAgency && c.knownAts).map((c) => c.companyKey)
      );
      renderCompanyPicker();
      updateRunButton();
    });
    els.btnSelectTop25.addEventListener('click', () => {
      if (!state.network) return;
      state.selectedCompanyKeys = new Set(
        state.network.companies.filter((c) => !c.isAgency).slice(0, 40).map((c) => c.companyKey)
      );
      renderCompanyPicker();
      updateRunButton();
    });
    els.btnSelectAll.addEventListener('click', () => {
      if (!state.network) return;
      state.selectedCompanyKeys = new Set(
        state.network.companies.filter((c) => !c.isAgency).map((c) => c.companyKey)
      );
      renderCompanyPicker();
      updateRunButton();
    });
    els.btnSelectNone.addEventListener('click', () => {
      state.selectedCompanyKeys.clear();
      renderCompanyPicker();
      updateRunButton();
    });

    // Mobile Dashboard Tabs & Filter Sheet
    if (els.mobileDashTabs) {
      els.mobileDashTabs.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-mobile-tab-btn]');
        if (!btn) return;
        setMobileTab(btn.dataset.mobileTabBtn, true);
      });
    }
    if (els.btnMobileNewScan) {
      els.btnMobileNewScan.addEventListener('click', () => {
        els.setupWorkspace.hidden = false;
        renderResumeBanner();
        window.scrollTo({ top: 0, behavior: 'smooth' });
      });
    }
    if (els.btnMobileFilters) els.btnMobileFilters.addEventListener('click', openMobileFilters);
    if (els.btnMobileFilterDone) els.btnMobileFilterDone.addEventListener('click', closeMobileFilters);
    if (els.mobileFilterBackdrop) els.mobileFilterBackdrop.addEventListener('click', closeMobileFilters);
    if (els.btnMobileFilterClear) {
      els.btnMobileFilterClear.addEventListener('click', () => {
        resetExplorerFilters();
        renderDashboard();
        closeMobileFilters();
      });
    }

    // Dashboard interactions
    els.funnelGrid.addEventListener('click', (e) => {
      const card = e.target.closest('[data-funnel-action]');
      if (!card) return;
      const act = card.dataset.funnelAction;
      if (act === 'all') {
        resetExplorerFilters();
      } else if (act === 'strong') {
        state.fitTab = 'strong';
      } else if (act === 'recruiter') {
        state.filterWarmPaths.add('recruiter');
      }
      renderDashboard();
      if (isMobileViewport()) {
        setMobileTab('jobs', true);
      } else {
        document.getElementById('explorer-section').scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });

    els.trackChartList.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-chart-track]');
      if (!btn) return;
      const label = btn.dataset.chartTrack;
      state.filterTrack = state.filterTrack === label ? null : label;
      renderDashboard();
      if (isMobileViewport() && state.filterTrack) {
        setMobileTab('jobs', true);
        showToast(`Filtered jobs to ${state.filterTrack}`);
      }
    });

    els.companyChartList.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-chart-company]');
      if (!btn) return;
      const name = btn.dataset.chartCompany;
      state.filterCompany = state.filterCompany === name ? null : name;
      renderDashboard();
      if (isMobileViewport() && state.filterCompany) {
        setMobileTab('jobs', true);
        showToast(`Filtered jobs to ${state.filterCompany}`);
      }
    });

    els.btnModeJobs.addEventListener('click', () => {
      state.viewMode = 'jobs';
      state.mobileTab = 'jobs';
      if (els.resultsDashboard) els.resultsDashboard.dataset.mobileTab = 'jobs';
      renderDashboard();
    });
    els.btnModeContacts.addEventListener('click', () => {
      state.viewMode = 'contacts';
      state.mobileTab = 'contacts';
      if (els.resultsDashboard) els.resultsDashboard.dataset.mobileTab = 'contacts';
      renderDashboard();
    });

    els.fitTabs.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-fit-tab]');
      if (!btn) return;
      state.fitTab = btn.dataset.fitTab;
      renderDashboard();
    });

    els.warmPathPills.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-warm-pill]');
      if (!btn) return;
      const v = btn.dataset.warmPill;
      if (state.filterWarmPaths.has(v)) state.filterWarmPaths.delete(v);
      else state.filterWarmPaths.add(v);
      renderDashboard();
    });

    els.locFilterPills.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-loc-pill]');
      if (!btn) return;
      const v = btn.dataset.locPill;
      if (state.filterLocations.has(v)) state.filterLocations.delete(v);
      else state.filterLocations.add(v);
      renderDashboard();
    });

    els.statusFilterPills.addEventListener('click', (e) => {
      if (e.target.closest('[data-hide-passed]')) {
        state.hidePassed = !state.hidePassed;
        renderDashboard();
        return;
      }
      const btn = e.target.closest('[data-st-pill]');
      if (!btn) return;
      const v = btn.dataset.stPill;
      if (state.filterStatuses.has(v)) state.filterStatuses.delete(v);
      else state.filterStatuses.add(v);
      renderDashboard();
    });

    els.activeChips.addEventListener('click', (e) => {
      if (e.target.closest('[data-clear-track]')) state.filterTrack = null;
      if (e.target.closest('[data-clear-company]')) state.filterCompany = null;
      renderDashboard();
    });

    els.explorerSearch.addEventListener('input', (e) => {
      state.search = e.target.value;
      renderExplorerContent();
    });

    els.explorerSort.addEventListener('change', (e) => {
      state.sortBy = e.target.value;
      renderExplorerContent();
    });

    els.btnClearExplorer.addEventListener('click', () => { resetExplorerFilters(); renderDashboard(); });
    els.btnEmptyReset.addEventListener('click', () => { resetExplorerFilters(); renderDashboard(); });

    if (els.navOutreachBadge) {
      els.navOutreachBadge.addEventListener('click', openActivityModal);
    }
    if (els.btnCloseActivity) els.btnCloseActivity.addEventListener('click', closeActivityModal);
    if (els.activityModalBackdrop) els.activityModalBackdrop.addEventListener('click', closeActivityModal);
    if (els.btnActivityExportCsv) els.btnActivityExportCsv.addEventListener('click', exportActivityCsv);
    if (els.btnActivityPrintPdf) els.btnActivityPrintPdf.addEventListener('click', printActivityPdf);
    if (els.activityFilterPills) {
      els.activityFilterPills.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-act-filter]');
        if (!btn) return;
        state.activityFilter = btn.dataset.actFilter;
        renderActivityModal();
      });
    }
    if (els.activityList) {
      els.activityList.addEventListener('change', (e) => {
        const sel = e.target.closest('[data-activity-status]');
        if (!sel) return;
        saveEdit(sel.dataset.activityStatus, { status: sel.value });
        sel.dataset.status = sel.value;
        renderActivityModal();
        if (state.scanResult) {
          renderExplorerControls();
          renderExplorerContent();
        }
      });
      els.activityList.addEventListener('click', (e) => {
        const rmBtn = e.target.closest('[data-activity-remove]');
        if (!rmBtn) return;
        const key = rmBtn.dataset.activityRemove;
        saveEdit(key, { status: 'to_review' });
        renderActivityModal();
        if (state.scanResult) {
          renderExplorerControls();
          renderExplorerContent();
        }
      });
    }
    if (els.btnActivityFilterScan) {
      els.btnActivityFilterScan.addEventListener('click', () => {
        if (!state.scanResult) return;
        closeActivityModal();
        if (els.resultsDashboard.hidden) {
          els.setupWorkspace.hidden = true;
          els.resultsDashboard.hidden = false;
          els.btnToggleSetup.querySelector('span').textContent = 'New scan / Edit';
        }
        const { jobCount, contactCount } = getScanContactedCounts();
        state.fitTab = 'all';
        state.filterStatuses = new Set(['sent', 'replied', 'applied', 'interviewing']);
        if (jobCount === 0 && contactCount > 0) {
          state.viewMode = 'contacts';
          setMobileTab('contacts', false);
        } else {
          state.viewMode = 'jobs';
          setMobileTab('jobs', false);
        }
        renderDashboard();
        const expEl = document.getElementById('explorer-section');
        if (expEl) expEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
        showToast('Filtered current scan to your active outreach & applications');
      });
    }

    // Explorer delegation (drawer toggle, expand contacts, copy, copy+sent, draft edit, know-personally, status change)
    const exp = document.getElementById('explorer-section');
    exp.addEventListener('click', async (e) => {
      const expandBtn = e.target.closest('[data-expand-contacts]');
      if (expandBtn) {
        const jid = expandBtn.dataset.expandContacts;
        if (state.expandedContactJobs.has(jid)) state.expandedContactJobs.delete(jid);
        else state.expandedContactJobs.add(jid);
        renderExplorerContent();
        return;
      }

      const quickBtn = e.target.closest('[data-apply-quick-name]');
      if (quickBtn) {
        const jid = quickBtn.dataset.applyQuickName;
        const inp = exp.querySelector(`[data-quick-name="${CSS.escape(jid)}"]`);
        const firstName = (inp?.value || '').trim().split(/\s+/)[0];
        if (!firstName) {
          showToast('Type your contact\'s first name to personalize the intro draft');
          return;
        }
        const jobObj = (state.scanResult?.jobs || []).find((x) => x.id === jid);
        if (jobObj) {
          const d1 = getDraft(jid, 'directDraft', jobObj.outreach?.directDraft).replace(/\[Name\]/g, firstName);
          const d2 = getDraft(jid, 'warmIntroDraft', jobObj.outreach?.warmIntroDraft).replace(/\[Name\]/g, firstName);
          saveEdit(jid, { directDraft: d1, warmIntroDraft: d2 });
          state.openDrawers.add(jid);
          renderExplorerContent();
          showToast(`Personalized warm intro draft for ${firstName}`);
        }
        return;
      }

      const toggleBtn = e.target.closest('[data-toggle-drawer]');
      if (toggleBtn) {
        const id = toggleBtn.dataset.toggleDrawer;
        if (state.openDrawers.has(id)) state.openDrawers.delete(id);
        else state.openDrawers.add(id);
        renderExplorerContent();
        return;
      }

      const liBtn = e.target.closest('.li-lookup-btn, .li-verify-link, .contact-li-open-btn');
      if (liBtn) {
        trackEvent('linkedin-1st-deg-clicked', 'LinkedIn 1st-Degree Lookup Clicked');
        return;
      }

      const copyBtn = e.target.closest('[data-copy-key]');
      if (copyBtn) {
        const keySpec = copyBtn.dataset.copyKey;
        const ta = exp.querySelector(`[data-draft-edit="${CSS.escape(keySpec)}"]`);
        if (ta) {
          await copyText(ta.value);
          trackEvent('outreach-copied', 'Outreach Draft Copied');
          copyBtn.classList.add('btn-copied');
          copyBtn.textContent = '✓ Copied';
          setTimeout(() => { copyBtn.classList.remove('btn-copied'); copyBtn.textContent = 'Copy'; }, 1600);
        }
        return;
      }

      const copySentBtn = e.target.closest('[data-copy-sent]');
      if (copySentBtn) {
        const keySpec = copySentBtn.dataset.copySent;
        const [itemId] = keySpec.split(':');
        const ta = exp.querySelector(`[data-draft-edit="${CSS.escape(keySpec)}"]`);
        if (ta) await copyText(ta.value);
        saveEdit(itemId, { status: 'sent' });
        trackEvent('outreach-copied-sent', 'Outreach Draft Copied + Marked Sent');
        renderExplorerContent();
        showToast('Copied outreach draft & marked Sent');
      }
    });

    if (els.gatedGrid) {
      els.gatedGrid.addEventListener('click', (e) => {
        const moreBtn = e.target.closest('[data-expand-gated]');
        if (moreBtn) {
          const gKey = moreBtn.dataset.expandGated;
          if (state.expandedGatedCompanies.has(gKey)) state.expandedGatedCompanies.delete(gKey);
          else state.expandedGatedCompanies.add(gKey);
          renderGatedPortals();
          return;
        }
        if (e.target.closest('.gated-contact-link')) {
          trackEvent('linkedin-1st-deg-clicked', 'LinkedIn 1st-Degree Lookup Clicked');
        }
      });
    }

    if (els.btnToggleAllGated) {
      els.btnToggleAllGated.addEventListener('click', () => {
        state.showAllGated = !state.showAllGated;
        renderGatedPortals();
        if (!state.showAllGated && els.gatedSection) {
          els.gatedSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      });
    }

    exp.addEventListener('input', (e) => {
      const ta = e.target.closest('[data-draft-edit]');
      if (!ta) return;
      const keySpec = ta.dataset.draftEdit;
      const [itemId, field] = keySpec.split(':');
      saveEdit(itemId, { [field]: ta.value });
      const counter = exp.querySelector(`[data-count="${CSS.escape(keySpec)}"]`);
      if (counter) {
        const len = ta.value.length;
        counter.textContent = `${len}/300 chars`;
        counter.classList.toggle('over', len > 300);
        counter.classList.toggle('warn', len >= 275 && len <= 300);
      }
    });

    exp.addEventListener('change', (e) => {
      const knowCb = e.target.closest('[data-know-contact]');
      if (knowCb) {
        toggleKnownContact(knowCb.dataset.knowContact, knowCb.checked);
        renderExplorerControls();
        renderExplorerContent();
        showToast(knowCb.checked ? 'Marked as personally known (synced across all roles at this company)' : 'Removed from personally known contacts');
        return;
      }

      const sel = e.target.closest('[data-status-key]');
      if (!sel) return;
      saveEdit(sel.dataset.statusKey, { status: sel.value });
      sel.dataset.status = sel.value;
      renderExplorerControls();
      if (state.filterStatuses.size > 0 || state.hidePassed) renderExplorerContent();
    });

    let activeVideoId = VIDEO_GUIDES[0]?.id || 'overview';
    let modalVideoCat = 'getting_started';

    function hasActiveSessionWork() {
      return Boolean(
        isScanning ||
        state.profile ||
        state.network ||
        state.scanResult ||
        state.selectedPackIds.size > 0
      );
    }

    function renderMiniTrustVideoCard(v) {
      return `
        <button type="button" class="trust-video-mini" data-open-video="${esc(v.id)}">
          <span class="tvm-thumb">
            <img src="${esc(v.poster)}" alt="" loading="lazy" />
            <span class="tvm-play" aria-hidden="true">
              <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor"><polygon points="6 4 20 12 6 20 6 4"/></svg>
            </span>
            <span class="tvm-dur">${esc(v.duration)}</span>
          </span>
          <span class="tvm-copy">
            <span class="tvm-title">${esc(v.title)}</span>
            <span class="tvm-sub">${esc(v.sub)}</span>
          </span>
        </button>
      `;
    }

    function renderVideoGuidesUI() {
      if (els.videoModalTabs) {
        els.videoModalTabs.querySelectorAll('[data-modal-cat]').forEach((btn) => {
          const active = btn.dataset.modalCat === modalVideoCat;
          btn.classList.toggle('active', active);
          btn.setAttribute('aria-selected', String(active));
        });
      }
      if (els.quickVideosGrid) {
        const essentials = VIDEO_GUIDES.filter((v) => v.id === 'overview' || v.id === 'privacy');
        els.quickVideosGrid.innerHTML = essentials.map(renderMiniTrustVideoCard).join('');
      }
      if (els.videoPlaylist) {
        const modalItems = VIDEO_GUIDES.filter((v) => v.category === modalVideoCat);
        els.videoPlaylist.innerHTML = modalItems.map((v) => `
          <button type="button" class="playlist-item${v.id === activeVideoId ? ' active' : ''}" data-select-video="${esc(v.id)}" role="listitem">
            <div>
              <div class="playlist-item-title">${esc(v.title)}</div>
              <div class="playlist-item-sub">${esc(v.kicker)}</div>
            </div>
            <span class="playlist-dur">${esc(v.duration)}</span>
          </button>
        `).join('');
      }
    }

    function selectVideoGuide(videoId, autoPlay = true) {
      const v = VIDEO_GUIDES.find((item) => item.id === videoId) || VIDEO_GUIDES[0];
      if (!v) return;
      activeVideoId = v.id;
      modalVideoCat = v.category || 'getting_started';
      if (els.videoModalTitle) els.videoModalTitle.textContent = v.title;
      if (els.videoModalSub) els.videoModalSub.textContent = v.sub;
      if (els.videoQuickSteps) {
        if (v.steps && v.steps.length) {
          els.videoQuickSteps.innerHTML =
            '<strong>Quick checklist:</strong>' +
            v.steps.map((st) => `<span class="video-quick-step-item">${esc(st)}</span>`).join('');
          els.videoQuickSteps.hidden = false;
        } else {
          els.videoQuickSteps.hidden = true;
          els.videoQuickSteps.innerHTML = '';
        }
      }
      if (els.explainerVideo) {
        els.explainerVideo.pause();
        els.explainerVideo.poster = v.poster;
        els.explainerVideo.src = v.src;
        els.explainerVideo.load();
        if (autoPlay) els.explainerVideo.play().catch(() => {});
      }
      trackEvent(v.eventName || `video-${v.id}`, `Video Opened: ${v.title}`);
      renderVideoGuidesUI();
    }

    function openVideoModal(videoId = VIDEO_GUIDES[0]?.id || 'overview') {
      if (!els.videoModal || !els.explainerVideo) return;
      els.videoModal.hidden = false;
      selectVideoGuide(videoId, true);
    }

    function closeVideoModal() {
      if (!els.videoModal || !els.explainerVideo) return;
      els.explainerVideo.pause();
      els.videoModal.hidden = true;
    }

    renderVideoGuidesUI();
    if (els.btnWatchVideo) els.btnWatchVideo.addEventListener('click', () => openVideoModal('overview'));
    document.addEventListener('click', (e) => {
      const videosLink = e.target.closest('[data-videos-page-link]');
      if (videosLink && hasActiveSessionWork()) {
        e.preventDefault();
        window.open(videosLink.href || '/videos', '_blank', 'noopener');
        showToast('Opened Video Guides in a new tab so your live scan stays safe');
        return;
      }
    });
    if (els.videoModalTabs) {
      els.videoModalTabs.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-modal-cat]');
        if (!btn) return;
        modalVideoCat = btn.dataset.modalCat;
        renderVideoGuidesUI();
      });
    }
    document.addEventListener('click', (e) => {
      const trigger = e.target.closest('[data-open-video]');
      if (!trigger) return;
      e.preventDefault();
      openVideoModal(trigger.dataset.openVideo);
    });
    if (els.videoPlaylist) {
      els.videoPlaylist.addEventListener('click', (e) => {
        const item = e.target.closest('[data-select-video]');
        if (item) selectVideoGuide(item.dataset.selectVideo, true);
      });
    }
    if (els.btnCloseVideo) els.btnCloseVideo.addEventListener('click', closeVideoModal);
    if (els.videoModalBackdrop) els.videoModalBackdrop.addEventListener('click', closeVideoModal);

    function openPrivacyModal(autoPlay = false) {
      if (!els.privacyModal) return;
      trackEvent(autoPlay ? 'video-privacy' : 'privacy-modal-opened', autoPlay ? 'Privacy Video Opened' : 'Privacy Promise Modal Opened');
      els.privacyModal.hidden = false;
      if (autoPlay && els.privacyVideo) {
        els.privacyVideo.currentTime = 0;
        els.privacyVideo.play().catch(() => {});
      }
    }
    function closePrivacyModal() {
      if (els.privacyVideo) els.privacyVideo.pause();
      if (els.privacyModal) els.privacyModal.hidden = true;
    }
    function clearLocalBrowserData() {
      localStorage.removeItem(STORAGE_EDITS);
      localStorage.removeItem(STORAGE_KNOWN);
      clearProfilePrefs();
      clearSavedScan();
      state.edits = {};
      state.knownContacts = new Set();
      updateNavContacted();
      closeActivityModal();
      if (state.scanResult) {
        renderExplorerControls();
        renderExplorerContent();
      }
      closePrivacyModal();
      showToast('Cleared all saved profile preferences, scan progress, checkboxes, and notes from your browser');
    }

    if (els.btnOpenPrivacyNav) els.btnOpenPrivacyNav.addEventListener('click', () => openPrivacyModal(false));
    if (els.btnOpenPrivacyStrip) els.btnOpenPrivacyStrip.addEventListener('click', () => openPrivacyModal(false));
    if (els.btnWatchPrivacyVideo) els.btnWatchPrivacyVideo.addEventListener('click', () => openPrivacyModal(true));
    if (els.btnOpenPrivacyFooter) els.btnOpenPrivacyFooter.addEventListener('click', () => openPrivacyModal(false));
    if (els.btnClosePrivacy) els.btnClosePrivacy.addEventListener('click', closePrivacyModal);
    if (els.btnPrivacyDone) els.btnPrivacyDone.addEventListener('click', closePrivacyModal);
    if (els.privacyModalBackdrop) els.privacyModalBackdrop.addEventListener('click', closePrivacyModal);
    if (els.btnClearLocalModal) els.btnClearLocalModal.addEventListener('click', clearLocalBrowserData);
    if (els.btnClearLocalFooter) els.btnClearLocalFooter.addEventListener('click', clearLocalBrowserData);

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        closeVideoModal();
        closePrivacyModal();
        closeActivityModal();
        closeMobileFilters();
        els.exportDropdown.classList.remove('open');
        document.querySelectorAll('.info-tip.is-open').forEach((el) => el.classList.remove('is-open'));
      } else if (e.key === '/' && !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName) && !els.resultsDashboard.hidden) {
        e.preventDefault();
        els.explorerSearch.focus();
      }
    });
  }

  async function init() {
    initTheme();
    initInfoTips();
    bindEvents();
    renderResumeBanner();
    updateNavContacted();
    try {
      const [tracksRes, packsRes] = await Promise.all([
        fetch('/api/tracks'),
        fetch('/api/company-packs')
      ]);
      const tracksData = await tracksRes.json();
      const packsData = await packsRes.json();
      state.tracks = tracksData.tracks || [];
      state.companyPacks = packsData.packs || [];
      restoreProfilePrefs();
      renderCompanyPacks();
    } catch {
      state.tracks = [];
      state.companyPacks = [];
      restoreProfilePrefs();
    }
  }

  init();
})();
