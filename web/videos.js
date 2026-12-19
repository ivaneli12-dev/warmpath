(() => {
  'use strict';

  const VIDEOS = window.WARMHIRING_VIDEOS || [];
  const elKicker = document.getElementById('theater-kicker');
  const elTitle = document.getElementById('theater-title');
  const elSub = document.getElementById('theater-sub');
  const elVideo = document.getElementById('theater-video');
  const elSteps = document.getElementById('theater-steps');
  const elStartGrid = document.getElementById('page-getting-started-grid');
  const elExportGrid = document.getElementById('page-export-grid');
  const btnCopyLink = document.getElementById('btn-copy-video-link');
  const elToast = document.getElementById('toast');
  const elTheater = document.getElementById('video-theater');

  let activeId = VIDEOS[0]?.id || 'overview';
  let toastTimer = null;

  function esc(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function showToast(msg) {
    if (!elToast) return;
    elToast.textContent = msg;
    elToast.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { elToast.hidden = true; }, 2600);
  }

  function trackEvent(path, title) {
    try {
      if (window.goatcounter && typeof window.goatcounter.count === 'function') {
        window.goatcounter.count({ path: 'event/' + path, title: title || path, event: true });
      }
    } catch {}
  }

  function renderCard(v) {
    const isCurrent = v.id === activeId;
    return `
      <button type="button" class="quick-video-card${isCurrent ? ' is-playing' : ''}" data-select-video="${esc(v.id)}">
        <span class="qv-thumb">
          <img src="${esc(v.poster)}" alt="" loading="lazy" />
          <span class="qv-play-dot" aria-hidden="true">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><polygon points="6 4 20 12 6 20 6 4"/></svg>
          </span>
          <span class="qv-duration">${esc(v.duration)}</span>
          ${isCurrent ? '<span class="qv-now-badge">Now selected</span>' : ''}
        </span>
        <span class="qv-copy">
          <span class="qv-kicker">${esc(v.kicker)}</span>
          <span class="qv-title">${esc(v.title)}</span>
          <span class="qv-desc">${esc(v.sub)}</span>
        </span>
      </button>
    `;
  }

  function renderGrids() {
    if (elStartGrid) {
      elStartGrid.innerHTML = VIDEOS.filter((v) => v.category === 'getting_started').map(renderCard).join('');
    }
    if (elExportGrid) {
      elExportGrid.innerHTML = VIDEOS.filter((v) => v.category === 'export').map(renderCard).join('');
    }
  }

  function selectVideo(id, { autoPlay = true, scroll = false, updateHash = true } = {}) {
    const v = VIDEOS.find((x) => x.id === id) || VIDEOS[0];
    if (!v) return;
    activeId = v.id;
    if (elKicker) elKicker.textContent = `${v.kicker} · ${v.duration}`;
    if (elTitle) elTitle.textContent = v.title;
    if (elSub) elSub.textContent = v.sub;

    if (elSteps) {
      if (v.steps && v.steps.length) {
        elSteps.innerHTML =
          '<strong>Quick checklist:</strong>' +
          v.steps.map((st) => `<span class="video-quick-step-item">${esc(st)}</span>`).join('');
        elSteps.hidden = false;
      } else {
        elSteps.hidden = true;
        elSteps.innerHTML = '';
      }
    }

    if (elVideo) {
      elVideo.pause();
      elVideo.poster = v.poster;
      elVideo.src = v.src;
      elVideo.load();
      if (autoPlay) elVideo.play().catch(() => {});
    }
    if (updateHash && window.location.hash !== `#${v.id}`) {
      history.replaceState(null, '', `#${v.id}`);
    }
    if (scroll && elTheater) {
      elTheater.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
    if (autoPlay) {
      trackEvent(v.eventName || `video-${v.id}`, `Videos Page Play: ${v.title}`);
    }
    renderGrids();
  }

  document.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-select-video]');
    if (!btn) return;
    selectVideo(btn.dataset.selectVideo, { autoPlay: true, scroll: true, updateHash: true });
  });

  if (btnCopyLink) {
    btnCopyLink.addEventListener('click', async () => {
      const shareUrl = `${window.location.origin}/videos#${activeId}`;
      try {
        await navigator.clipboard.writeText(shareUrl);
        showToast(`Copied direct link: ${shareUrl}`);
      } catch {
        showToast(shareUrl);
      }
    });
  }

  window.addEventListener('hashchange', () => {
    const hashId = window.location.hash.replace(/^#/, '');
    if (hashId && VIDEOS.some((v) => v.id === hashId)) {
      selectVideo(hashId, { autoPlay: false, scroll: true, updateHash: false });
    }
  });

  const initialHash = window.location.hash.replace(/^#/, '');
  const initialValid = VIDEOS.find((v) => v.id === initialHash);
  selectVideo(initialValid ? initialValid.id : VIDEOS[0]?.id, {
    autoPlay: false,
    scroll: Boolean(initialValid),
    updateHash: false
  });
})();
