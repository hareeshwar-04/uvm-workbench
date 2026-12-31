/* Local Vivado XSIM Interactive Workbench — Technical Editorial Workbench UI */
(function () {
  const PAGE_ID = document.body.dataset.lesson || 'dashboard';
  const STORAGE_KEY = `wb_vivado_ws_${PAGE_ID}`;

  const ICO_PLAY = '<svg class="ico ico-xs" viewBox="0 0 24 24"><polygon points="6 4 20 12 6 20 6 4"/></svg>';
  const ICO_STOP = '<svg class="ico ico-xs" viewBox="0 0 24 24"><rect x="6" y="6" width="12" height="12" rx="1"/></svg>';
  const ICO_MAX = '<svg class="ico ico-xs" viewBox="0 0 24 24"><polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/><line x1="21" y1="3" x2="14" y2="10"/><line x1="3" y1="21" x2="10" y2="14"/></svg>';
  const ICO_X = '<svg class="ico ico-xs" viewBox="0 0 24 24"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>';
  const ICO_EXT = '<svg class="ico ico-xs" viewBox="0 0 24 24"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>';

  const SV_KW = new Set([
    'module','endmodule','class','endclass','extends','implements','virtual','function','endfunction',
    'task','endtask','package','endpackage','import','export','typedef','enum','struct','union','packed',
    'if','else','for','foreach','while','do','repeat','forever','case','casez','casex','endcase','default',
    'begin','end','return','break','continue','fork','join','join_any','join_none','disable','wait',
    'initial','always','always_ff','always_comb','always_latch','assign','interface','endinterface',
    'modport','clocking','endclocking','property','endproperty','sequence','endsequence','assert',
    'cover','assume','restrict','program','endprogram','generate','endgenerate','genvar','parameter',
    'localparam','extern','static','automatic','protected','local','const','rand','randc','constraint',
    'with','inside','solve','before','new','super','this','null','void','input','output','inout','ref',
    'posedge','negedge','edge','and','or','not','xor','include','define','ifdef','ifndef','endif','undef',
    'timescale','covergroup','endgroup','coverpoint','cross','bins','illegal_bins','ignore_bins'
  ]);
  const SV_TYPES = new Set([
    'bit','byte','shortint','int','longint','integer','time','realtime','real','shortreal','logic','reg',
    'wire','tri','string','chandle','event','semaphore','mailbox','process'
  ]);
  const TOK_RE = /(\/\/[^\n]*|\/\*[\s\S]*?\*\/)|("(?:\\.|[^"\\])*")|(`[A-Za-z_]\w*)|(\$[A-Za-z_]\w*)|(\b\d+'[bBhHdDoO][0-9a-fA-F_xXzZ]+\b|\b\d+(?:\.\d+)?\b)|(::|->|<=|>=|==|!=|===|!==|&&|\|\||[=#@])|(\b[A-Za-z_]\w*\b)/g;

  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const toast = msg => window.WB_TOAST ? window.WB_TOAST(msg) : null;

  function highlightSV(code) {
    let out = '', last = 0, m;
    const len = code.length;
    TOK_RE.lastIndex = 0;
    while ((m = TOK_RE.exec(code)) !== null) {
      if (m.index > last) out += esc(code.slice(last, m.index));
      const tok = m[0];
      if (m[1]) out += `<span class="tok-cmt">${esc(tok)}</span>`;
      else if (m[2]) out += `<span class="tok-str">${esc(tok)}</span>`;
      else if (m[3]) out += `<span class="tok-macro">${esc(tok)}</span>`;
      else if (m[4]) out += `<span class="tok-sys">${esc(tok)}</span>`;
      else if (m[5]) out += `<span class="tok-num">${esc(tok)}</span>`;
      else if (m[6]) out += `<span class="tok-op">${esc(tok)}</span>`;
      else if (m[7]) {
        if (SV_KW.has(tok)) out += `<span class="tok-kw">${esc(tok)}</span>`;
        else if (tok.startsWith('UVM_') || (tok.length >= 3 && tok === tok.toUpperCase() && tok.includes('_')))
          out += `<span class="tok-const">${esc(tok)}</span>`;
        else if (SV_TYPES.has(tok) || tok.startsWith('uvm_'))
          out += `<span class="tok-type">${esc(tok)}</span>`;
        else {
          let j = m.index + tok.length;
          while (j < len && (code[j] === ' ' || code[j] === '\t')) j++;
          out += j < len && code[j] === '(' ? `<span class="tok-fn">${esc(tok)}</span>` : esc(tok);
        }
      }
      last = m.index + tok.length;
    }
    if (last < len) out += esc(code.slice(last));
    return out + (code.endsWith('\n') ? ' ' : '');
  }

  const extractCardCode = card => {
    const lines = [...card.querySelectorAll('.code-text')];
    return lines.length ? lines.map(l => l.textContent).join('\n') : (card.querySelector('pre')?.innerText || '');
  };

  function guessFilename(card, code, idx) {
    const fn = card.querySelector('.code-file')?.textContent?.trim();
    if (fn && /\.(sv|svh|v|vh)$/i.test(fn)) return fn;
    const mm = code.match(/\bmodule\s+([A-Za-z_]\w*)/);
    if (mm) return `${mm[1]}.sv`;
    const pm = code.match(/\bpackage\s+([A-Za-z_]\w*)/);
    if (pm) return `${pm[1]}.sv`;
    const cm = code.match(/\bclass\s+([A-Za-z_]\w*)/);
    if (cm) return `${cm[1]}.sv`;
    return `snippet_${idx + 1}.sv`;
  }

  function detectTops(files) {
    const found = [];
    for (const f of files) {
      const clean = f.content.replace(/\/\/[^\n]*|\/\*[\s\S]*?\*\//g, '');
      const re = /\bmodule\s+([A-Za-z_]\w*)\b/g;
      let m;
      while ((m = re.exec(clean)) !== null) {
        if (!found.includes(m[1])) found.push(m[1]);
      }
    }
    return found.sort((a, b) => {
      const s = x => ['tbench_top', 'tb_top', 'top', 'tb'].includes(x.toLowerCase()) ? 0 : (x.toLowerCase().includes('tb') ? 1 : 2);
      return s(a) - s(b);
    });
  }

  let state = { files: [], activeIdx: 0, top: '', uvmTest: '', originalFiles: [], lastSimId: '', diagnostics: [], running: false, waveZoom: 1, lastVcdData: null };
  const saveWs = () => { try { localStorage.setItem(STORAGE_KEY, JSON.stringify({ files: state.files, activeIdx: state.activeIdx, top: state.top, uvmTest: state.uvmTest })); } catch {} };

  const drawer = document.createElement('section');
  drawer.id = 'vivado-drawer';
  drawer.className = 'vw-drawer';
  drawer.setAttribute('aria-label', 'Vivado XSIM Lab');
  drawer.innerHTML = `
    <div class="vw-resize-handle" id="vw-resize"></div>
    <div class="vw-header">
      <div class="vw-title-wrap">
        <span class="vw-badge" id="vw-status-badge"><span class="vw-status-dot"></span><span id="vw-status-text">Checking Vivado...</span></span>
        <span class="vw-title">XSIM Lab</span>
        <span class="vw-hint">Local simulation · <code>Ctrl+Enter</code></span>
      </div>
      <div class="vw-header-actions">
        <button class="vw-btn" id="vw-combine-btn" type="button">Combine Page</button>
        <button class="vw-btn" id="vw-wrap-btn" type="button">Wrap Harness</button>
        <button class="vw-btn" id="vw-reset-btn" type="button">Reset</button>
        <button class="vw-btn vw-btn-icon" id="vw-max-btn" type="button" aria-label="Toggle fullscreen">${ICO_MAX}</button>
        <button class="vw-btn vw-btn-icon" id="vw-close-btn" type="button" aria-label="Close workbench">${ICO_X}</button>
      </div>
    </div>
    <div class="vw-controls">
      <div class="vw-field"><label for="vw-top-select">Top</label><select id="vw-top-select"><option value="">auto</option></select></div>
      <div class="vw-field"><label for="vw-test-input">+UVM_TESTNAME</label><input id="vw-test-input" type="text" placeholder="optional" spellcheck="false" /></div>
      <label class="vw-check"><input id="vw-relnotes-chk" type="checkbox" checked /> Hide relnotes</label>
      <label class="vw-check"><input id="vw-autouvm-chk" type="checkbox" checked /> Auto UVM prelude</label>
      <div class="vw-controls-spacer"></div>
      <button class="vw-btn" id="vw-gui-btn" type="button" disabled>${ICO_EXT}<span>Vivado GUI</span></button>
      <button class="vw-btn vw-btn-stop" id="vw-stop-btn" type="button" hidden>${ICO_STOP}<span>Stop</span></button>
      <button class="vw-btn vw-btn-run" id="vw-run-btn" type="button">${ICO_PLAY}<span>Run in Vivado</span></button>
    </div>
    <div class="vw-body">
      <div class="vw-pane vw-editor-pane">
        <div class="vw-tabs" id="vw-file-tabs"></div>
        <div class="vw-editor-shell">
          <div class="vw-gutter" id="vw-gutter"></div>
          <div class="vw-code-stage">
            <div class="vw-error-highlights" id="vw-err-lines"></div>
            <pre class="vw-highlight" aria-hidden="true"><code id="vw-highlight-code"></code></pre>
            <textarea class="vw-textarea" id="vw-textarea" spellcheck="false" autocapitalize="off" autocomplete="off" autocorrect="off" aria-label="SystemVerilog editor"></textarea>
          </div>
        </div>
      </div>
      <div class="vw-pane vw-output-pane">
        <div class="vw-out-tabs">
          <button class="vw-out-tab active" data-out="log" type="button">Console</button>
          <button class="vw-out-tab" data-out="diag" type="button">Diagnostics <span class="vw-pill-cnt" id="vw-diag-cnt">0</span></button>
          <button class="vw-out-tab" data-out="wave" type="button">Waveforms</button>
          <div class="vw-out-summary" id="vw-summary"></div>
        </div>
        <div class="vw-out-content active" id="vw-out-log"><div class="vw-log-empty">Click <strong>Run in Vivado</strong> (<code>Ctrl+Enter</code>) to execute <code>xvlog -sv -L uvm</code>, <code>xelab -L uvm</code>, and <code>xsim</code> locally.</div></div>
        <div class="vw-out-content" id="vw-out-diag"><div class="vw-log-empty">No errors or warnings yet.</div></div>
        <div class="vw-out-content" id="vw-out-wave">
          <div class="vw-wave-toolbar">
            <button class="vw-btn" id="vw-wave-out" type="button">Zoom −</button>
            <button class="vw-btn" id="vw-wave-in" type="button">Zoom +</button>
            <span class="vw-wave-info" id="vw-wave-info">No VCD waveform generated yet</span>
          </div>
          <div class="vw-wave-stage" id="vw-wave-stage"><div class="vw-log-empty">Add <code>$dumpfile("dump.vcd"); $dumpvars(0, tb);</code> to inspect digital waves here, or click <strong>Vivado GUI</strong>.</div></div>
        </div>
      </div>
    </div>
  `;
  document.body.appendChild(drawer);

  const $ = id => document.getElementById(id);
  const textarea = $('vw-textarea'), hlCode = $('vw-highlight-code'), gutter = $('vw-gutter'), errLinesEl = $('vw-err-lines');
  const tabsEl = $('vw-file-tabs'), topSelect = $('vw-top-select'), testInput = $('vw-test-input');
  const relnotesChk = $('vw-relnotes-chk'), autoUvmChk = $('vw-autouvm-chk');
  const runBtn = $('vw-run-btn'), stopBtn = $('vw-stop-btn'), guiBtn = $('vw-gui-btn');
  const outLog = $('vw-out-log'), outDiag = $('vw-out-diag'), diagCnt = $('vw-diag-cnt'), summaryEl = $('vw-summary');
  const waveStage = $('vw-wave-stage'), waveInfo = $('vw-wave-info');

  function renderEditor() {
    const active = state.files[state.activeIdx];
    const code = active ? active.content : '';
    if (textarea.value !== code) textarea.value = code;
    hlCode.innerHTML = highlightSV(code);
    const lc = Math.max(1, code.split('\n').length);
    const activeName = active ? active.name.toLowerCase() : '';
    const errSet = new Set(state.diagnostics.filter(d => d.line > 0 && (!d.file || d.file.toLowerCase() === activeName)).map(d => d.line));
    let gh = '', eh = '';
    for (let i = 1; i <= lc; i++) {
      gh += `<div class="${errSet.has(i) ? 'vw-ln err' : 'vw-ln'}">${i}</div>`;
      if (errSet.has(i)) eh += `<div class="vw-err-bar" style="top:${(i - 1) * 20.8 + 12}px"></div>`;
    }
    gutter.innerHTML = gh;
    errLinesEl.innerHTML = eh;
  }

  function renderTabs() {
    tabsEl.innerHTML = state.files.map((f, i) => `
      <div class="vw-tab ${i === state.activeIdx ? 'active' : ''}" data-idx="${i}">
        <span>${esc(f.name)}</span>
        ${state.files.length > 1 ? `<button class="vw-tab-del" data-del="${i}" type="button" aria-label="Remove">${ICO_X}</button>` : ''}
      </div>`).join('') + `<button class="vw-tab-add" id="vw-add-file" type="button">+ File</button>`;
    tabsEl.querySelectorAll('.vw-tab').forEach(el => {
      const i = Number(el.dataset.idx);
      el.addEventListener('click', e => { if (e.target.closest('.vw-tab-del')) return; state.activeIdx = i; renderTabs(); renderEditor(); saveWs(); });
    });
    tabsEl.querySelectorAll('.vw-tab-del').forEach(b => b.addEventListener('click', e => {
      e.stopPropagation(); state.files.splice(Number(b.dataset.del), 1); state.activeIdx = Math.min(state.activeIdx, state.files.length - 1);
      refreshTops(); renderTabs(); renderEditor(); saveWs();
    }));
    const add = $('vw-add-file');
    if (add) add.addEventListener('click', () => {
      const n = prompt('New file name:', `file_${state.files.length + 1}.sv`);
      if (!n || !n.trim()) return;
      let clean = n.trim().replace(/[^A-Za-z0-9_.\-]/g, '_');
      if (!/\.(sv|svh|v|vh)$/i.test(clean)) clean += '.sv';
      state.files.push({ name: clean, content: `// ${clean}\n` }); state.activeIdx = state.files.length - 1;
      refreshTops(); renderTabs(); renderEditor(); saveWs();
    });
  }

  function refreshTops() {
    const tops = detectTops(state.files);
    const prev = state.top || topSelect.value;
    topSelect.innerHTML = tops.length ? tops.map(t => `<option value="${esc(t)}">${esc(t)}</option>`).join('') : '<option value="">no module</option>';
    state.top = (prev && tops.includes(prev)) ? prev : (tops[0] || '');
    topSelect.value = state.top;
  }

  textarea.addEventListener('input', () => {
    if (!state.files[state.activeIdx]) return;
    state.files[state.activeIdx].content = textarea.value;
    hlCode.innerHTML = highlightSV(textarea.value);
    if (gutter.children.length !== Math.max(1, textarea.value.split('\n').length)) renderEditor();
    refreshTops(); saveWs();
  });
  textarea.addEventListener('scroll', () => {
    hlCode.parentElement.scrollTop = textarea.scrollTop;
    hlCode.parentElement.scrollLeft = textarea.scrollLeft;
    gutter.scrollTop = textarea.scrollTop;
    errLinesEl.style.transform = `translateY(-${textarea.scrollTop}px)`;
  });
  textarea.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); runSimulation(); return; }
    if (e.key === 'Tab') {
      e.preventDefault();
      const s = textarea.selectionStart, en = textarea.selectionEnd;
      textarea.value = textarea.value.slice(0, s) + '  ' + textarea.value.slice(en);
      textarea.selectionStart = textarea.selectionEnd = s + 2;
      textarea.dispatchEvent(new Event('input'));
    }
  });

  const setOutTab = name => {
    drawer.querySelectorAll('.vw-out-tab').forEach(b => b.classList.toggle('active', b.dataset.out === name));
    ['log', 'diag', 'wave'].forEach(k => $(`vw-out-${k}`).classList.toggle('active', k === name));
  };
  drawer.querySelectorAll('.vw-out-tab').forEach(b => b.addEventListener('click', () => setOutTab(b.dataset.out)));

  function renderColoredLog(raw) {
    return '<div class="vw-log-lines">' + String(raw || '').split('\n').map(ln => {
      let cls = 'lg-plain';
      if (/^===.*===$/.test(ln)) cls = 'lg-stage';
      else if (/^UVM_(INFO|WARNING|ERROR|FATAL)\s*:\s*0\s*$/.test(ln)) cls = 'lg-info';
      else if (/^(UVM_FATAL\s+[^:\s]|FATAL:)/.test(ln)) cls = 'lg-fatal';
      else if (/^(UVM_ERROR\s+[^:\s]|ERROR:)/.test(ln)) cls = 'lg-err';
      else if (/^(UVM_WARNING\s+[^:\s]|WARNING:|CRITICAL WARNING:)/.test(ln)) cls = 'lg-warn';
      else if (/^UVM_INFO\b/.test(ln)) cls = 'lg-uvm';
      else if (/^INFO:/.test(ln)) cls = 'lg-info';
      else if (/^\$finish called/.test(ln)) cls = 'lg-ok';
      return `<div class="${cls}">${esc(ln) || ' '}</div>`;
    }).join('') + '</div>';
  }

  function renderDiagnostics(diags) {
    state.diagnostics = diags || [];
    diagCnt.textContent = String(state.diagnostics.length);
    if (!state.diagnostics.length) { outDiag.innerHTML = '<div class="vw-log-empty">Clean run — zero errors or warnings.</div>'; return; }
    outDiag.innerHTML = state.diagnostics.map((d, i) => `
      <button class="vw-diag-item" data-di="${i}" type="button">
        <span class="vw-diag-sev">${esc(d.severity)}</span>
        <span class="vw-diag-loc">${esc(d.file || 'design')}${d.line ? ':' + d.line : ''}</span>
        <span>${esc(d.message)}</span>
      </button>`).join('');
    outDiag.querySelectorAll('.vw-diag-item').forEach(btn => btn.addEventListener('click', () => {
      const d = state.diagnostics[Number(btn.dataset.di)]; if (!d) return;
      const fi = state.files.findIndex(f => f.name.toLowerCase() === (d.file || '').toLowerCase());
      if (fi >= 0) { state.activeIdx = fi; renderTabs(); renderEditor(); }
      if (d.line > 0) { textarea.scrollTop = Math.max(0, (d.line - 1) * 20.8 - 80); textarea.dispatchEvent(new Event('scroll')); }
    }));
  }

  const readVar = (n, fb) => getComputedStyle(document.documentElement).getPropertyValue(n).trim() || fb;

  function renderWaveform(data) {
    if (!data || !data.signals || !data.signals.length) { waveInfo.textContent = 'No transitions in VCD'; return; }
    state.lastVcdData = data;
    const cInk = readVar('--ink', '#ECEBE6'), cMuted = readVar('--muted', '#9B9A94'), cBorder = readVar('--border', '#282825');
    const cStripe = readVar('--surface', '#191917'), cOk = readVar('--ok', '#74BC98'), cBus = readVar('--info', '#7EB0D4');
    const cBusBg = readVar('--info-soft', '#161F26'), cErr = readVar('--err', '#E07870'), cErrBg = readVar('--err-soft', '#251716');
    const endT = Math.max(1, data.end_time), labelW = 190, chartW = Math.round(Math.max(700, waveStage.clientWidth - labelW - 36) * state.waveZoom);
    const rowH = 38, topH = 26, totalH = topH + data.signals.length * rowH + 10;
    const xOf = t => (t / endT) * chartW;
    waveInfo.textContent = `${data.name || 'dump.vcd'} · ${data.signals.length} signals · end @ ${endT} (${data.timescale})`;
    let ruler = '', rows = '';
    for (let i = 0; i <= 8; i++) {
      const t = Math.round((endT * i) / 8), x = labelW + xOf(t);
      ruler += `<line x1="${x}" y1="${topH - 4}" x2="${x}" y2="${totalH}" stroke="${cBorder}" stroke-dasharray="3 3"/>`;
      ruler += `<text x="${x}" y="15" text-anchor="${i === 8 ? 'end' : (i === 0 ? 'start' : 'middle')}" fill="${cMuted}" font-family="JetBrains Mono, monospace" font-size="10">${t}</text>`;
    }
    data.signals.forEach((sig, idx) => {
      const yb = topH + idx * rowH, yh = yb + 7, yl = yb + rowH - 9, ym = (yh + yl) / 2;
      rows += `<rect x="0" y="${yb}" width="${labelW + chartW + 20}" height="${rowH}" fill="${idx % 2 ? cStripe : 'transparent'}"/>`;
      rows += `<text x="10" y="${ym + 4}" fill="${cInk}" font-family="JetBrains Mono, monospace" font-size="11">${esc(sig.short)}${sig.width > 1 ? `[${sig.width - 1}:0]` : ''}</text>`;
      if (sig.width === 1) {
        let d = '', py = null;
        sig.changes.forEach(([t, v], k) => { const x = labelW + xOf(t), y = v === '1' ? yh : (v === '0' ? yl : ym); d += k === 0 ? `M ${x} ${y}` : ` L ${x} ${py} L ${x} ${y}`; py = y; });
        rows += `<path d="${d} L ${labelW + chartW} ${py}" fill="none" stroke="${cOk}" stroke-width="1.8"/>`;
      } else {
        sig.changes.forEach(([t, v], k) => {
          const nt = k + 1 < sig.changes.length ? sig.changes[k + 1][0] : endT;
          const x1 = labelW + xOf(t), w = Math.max(2, labelW + xOf(nt) - x1);
          const isX = /[xz]/i.test(String(v).replace(/^0x/i, ''));
          rows += `<rect x="${x1}" y="${yh}" width="${w}" height="${yl - yh}" rx="2" fill="${isX ? cErrBg : cBusBg}" stroke="${isX ? cErr : cBus}" stroke-width="1.2"/>`;
          if (w > 30) rows += `<text x="${x1 + w / 2}" y="${ym + 3.5}" text-anchor="middle" fill="${cInk}" font-family="JetBrains Mono, monospace" font-size="9.5">${esc(v)}</text>`;
        });
      }
    });
    waveStage.innerHTML = `<svg width="${labelW + chartW + 20}" height="${totalH}" viewBox="0 0 ${labelW + chartW + 20} ${totalH}" xmlns="http://www.w3.org/2000/svg">${ruler}${rows}</svg>`;
  }

  window.addEventListener('vg-theme-change', () => { if (state.lastVcdData) renderWaveform(state.lastVcdData); });
  $('vw-wave-in').addEventListener('click', () => { state.waveZoom = Math.min(8, state.waveZoom * 1.45); if (state.lastVcdData) renderWaveform(state.lastVcdData); });
  $('vw-wave-out').addEventListener('click', () => { state.waveZoom = Math.max(0.6, state.waveZoom / 1.45); if (state.lastVcdData) renderWaveform(state.lastVcdData); });

  async function runSimulation() {
    if (state.running) return;
    state.running = true; runBtn.disabled = true; runBtn.textContent = 'Running...'; stopBtn.hidden = false; guiBtn.disabled = true;
    setOutTab('log');
    summaryEl.innerHTML = '<span class="vw-sum-chip info">Running XSIM</span>';
    try {
      const res = await fetch('/api/run', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ files: state.files, top: topSelect.value || state.top, uvm_test: testInput.value.trim(), hide_relnotes: relnotesChk.checked, auto_uvm: autoUvmChk.checked, use_uvm: true }),
      });
      const data = await res.json();
      outLog.innerHTML = renderColoredLog(data.log || '');
      renderDiagnostics(data.diagnostics || []);
      renderEditor();
      const u = data.uvm || { info: 0, warning: 0, error: 0, fatal: 0 };
      const st = data.stage === 'compile_only' ? 'COMPILE OK' : (data.ok ? 'PASSED' : `FAILED (${data.stage})`);
      summaryEl.innerHTML = `<span class="vw-sum-chip ${data.ok ? 'ok' : 'err'}">${esc(st)} · ${((data.duration_ms || 0) / 1000).toFixed(2)}s</span><span class="vw-sum-chip info">INFO ${u.info}</span>${u.warning ? `<span class="vw-sum-chip warn">WARN ${u.warning}</span>` : ''}${u.error ? `<span class="vw-sum-chip err">ERR ${u.error}</span>` : ''}${u.fatal ? `<span class="vw-sum-chip err">FATAL ${u.fatal}</span>` : ''}`;
      if (data.sim_id && data.stage === 'sim') { state.lastSimId = data.sim_id; guiBtn.disabled = false; }
      if (data.has_vcd && data.sim_id) {
        const vr = await fetch(`/api/vcd?id=${encodeURIComponent(data.sim_id)}`);
        const vdata = await vr.json();
        if (vdata.ok) renderWaveform(vdata);
        toast('Simulation finished · VCD ready');
      } else toast(data.ok ? 'Simulation passed' : `Failed at ${data.stage}`);
    } catch (e) {
      outLog.innerHTML = renderColoredLog(`ERROR: Local Vivado server offline.\nRun: python3 server.py\n${e}`);
      summaryEl.innerHTML = '<span class="vw-sum-chip err">OFFLINE</span>';
    } finally {
      state.running = false; runBtn.disabled = false; runBtn.innerHTML = `${ICO_PLAY}<span>Run in Vivado</span>`; stopBtn.hidden = true;
    }
  }

  runBtn.addEventListener('click', runSimulation);
  stopBtn.addEventListener('click', async () => { try { await fetch('/api/stop', { method: 'POST' }); } catch {} toast('Stopping...'); });
  guiBtn.addEventListener('click', async () => {
    if (!state.lastSimId) return;
    try {
      const r = await fetch('/api/open-gui', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ sim_id: state.lastSimId }) });
      const d = await r.json(); toast(d.ok ? 'Launching Vivado GUI...' : (d.error || 'Error'));
    } catch { toast('Server offline'); }
  });

  function openWb(files, autoRun) {
    state.originalFiles = files.map(f => ({ ...f }));
    state.files = files.map(f => ({ ...f }));
    state.activeIdx = 0; state.diagnostics = [];
    refreshTops(); renderTabs(); renderEditor();
    drawer.classList.add('open'); document.body.classList.add('vw-open');
    saveWs(); if (autoRun) setTimeout(runSimulation, 120);
  }

  function combinePage() {
    const out = [];
    document.querySelectorAll('.code-card').forEach((c, idx) => {
      const lang = (c.dataset.lang || c.querySelector('.code-lang')?.textContent || '').toLowerCase();
      if (/\bsimulation log\b/.test(lang)) return;
      const code = extractCardCode(c).trim();
      if (code.length < 15) return;
      out.push({ name: guessFilename(c, code, idx), content: code });
    });
    return out.length ? out : null;
  }

  $('vw-combine-btn').addEventListener('click', () => { const all = combinePage(); if (all) openWb(all, false); else toast('No runnable snippets on page'); });
  $('vw-wrap-btn').addEventListener('click', () => {
    const cur = state.files[state.activeIdx]; if (!cur) return;
    if (/\bmodule\s+[A-Za-z_]\w*/.test(cur.content)) { toast('Already contains a module'); return; }
    cur.content = '`include "uvm_macros.svh"\nimport uvm_pkg::*;\n\n' + cur.content.trim() + '\n\nmodule tb;\n  initial begin\n    $dumpfile("dump.vcd");\n    $dumpvars(0, tb);\n    `uvm_info("TB", "Harness ready", UVM_LOW)\n    $finish;\n  end\nendmodule\n';
    refreshTops(); renderEditor(); saveWs(); toast('Wrapped in UVM harness');
  });
  $('vw-reset-btn').addEventListener('click', () => { if (state.originalFiles.length) openWb(state.originalFiles, false); });
  $('vw-max-btn').addEventListener('click', () => drawer.classList.toggle('maximized'));
  $('vw-close-btn').addEventListener('click', () => { drawer.classList.remove('open', 'maximized'); document.body.classList.remove('vw-open'); });

  const rh = $('vw-resize'); let resizing = false;
  rh.addEventListener('pointerdown', e => { resizing = true; rh.setPointerCapture(e.pointerId); });
  rh.addEventListener('pointermove', e => { if (resizing) drawer.style.height = Math.max(240, Math.min(window.innerHeight - 60, window.innerHeight - e.clientY)) + 'px'; });
  rh.addEventListener('pointerup', () => { resizing = false; });

  // Inject icon-only Run button on all SystemVerilog / UVM cards
  document.querySelectorAll('.code-card').forEach((card, idx) => {
    const lang = (card.dataset.lang || card.querySelector('.code-lang')?.textContent || '').toLowerCase();
    if (/\bsimulation log\b/.test(lang)) return;
    const copyBtn = card.querySelector('.copy-btn');
    if (!copyBtn || card.querySelector('.run-vivado-btn')) return;
    const wrap = copyBtn.closest('.code-head-actions') || (() => {
      const d = document.createElement('div'); d.className = 'code-head-actions'; copyBtn.parentNode.insertBefore(d, copyBtn); d.appendChild(copyBtn); return d;
    })();
    const run = document.createElement('button');
    run.type = 'button'; run.className = 'run-vivado-btn icon-only-btn';
    run.setAttribute('title', 'Run in Vivado XSIM');
    run.setAttribute('aria-label', 'Run in Vivado XSIM');
    run.innerHTML = ICO_PLAY;
    run.addEventListener('click', () => { const code = extractCardCode(card); openWb([{ name: guessFilename(card, code, idx), content: code }], false); });
    wrap.insertBefore(run, copyBtn);
  });

  // Wire "Load in XSIM" verified stage bundle buttons
  document.querySelectorAll('[data-run-bundle]').forEach(btn => btn.addEventListener('click', () => {
    const sid = btn.dataset.runBundle;
    const files = (window.WB_STAGE_BUNDLES || {})[sid];
    if (files && files.length) {
      openWb(files.map(f => ({ name: f.name, content: f.content })), false);
      toast(`Loaded ${files.length} files (${sid}) into XSIM Lab`);
    } else toast('Bundle arrives in Phase 4');
  }));

  // Topbar XSIM trigger wiring
  document.querySelectorAll('[data-open-xsim]').forEach(btn => btn.addEventListener('click', () => {
    if (drawer.classList.contains('open')) { drawer.classList.remove('open', 'maximized'); document.body.classList.remove('vw-open'); }
    else if (state.files.length) { drawer.classList.add('open'); document.body.classList.add('vw-open'); }
    else {
      const all = combinePage();
      openWb(all || [{
        name: 'tb.sv',
        content: '`include "uvm_macros.svh"\nmodule tb;\n  import uvm_pkg::*;\n  logic clk = 0;\n  logic [7:0] data = 8\'h00;\n  always #5 clk = ~clk;\n  initial begin\n    $dumpfile("dump.vcd");\n    $dumpvars(0, tb);\n    `uvm_info("DEMO", "Vivado XSIM 2025.2 connected", UVM_LOW)\n    repeat (4) begin @(posedge clk); data <= data + 8\'h11; end\n    #10;\n    `uvm_info("DEMO", $sformatf("data=0x%0h", data), UVM_LOW)\n    $finish;\n  end\nendmodule\n'
      }], false);
    }
  }));

  (async function checkStatus() {
    const dot = document.getElementById('hdr-vw-dot'), lbl = document.getElementById('hdr-vw-lbl');
    const badge = $('vw-status-badge'), stxt = $('vw-status-text');
    try {
      const d = await (await fetch('/api/status', { cache: 'no-store' })).json();
      if (d.available) {
        const sv = (d.version || 'Vivado').replace('Vivado Simulator ', 'XSIM ');
        if (dot) dot.classList.add('ok'); if (lbl) lbl.textContent = sv;
        if (badge) badge.classList.add('ready'); if (stxt) stxt.textContent = `${sv} · Ready`;
      } else {
        if (dot) dot.classList.add('err'); if (badge) badge.classList.add('offline'); if (stxt) stxt.textContent = 'Vivado not found';
      }
    } catch {
      if (dot) dot.classList.add('err'); if (lbl) lbl.textContent = 'Offline';
      if (badge) badge.classList.add('offline'); if (stxt) stxt.textContent = 'Start server.py';
    }
  })();

  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && drawer.classList.contains('open')) {
      const sm = document.getElementById('search-modal');
      if (sm && sm.classList.contains('open')) return;
      drawer.classList.remove('open', 'maximized'); document.body.classList.remove('vw-open');
    }
  });
})();
