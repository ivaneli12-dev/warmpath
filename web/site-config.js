(() => {
  'use strict';

  // Single source of truth for WarmHiring legal / beta notice & entity name.
  // Update `entityName` (e.g. to 'WarmHiring LLC') or `customBetaDisclaimer` anytime to update all pages.
  const SITE_CONFIG = {
    entityName: 'WarmHiring',
    showBetaDisclaimer: true,
    customBetaDisclaimer: '',
    showTipsDisclaimer: false,
    tipsDisclaimer:
      'Optional tips or contributions help cover development and hosting costs and are not tax-deductible charitable donations.'
  };

  function buildDisclaimerText(cfg) {
    const parts = [];
    if (cfg.showBetaDisclaimer) {
      const entity = cfg.entityName || 'WarmHiring';
      const betaText =
        cfg.customBetaDisclaimer ||
        `Early Beta: ${entity} is provided as-is for testing and feedback. No personal data is stored or saved on this site. ${entity} does not guarantee interviews, hiring outcomes, or employment-law compliance—please do not submit sensitive personal information (such as SSNs, IDs, or banking details).`;
      parts.push(betaText);
    }
    if (cfg.showTipsDisclaimer && cfg.tipsDisclaimer) {
      parts.push(cfg.tipsDisclaimer);
    }
    return parts.join(' ');
  }

  function applySiteDisclaimer() {
    const text = buildDisclaimerText(SITE_CONFIG);
    document.querySelectorAll('[data-site-disclaimer]').forEach((el) => {
      if (!text) {
        el.hidden = true;
        el.textContent = '';
      } else {
        el.textContent = text;
        el.hidden = false;
      }
    });
  }

  window.WARMHIRING_SITE_CONFIG = SITE_CONFIG;
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', applySiteDisclaimer);
  } else {
    applySiteDisclaimer();
  }
})();
