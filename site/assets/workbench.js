/* Verification Guide — UVM Technical Editorial Workbench Engine */
(function () {
  const ROOT = document.body.dataset.root || '';
  const LESSON_CODE = document.body.dataset.lesson || '';
  const TOTAL_LESSONS = Number(document.body.dataset.total || 32);

  /* ---------- Toast ---------- */
  let toastTimer = null;
  function showToast(msg) {
    let el = document.getElementById('wb-toast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'wb-toast';
      el.className = 'toast';
      document.body.appendChild(el);
    }
    el.textContent = msg;
    el.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove('show'), 1900);
  }
  window.WB_TOAST = showToast;

  /* ---------- Theme Toggle (Dark Warm Obsidian DEFAULT, Light Warm Paper) ---------- */
  const THEME_KEY = 'uvm_wb_theme';
  const themeBtn = document.getElementById('theme-toggle');
  const SUN_ICO = '<svg class="ico ico-sm" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>';
  const MOON_ICO = '<svg class="ico ico-sm" viewBox="0 0 24 24"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>';

  function applyTheme(t) {
    const mode = t === 'light' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', mode);
    if (themeBtn) {
      themeBtn.innerHTML = mode === 'dark' ? SUN_ICO : MOON_ICO;
      themeBtn.setAttribute('aria-label', mode === 'dark' ? 'Switch to light mode' : 'Switch to dark mode');
      themeBtn.setAttribute('title', mode === 'dark' ? 'Warm Paper (Light)' : 'Warm Obsidian (Dark)');
    }
    window.dispatchEvent(new CustomEvent('vg-theme-change', { detail: { theme: mode } }));
  }
  applyTheme(document.documentElement.getAttribute('data-theme') || 'dark');
  if (themeBtn) {
    themeBtn.addEventListener('click', () => {
      const next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      try { localStorage.setItem(THEME_KEY, next); } catch {}
      applyTheme(next);
      showToast(next === 'dark' ? 'Dark theme (Warm Obsidian)' : 'Light theme (Warm Paper)');
    });
  }

  /* ---------- 4-State Mastery Tracker (localStorage) ---------- */
  const MASTERY_KEY = 'uvm_wb_mastery_v1';
  const LAST_KEY = 'uvm_wb_last_lesson';
  const VALID_STATES = ['unseen', 'read', 'simulated', 'review'];

  function loadMastery() {
    try { return JSON.parse(localStorage.getItem(MASTERY_KEY) || '{}'); }
    catch { return {}; }
  }
  function saveMastery(map) {
    try { localStorage.setItem(MASTERY_KEY, JSON.stringify(map)); } catch {}
  }

  if (LESSON_CODE && LESSON_CODE !== 'dashboard' && LESSON_CODE !== 'preview') {
    try { localStorage.setItem(LAST_KEY, JSON.stringify({ code: LESSON_CODE, href: location.pathname, title: document.querySelector('.lesson-h1')?.textContent || LESSON_CODE })); } catch {}
  }

  function syncMasteryUI() {
    const map = loadMastery();
    let cntRead = 0, cntSim = 0, cntRev = 0, cntSeen = 0;

    document.querySelectorAll('.lesson-link[data-code]').forEach(a => {
      const st = VALID_STATES.includes(map[a.dataset.code]) ? map[a.dataset.code] : 'unseen';
      const dot = a.querySelector('.status-dot');
      if (dot) dot.setAttribute('data-s', st);
      a.setAttribute('data-state', st);
    });

    // Count across unique lessons in catalog if present
    const catalog = window.WB_LESSONS || [];
    const total = catalog.length || TOTAL_LESSONS;
    catalog.forEach(l => {
      const st = map[l.code] || 'unseen';
      if (st === 'read') { cntRead++; cntSeen++; }
      else if (st === 'simulated') { cntSim++; cntSeen++; }
      else if (st === 'review') { cntRev++; cntSeen++; }
    });

    const pct = total ? Math.round(((cntRead + cntSim) / total) * 100) : 0;
    const rf = document.getElementById('rail-progress-fill');
    const rt = document.getElementById('rail-progress-text');
    if (rf) rf.style.width = pct + '%';
    if (rt) rt.textContent = `${cntRead + cntSim}/${total} (${pct}%)`;

    // Per-stage mini progress bars & dashboard stage rows
    document.querySelectorAll('[data-stage-codes]').forEach(el => {
      const codes = (el.dataset.stageCodes || '').split(',').filter(Boolean);
      const done = codes.filter(c => map[c] === 'read' || map[c] === 'simulated').length;
      if (el.classList.contains('stage-mini-fill')) {
        el.style.width = (codes.length ? Math.round((done / codes.length) * 100) : 0) + '%';
      } else {
        el.innerHTML = `<strong>${done}/${codes.length}</strong> done`;
      }
    });

    // Dashboard ledger counters
    const setTxt = (id, v) => { const e = document.getElementById(id); if (e) e.textContent = String(v); };
    setTxt('stat-total', total);
    setTxt('stat-unseen', Math.max(0, total - cntSeen));
    setTxt('stat-read', cntRead);
    setTxt('stat-sim', cntSim);
    setTxt('stat-review', cntRev);

    // Dashboard Continue Where You Left Off
    const contWrap = document.getElementById('continue-card');
    if (contWrap) {
      try {
        const last = JSON.parse(localStorage.getItem(LAST_KEY) || 'null');
        if (last && last.code) {
          const match = catalog.find(l => l.code === last.code);
          if (match) {
            document.getElementById('continue-title').textContent = `${match.code} — ${match.title}`;
            document.getElementById('continue-desc').textContent = match.summary || 'Pick up where you stopped.';
            document.getElementById('continue-link').setAttribute('href', ROOT + match.path);
          }
        }
      } catch {}
    }

    // Dashboard Needs Review Queue
    const revList = document.getElementById('review-queue-list');
    if (revList) {
      const revItems = catalog.filter(l => map[l.code] === 'review');
      if (!revItems.length) {
        revList.innerHTML = '<li class="review-empty">No lessons flagged for review. Mark any tricky topic as <strong>Needs Review</strong> inside its header.</li>';
      } else {
        revList.innerHTML = revItems.slice(0, 6).map(l => `<li><a href="${ROOT}${l.path}"><span>${l.title}</span><span class="l-code">${l.code}</span></a></li>`).join('');
      }
    }

    // Lesson header status dropdown
    const sel = document.getElementById('lesson-status-select');
    if (sel && LESSON_CODE) {
      const cur = VALID_STATES.includes(map[LESSON_CODE]) ? map[LESSON_CODE] : 'unseen';
      sel.value = cur;
      sel.setAttribute('data-state', cur);
    }
  }
  syncMasteryUI();

  const statusSel = document.getElementById('lesson-status-select');
  if (statusSel && LESSON_CODE) {
    statusSel.addEventListener('change', () => {
      const map = loadMastery();
      const val = statusSel.value;
      if (val === 'unseen') delete map[LESSON_CODE];
      else map[LESSON_CODE] = val;
      saveMastery(map);
      syncMasteryUI();
      const labels = { unseen: 'Reset to Unseen', read: 'Marked Read', simulated: 'Marked Simulated', review: 'Flagged Needs Review' };
      showToast(labels[val] || 'Updated status');
    });
  }

  /* ---------- Left/Right Collapsible Rails & Mobile Drawer ---------- */
  const shell = document.getElementById('wb-shell');
  const leftBtn = document.getElementById('toggle-left-rail');
  const rightBtn = document.getElementById('toggle-right-rail');
  const mobileBtn = document.getElementById('mobile-menu-btn');
  const leftRail = document.getElementById('left-rail');
  const scrim = document.getElementById('mobile-scrim');

  if (leftBtn && shell) {
    leftBtn.addEventListener('click', () => {
      shell.classList.toggle('left-collapsed');
      leftBtn.classList.toggle('is-active', shell.classList.contains('left-collapsed'));
    });
  }
  if (rightBtn && shell) {
    rightBtn.addEventListener('click', () => {
      shell.classList.toggle('right-collapsed');
      rightBtn.classList.toggle('is-active', shell.classList.contains('right-collapsed'));
    });
  }
  function setMobileRail(open) {
    if (!leftRail) return;
    leftRail.classList.toggle('open', open);
    if (open) leftRail.scrollTop = 0;
    if (scrim) scrim.classList.toggle('open', open);
  }
  if (mobileBtn) mobileBtn.addEventListener('click', () => setMobileRail(!leftRail.classList.contains('open')));
  if (scrim) scrim.addEventListener('click', () => setMobileRail(false));

  // Stage accordions
  document.querySelectorAll('.stage-acc-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const acc = btn.closest('.stage-acc');
      acc.classList.toggle('open');
      btn.setAttribute('aria-expanded', String(acc.classList.contains('open')));
    });
  });

  // Needs Review quick filter in left rail
  const revFilterBtn = document.getElementById('filter-review-btn');
  if (revFilterBtn) {
    revFilterBtn.addEventListener('click', () => {
      const on = revFilterBtn.classList.toggle('active');
      document.querySelectorAll('.lesson-link[data-code]').forEach(a => {
        const show = !on || a.getAttribute('data-state') === 'review';
        a.classList.toggle('hidden-by-filter', !show);
      });
      if (on) {
        document.querySelectorAll('.stage-acc').forEach(acc => {
          const anyVis = acc.querySelector('.lesson-link:not(.hidden-by-filter)');
          if (anyVis) acc.classList.add('open');
        });
      }
      showToast(on ? 'Filtering: Needs Review' : 'Showing all lessons');
    });
  }

  /* ---------- Reading Progress Bar ---------- */
  const bar = document.getElementById('read-progress');
  function updateProgress() {
    if (!bar) return;
    const st = window.scrollY || document.documentElement.scrollTop;
    const dh = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
    bar.style.transform = `scaleX(${Math.min(1, Math.max(0, st / dh))})`;
  }
  window.addEventListener('scroll', updateProgress, { passive: true });
  updateProgress();

  /* ---------- Scroll-Spy TOC ---------- */
  const tocLinks = [...document.querySelectorAll('.toc-list a')];
  if (tocLinks.length && 'IntersectionObserver' in window) {
    const targets = tocLinks.map(a => document.getElementById(a.getAttribute('href').slice(1))).filter(Boolean);
    const spy = new IntersectionObserver(entries => {
      entries.forEach(en => {
        if (en.isIntersecting) {
          tocLinks.forEach(a => a.classList.toggle('active', a.getAttribute('href') === '#' + en.target.id));
        }
      });
    }, { rootMargin: '-68px 0px -70% 0px', threshold: 0.05 });
    targets.forEach(t => spy.observe(t));
  }

  /* ---------- Copy Code Buttons ---------- */
  const ICO_COPY = '<svg class="ico ico-xs" viewBox="0 0 24 24"><rect x="9" y="9" width="13" height="13" rx="1.5"/><path d="M5 15H4a1.5 1.5 0 0 1-1.5-1.5V4A1.5 1.5 0 0 1 4 2.5h9.5A1.5 1.5 0 0 1 15 4v1"/></svg>';
  const ICO_CHK = '<svg class="ico ico-xs" viewBox="0 0 24 24"><polyline points="20 6 9 17 4 12"/></svg>';
  document.querySelectorAll('.copy-btn').forEach(btn => {
    btn.addEventListener('click', async () => {
      const card = btn.closest('.code-card');
      const lines = card ? [...card.querySelectorAll('.code-text')] : [];
      const txt = lines.length ? lines.map(l => l.textContent).join('\n') : (card?.querySelector('pre')?.innerText || '');
      try { await navigator.clipboard.writeText(txt); } catch {}
      btn.classList.add('copied');
      btn.innerHTML = ICO_CHK;
      showToast('Code copied');
      setTimeout(() => {
        btn.classList.remove('copied');
        btn.innerHTML = ICO_COPY;
      }, 1500);
    });
  });

  /* ---------- Tool 1: Plain SV vs. UVM Diff Switcher ---------- */
  document.querySelectorAll('.sv-diff').forEach(diff => {
    const modeBtns = diff.querySelectorAll('.seg-btn[data-mode]');
    modeBtns.forEach(b => {
      b.addEventListener('click', () => {
        modeBtns.forEach(x => x.classList.remove('active'));
        b.classList.add('active');
        diff.setAttribute('data-mode', b.dataset.mode);
      });
    });
    // Callout highlight sync
    diff.querySelectorAll('.diff-note-btn').forEach(nb => {
      nb.addEventListener('click', () => {
        const active = nb.classList.toggle('active');
        const svLines = (nb.dataset.svLines || '').split(',').map(Number).filter(Boolean);
        const uvmLines = (nb.dataset.uvmLines || '').split(',').map(Number).filter(Boolean);
        diff.querySelectorAll('.diff-note-btn').forEach(o => { if (o !== nb) o.classList.remove('active'); });
        diff.querySelectorAll('.code-line').forEach(ln => ln.classList.remove('focus'));
        if (active) {
          diff.querySelectorAll('.diff-pane-sv .code-line').forEach((el, i) => { if (svLines.includes(i + 1)) el.classList.add('focus'); });
          diff.querySelectorAll('.diff-pane-uvm .code-line').forEach((el, i) => { if (uvmLines.includes(i + 1)) el.classList.add('focus'); });
        }
      });
    });
  });

  /* ---------- Tool 2: Interactive Phase & Handshake Execution Stepper ---------- */
  document.querySelectorAll('.stepper').forEach(st => {
    const raw = st.querySelector('.stepper-data');
    if (!raw) return;
    let steps = [];
    try { steps = JSON.parse(raw.textContent); } catch { return; }
    if (!steps.length) return;

    let idx = 0;
    let timer = null;
    const prevBtn = st.querySelector('[data-st="prev"]');
    const nextBtn = st.querySelector('[data-st="next"]');
    const autoBtn = st.querySelector('[data-st="auto"]');
    const countEl = st.querySelector('.stepper-count');
    const expEl = st.querySelector('.stepper-explain');
    const logEl = st.querySelector('.trace-log');

    function render() {
      const s = steps[idx];
      if (countEl) countEl.textContent = `${idx + 1} / ${steps.length}`;
      if (expEl) expEl.innerHTML = `<strong>${s.label}</strong>${s.desc}`;
      st.querySelectorAll('.st-node').forEach(n => n.classList.toggle('active', (s.nodes || []).includes(n.dataset.node)));
      st.querySelectorAll('.st-wire').forEach(w => w.classList.toggle('active', (s.wires || []).includes(w.dataset.wire)));
      if (logEl) {
        logEl.innerHTML = steps.map((item, i) => {
          const cls = i === idx ? 'active' : (i < idx ? 'done' : '');
          return `<li class="${cls}">${item.log}</li>`;
        }).join('');
        const curLi = logEl.querySelector('li.active');
        if (curLi) curLi.scrollIntoView({ block: 'nearest' });
      }
      if (prevBtn) prevBtn.disabled = idx === 0;
      if (nextBtn) nextBtn.disabled = idx === steps.length - 1;
    }

    function stopAuto() {
      clearInterval(timer);
      timer = null;
      if (autoBtn) autoBtn.textContent = 'Auto';
    }

    if (prevBtn) prevBtn.addEventListener('click', () => { stopAuto(); if (idx > 0) { idx--; render(); } });
    if (nextBtn) nextBtn.addEventListener('click', () => { stopAuto(); if (idx < steps.length - 1) { idx++; render(); } });
    if (autoBtn) {
      autoBtn.addEventListener('click', () => {
        if (timer) { stopAuto(); return; }
        autoBtn.textContent = 'Pause';
        timer = setInterval(() => {
          if (idx < steps.length - 1) { idx++; render(); }
          else stopAuto();
        }, 1450);
      });
    }
    st.addEventListener('keydown', e => {
      if (e.key === 'ArrowRight') { stopAuto(); if (idx < steps.length - 1) { idx++; render(); } }
      else if (e.key === 'ArrowLeft') { stopAuto(); if (idx > 0) { idx--; render(); } }
    });
    render();
  });

  /* ---------- Tool 3: 3-Level Depth Switcher ---------- */
  document.querySelectorAll('.depth-box').forEach(box => {
    const tabs = box.querySelectorAll('.depth-tab');
    const panels = box.querySelectorAll('.depth-panel');
    tabs.forEach(t => {
      t.addEventListener('click', () => {
        const lvl = t.dataset.lvl;
        tabs.forEach(x => x.classList.toggle('active', x === t));
        panels.forEach(p => p.classList.toggle('active', p.dataset.lvl === lvl));
      });
    });
  });

  /* ---------- Tool 5: DUT Evolution Diff Drawer ---------- */
  const evoDrawer = document.getElementById('evo-drawer');
  const evoBack = document.getElementById('evo-backdrop');
  const evoClose = document.getElementById('evo-close');
  const evoStagesEl = document.getElementById('evo-stages');
  const evoTreeEl = document.getElementById('evo-tree');
  const evoViewEl = document.getElementById('evo-diff-view');
  let evoData = null;
  let evoStageIdx = 0;

  function esc(s) {
    return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }

  function renderEvoStage(si) {
    if (!evoData || !evoData.stages[si]) return;
    evoStageIdx = si;
    const st = evoData.stages[si];
    evoStagesEl.querySelectorAll('.evo-stage-btn').forEach((b, i) => b.classList.toggle('active', i === si));
    evoTreeEl.innerHTML = st.files.map((f, fi) => `
      <button class="evo-file ${fi === 0 ? 'active' : ''}" data-fi="${fi}" type="button">
        <span>${esc(f.path)}</span>
        <span class="f-badge ${f.status}">${f.status === 'add' ? 'NEW' : (f.status === 'mod' ? 'MOD' : '—')}</span>
      </button>`).join('');
    const showFile = fi => {
      const f = st.files[fi];
      evoTreeEl.querySelectorAll('.evo-file').forEach((b, i) => b.classList.toggle('active', i === fi));
      const lines = f.snippet.split('\n').map(ln => {
        if (ln.startsWith('+ ')) return `<div style="color:var(--ok);background:var(--ok-soft);padding:0 6px">${esc(ln)}</div>`;
        if (ln.startsWith('- ')) return `<div style="color:var(--err);background:var(--err-soft);padding:0 6px">${esc(ln)}</div>`;
        return `<div style="padding:0 6px">${esc(ln) || ' '}</div>`;
      }).join('');
      evoViewEl.innerHTML = `<div class="evo-note"><strong>Stage ${st.num}: ${esc(st.summary)}</strong></div>${lines}`;
    };
    evoTreeEl.querySelectorAll('.evo-file').forEach(b => b.addEventListener('click', () => showFile(Number(b.dataset.fi))));
    if (st.files.length) showFile(0);
  }

  async function openEvoDrawer() {
    if (!evoDrawer) return;
    evoDrawer.classList.add('open');
    if (evoBack) evoBack.classList.add('open');
    if (!evoData) {
      evoData = window.WB_DUT_EVOLUTION || null;
      if (!evoData) {
        try {
          const r = await fetch(`${ROOT}assets/dut-evolution.json`);
          evoData = await r.json();
        } catch {
          evoViewEl.innerHTML = '<div class="evo-note">DUT evolution snapshots populate in Phase 3 &amp; Phase 4.</div>';
          return;
        }
      }
      evoStagesEl.innerHTML = evoData.stages.map((s, i) => `<button class="evo-stage-btn" data-si="${i}" type="button">Stage ${s.num}</button>`).join('');
      evoStagesEl.querySelectorAll('.evo-stage-btn').forEach(b => b.addEventListener('click', () => renderEvoStage(Number(b.dataset.si))));
    }
    const curStageMatch = (LESSON_CODE || '').slice(0, 2);
    const idxMatch = evoData.stages.findIndex(s => s.num === curStageMatch);
    renderEvoStage(idxMatch >= 0 ? idxMatch : evoStageIdx);
  }
  function closeEvoDrawer() {
    if (evoDrawer) evoDrawer.classList.remove('open');
    if (evoBack) evoBack.classList.remove('open');
  }
  document.querySelectorAll('[data-open-evo]').forEach(b => b.addEventListener('click', openEvoDrawer));
  if (evoClose) evoClose.addEventListener('click', closeEvoDrawer);
  if (evoBack) evoBack.addEventListener('click', closeEvoDrawer);

  /* ---------- Export / Copy Runnable Stage Bundle ---------- */
  document.querySelectorAll('[data-export-bundle]').forEach(btn => {
    btn.addEventListener('click', async () => {
      const stageId = btn.dataset.exportBundle;
      const real = (window.WB_STAGE_BUNDLES || {})[stageId];
      if (real && real.length) {
        const joined = real.map(f => `// ===== ${f.name} (${stageId}) =====\n${f.content}`).join('\n\n');
        try { await navigator.clipboard.writeText(joined); showToast(`Copied ${real.length} verified files (${stageId})`); }
        catch { showToast('Clipboard unavailable'); }
        return;
      }
      showToast('Runnable bundle arrives in Phase 4');
    });
  });

  /* ---------- Tool 7: Command Palette (Ctrl+K / Cmd+K) ---------- */
  const modal = document.getElementById('search-modal');
  const input = document.getElementById('search-input');
  const resultsEl = document.getElementById('search-results');
  const closeEsc = document.getElementById('search-esc');
  let selIdx = 0;

  function highlight(text, terms) {
    let out = esc(text);
    terms.forEach(t => {
      if (t.length < 2) return;
      const re = new RegExp(`(${t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'ig');
      out = out.replace(re, '<mark>$1</mark>');
    });
    return out;
  }

  function renderSearch(q) {
    const data = window.WB_SEARCH_INDEX || [];
    const terms = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
    let hits;
    if (!terms.length) {
      hits = data.slice(0, 12);
    } else {
      const scored = [];
      for (const item of data) {
        const hay = `${item.title} ${item.stage} ${item.tags || ''} ${item.covers || ''} ${item.snippet || ''}`.toLowerCase();
        let score = 0, ok = true;
        for (const t of terms) {
          let hit = false;
          if (item.title.toLowerCase().includes(t)) { score += 12; hit = true; }
          if ((item.tags || '').toLowerCase().includes(t)) { score += 6; hit = true; }
          if ((item.covers || '').toLowerCase().includes(t)) { score += 5; hit = true; }
          if (hay.includes(t)) { score += 2; hit = true; }
          if (!hit) { ok = false; break; }
        }
        if (ok) scored.push({ ...item, score });
      }
      scored.sort((a, b) => b.score - a.score);
      hits = scored.slice(0, 20);
    }
    selIdx = 0;
    if (!hits.length) {
      resultsEl.innerHTML = `<div class="search-empty">No lessons, tags, or debug labs match "<strong>${esc(q)}</strong>".</div>`;
      return;
    }
    resultsEl.innerHTML = hits.map((h, i) => `
      <a class="search-hit ${i === 0 ? 'selected' : ''}" href="${ROOT}${h.path}">
        <div class="search-hit-top">
          <span class="search-hit-title">${terms.length ? highlight(h.title, terms) : esc(h.title)}</span>
          <span class="search-hit-cat">${esc(h.kind || h.stage)}</span>
        </div>
        <div class="search-hit-snip">${terms.length ? highlight(h.snippet, terms) : esc(h.snippet)}</div>
      </a>`).join('');
  }

  function openSearch() {
    if (!modal) return;
    modal.classList.add('open');
    renderSearch(input.value);
    setTimeout(() => input.focus(), 30);
  }
  function closeSearch() { if (modal) modal.classList.remove('open'); }

  document.querySelectorAll('[data-open-search]').forEach(el => el.addEventListener('click', openSearch));
  if (closeEsc) closeEsc.addEventListener('click', closeSearch);
  if (modal) modal.addEventListener('click', e => { if (e.target === modal) closeSearch(); });
  if (input) {
    input.addEventListener('input', () => renderSearch(input.value));
    input.addEventListener('keydown', e => {
      const items = [...resultsEl.querySelectorAll('.search-hit')];
      if (!items.length) return;
      if (e.key === 'ArrowDown') { e.preventDefault(); selIdx = (selIdx + 1) % items.length; }
      else if (e.key === 'ArrowUp') { e.preventDefault(); selIdx = (selIdx - 1 + items.length) % items.length; }
      else if (e.key === 'Enter') { e.preventDefault(); if (items[selIdx]) location.href = items[selIdx].getAttribute('href'); return; }
      else return;
      items.forEach((h, i) => h.classList.toggle('selected', i === selIdx));
      items[selIdx].scrollIntoView({ block: 'nearest' });
    });
  }

  /* ---------- Global Keyboard Shortcuts (Ctrl+K, [, ], Alt+Left/Right, Esc) ---------- */
  document.addEventListener('keydown', e => {
    const ae = document.activeElement;
    const typing = ae && (['INPUT', 'TEXTAREA', 'SELECT'].includes(ae.tagName) || ae.isContentEditable);

    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      if (modal && modal.classList.contains('open')) closeSearch(); else openSearch();
      return;
    }
    if (e.key === 'Escape') {
      if (modal && modal.classList.contains('open')) { closeSearch(); return; }
      if (evoDrawer && evoDrawer.classList.contains('open')) { closeEvoDrawer(); return; }
      if (leftRail && leftRail.classList.contains('open')) { setMobileRail(false); return; }
    }
    if (typing) return;
    if (e.key === '[' || (e.altKey && e.key === 'ArrowLeft')) {
      const p = document.querySelector('.pager-card.prev');
      if (p) location.href = p.href;
    } else if (e.key === ']' || (e.altKey && e.key === 'ArrowRight')) {
      const n = document.querySelector('.pager-card.next');
      if (n) location.href = n.href;
    }
  });
})();
