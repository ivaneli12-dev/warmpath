(() => {
  'use strict';

  window.WARMHIRING_VIDEOS = [
    {
      id: 'overview',
      category: 'getting_started',
      kicker: '1 · Overview',
      title: 'Meet WarmHiring',
      sub: 'Why warm 1st-degree referrals beat 100 cold applications.',
      duration: '1:00',
      src: '/warmhiring-demo.mp4?v=18',
      poster: '/warmhiring-demo-poster.jpg?v=18',
      eventName: 'video-explainer',
      steps: []
    },
    {
      id: 'privacy',
      category: 'getting_started',
      kicker: '2 · Privacy',
      title: 'Your Privacy Promise',
      sub: 'Zero server storage, zero LinkedIn login, and 1-click browser clear.',
      duration: '0:35',
      src: '/warmhiring-privacy.mp4?v=12',
      poster: '/warmhiring-privacy-poster.jpg?v=12',
      eventName: 'video-privacy',
      steps: []
    },
    {
      id: 'guide-resume',
      category: 'getting_started',
      kicker: '3 · Step 1',
      title: 'Upload Resume & Set Preferences',
      sub: 'Drop your PDF/DOCX, confirm city & work style, or fine-tune skills.',
      duration: '0:35',
      src: '/warmhiring-guide-resume.mp4?v=23',
      poster: '/warmhiring-guide-resume-poster.jpg?v=23',
      eventName: 'video-guide-resume',
      steps: [
        '1. Drop your PDF or DOCX resume in Step 1 (processed strictly in RAM)',
        '2. Confirm your Target City and Remote / Hybrid / On-site boxes',
        '3. Optional: open "Customize skills & job families" to add suggestions or Skills.csv'
      ]
    },
    {
      id: 'guide-contacts',
      category: 'getting_started',
      kicker: '4 · Step 2',
      title: 'Upload People You Actually Know',
      sub: 'Why real friends beat random connections — plus combining multiple files in one scan.',
      duration: '0:50',
      src: '/warmhiring-guide-contacts.mp4?v=26',
      poster: '/warmhiring-guide-contacts-poster.jpg?v=26',
      eventName: 'video-guide-contacts',
      steps: [
        '1. Click "Upload Contacts" in Step 2',
        '2. Drop one or multiple files together (Apple .vcf, Google/Android, Outlook .csv, or LinkedIn CSV) — WarmHiring auto-merges & deduplicates them',
        '3. Watch the step-by-step export guides below if you need help exporting'
      ]
    },
    {
      id: 'guide-nocsv',
      category: 'getting_started',
      kicker: '5 · No CSV?',
      title: 'Scan Without a Contacts File',
      sub: 'Use curated Industry Packs, Quick-Add, and 1-click LinkedIn lookup.',
      duration: '0:33',
      src: '/warmhiring-guide-nocsv.mp4?v=24',
      poster: '/warmhiring-guide-nocsv-poster.jpg?v=24',
      eventName: 'video-guide-nocsv',
      steps: [
        '1. Click 1+ recommended Industry Packs in Step 2 (unlocks Run Live immediately)',
        '2. Or use "Quick-Add Companies" to type dream employers & friends who work there',
        '3. Click "See my 1st-degree on LinkedIn" on any matched job card'
      ]
    },
    {
      id: 'guide-intros',
      category: 'getting_started',
      kicker: '6 · Step 3',
      title: 'Turn Matches Into Warm Intros',
      sub: 'Flag people you know, copy your 300-char note, and send manually in LinkedIn.',
      duration: '0:45',
      src: '/warmhiring-guide-intros.mp4?v=26',
      poster: '/warmhiring-guide-intros-poster.jpg?v=26',
      eventName: 'video-guide-intros',
      steps: [
        '1. Check "★ Know personally" next to contacts who would vouch for you',
        '2. Filter straight to "★ Personally know" to build a focused shortlist',
        '3. Click "Copy" on your 300-char draft, paste & send manually in LinkedIn (WarmHiring never auto-sends), then mark Sent'
      ]
    },
    {
      id: 'export-apple',
      category: 'export',
      kicker: 'iPhone & Mac',
      title: 'Apple Contacts',
      sub: 'Export a privacy-filtered .vcf in 10 seconds (Name, Company & Email only).',
      duration: '0:46',
      src: '/warmhiring-export-apple.mp4?v=26',
      poster: '/warmhiring-export-apple-poster.jpg?v=26',
      eventName: 'video-export-apple',
      steps: [
        'iPhone: Contacts → Lists → press & hold the list you want (e.g. All Contacts, All iCloud, or custom list) → Export',
        'Privacy tip: Tap "Filter Fields" and keep ONLY Name, Company, Job Title & Email checked (uncheck phone numbers, addresses & notes!) → Done → Save to Files',
        'Mac: Contacts → Cmd+A → File → Export → Export vCard (.vcf), then drop into Step 2 → Upload Contacts'
      ]
    },
    {
      id: 'export-google',
      category: 'export',
      kicker: 'Android & Web',
      title: 'Google Contacts',
      sub: 'Export from the Android app (.vcf) or contacts.google.com (.csv).',
      duration: '0:32',
      src: '/warmhiring-export-google.mp4?v=24',
      poster: '/warmhiring-export-google-poster.jpg?v=24',
      eventName: 'video-export-google',
      steps: [
        'Android phone: Open Google Contacts app → tap Organize (bottom) → Export to file (.vcf)',
        'Computer: Open contacts.google.com → Export → pick All contacts or a Label → Google CSV',
        'Drop either your .vcf or .csv file into Step 2 → Upload Contacts'
      ]
    },
    {
      id: 'export-outlook',
      category: 'export',
      kicker: 'Outlook Web',
      title: 'Microsoft Outlook',
      sub: '3 clicks in outlook.com → People → Manage contacts → Export.',
      duration: '0:24',
      src: '/warmhiring-export-outlook.mp4?v=23',
      poster: '/warmhiring-export-outlook-poster.jpg?v=23',
      eventName: 'video-export-outlook',
      steps: [
        '1. Open outlook.com and click the People icon on the left sidebar',
        '2. Click "Manage contacts" (top right) → "Export contacts"',
        '3. Choose All contacts (or a folder) → Export → drop contacts.csv into Step 2'
      ]
    },
    {
      id: 'export-linkedin',
      category: 'export',
      kicker: 'LinkedIn',
      title: 'LinkedIn Archive & Skills',
      sub: 'How to request the larger data archive + Dec 20, 2026 update.',
      duration: '0:37',
      src: '/warmhiring-export-linkedin.mp4?v=23',
      poster: '/warmhiring-export-linkedin-poster.jpg?v=23',
      eventName: 'video-export-linkedin',
      steps: [
        '1. LinkedIn → Me → Settings & Privacy → Data privacy → Get a copy of your data',
        '2. Choose "Download larger data archive" → Request archive (ZIP includes Connections.csv & Skills.csv)',
        '3. Note: Post-Dec 20, 2026 exports omit Company/Title — use an earlier CSV, Skills.csv, or Apple/Google/Outlook'
      ]
    }
  ];
})();
