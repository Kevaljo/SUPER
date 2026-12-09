/* ============================================================
   SAMAJH (समझ) — front-end demo logic
   Front-end simulation only: no clinical data leaves the browser.
   ============================================================ */
(() => {
  'use strict';

  const SAMPLE_TEXT =
    'Patient Discharge Summary: Tab. Metformin 500mg BD PC, Tab. Amlodipine 5mg OD. ' +
    'Avoid strenuous activity for 2 weeks. Follow up after 14 days.';

  const CONTENT = {
    hi: {
      listenAll: 'अपनी भाषा में सुनें',
      greeting: 'आपकी दवा की जानकारी',
      medicines: [
        {
          name: 'मेटफॉर्मिन 500mg',
          text: 'मेटफॉर्मिन 500mg — सुबह नाश्ते के बाद और रात को भोजन के बाद लें।',
          tags: [
            { icon: '🌅', label: 'सुबह: भोजन के बाद (1 गोली)', cls: 'morning' },
            { icon: '🌙', label: 'रात: भोजन के बाद (1 गोली)', cls: 'night' }
          ]
        },
        {
          name: 'एम्लोडिपिन 5mg',
          text: 'एम्लोडिपिन 5mg — सुबह एक बार लें।',
          tags: [{ icon: '🌅', label: 'सुबह: 1 गोली', cls: 'morning' }]
        }
      ],
      careTitle: 'आराम और अगली जांच',
      care: '2 हफ्ते तक भारी काम न करें। 14 दिन बाद डॉक्टर को दिखाएं।'
    },
    gu: {
      listenAll: 'તમારી ભાષામાં સાંભળો',
      greeting: 'તમારી દવાની માહિતી',
      medicines: [
        {
          name: 'મેટફોર્મિન 500mg',
          text: 'મેટફોર્મિન 500mg — સવારે નાસ્તા પછી અને રાત્રે જમ્યા પછી લો.',
          tags: [
            { icon: '🌅', label: 'સવારે: જમ્યા પછી (1 ગોળી)', cls: 'morning' },
            { icon: '🌙', label: 'રાત્રે: જમ્યા પછી (1 ગોળી)', cls: 'night' }
          ]
        },
        {
          name: 'એમ્લોડિપિન 5mg',
          text: 'એમ્લોડિપિન 5mg — સવારે એક વખત લો.',
          tags: [{ icon: '🌅', label: 'સવારે: 1 ગોળી', cls: 'morning' }]
        }
      ],
      careTitle: 'આરામ અને આગળની તપાસ',
      care: '2 અઠવાડિયા સુધી ભારે કામ ન કરો. 14 દિવસ પછી ડૉક્ટરને બતાવો.'
    },
    en: {
      listenAll: 'Listen to All Instructions',
      greeting: 'Your medicine guide',
      medicines: [
        {
          name: 'Metformin 500mg',
          text: 'Metformin 500mg — take in the morning after breakfast and at night after dinner.',
          tags: [
            { icon: '🌅', label: 'Morning: After food (1 pill)', cls: 'morning' },
            { icon: '🌙', label: 'Night: After food (1 pill)', cls: 'night' }
          ]
        },
        {
          name: 'Amlodipine 5mg',
          text: 'Amlodipine 5mg — take once in the morning.',
          tags: [{ icon: '🌅', label: 'Morning: 1 pill', cls: 'morning' }]
        }
      ],
      careTitle: 'Recovery & Follow-up',
      care: 'Avoid heavy work for 2 weeks. Visit the doctor after 14 days.'
    }
  };

  const SPEECH_LANG = { hi: 'hi-IN', gu: 'gu-IN', en: 'en-IN' };
  const SPEECH_RATE = { hi: 0.9, gu: 0.88, en: 0.95 };

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  /* ------------------------------------------------------------
     Navbar: scroll state + mobile menu
     ------------------------------------------------------------ */
  const navbar = $('#navbar');
  const navToggle = $('#navToggle');
  const navMenu = $('#navMenu');

  const onScroll = () => navbar.classList.toggle('is-scrolled', window.scrollY > 8);
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  const closeNav = () => {
    navMenu.classList.remove('is-open');
    navToggle.setAttribute('aria-expanded', 'false');
    navToggle.setAttribute('aria-label', 'Open navigation menu');
  };

  navToggle.addEventListener('click', () => {
    const open = navMenu.classList.toggle('is-open');
    navToggle.setAttribute('aria-expanded', String(open));
    navToggle.setAttribute('aria-label', open ? 'Close navigation menu' : 'Open navigation menu');
  });

  navMenu.addEventListener('click', (e) => {
    if (e.target.closest('a')) closeNav();
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && navMenu.classList.contains('is-open')) {
      closeNav();
      navToggle.focus();
    }
  });

  /* ------------------------------------------------------------
     Reveal on scroll + stat counters
     ------------------------------------------------------------ */
  const reveals = $$('.reveal');
  if ('IntersectionObserver' in window) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add('is-visible');
        io.unobserve(entry.target);
      });
    }, { threshold: 0.12, rootMargin: '0px 0px -40px 0px' });
    reveals.forEach((el) => io.observe(el));
  } else {
    reveals.forEach((el) => el.classList.add('is-visible'));
  }

  const prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const counters = $$('[data-count]');
  const runCounter = (el) => {
    const target = parseFloat(el.dataset.count);
    const decimals = parseInt(el.dataset.decimals || '0', 10);
    const suffix = el.dataset.suffix || '';
    if (prefersReduced || typeof requestAnimationFrame !== 'function') {
      el.textContent = target.toFixed(decimals) + suffix;
      return;
    }
    const duration = 1200;
    const start = performance.now();
    const tick = (now) => {
      const p = Math.min((now - start) / duration, 1);
      const eased = 1 - Math.pow(1 - p, 3);
      el.textContent = (target * eased).toFixed(decimals) + suffix;
      if (p < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  };

  if ('IntersectionObserver' in window && counters.length) {
    const cio = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        runCounter(entry.target);
        cio.unobserve(entry.target);
      });
    }, { threshold: 0.5 });
    counters.forEach((el) => cio.observe(el));
  }

  /* ------------------------------------------------------------
     Tabs
     ------------------------------------------------------------ */
  const tabs = $$('.tab');
  const panels = { staff: $('#panel-staff'), patient: $('#panel-patient') };

  function activateTab(name, focusTab = false) {
    tabs.forEach((t) => {
      const active = t.id === `tab-${name}`;
      t.classList.toggle('is-active', active);
      t.setAttribute('aria-selected', String(active));
      t.tabIndex = active ? 0 : -1;
      if (active && focusTab) t.focus();
    });
    Object.entries(panels).forEach(([key, panel]) => {
      const active = key === name;
      panel.classList.toggle('is-active', active);
      panel.hidden = !active;
    });
    if (name === 'patient') renderPatient();
  }

  tabs.forEach((tab, i) => {
    tab.addEventListener('click', () => activateTab(tab.id.replace('tab-', '')));
    tab.addEventListener('keydown', (e) => {
      if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft' && e.key !== 'Home' && e.key !== 'End') return;
      e.preventDefault();
      let next = i;
      if (e.key === 'ArrowRight') next = (i + 1) % tabs.length;
      if (e.key === 'ArrowLeft') next = (i - 1 + tabs.length) % tabs.length;
      if (e.key === 'Home') next = 0;
      if (e.key === 'End') next = tabs.length - 1;
      activateTab(tabs[next].id.replace('tab-', ''), true);
    });
  });

  $$('[data-launch-demo]').forEach((btn) => {
    btn.addEventListener('click', () => {
      activateTab('staff');
      setTimeout(() => $('#demo')?.scrollIntoView({ behavior: prefersReduced ? 'auto' : 'smooth', block: 'start' }), 0);
    });
  });

  /* ------------------------------------------------------------
     Staff dashboard: upload + sample
     ------------------------------------------------------------ */
  const dropzone = $('#dropzone');
  const fileInput = $('#fileInput');
  const fileStatus = $('#fileStatus');
  const ocrText = $('#ocrText');
  const staffLangInputs = $$('input[name="staff-lang"]');
  const piiCheck = $('#piiCheck');
  const consentCheck = $('#consentCheck');
  const consentWarn = $('#consentWarn');
  const generateBtn = $('#generateBtn');
  const output = $('#output');
  const patientLink = $('#patientLink');
  const copyLink = $('#copyLink');
  const previewPatient = $('#previewPatient');
  const pipelineItems = $$('.pipe');

  const setStatus = (msg) => { fileStatus.textContent = msg; };

  dropzone.addEventListener('click', () => fileInput.click());
  dropzone.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fileInput.click(); }
  });
  ['dragenter', 'dragover'].forEach((evt) =>
    dropzone.addEventListener(evt, (e) => { e.preventDefault(); dropzone.classList.add('is-over'); })
  );
  ['dragleave', 'drop'].forEach((evt) =>
    dropzone.addEventListener(evt, (e) => { e.preventDefault(); dropzone.classList.remove('is-over'); })
  );
  dropzone.addEventListener('drop', (e) => {
    const file = e.dataTransfer?.files?.[0];
    if (file) handleFile(file);
  });
  fileInput.addEventListener('change', () => {
    const file = fileInput.files?.[0];
    if (file) handleFile(file);
  });

  function handleFile(file) {
    setStatus(`Selected: ${file.name} (${Math.max(1, Math.round(file.size / 1024))} KB) — demo uses the sample text.`);
    if (!ocrText.value.trim()) {
      ocrText.value = SAMPLE_TEXT;
      setStatus(`Selected: ${file.name} — sample text loaded for this front-end demo.`);
    }
    generateBtn.disabled = false;
  }

  $('#loadSample').addEventListener('click', () => {
    ocrText.value = SAMPLE_TEXT;
    setStatus('Sample discharge summary loaded.');
    ocrText.focus();
    ocrText.setSelectionRange(ocrText.value.length, ocrText.value.length);
  });

  const getStaffLang = () => (staffLangInputs.find((i) => i.checked)?.value) || 'hi';

  /* ------------------------------------------------------------
     Pipeline
     ------------------------------------------------------------ */
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  async function runPipeline() {
    pipelineItems.forEach((li) => li.classList.remove('is-running', 'is-done'));
    const stepMs = prefersReduced ? 180 : 850;
    for (const item of pipelineItems) {
      item.classList.add('is-running');
      await sleep(stepMs);
      item.classList.remove('is-running');
      item.classList.add('is-done');
    }
  }

  function randomToken(len = 10) {
    const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
    let out = '';
    if (window.crypto?.getRandomValues) {
      const buf = new Uint8Array(len);
      window.crypto.getRandomValues(buf);
      for (let i = 0; i < len; i++) out += chars[buf[i] % chars.length];
    } else {
      for (let i = 0; i < len; i++) out += chars[Math.floor(Math.random() * chars.length)];
    }
    return out;
  }

  function buildQrMockup(seed) {
    const grid = $('#qrGrid');
    const cells = Array.from({ length: 121 }, (_, i) => {
      const r = Math.floor(i / 11);
      const c = i % 11;
      const nearFinder = (R, C) => r >= R && r < R + 3 && c >= C && c < C + 3;
      if (nearFinder(0, 0) || nearFinder(0, 8) || nearFinder(8, 0)) {
        const localR = r % 8, localC = c % 8;
        return localR === 0 || localR === 2 || localC === 0 || localC === 2 || (localR === 1 && localC === 1);
      }
      return (seed.charCodeAt(i % seed.length) * (i + 7)) % 5 < 2;
    });
    grid.innerHTML = cells.map((on) => `<span class="${on ? 'on' : ''}"></span>`).join('');
  }

  function resetOutput(lang) {
    const token = randomToken();
    const url = `https://samajh.health/p/${token}?t=${lang}`;
    patientLink.textContent = url;
    buildQrMockup(token);
    output.hidden = false;
    /* Output comes only from the rule-based dictionary for this demo; no free-text model output. */
    output.dataset.lang = lang;
    return url;
  }

  let busy = false;
  generateBtn.addEventListener('click', async () => {
    if (busy) return;
    consentWarn.hidden = true;

    if (!ocrText.value.trim()) {
      consentWarn.textContent = 'Please add the extracted discharge text, or load the sample summary.';
      consentWarn.hidden = false;
      ocrText.focus();
      return;
    }
    if (!piiCheck.checked || !consentCheck.checked) {
      consentWarn.textContent = 'Please confirm both privacy and consent boxes before generating a patient guide.';
      consentWarn.hidden = false;
      (piiCheck.checked ? consentCheck : piiCheck).focus();
      return;
    }

    busy = true;
    generateBtn.disabled = true;
    generateBtn.setAttribute('aria-busy', 'true');
    output.hidden = true;

    await runPipeline();

    const lang = getStaffLang();
    resetOutput(lang);
    patientLang = lang;
    renderPatient();

    generateBtn.disabled = false;
    generateBtn.removeAttribute('aria-busy');
    busy = false;
    output.scrollIntoView({ behavior: prefersReduced ? 'auto' : 'smooth', block: 'nearest' });
  });

  [piiCheck, consentCheck, ocrText].forEach((el) => {
    el.addEventListener('input', () => { consentWarn.hidden = true; });
  });

  copyLink.addEventListener('click', async () => {
    const text = patientLink.textContent;
    try {
      await navigator.clipboard.writeText(text);
      copyLink.textContent = 'Copied';
    } catch {
      const range = document.createRange();
      range.selectNodeContents(patientLink);
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
      copyLink.textContent = 'Select & copy';
    }
    setTimeout(() => { copyLink.textContent = 'Copy'; }, 2200);
  });

  previewPatient.addEventListener('click', () => {
    activateTab('patient');
    $('#demo')?.scrollIntoView({ behavior: prefersReduced ? 'auto' : 'smooth', block: 'start' });
  });

  /* ------------------------------------------------------------
     Patient view
     ------------------------------------------------------------ */
  let patientLang = 'hi';
  const medList = $('#medList');
  const careCard = $('#careCard');
  const listenAll = $('#listenAll');
  const listenAllLabel = $('#listenAllLabel');
  const listenStatus = $('#listenStatus');
  const patientGreeting = $('#patientGreeting');
  const langButtons = $$('[data-patient-lang]');

  function renderPatient() {
    const data = CONTENT[patientLang];
    const langAttr = patientLang === 'hi' ? 'hi' : patientLang === 'gu' ? 'gu' : 'en';

    patientGreeting.textContent = data.greeting;
    patientGreeting.lang = langAttr;

    listenAllLabel.textContent = data.listenAll;
    listenAllLabel.lang = langAttr;

    medList.innerHTML = data.medicines.map((med, idx) => `
      <article class="med-card" lang="${langAttr}">
        <div class="med-card__head">
          <p class="med-card__name"><span class="med-card__pill-ico" aria-hidden="true">💊</span>${med.name}</p>
          <button class="med-card__speak" type="button" data-say-index="${idx}" aria-label="Listen to instructions for ${med.name}">
            <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M4 9v6h4l5 4V5L8 9H4z" fill="currentColor"/><path d="M16.5 8.5a5 5 0 010 7M19 6a8.5 8.5 0 010 12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
          </button>
        </div>
        <p class="med-card__text">${med.text}</p>
        <div class="tag-row">
          ${med.tags.map((t) => `<span class="vtag vtag--${t.cls}"><span aria-hidden="true">${t.icon}</span> ${t.label}</span>`).join('')}
        </div>
      </article>
    `).join('');

    careCard.innerHTML = `
      <div class="care-card__head">
        <h3 lang="${langAttr}"><span aria-hidden="true">📅</span> ${data.careTitle}</h3>
        <button class="med-card__speak" type="button" data-say-care aria-label="Listen to recovery and follow-up instructions">
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M4 9v6h4l5 4V5L8 9H4z" fill="currentColor"/><path d="M16.5 8.5a5 5 0 010 7M19 6a8.5 8.5 0 010 12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
        </button>
      </div>
      <p lang="${langAttr}">${data.care}</p>
    `;
    careCard.lang = langAttr;

    langButtons.forEach((b) => {
      b.classList.toggle('is-active', b.dataset.patientLang === patientLang);
      b.setAttribute('aria-pressed', String(b.dataset.patientLang === patientLang));
    });
  }

  langButtons.forEach((btn) => {
    btn.addEventListener('click', () => {
      patientLang = btn.dataset.patientLang;
      stopSpeaking();
      renderPatient();
    });
  });

  /* ------------------------------------------------------------
     Speech synthesis
     ------------------------------------------------------------ */
  const synthesis = window.speechSynthesis;
  let speakers = [];

  function voiceFor(langPrefix) {
    if (!synthesis) return null;
    const voices = synthesis.getVoices();
    return voices.find((v) => v.lang?.toLowerCase().startsWith(langPrefix)) || null;
  }

  function stopSpeaking() {
    if (synthesis) synthesis.cancel();
    speakers.forEach((el) => el.classList.remove('is-speaking'));
    speakers = [];
    listenAll.classList.remove('is-speaking');
    listenStatus.textContent = '';
  }

  function speak(text, lang) {
    if (!synthesis) {
      listenStatus.textContent = 'Voice playback is not supported in this browser.';
      return;
    }
    stopSpeaking();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = SPEECH_LANG[lang] || 'en-IN';
    utter.rate = SPEECH_RATE[lang] || 0.95;
    const voice = voiceFor((SPEECH_LANG[lang] || 'en').slice(0, 2));
    if (voice) utter.voice = voice;
    return utter;
  }

  function buildFullScript() {
    const data = CONTENT[patientLang];
    const parts = data.medicines.map((m) => m.text);
    parts.push(data.care);
    return parts.join('. ');
  }

  function setSpeakingStatus(lang) {
    const has = voiceFor((SPEECH_LANG[lang] || 'en').slice(0, 2));
    listenStatus.textContent = has
      ? 'Playing audio…'
      : 'Playing with the default voice — a regional voice pack may not be installed on this device.';
  }

  listenAll.addEventListener('click', () => {
    if (!synthesis) {
      listenStatus.textContent = 'Voice playback is not supported in this browser. Use Chrome, Edge or Safari.';
      return;
    }
    if (synthesis.speaking) { stopSpeaking(); return; }
    const utter = speak(buildFullScript(), patientLang);
    if (!utter) return;
    setSpeakingStatus(patientLang);
    listenAll.classList.add('is-speaking');
    utter.onend = stopSpeaking;
    utter.onerror = stopSpeaking;
    synthesis.speak(utter);
  });

  medList.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-say-index]');
    if (!btn) return;
    const idx = parseInt(btn.dataset.sayIndex, 10);
    const med = CONTENT[patientLang].medicines[idx];
    if (!med) return;
    const utter = speak(med.text, patientLang);
    if (!utter) return;
    setSpeakingStatus(patientLang);
    btn.classList.add('is-speaking');
    utter.onend = stopSpeaking;
    utter.onerror = stopSpeaking;
    synthesis.speak(utter);
  });

  careCard.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-say-care]');
    if (!btn) return;
    const utter = speak(CONTENT[patientLang].care, patientLang);
    if (!utter) return;
    setSpeakingStatus(patientLang);
    btn.classList.add('is-speaking');
    utter.onend = stopSpeaking;
    utter.onerror = stopSpeaking;
    synthesis.speak(utter);
  });

  /* Hero audio pill */
  $$('[data-say]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const utter = speak(btn.dataset.say, btn.dataset.lang || 'hi');
      if (!utter) return;
      synthesis.speak(utter);
    });
  });

  if (synthesis) {
    window.addEventListener('pagehide', () => synthesis.cancel());
  }

  /* ------------------------------------------------------------
     Initial render
     ------------------------------------------------------------ */
  renderPatient();
})();
