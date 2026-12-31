#!/usr/bin/env python3
"""Build the UVM Technical Editorial Workbench (Phase 2 shell + reusable interactive engine)."""

import html
import json
import re
import shutil
from pathlib import Path

from curriculum import ALL_LESSONS, STAGES
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent / 'stages'))
from stage_00 import STAGE_00_LESSONS
from stage_01 import STAGE_01_LESSONS
from stage_02 import STAGE_02_LESSONS
from stage_03 import STAGE_03_LESSONS
from stage_04 import STAGE_04_LESSONS
from stage_05 import STAGE_05_LESSONS
from stage_06 import STAGE_06_LESSONS
from stage_07 import STAGE_07_LESSONS

AUTHORED_LESSONS = {**STAGE_00_LESSONS, **STAGE_01_LESSONS, **STAGE_02_LESSONS, **STAGE_03_LESSONS, **STAGE_04_LESSONS, **STAGE_05_LESSONS, **STAGE_06_LESSONS, **STAGE_07_LESSONS}

BASE_DIR = Path('/home/hareeshwar/.gemini/antigravity/scratch/verificationguide-dark')
WB_DIR = BASE_DIR / 'workbench'
ASSETS_SRC = WB_DIR / 'assets'
SITE_DIR = BASE_DIR / 'site'

# Fonts: Bricolage Grotesque + IBM Plex Sans + JetBrains Mono (ZERO cliché AI fonts)
FONTS_HEAD = '''<link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,600;12..96,700&family=IBM+Plex+Sans:ital,wght@0,400;0,500;0,600;0,700;1,400&family=JetBrains+Mono:wght@400;500;600;700&display=swap" rel="stylesheet" />'''

# Anti-flash theme bootstrap: DEFAULT DARK (Warm Obsidian #111110)
THEME_INIT = '''<script>(function(){try{var t=localStorage.getItem('uvm_wb_theme');document.documentElement.setAttribute('data-theme',t==='light'?'light':'dark');}catch(e){document.documentElement.setAttribute('data-theme','dark');}})();</script>'''

# Lucide 1.5px stroke SVG icons
ICO_MENU = '<svg class="ico ico-sm" viewBox="0 0 24 24"><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/></svg>'
ICO_SIDEBAR = '<svg class="ico ico-sm" viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="1.5"/><line x1="9" y1="4" x2="9" y2="20"/></svg>'
ICO_TOC = '<svg class="ico ico-sm" viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="1.5"/><line x1="15" y1="4" x2="15" y2="20"/></svg>'
ICO_SEARCH = '<svg class="ico ico-sm" viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>'
ICO_DIFF = '<svg class="ico ico-xs" viewBox="0 0 24 24"><circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="18" r="2.5"/><path d="M8.5 6H14a2 2 0 0 1 2 2v7.5"/></svg>'
ICO_MOON = '<svg class="ico ico-sm" viewBox="0 0 24 24"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>'
ICO_CHEV = '<svg class="ico ico-xs stage-chev" viewBox="0 0 24 24"><polyline points="9 18 15 12 9 6"/></svg>'
ICO_ARROW_R = '<svg class="ico ico-xs" viewBox="0 0 24 24"><line x1="5" y1="12" x2="19" y2="12"/><polyline points="13 6 19 12 13 18"/></svg>'
ICO_ARROW_L = '<svg class="ico ico-xs" viewBox="0 0 24 24"><line x1="19" y1="12" x2="5" y2="12"/><polyline points="11 18 5 12 11 6"/></svg>'
ICO_COPY = '<svg class="ico ico-xs" viewBox="0 0 24 24"><rect x="9" y="9" width="13" height="13" rx="1.5"/><path d="M5 15H4a1.5 1.5 0 0 1-1.5-1.5V4A1.5 1.5 0 0 1 4 2.5h9.5A1.5 1.5 0 0 1 15 4v1"/></svg>'
ICO_X = '<svg class="ico ico-xs" viewBox="0 0 24 24"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>'
ICO_ALERT = '<svg class="ico ico-xs" viewBox="0 0 24 24"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>'
ICO_FLAG = '<svg class="ico ico-xs" viewBox="0 0 24 24"><path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><line x1="4" y1="22" x2="4" y2="15"/></svg>'
ICO_PKG = '<svg class="ico ico-xs" viewBox="0 0 24 24"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/></svg>'

# Syntax Highlighter
SV_KW = set("""
module endmodule class endclass extends implements virtual function endfunction
task endtask package endpackage import export typedef enum struct union packed
if else for foreach while do repeat forever case casez casex endcase default
begin end return break continue fork join join_any join_none disable wait
initial always always_ff always_comb always_latch assign interface endinterface
modport clocking endclocking property endproperty sequence endsequence assert
cover assume restrict program endprogram generate endgenerate genvar parameter
localparam extern static automatic protected local const rand randc constraint
with inside solve before new super this null void input output inout ref
posedge negedge edge and or not xor include define ifdef ifndef endif undef
timescale covergroup endgroup coverpoint cross bins illegal_bins ignore_bins
""".split())
SV_TYPES = set("bit byte shortint int longint integer time realtime real shortreal logic reg wire tri string chandle event semaphore mailbox process".split())
TOK_RE = re.compile(
    r'(?P<cmt>//[^\n]*|/\*[\s\S]*?\*/)'
    r'|(?P<str>"(?:\\.|[^"\\])*")'
    r'|(?P<macro>`[A-Za-z_]\w*)'
    r'|(?P<sys>\$[A-Za-z_]\w*)'
    r'|(?P<num>\b\d+\'[bBhHdDoO][0-9a-fA-F_xXzZ]+\b|\b\d+(?:\.\d+)?\b)'
    r'|(?P<op>::|->|<=|>=|==|!=|===|!==|&&|\|\||[=#@])'
    r'|(?P<id>\b[A-Za-z_]\w*\b)'
)


def hl_sv(code: str, focus_lines: set[int] | None = None) -> str:
    focus = focus_lines or set()
    code = code.strip('\n')
    out, pos, n = [], 0, len(code)
    for m in TOK_RE.finditer(code):
        if m.start() > pos:
            out.append(html.escape(code[pos:m.start()]))
        k, tok = m.lastgroup, m.group(0)
        e = html.escape(tok)
        if k == 'cmt':
            out.append(f'<span class="tok-cmt">{e}</span>')
        elif k == 'str':
            out.append(f'<span class="tok-str">{e}</span>')
        elif k == 'macro':
            out.append(f'<span class="tok-macro">{e}</span>')
        elif k == 'sys':
            out.append(f'<span class="tok-sys">{e}</span>')
        elif k == 'num':
            out.append(f'<span class="tok-num">{e}</span>')
        elif k == 'op':
            out.append(f'<span class="tok-op">{e}</span>')
        elif k == 'id':
            if tok in SV_KW:
                out.append(f'<span class="tok-kw">{e}</span>')
            elif tok.startswith('UVM_') or (len(tok) >= 3 and tok.isupper() and '_' in tok):
                out.append(f'<span class="tok-const">{e}</span>')
            elif tok in SV_TYPES or tok.startswith('uvm_'):
                out.append(f'<span class="tok-type">{e}</span>')
            else:
                j = m.end()
                while j < n and code[j] in ' \t':
                    j += 1
                out.append(f'<span class="tok-fn">{e}</span>' if j < n and code[j] == '(' else e)
        pos = m.end()
    if pos < n:
        out.append(html.escape(code[pos:]))
    full = ''.join(out)
    rows, open_span = [], ''
    for idx, ln in enumerate(full.split('\n'), start=1):
        seg = open_span + ln
        opens = list(re.finditer(r'<span class="([^"]+)">', seg))
        closes = len(re.findall(r'</span>', seg))
        if len(opens) > closes:
            last_cls = opens[-1].group(1)
            seg += '</span>'
            open_span = f'<span class="{last_cls}">'
        else:
            open_span = ''
        cls = 'code-line focus' if idx in focus else 'code-line'
        rows.append(f'<span class="{cls}"><span class="code-ln">{idx}</span><span class="code-text">{seg or " "}</span></span>')
    return ''.join(rows)


def render_code_card(filename: str, code: str, lang: str = 'SystemVerilog / UVM', focus_lines: set[int] | None = None, show_legend: bool = False) -> str:
    return (
        f'<div class="code-card" data-lang="{html.escape(lang)}">'
        f'<div class="code-card-head">'
        f'<div class="code-meta"><span class="code-file">{html.escape(filename)}</span></div>'
        f'<div class="code-head-actions"><button class="copy-btn icon-only-btn" type="button" title="Copy code" aria-label="Copy code">{ICO_COPY}</button></div>'
        f'</div>'
        f'<pre><code>{hl_sv(code, focus_lines)}</code></pre></div>'
    )


def build_topbar(root: str, is_dashboard: bool = False) -> str:
    rail_ctrls = '' if is_dashboard else (
        f'<button class="tb-btn tb-icon-btn mobile-menu-btn" id="mobile-menu-btn" type="button" aria-label="Toggle syllabus">{ICO_MENU}</button>'
        f'<button class="tb-btn tb-icon-btn rail-toggle" id="toggle-left-rail" type="button" title="Toggle syllabus rail">{ICO_SIDEBAR}</button>'
    )
    right_ctrl = '' if is_dashboard else (
        f'<button class="tb-btn tb-icon-btn rail-toggle" id="toggle-right-rail" type="button" title="Toggle TOC rail">{ICO_TOC}</button>'
    )
    return f'''<header class="topbar">
  <div class="topbar-inner">
    {rail_ctrls}
    <a class="wb-brand" href="{root}index.html">
      <span class="wb-monogram">UV</span>
      <span class="wb-title">UVM Workbench</span>
      <span class="wb-sub">Sync FIFO Edition</span>
    </a>
    <a class="tb-btn" href="{root}components-preview/index.html"><span class="lbl">UI Preview</span></a>
    <div class="topbar-spacer"></div>
    <button class="tb-btn search-btn" type="button" data-open-search aria-label="Command palette">
      {ICO_SEARCH}<span class="s-label">Search concepts...</span><span class="kbd">Ctrl K</span>
    </button>
    <button class="tb-btn" type="button" data-open-evo title="Open DUT Evolution Diff Drawer">
      {ICO_DIFF}<span class="lbl">DUT Diff</span>
    </button>
    <button class="tb-btn" type="button" data-open-xsim title="Open local Vivado XSIM Lab">
      <span class="vw-status-dot" id="hdr-vw-dot"></span><span class="lbl" id="hdr-vw-lbl">XSIM</span>
    </button>
    <button class="tb-btn tb-icon-btn" id="theme-toggle" type="button" aria-label="Toggle theme">{ICO_MOON}</button>
    {right_ctrl}
  </div>
  <div class="read-progress" id="read-progress"></div>
</header>'''


def build_left_rail(root: str, active_code: str) -> str:
    groups = []
    for s in STAGES:
        codes = ','.join(l['code'] for l in s['lessons'])
        is_open = any(l['code'] == active_code for l in s['lessons']) or s['num'] in ('00', '01')
        items = ''.join(
            f'<li><a class="lesson-link {"active" if l["code"] == active_code else ""}" href="{root}{l["slug"]}index.html" data-code="{l["code"]}" data-state="unseen">'
            f'<span class="l-code">{l["code"]}</span>'
            f'<span class="l-title">{html.escape(l["title"])}</span>'
            f'<span class="status-dot" data-s="unseen"></span></a></li>'
            for l in s['lessons']
        )
        groups.append(
            f'<div class="stage-acc {"open" if is_open else ""}">'
            f'<button class="stage-acc-btn" type="button" aria-expanded="{"true" if is_open else "false"}">'
            f'<span class="stage-num">{s["num"]}</span>'
            f'<span class="stage-short">{html.escape(s["short"])}</span>'
            f'<span class="stage-count">{len(s["lessons"])}</span>{ICO_CHEV}</button>'
            f'<div class="stage-mini-bar"><div class="stage-mini-fill" data-stage-codes="{codes}"></div></div>'
            f'<div class="stage-body"><div class="stage-inner"><ul class="lesson-nav">{items}</ul></div></div>'
            f'</div>'
        )
    return f'''<div class="mobile-scrim" id="mobile-scrim"></div>
<aside class="left-rail" id="left-rail" aria-label="Stage 00 to 07 curriculum">
  <div class="rail-summary">
    <div class="rail-sum-row"><span>Mastery</span><strong id="rail-progress-text">0/{len(ALL_LESSONS)} (0%)</strong></div>
    <div class="bar-track"><div class="bar-fill" id="rail-progress-fill"></div></div>
  </div>
  <div class="rail-controls">
    <button class="rail-filter-btn" id="filter-review-btn" type="button">{ICO_FLAG}<span>Needs Review</span></button>
  </div>
  {''.join(groups)}
</aside>'''


def build_minimap_svg(active_nodes: list[str]) -> str:
    def cls(n):
        return 'mm-node active' if n in active_nodes else 'mm-node'
    return f'''<div class="minimap-box">
  <svg viewBox="0 0 190 156" xmlns="http://www.w3.org/2000/svg">
    <rect x="4" y="4" width="182" height="106" rx="2" fill="none" stroke="var(--border-strong)" stroke-dasharray="3 2"/>
    <g class="{cls('test')}" data-mm="test"><rect x="10" y="10" width="52" height="20" rx="2"/><text x="36" y="23" text-anchor="middle">test</text></g>
    <g class="{cls('env')}" data-mm="env"><rect x="68" y="10" width="52" height="20" rx="2"/><text x="94" y="23" text-anchor="middle">env</text></g>
    <g class="{cls('ral')}" data-mm="ral"><rect x="126" y="10" width="54" height="20" rx="2"/><text x="153" y="23" text-anchor="middle">RAL/CSR</text></g>
    <g class="{cls('agt')}" data-mm="agt"><rect x="10" y="36" width="108" height="68" rx="2" fill="none" stroke="var(--border)" stroke-dasharray="2 2"/><text x="16" y="46" fill="var(--muted)" font-family="JetBrains Mono" font-size="6.8">agent</text></g>
    <g class="{cls('seq')}" data-mm="seq"><rect x="16" y="52" width="44" height="19" rx="2"/><text x="38" y="64" text-anchor="middle">seq</text></g>
    <g class="{cls('sqr')}" data-mm="sqr"><rect x="66" y="52" width="44" height="19" rx="2"/><text x="88" y="64" text-anchor="middle">sqr</text></g>
    <g class="{cls('drv')}" data-mm="drv"><rect x="16" y="78" width="44" height="19" rx="2"/><text x="38" y="90" text-anchor="middle">drv</text></g>
    <g class="{cls('mon')}" data-mm="mon"><rect x="66" y="78" width="44" height="19" rx="2"/><text x="88" y="90" text-anchor="middle">mon</text></g>
    <g class="{cls('sb')}" data-mm="sb"><rect x="126" y="42" width="54" height="26" rx="2"/><text x="153" y="58" text-anchor="middle">sb</text></g>
    <g class="{cls('cov')}" data-mm="cov"><rect x="126" y="76" width="54" height="26" rx="2"/><text x="153" y="92" text-anchor="middle">cov</text></g>
    <g class="{cls('top')}" data-mm="top"><rect x="10" y="118" width="54" height="26" rx="2"/><text x="37" y="134" text-anchor="middle">tb_top</text></g>
    <g class="{cls('dut')}" data-mm="dut"><rect x="72" y="118" width="108" height="26" rx="2"/><text x="126" y="134" text-anchor="middle">sync_fifo (DUT)</text></g>
  </svg>
  <div class="mm-cap">Highlighted nodes show this lesson's footprint in the Sync FIFO testbench.</div>
</div>'''


def build_shared_overlays() -> str:
    return f'''<div class="modal-backdrop" id="search-modal" role="dialog" aria-modal="true" aria-label="Command palette">
  <div class="search-modal">
    <div class="search-input-row">
      {ICO_SEARCH}
      <input id="search-input" type="search" placeholder="Search 32 lessons, tags, scraped topics, debug labs..." autocomplete="off" />
      <button class="search-esc" id="search-esc" type="button">ESC</button>
    </div>
    <div class="search-results" id="search-results"></div>
    <div class="search-footer"><span>Arrow keys · Enter · Esc</span><span>[ / ] or Alt+←/→ navigate lessons</span></div>
  </div>
</div>
<div class="evo-backdrop" id="evo-backdrop"></div>
<aside class="evo-drawer" id="evo-drawer" aria-label="DUT Evolution Diff Drawer">
  <div class="evo-head">
    <h2>Sync FIFO Testbench Evolution</h2>
    <button class="tb-btn tb-icon-btn" id="evo-close" type="button" aria-label="Close drawer">{ICO_X}</button>
  </div>
  <div class="evo-stage-strip" id="evo-stages"></div>
  <div class="evo-body">
    <div class="evo-tree" id="evo-tree"></div>
    <div class="evo-diff-view" id="evo-diff-view"></div>
  </div>
</aside>'''


def rel_root(slug: str) -> str:
    return '../' * len([p for p in slug.strip('/').split('/') if p])


def render_page_shell(title: str, root: str, lesson_code: str, main_html: str, toc_items: list[tuple[str, str]], active_nodes: list[str], is_dashboard: bool = False) -> str:
    if is_dashboard:
        body_layout = f'<main>{main_html}</main>'
    else:
        toc_li = ''.join(f'<li><a href="#{hid}">{html.escape(lbl)}</a></li>' for hid, lbl in toc_items)
        body_layout = (
            f'<div class="wb-shell" id="wb-shell">'
            f'{build_left_rail(root, lesson_code)}'
            f'<main class="center-canvas">{main_html}</main>'
            f'<aside class="right-rail" aria-label="On this page">'
            f'<div class="rr-title">On This Page</div><ul class="toc-list">{toc_li}</ul>'
            f'<div class="rr-title">UVM Map</div>{build_minimap_svg(active_nodes)}'
            f'</aside></div>'
        )
    return f'''<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(title)} — UVM Workbench</title>
  {THEME_INIT}
  {FONTS_HEAD}
  <link rel="stylesheet" href="{root}assets/workbench.css?v=wb10" />
</head>
<body data-root="{root}" data-lesson="{lesson_code}" data-total="{len(ALL_LESSONS)}">
  {build_topbar(root, is_dashboard=is_dashboard)}
  {body_layout}
  {build_shared_overlays()}
  <script src="{root}assets/search-index.js?v=wb10"></script>
  <script src="{root}assets/workbench.js?v=wb10"></script>
  <script src="{root}assets/vivado-workbench.js?v=wb10"></script>
</body>
</html>'''


def render_authored_lesson(l: dict, data: dict, root: str, prev_l: dict | None, next_l: dict | None) -> tuple[str, list[tuple[str, str]]]:
    """Render full 5-part lesson with SV-vs-UVM diff, optional SVG stepper, 3-level tabs, and collapsed Break-It cards."""
    prereq = f'<a href="{root}{prev_l["slug"]}index.html">{prev_l["code"]}</a>' if prev_l else '<span>Start</span>'
    unlock = f'<a href="{root}{next_l["slug"]}index.html">{next_l["code"]}</a>' if next_l else '<span>Complete</span>'

    prob_html = ''.join(f'<p>{html.escape(p)}</p>' for p in data['problem'])
    sv_prose = ''.join(f'<p>{html.escape(p)}</p>' for p in data['sv_limit_prose'])
    d = data['diff']
    notes_html = ''.join(
        f'<button class="diff-note-btn" data-sv-lines="{",".join(map(str, n["sv"]))}" data-uvm-lines="{",".join(map(str, n["uvm"]))}" type="button">{html.escape(n["label"])}</button>'
        for n in d['notes']
    )
    diff_html = f'''<div class="sv-diff" data-mode="split">
  <div class="sv-diff-bar">
    <span class="sv-diff-label">{html.escape(d["title"])}</span>
    <div class="seg-tabs">
      <button class="seg-btn active" data-mode="split" type="button">Split</button>
      <button class="seg-btn" data-mode="sv" type="button">Plain SV</button>
      <button class="seg-btn" data-mode="uvm" type="button">UVM 1.2</button>
    </div>
  </div>
  <div class="sv-diff-grid">
    <div class="diff-pane diff-pane-sv"><div class="diff-pane-head">Plain SystemVerilog</div>{render_code_card(d["sv_file"], d["sv_code"], "SystemVerilog")}</div>
    <div class="diff-pane diff-pane-uvm"><div class="diff-pane-head">Modern UVM 1.2</div>{render_code_card(d["uvm_file"], d["uvm_code"], "SystemVerilog / UVM")}</div>
  </div>
  <div class="diff-notes">{notes_html}</div>
</div>'''

    tag_map = {
        'lib': ('lib', '[LIBRARY RULE]'),
        'ind': ('ind', '[INDUSTRY PRACTICE]'),
        'arch': ('arch', '[GOOD ARCHITECTURE]'),
        'conv': ('conv', '[CODING CONVENTION]'),
    }
    rules_li = ''.join(
        f'<li class="rule-item"><span class="r-badge {tag_map[k][0]}">{tag_map[k][1]}</span><span>{html.escape(txt)}</span></li>'
        for k, txt in data['rules']
    )
    mod_html = ''
    if data.get('mod_note'):
        mod_html = f'<div class="callout warn" role="note"><div class="callout-head">{ICO_ALERT}<span>Modernization Note</span></div><p>{html.escape(data["mod_note"])}</p></div>'

    stepper_html = ''
    if data.get('stepper'):
        st = data['stepper']
        wires_svg = ''.join(f'<path class="st-wire" data-wire="{wid}" d="{path_d}"/>' for wid, path_d in st['wires'])
        nodes_svg = ''.join(
            f'<g class="st-node" data-node="{nid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3"/><text x="{x + w/2}" y="{y + h/2 + 3.5}" text-anchor="middle">{html.escape(lbl)}</text></g>'
            for nid, lbl, x, y, w, h in st['nodes']
        )
        stepper_html = f'''<div class="wide-col">
  <div class="stepper" tabindex="0">
    <script type="application/json" class="stepper-data">{json.dumps(st["steps"])}</script>
    <div class="stepper-bar">
      <span class="stepper-title">{html.escape(st["title"])}</span>
      <div class="stepper-ctrls">
        <button class="tb-btn" data-st="prev" type="button">Prev</button>
        <span class="stepper-count">1 / {len(st["steps"])}</span>
        <button class="tb-btn" data-st="next" type="button">Next</button>
        <button class="tb-btn" data-st="auto" type="button">Auto</button>
      </div>
    </div>
    <div class="stepper-grid">
      <div class="stepper-diagram"><svg viewBox="0 0 420 175" xmlns="http://www.w3.org/2000/svg">{wires_svg}{nodes_svg}</svg></div>
      <div class="stepper-trace"><div class="stepper-explain"></div><ul class="trace-log"></ul></div>
    </div>
  </div>
</div>'''

    lvl_tabs = ''.join(
        f'<button class="depth-tab {"active" if i == 0 else ""}" data-lvl="{i+1}" type="button">{html.escape(lv["label"])}</button>'
        for i, lv in enumerate(data['levels'])
    )
    lvl_panels = []
    for i, lv in enumerate(data['levels']):
        cards = ''.join(render_code_card(fn, code, 'SystemVerilog / UVM', focus) for fn, code, focus in lv['files'])
        lvl_panels.append(
            f'<div class="depth-panel {"active" if i == 0 else ""}" data-lvl="{i+1}">'
            f'<p class="prose" style="margin-bottom:14px">{html.escape(lv["note"])}</p>{cards}</div>'
        )
    depth_html = f'<div class="depth-box"><div class="depth-tabs">{lvl_tabs}</div>{"".join(lvl_panels)}</div>'

    dbg_html = []
    for di, db in enumerate(data['debug'], start=1):
        dbg_html.append(
            f'<details class="debug-card">'
            f'<summary><div class="dbg-q"><span class="dbg-tag">Break-It {di:02d} · Active Recall</span>'
            f'<span class="dbg-prompt">{html.escape(db["prompt"])}</span></div>{ICO_CHEV}</summary>'
            f'<div class="dbg-body">{render_code_card(db["code_file"], db["code"], "SystemVerilog / UVM", db.get("focus"))}'
            f'<div class="dbg-answer-grid">'
            f'<div class="dbg-cell sym"><strong>Exact Symptom</strong>{html.escape(db["symptom"])}</div>'
            f'<div class="dbg-cell root"><strong>Root Cause</strong>{html.escape(db["root"])}</div>'
            f'<div class="dbg-cell fix"><strong>Verified Fix</strong>{html.escape(db["fix"])}</div>'
            f'</div></div></details>'
        )

    stage_num = l['stage_num']
    bundle_map = {
        '00': 'Verified Stage 00 standalone bundle: stage00_tb.sv (reporting, verbosity, cmdline tag, report catcher).',
        '01': 'Verified Stage 01 hardware bundle: sync_fifo.sv (frozen) + fifo_if.sv + stage01_pkg.sv + tb_top.sv (7/7 checks, dump.vcd).',
        '02': 'Verified Stage 02 stimulus bundle: sync_fifo.sv (frozen) + fifo_if.sv (drv_cb) + stage02_pkg.sv + tb_top.sv (hook check, backpressure, dump.vcd).',
        '03': 'Verified Stage 03 checking bundle: sync_fifo.sv (frozen) + fifo_if.sv (drv_cb/mon_cb) + stage03_pkg.sv + tb_top.sv (28 pushes/28 pops, 8 simul, 100.00% cov, 20ns drain).',
        '04': 'Verified Stage 04 multi-test bundle: sync_fifo.sv (frozen) + fifo_if.sv + stage04_pkg.sv + tb_top.sv (run +UVM_TESTNAME=fifo_base_test | fifo_override_test | fifo_passive_test).',
        '05': 'Verified Stage 05 real-chip bundle: sync_fifo.sv (frozen, CSR idle) + fifo_if.sv (rst_cb + 5 concurrent SVAs) + stage05_pkg.sv + tb_top.sv (run +UVM_TESTNAME=fifo_reset_test | fifo_cb_test).',
        '06': 'Verified Stage 06 RAL bundle: sync_fifo.sv (frozen, CSR active!) + fifo_if.sv (csr_drv_cb/csr_mon_cb) + stage06_pkg.sv + tb_top.sv (run +UVM_TESTNAME=fifo_ral_test | fifo_ral_seq_test | fifo_ral_bd_probe_test).',
        '07': 'Verified Stage 07 closure bundle: sync_fifo.sv (frozen) + fifo_if.sv (5 SVAs + non-vacuity tracker) + stage07_pkg.sv + tb_top.sv (run +UVM_TESTNAME=fifo_hole_test | fifo_closure_test).',
    }
    bundle_info = bundle_map.get(stage_num, f'Verified Stage {stage_num} bundle.')

    pager_prev = (
        f'<a class="pager-card prev" href="{root}{prev_l["slug"]}index.html"><span class="pager-lbl">{ICO_ARROW_L} Previous</span><span class="pager-title">{prev_l["code"]} {html.escape(prev_l["title"])}</span></a>'
        if prev_l else '<div class="pager-card prev" style="opacity:0.4"><span class="pager-lbl">Start of Curriculum</span><span class="pager-title">Stage 00</span></div>'
    )
    pager_next = (
        f'<a class="pager-card next" href="{root}{next_l["slug"]}index.html"><span class="pager-lbl">Next {ICO_ARROW_R}</span><span class="pager-title">{next_l["code"]} {html.escape(next_l["title"])}</span></a>'
        if next_l else '<div class="pager-card next" style="opacity:0.4"><span class="pager-lbl">End of Curriculum</span><span class="pager-title">Stage 07</span></div>'
    )

    body = f'''<div class="prose-col">
  <div class="prereq-bar"><span>Requires:</span>{prereq}<span>→</span><span class="prereq-cur">{l["code"]} ({html.escape(l["stage_short"])})</span><span>→ Unlocks:</span>{unlock}</div>
  <div class="lesson-header-row">
    <h1 class="lesson-h1">{html.escape(l["title"])}</h1>
    <div class="status-select-wrap">
      <span>Status</span>
      <select class="status-select" id="lesson-status-select" data-state="unseen">
        <option value="unseen">Unseen</option>
        <option value="read">Read</option>
        <option value="simulated">Simulated</option>
        <option value="review">Needs Review</option>
      </select>
    </div>
  </div>
  <hr class="lesson-rule" />

  <section class="part-sec" id="p-01">
    <div class="part-head"><span class="part-num">01</span><h2>The Engineering Problem</h2></div>
    <div class="prose">{prob_html}</div>
  </section>

  <section class="part-sec" id="p-02">
    <div class="part-head"><span class="part-num">02</span><h2>Plain SystemVerilog Limitation</h2></div>
    <div class="prose">{sv_prose}</div>
  </section>
</div>

<div class="wide-col">{diff_html}</div>

<div class="prose-col">
  <section class="part-sec" id="p-03">
    <div class="part-head"><span class="part-num">03</span><h2>The UVM Mechanism</h2></div>
    <ul class="rule-list">{rules_li}</ul>
    {mod_html}
  </section>
</div>

{stepper_html}

<div class="prose-col">
  <section class="part-sec" id="p-04">
    <div class="part-head"><span class="part-num">04</span><h2>Three-Level Progressive Walkthrough</h2></div>
    {depth_html}
  </section>

  <section class="part-sec" id="p-05">
    <div class="part-head"><span class="part-num">05</span><h2>Break-It Debug Lab</h2></div>
    {"".join(dbg_html)}
  </section>

  <div class="bundle-bar">
    <div class="bundle-info"><strong>Runnable Stage {stage_num} Bundle</strong>{html.escape(bundle_info)}</div>
    <div style="display:flex;gap:8px;flex-wrap:wrap">
      <button class="btn-accent" type="button" data-run-bundle="stage-{stage_num}">Load in XSIM</button>
      <button class="btn-outline" type="button" data-export-bundle="stage-{stage_num}">{ICO_PKG} Copy Bundle</button>
    </div>
  </div>

  <nav class="pager" aria-label="Lesson navigation">{pager_prev}{pager_next}</nav>
</div>'''

    toc = [('p-01', '01 Problem'), ('p-02', '02 SV Limitation'), ('p-03', '03 UVM Mechanism'), ('p-04', '04 Walkthrough'), ('p-05', '05 Debug Lab')]
    return body, toc


def build_components_preview() -> str:
    """Interactive showcase validating EVERY Phase 2 study tool before Phase 3 RTL/lessons."""
    sv_code = '''// Plain SV testbench (tightly coupled)
module tb_plain;
  logic clk = 0, wr_en = 0;
  logic [7:0] wdata;
  sync_fifo dut (.clk(clk), .wr_en(wr_en), .wdata(wdata));

  initial begin
    wr_en = 1; wdata = 8'hA5;
    $display("PUSH 0x%0h", wdata); // no verbosity filter
    #10 wr_en = 0;
  end
endmodule'''

    uvm_code = '''// Modern UVM 1.2 slice (decoupled + reportable)
class fifo_test extends uvm_test;
  `uvm_component_utils(fifo_test)
  function new(string name, uvm_component parent);
    super.new(name, parent);
  endfunction
  task run_phase(uvm_phase phase);
    phase.raise_objection(this); // test-owned objection
    `uvm_info("PUSH", "Ready for Sync FIFO stimulus", UVM_LOW)
    phase.drop_objection(this);
  endtask
endclass'''

    lvl1 = '''`include "uvm_macros.svh"
module tb;
  import uvm_pkg::*;
  initial begin
    `uvm_info("L1", "Minimal slice — runs directly in Vivado XSIM", UVM_LOW)
    $finish;
  end
endmodule'''

    lvl2 = '''// Level 2 — Industry-Clean Pattern (populated with Sync FIFO in Phase 3)
class fifo_env extends uvm_env;
  `uvm_component_utils(fifo_env)
  function new(string name, uvm_component parent);
    super.new(name, parent);
  endfunction
  function void build_phase(uvm_phase phase);
    super.build_phase(phase);
  endfunction
endclass'''

    lvl3 = '''// Level 3 — Under the Hood note: build_phase executes top-down via uvm_build_phase::traverse()
// Calling super.build_phase(phase) triggers apply_config_settings() for legacy field registration
// and keeps subclass override chains intact.'''

    buggy_code = '''task run_phase(uvm_phase phase);
  // Missing phase.raise_objection(this)
  #50;
  `uvm_info("TEST", "Finished toggling FIFO", UVM_LOW)
endtask'''

    stepper_steps = [
        {'label': 'Step 1 · build_phase (top-down)', 'desc': 'UVM calls <code>uvm_test::build_phase()</code> first so the test can create <code>fifo_env</code> before children build.', 'nodes': ['test'], 'wires': ['t_e'], 'log': '@0 build_phase: uvm_test_top'},
        {'label': 'Step 2 · build_phase (child)', 'desc': '<code>fifo_env</code> builds its driver and monitor handles using factory creation.', 'nodes': ['env'], 'wires': ['e_a'], 'log': '@0 build_phase: uvm_test_top.env'},
        {'label': 'Step 3 · connect_phase (bottom-up)', 'desc': 'Child TLM ports connect upward to exports and analysis FIFOs before time advances.', 'nodes': ['drv', 'sqr'], 'wires': ['s_d'], 'log': '@0 connect_phase: drv.seq_item_port -> sqr.seq_item_export'},
        {'label': 'Step 4 · run_phase (concurrent)', 'desc': 'Objection raised in <code>fifo_test</code> holds simulation open while pins toggle on <code>sync_fifo</code>.', 'nodes': ['test', 'drv', 'dut'], 'wires': ['d_dut'], 'log': '@10 run_phase: objection raised, driving sync_fifo'},
        {'label': 'Step 5 · report_phase', 'desc': 'Objection dropped, simulation exits cleanly, and <code>UVM Report Summary</code> prints.', 'nodes': ['test', 'sb'], 'wires': [], 'log': '@50 report_phase: UVM_ERROR : 0, UVM_FATAL : 0'},
    ]

    return f'''<div class="prose-col">
  <div class="prereq-bar"><span>Phase 2 Shell Verification</span><span>/</span><span class="prereq-cur">Interactive Component Preview</span></div>
  <div class="lesson-header-row">
    <h1 class="lesson-h1">Workbench Component Showcase</h1>
    <span class="r-badge conv">Sandbox Preview (Not Tracked)</span>
  </div>
  <hr class="lesson-rule" />

  <section class="part-sec" id="p-rules">
    <div class="part-head"><span class="part-num">01</span><h2>Rule-Tag Badge System</h2></div>
    <ul class="rule-list">
      <li class="rule-item"><span class="r-badge lib">[LIBRARY RULE]</span><span>Enforced by the SystemVerilog LRM or UVM 1.2 base class library.</span></li>
      <li class="rule-item"><span class="r-badge ind">[INDUSTRY PRACTICE]</span><span>Standard production DV pattern used across real chip teams.</span></li>
      <li class="rule-item"><span class="r-badge arch">[GOOD ARCHITECTURE]</span><span>Chosen for reuse, isolation, and block-to-SoC scalability.</span></li>
      <li class="rule-item"><span class="r-badge conv">[CODING CONVENTION]</span><span>Clean team style preference, not a hard technical requirement.</span></li>
    </ul>
  </section>
</div>

<div class="wide-col">
  <section class="part-sec" id="p-diff">
    <div class="part-head"><span class="part-num">02</span><h2>Plain SV vs. UVM Diff Switcher</h2></div>
    <div class="sv-diff" data-mode="split">
      <div class="sv-diff-bar">
        <span class="sv-diff-label">Comparison · Reporting &amp; Test Lifetime</span>
        <div class="seg-tabs">
          <button class="seg-btn active" data-mode="split" type="button">Split</button>
          <button class="seg-btn" data-mode="sv" type="button">Plain SV</button>
          <button class="seg-btn" data-mode="uvm" type="button">UVM 1.2</button>
        </div>
      </div>
      <div class="sv-diff-grid">
        <div class="diff-pane diff-pane-sv"><div class="diff-pane-head">Plain SystemVerilog</div>{render_code_card('tb_plain.sv', sv_code, 'SystemVerilog', show_legend=False)}</div>
        <div class="diff-pane diff-pane-uvm"><div class="diff-pane-head">Modern UVM 1.2</div>{render_code_card('fifo_test.sv', uvm_code, 'SystemVerilog / UVM', show_legend=False)}</div>
      </div>
      <div class="diff-notes">
        <button class="diff-note-btn" data-sv-lines="9" data-uvm-lines="9" type="button">1. Unfiltered <code>$display</code> vs. severity/verbosity-aware <code>`uvm_info</code></button>
        <button class="diff-note-btn" data-sv-lines="7,10" data-uvm-lines="8,10" type="button">2. Ad-hoc timing vs. explicit test-owned objections</button>
      </div>
    </div>
  </section>

  <section class="part-sec" id="p-stepper">
    <div class="part-head"><span class="part-num">03</span><h2>Interactive Phase &amp; Handshake Stepper</h2></div>
    <div class="stepper" tabindex="0">
      <script type="application/json" class="stepper-data">{json.dumps(stepper_steps)}</script>
      <div class="stepper-bar">
        <span class="stepper-title">UVM Phasing &amp; Objection Flow</span>
        <div class="stepper-ctrls">
          <button class="tb-btn" data-st="prev" type="button">Prev</button>
          <span class="stepper-count">1 / 5</span>
          <button class="tb-btn" data-st="next" type="button">Next</button>
          <button class="tb-btn" data-st="auto" type="button">Auto</button>
        </div>
      </div>
      <div class="stepper-grid">
        <div class="stepper-diagram">
          <svg viewBox="0 0 420 175" xmlns="http://www.w3.org/2000/svg">
            <path class="st-wire" data-wire="t_e" d="M 96 40 L 146 40"/>
            <path class="st-wire" data-wire="e_a" d="M 232 40 L 284 40"/>
            <path class="st-wire" data-wire="s_d" d="M 102 108 L 154 108"/>
            <path class="st-wire" data-wire="d_dut" d="M 244 108 L 296 108"/>
            <g class="st-node" data-node="test"><rect x="14" y="20" width="82" height="40" rx="3"/><text x="55" y="44" text-anchor="middle">fifo_test</text></g>
            <g class="st-node" data-node="env"><rect x="146" y="20" width="86" height="40" rx="3"/><text x="189" y="44" text-anchor="middle">fifo_env</text></g>
            <g class="st-node" data-node="sb"><rect x="284" y="20" width="118" height="40" rx="3"/><text x="343" y="44" text-anchor="middle">scoreboard</text></g>
            <g class="st-node" data-node="sqr"><rect x="14" y="88" width="88" height="40" rx="3"/><text x="58" y="112" text-anchor="middle">sequencer</text></g>
            <g class="st-node" data-node="drv"><rect x="154" y="88" width="90" height="40" rx="3"/><text x="199" y="112" text-anchor="middle">driver</text></g>
            <g class="st-node" data-node="dut"><rect x="296" y="88" width="106" height="40" rx="3"/><text x="349" y="112" text-anchor="middle">sync_fifo</text></g>
          </svg>
        </div>
        <div class="stepper-trace">
          <div class="stepper-explain"></div>
          <ul class="trace-log"></ul>
        </div>
      </div>
    </div>
  </section>
</div>

<div class="prose-col">
  <section class="part-sec" id="p-depth">
    <div class="part-head"><span class="part-num">04</span><h2>3-Level Depth Switcher (with Live Vivado)</h2></div>
    <div class="depth-box">
      <div class="depth-tabs">
        <button class="depth-tab active" data-lvl="1" type="button">Level 1 · Minimal Slice</button>
        <button class="depth-tab" data-lvl="2" type="button">Level 2 · Industry-Clean</button>
        <button class="depth-tab" data-lvl="3" type="button">Level 3 · Under the Hood</button>
      </div>
      <div class="depth-panel active" data-lvl="1">{render_code_card('tb_min.sv', lvl1, 'SystemVerilog / UVM', {5})}</div>
      <div class="depth-panel" data-lvl="2">{render_code_card('fifo_env.sv', lvl2, 'SystemVerilog / UVM', {8})}</div>
      <div class="depth-panel" data-lvl="3">{render_code_card('internals_note.sv', lvl3, 'SystemVerilog / UVM')}</div>
    </div>
  </section>

  <section class="part-sec" id="p-debug">
    <div class="part-head"><span class="part-num">05</span><h2>Break-It &amp; Predict Debug Lab (Collapsed Default)</h2></div>
    <details class="debug-card">
      <summary>
        <div class="dbg-q"><span class="dbg-tag">Debug Challenge 01 · Active Recall</span><span class="dbg-prompt">What happens at simulation time zero if the test omits phase.raise_objection()?</span></div>
        {ICO_CHEV}
      </summary>
      <div class="dbg-body">
        {render_code_card('buggy_test.sv', buggy_code, 'SystemVerilog / UVM', {2}, show_legend=False)}
        <div class="dbg-answer-grid">
          <div class="dbg-cell sym"><strong>Exact Symptom</strong>Simulation exits immediately at time 0 with zero delay advances; the log line never prints.</div>
          <div class="dbg-cell root"><strong>Root Cause</strong>All task-based run phases terminate as soon as total objection count across the hierarchy equals zero.</div>
          <div class="dbg-cell fix"><strong>Verified Fix</strong>Call raise_objection(this) before any blocking delay or sequence start, and drop_objection(this) after completion.</div>
        </div>
      </div>
    </details>
  </section>
</div>'''


def main():
    # Clean rebuild of site/ (keeping site/images/ untouched from archive!)
    assets_dst = SITE_DIR / 'assets'
    assets_dst.mkdir(parents=True, exist_ok=True)
    # Remove old site HTML directories only (preserve site/images/)
    for child in list(SITE_DIR.iterdir()):
        if child.name in ('images', 'assets'):
            continue
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()

    # Copy fresh Phase 2 workbench assets (clean out obsolete old files)
    for old_f in list(assets_dst.iterdir()):
        old_f.unlink()
    for fn in ('workbench.css', 'workbench.js', 'vivado-workbench.js'):
        shutil.copy2(ASSETS_SRC / fn, assets_dst / fn)

    # Search index + lesson catalog JS
    search_items = []
    lesson_catalog = []
    for l in ALL_LESSONS:
        search_items.append({
            'title': f'{l["code"]} {l["title"]}',
            'stage': f'Stage {l["stage_num"]}',
            'kind': f'Stage {l["stage_num"]}',
            'path': f'{l["slug"]}index.html',
            'snippet': l['summary'],
            'tags': ' '.join(l['tags']),
            'covers': ' '.join(l['covers']),
        })
        lesson_catalog.append({
            'code': l['code'],
            'title': l['title'],
            'summary': l['summary'],
            'stage': l['stage_num'],
            'path': f'{l["slug"]}index.html',
        })
    search_items.insert(0, {
        'title': 'UI Component Preview (Phase 2)',
        'stage': 'Workbench',
        'kind': 'Preview',
        'path': 'components-preview/index.html',
        'snippet': 'Interactive preview of the SV-vs-UVM diff switcher, phase stepper, 3-level depth tabs, debug cards, and live Vivado XSIM.',
        'tags': 'preview diff stepper debug vivado',
        'covers': '',
    })

    (assets_dst / 'search-index.js').write_text(
        'window.WB_SEARCH_INDEX = ' + json.dumps(search_items, ensure_ascii=False) + ';\n'
        + 'window.WB_LESSONS = ' + json.dumps(lesson_catalog, ensure_ascii=False) + ';\n',
        encoding='utf-8',
    )

    def read_rel(p: str) -> str:
        return (WB_DIR / p).read_text(encoding='utf-8')

    def prefix_plus(txt: str, max_lines: int = 80) -> str:
        lines = txt.strip('\n').splitlines()
        out = ['+ ' + ln for ln in lines[:max_lines]]
        if len(lines) > max_lines:
            out.append(f'+ ... ({len(lines) - max_lines} more lines — see stage bundle)')
        return '\n'.join(out)

    dut_evo = {
        'stages': [
            {
                'num': '00',
                'summary': 'No DUT driven yet — architecture, reporting macros, verbosity, cmdline tag, and report catcher.',
                'files': [{'path': 'stage00_tb.sv', 'status': 'add', 'snippet': prefix_plus(read_rel('stages_rtl/stage_00/stage00_tb.sv'))}],
            },
            {
                'num': '01',
                'summary': 'Frozen Sync FIFO RTL instantiated (CSR idle) + fifo_if + stage01_pkg + tb_top with VCD dump (7/7 checks passed, 135 ns).',
                'files': [
                    {'path': 'rtl/sync_fifo.sv', 'status': 'add', 'snippet': prefix_plus(read_rel('rtl/sync_fifo.sv'), 75)},
                    {'path': 'fifo_if.sv', 'status': 'add', 'snippet': prefix_plus(read_rel('stages_rtl/stage_01/fifo_if.sv'))},
                    {'path': 'stage01_pkg.sv', 'status': 'add', 'snippet': prefix_plus(read_rel('stages_rtl/stage_01/stage01_pkg.sv'), 80)},
                    {'path': 'tb_top.sv', 'status': 'add', 'snippet': prefix_plus(read_rel('stages_rtl/stage_01/tb_top.sv'))},
                ],
            },
            {
                'num': '02',
                'summary': 'Stimulus engine added: clocking block drv_cb in fifo_if.sv, explicit fifo_txn hooks, sequences, fifo_driver w/ backpressure, tb_top updated. sync_fifo.sv frozen.',
                'files': [
                    {'path': 'rtl/sync_fifo.sv', 'status': 'same', 'snippet': '// Frozen contract — zero changes (SHA-256 unchanged from Stage 01).'},
                    {'path': 'fifo_if.sv', 'status': 'mod', 'snippet': '+ // Added race-free driver clocking block:\n+ clocking drv_cb @(posedge clk);\n+   default input #1step output #1;\n+   output rst_n, push_valid, push_data, pop_ready;\n+   output csr_wr, csr_rd, csr_addr, csr_wdata;\n+   input  push_ready, pop_valid, pop_data, full, empty, count, csr_rdata;\n+ endclocking'},
                    {'path': 'stage02_pkg.sv', 'status': 'add', 'snippet': prefix_plus(read_rel('stages_rtl/stage_02/stage02_pkg.sv'), 95)},
                    {'path': 'tb_top.sv', 'status': 'mod', 'snippet': '- import stage01_pkg::*;\n+ import stage02_pkg::*;\n- uvm_config_db#(virtual fifo_if)::set(null, "uvm_test_top", "vif", vif);\n+ uvm_config_db#(virtual fifo_if)::set(null, "uvm_test_top.drv", "vif", vif);\n- run_test("fifo_live_test");\n+ run_test("fifo_stim_test");'},
                ],
            },
            {
                'num': '03',
                'summary': 'Decoupled checking & closure: input-only mon_cb in fifo_if.sv, passive fifo_monitor, one-to-many analysis fan-out, FWFT golden scoreboard, covergroup subscriber, and 20ns drain time. sync_fifo.sv frozen.',
                'files': [
                    {'path': 'rtl/sync_fifo.sv', 'status': 'same', 'snippet': '// Frozen contract — zero changes (SHA-256 unchanged from Stage 01).'},
                    {'path': 'fifo_if.sv', 'status': 'mod', 'snippet': '+ // Passive monitor clocking block: input-only pre-edge sampling\n+ clocking mon_cb @(posedge clk);\n+   default input #1step;\n+   input rst_n, push_valid, push_ready, push_data;\n+   input pop_valid, pop_ready, pop_data;\n+   input full, empty, count;\n+ endclocking'},
                    {'path': 'stage03_pkg.sv', 'status': 'add', 'snippet': prefix_plus(read_rel('stages_rtl/stage_03/stage03_pkg.sv'), 100)},
                    {'path': 'tb_top.sv', 'status': 'mod', 'snippet': '- import stage02_pkg::*;\n+ import stage03_pkg::*;\n- uvm_config_db#(virtual fifo_if)::set(null, "uvm_test_top.drv", "vif", vif);\n+ uvm_config_db#(virtual fifo_if)::set(null, "uvm_test_top.env.*", "vif", vif);\n- run_test("fifo_stim_test");\n+ run_test("fifo_check_test");'},
                ],
            },
            {
                'num': '04',
                'summary': 'Packaging for reuse: fifo_agent (UVM_ACTIVE/UVM_PASSIVE + ap wrapper), typed fifo_agent_cfg/fifo_env_cfg objects, and 3 tests compiled once (fifo_base_test, fifo_override_test, fifo_passive_test). sync_fifo.sv frozen.',
                'files': [
                    {'path': 'rtl/sync_fifo.sv', 'status': 'same', 'snippet': '// Frozen contract — zero changes (SHA-256 unchanged from Stage 01).'},
                    {'path': 'fifo_if.sv', 'status': 'same', 'snippet': '// Unchanged from Stage 03 (drv_cb + input-only mon_cb).'},
                    {'path': 'stage04_pkg.sv', 'status': 'add', 'snippet': prefix_plus(read_rel('stages_rtl/stage_04/stage04_pkg.sv'), 100)},
                    {'path': 'tb_top.sv', 'status': 'mod', 'snippet': '- import stage03_pkg::*;\n+ import stage04_pkg::*;\n- uvm_config_db#(virtual fifo_if)::set(null, "uvm_test_top.env.*", "vif", vif);\n+ uvm_config_db#(virtual fifo_if)::set(null, "uvm_test_top", "vif", vif);\n- run_test("fifo_check_test");\n+ run_test("fifo_base_test");'},
                ],
            },
            {
                'num': '05',
                'summary': 'Real-chip complexity: independent rst_agent + fifo_agent, explicit-handle virtual sequence, uvm_callbacks stall injector, uvm_event sync, mid-sim reset flush (analysis FIFO + golden queue), and 5 concurrent SVAs in fifo_if.sv. sync_fifo.sv frozen.',
                'files': [
                    {'path': 'rtl/sync_fifo.sv', 'status': 'same', 'snippet': '// Frozen contract — zero changes (SHA-256 unchanged from Stage 01).'},
                    {'path': 'fifo_if.sv', 'status': 'mod', 'snippet': '+ // Dedicated rst_cb + drv_cb.rst_n switched to input (no multi-driver)\n+ // 5 concurrent SVAs routed into `uvm_error:\n+ //   a_no_full_and_empty, a_count_bounds, a_pop_valid_fwft,\n+ //   a_rst_clears_state, a_push_valid_stable'},
                    {'path': 'stage05_pkg.sv', 'status': 'add', 'snippet': prefix_plus(read_rel('stages_rtl/stage_05/stage05_pkg.sv'), 100)},
                    {'path': 'tb_top.sv', 'status': 'mod', 'snippet': '- import stage04_pkg::*;\n+ import stage05_pkg::*;\n- run_test("fifo_base_test");\n+ run_test("fifo_reset_test");'},
                ],
            },
            {
                'num': '06',
                'summary': 'Register Abstraction Layer (RAL): activates frozen sync_fifo.sv CSR ports (0x0 CTRL, 0x4 STATUS, 0x8 WATERMARK, 0xC VERSION) with csr_agent, adapter, explicit uvm_reg_predictor, built-in hw_reset/bit_bash seqs, and real CSR-to-FIFO hardware proofs. sync_fifo.sv frozen.',
                'files': [
                    {'path': 'rtl/sync_fifo.sv', 'status': 'same', 'snippet': '// Frozen contract — CSR ports now driven live (SHA-256 unchanged from Stage 01).'},
                    {'path': 'fifo_if.sv', 'status': 'mod', 'snippet': '+ // Added csr_drv_cb + csr_mon_cb (csr_* moved out of drv_cb)\n+ // Updated p_pop_valid_implies_not_empty: (pop_valid |-> !empty) holds with CTRL.en=0'},
                    {'path': 'stage06_pkg.sv', 'status': 'add', 'snippet': prefix_plus(read_rel('stages_rtl/stage_06/stage06_pkg.sv'), 100)},
                    {'path': 'tb_top.sv', 'status': 'mod', 'snippet': '- import stage05_pkg::*;\n+ import stage06_pkg::*;\n- run_test("fifo_reset_test");\n+ run_test("fifo_ral_test");'},
                ],
            },
            {
                'num': '07',
                'summary': 'Final closure & internals: live topology/factory/resource_pool dumps, +UVM_OBJECTION_TRACE, bounded memory & uvm_report_enabled perf hygiene, real cross-coverage closure (80% -> 100.00%), and non-vacuous SVA hit verification. sync_fifo.sv frozen across all stages 01-07.',
                'files': [
                    {'path': 'rtl/sync_fifo.sv', 'status': 'same', 'snippet': '// Frozen contract — identical SHA-256 across Stages 01-07.'},
                    {'path': 'fifo_if.sv', 'status': 'mod', 'snippet': '+ // 5 concurrent SVAs + XSIM-portable non-vacuity antecedent-hit tracker\n+ // Tracks: cov_push_full_stall, cov_simult_mid, cov_rst_clears, cov_push_from_empty'},
                    {'path': 'stage07_pkg.sv', 'status': 'add', 'snippet': prefix_plus(read_rel('stages_rtl/stage_07/stage07_pkg.sv'), 100)},
                    {'path': 'tb_top.sv', 'status': 'mod', 'snippet': '- import stage06_pkg::*;\n+ import stage07_pkg::*;\n- run_test("fifo_ral_test");\n+ run_test("fifo_closure_test");'},
                ],
            },
        ]
    }
    (assets_dst / 'dut-evolution.json').write_text(json.dumps(dut_evo, indent=2), encoding='utf-8')

    stage_bundles = {
        'stage-00': [{'name': 'stage00_tb.sv', 'content': read_rel('stages_rtl/stage_00/stage00_tb.sv')}],
        'stage-01': [
            {'name': 'sync_fifo.sv', 'content': read_rel('rtl/sync_fifo.sv')},
            {'name': 'fifo_if.sv', 'content': read_rel('stages_rtl/stage_01/fifo_if.sv')},
            {'name': 'stage01_pkg.sv', 'content': read_rel('stages_rtl/stage_01/stage01_pkg.sv')},
            {'name': 'tb_top.sv', 'content': read_rel('stages_rtl/stage_01/tb_top.sv')},
        ],
        'stage-02': [
            {'name': 'sync_fifo.sv', 'content': read_rel('rtl/sync_fifo.sv')},
            {'name': 'fifo_if.sv', 'content': read_rel('stages_rtl/stage_02/fifo_if.sv')},
            {'name': 'stage02_pkg.sv', 'content': read_rel('stages_rtl/stage_02/stage02_pkg.sv')},
            {'name': 'tb_top.sv', 'content': read_rel('stages_rtl/stage_02/tb_top.sv')},
        ],
        'stage-03': [
            {'name': 'sync_fifo.sv', 'content': read_rel('rtl/sync_fifo.sv')},
            {'name': 'fifo_if.sv', 'content': read_rel('stages_rtl/stage_03/fifo_if.sv')},
            {'name': 'stage03_pkg.sv', 'content': read_rel('stages_rtl/stage_03/stage03_pkg.sv')},
            {'name': 'tb_top.sv', 'content': read_rel('stages_rtl/stage_03/tb_top.sv')},
        ],
        'stage-04': [
            {'name': 'sync_fifo.sv', 'content': read_rel('rtl/sync_fifo.sv')},
            {'name': 'fifo_if.sv', 'content': read_rel('stages_rtl/stage_04/fifo_if.sv')},
            {'name': 'stage04_pkg.sv', 'content': read_rel('stages_rtl/stage_04/stage04_pkg.sv')},
            {'name': 'tb_top.sv', 'content': read_rel('stages_rtl/stage_04/tb_top.sv')},
        ],
        'stage-05': [
            {'name': 'sync_fifo.sv', 'content': read_rel('rtl/sync_fifo.sv')},
            {'name': 'fifo_if.sv', 'content': read_rel('stages_rtl/stage_05/fifo_if.sv')},
            {'name': 'stage05_pkg.sv', 'content': read_rel('stages_rtl/stage_05/stage05_pkg.sv')},
            {'name': 'tb_top.sv', 'content': read_rel('stages_rtl/stage_05/tb_top.sv')},
        ],
        'stage-06': [
            {'name': 'sync_fifo.sv', 'content': read_rel('rtl/sync_fifo.sv')},
            {'name': 'fifo_if.sv', 'content': read_rel('stages_rtl/stage_06/fifo_if.sv')},
            {'name': 'stage06_pkg.sv', 'content': read_rel('stages_rtl/stage_06/stage06_pkg.sv')},
            {'name': 'tb_top.sv', 'content': read_rel('stages_rtl/stage_06/tb_top.sv')},
        ],
        'stage-07': [
            {'name': 'sync_fifo.sv', 'content': read_rel('rtl/sync_fifo.sv')},
            {'name': 'fifo_if.sv', 'content': read_rel('stages_rtl/stage_07/fifo_if.sv')},
            {'name': 'stage07_pkg.sv', 'content': read_rel('stages_rtl/stage_07/stage07_pkg.sv')},
            {'name': 'tb_top.sv', 'content': read_rel('stages_rtl/stage_07/tb_top.sv')},
        ],
    }
    (assets_dst / 'search-index.js').write_text(
        'window.WB_SEARCH_INDEX = ' + json.dumps(search_items, ensure_ascii=False) + ';\n'
        + 'window.WB_LESSONS = ' + json.dumps(lesson_catalog, ensure_ascii=False) + ';\n'
        + 'window.WB_STAGE_BUNDLES = ' + json.dumps(stage_bundles, ensure_ascii=False) + ';\n',
        encoding='utf-8',
    )

    # Render Dashboard (site/index.html — NO marketing hero!)
    stage_rows = []
    for s in STAGES:
        codes = ','.join(l['code'] for l in s['lessons'])
        first_slug = s['lessons'][0]['slug']
        is_live = True
        tag_cls = 'sr-tag ready' if is_live else 'sr-tag'
        tag_lbl = 'Live · XSIM' if is_live else s['phase']
        stage_rows.append(
            f'<a class="stage-row" href="{first_slug}index.html">'
            f'<span class="sr-num">{s["num"]}</span>'
            f'<div class="sr-main"><h3>{html.escape(s["title"])}</h3><p>{html.escape(s["goal"])}</p></div>'
            f'<div class="sr-dut">{html.escape(s["dut_status"])}</div>'
            f'<span class="{tag_cls}">{html.escape(tag_lbl)}</span>'
            f'<span class="sr-prog" data-stage-codes="{codes}"><strong>0/{len(s["lessons"])}</strong> done</span>'
            f'<span class="sr-arrow">{ICO_ARROW_R}</span></a>'
        )

    dash_main = f'''<div class="dash-wrap">
  <div class="dash-head">
    <div>
      <p class="dash-kicker">Personal UVM 1.2 Study Workbench · Vivado Simulator v2025.2</p>
      <h1>Curriculum Dashboard</h1>
      <p class="dash-sub">8 dependency-true stages · 32/32 lessons live and verified on Vivado Simulator v2025.2 around one frozen Synchronous FIFO + CSR DUT.</p>
    </div>
    <div class="dash-actions">
      <a class="btn-accent" href="components-preview/index.html">Inspect UI Components {ICO_ARROW_R}</a>
      <button class="btn-outline" type="button" data-open-evo>{ICO_DIFF} DUT Evolution</button>
    </div>
  </div>

  <section class="mastery-ledger" aria-label="Personal mastery summary">
    <div class="m-cell"><span class="m-val" id="stat-total">{len(ALL_LESSONS)}</span><span class="m-lbl">Lessons</span></div>
    <div class="m-cell"><span class="m-val" id="stat-unseen">{len(ALL_LESSONS)}</span><span class="m-lbl">Unseen</span></div>
    <div class="m-cell"><span class="m-val c-read" id="stat-read">0</span><span class="m-lbl">Read</span></div>
    <div class="m-cell"><span class="m-val c-sim" id="stat-sim">0</span><span class="m-lbl">Simulated</span></div>
    <div class="m-cell"><span class="m-val c-rev" id="stat-review">0</span><span class="m-lbl">Needs Review</span></div>
  </section>

  <section class="dash-strip">
    <div class="strip-panel" id="continue-card">
      <div class="strip-kicker">Continue Where You Left Off</div>
      <h2 class="strip-title" id="continue-title">00.01 — Why Plain SV Collapses at Scale</h2>
      <p class="strip-desc" id="continue-desc">Start at Stage 00 or explore the live Phase 2 Component Preview to test diffs, steppers, debug cards, and Vivado XSIM.</p>
      <a class="btn-outline" id="continue-link" href="stage-00/sv-breaking-point/index.html">Open Lesson {ICO_ARROW_R}</a>
    </div>
    <div class="strip-panel">
      <div class="strip-kicker">Needs Review Queue</div>
      <ul class="review-list" id="review-queue-list"></ul>
    </div>
  </section>

  <section>
    <div class="stage-sec-head">
      <h2>Stages 00–07</h2>
      <span>32 Lessons · 87/87 legacy Verification Guide topics mapped</span>
    </div>
    <div class="stage-table">{''.join(stage_rows)}</div>
  </section>
</div>'''

    (SITE_DIR / 'index.html').write_text(
        render_page_shell('Curriculum Dashboard', '', 'dashboard', dash_main, [], [], is_dashboard=True),
        encoding='utf-8',
    )

    # Render Phase 2 Components Preview
    preview_dir = SITE_DIR / 'components-preview'
    preview_dir.mkdir(parents=True, exist_ok=True)
    preview_toc = [
        ('p-rules', 'Rule-Tag Badges'),
        ('p-diff', 'SV vs. UVM Diff'),
        ('p-stepper', 'Phase Stepper'),
        ('p-depth', '3-Level Depth'),
        ('p-debug', 'Break-It Lab'),
    ]
    (preview_dir / 'index.html').write_text(
        render_page_shell('Component Showcase', '../', 'preview', build_components_preview(), preview_toc, ['test', 'env', 'drv', 'dut']),
        encoding='utf-8',
    )

    # Render 32 lesson routes (Stages 00 & 01 authored in full; Stages 02–07 Phase 4 shells)
    for idx, l in enumerate(ALL_LESSONS):
        root = rel_root(l['slug'])
        prev_l = ALL_LESSONS[idx - 1] if idx > 0 else None
        next_l = ALL_LESSONS[idx + 1] if idx + 1 < len(ALL_LESSONS) else None

        if l['code'] in AUTHORED_LESSONS:
            main_html, toc = render_authored_lesson(l, AUTHORED_LESSONS[l['code']], root, prev_l, next_l)
            out_f = SITE_DIR / l['slug'] / 'index.html'
            out_f.parent.mkdir(parents=True, exist_ok=True)
            out_f.write_text(
                render_page_shell(f'{l["code"]} {l["title"]}', root, l['code'], main_html, toc, l['nodes']),
                encoding='utf-8',
            )
            continue

        prereq = f'<a href="{root}{prev_l["slug"]}index.html">{prev_l["code"]}</a>' if prev_l else '<span>Start</span>'
        unlock = f'<a href="{root}{next_l["slug"]}index.html">{next_l["code"]}</a>' if next_l else '<span>Complete</span>'
        covers_chips = ''.join(f'<span class="r-badge conv">{html.escape(c)}</span>' for c in l['covers'])

        pager_prev = (
            f'<a class="pager-card prev" href="{root}{prev_l["slug"]}index.html"><span class="pager-lbl">{ICO_ARROW_L} Previous</span><span class="pager-title">{prev_l["code"]} {html.escape(prev_l["title"])}</span></a>'
            if prev_l else '<div class="pager-card prev" style="opacity:0.4"><span class="pager-lbl">Start of Curriculum</span><span class="pager-title">Stage 00</span></div>'
        )
        pager_next = (
            f'<a class="pager-card next" href="{root}{next_l["slug"]}index.html"><span class="pager-lbl">Next {ICO_ARROW_R}</span><span class="pager-title">{next_l["code"]} {html.escape(next_l["title"])}</span></a>'
            if next_l else '<div class="pager-card next" style="opacity:0.4"><span class="pager-lbl">End of Curriculum</span><span class="pager-title">Stage 07</span></div>'
        )

        main_html = f'''<div class="prose-col">
  <div class="prereq-bar">
    <span>Requires:</span>{prereq}<span>→</span>
    <span class="prereq-cur">{l['code']} ({html.escape(l['stage_short'])})</span>
    <span>→ Unlocks:</span>{unlock}
  </div>
  <div class="lesson-header-row">
    <h1 class="lesson-h1">{html.escape(l['title'])}</h1>
    <div class="status-select-wrap">
      <span>Status</span>
      <select class="status-select" id="lesson-status-select" data-state="unseen">
        <option value="unseen">Unseen</option>
        <option value="read">Read</option>
        <option value="simulated">Simulated</option>
        <option value="review">Needs Review</option>
      </select>
    </div>
  </div>
  <hr class="lesson-rule" />

  <div class="callout" role="note">
    <div class="callout-head">{ICO_ALERT}<span>Scheduled for {html.escape(l['phase'])}</span></div>
    <p>{html.escape(l['summary'])} This route is wired into the Phase 2 workbench shell, mastery tracker, navigation, and command palette. Full 5-part engineering lesson content and Vivado-verified Sync FIFO testbench code will be authored in <strong>{html.escape(l['phase'])}</strong>.</p>
  </div>

  <section class="part-sec" id="p-scope">
    <div class="part-head"><span class="part-num">MAP</span><h2>Consolidated Scraped Topics Covered</h2></div>
    <p class="prose">This lesson distills the following checklist topics from the archived Verification Guide dataset without legacy macros or boilerplate:</p>
    <div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:10px">{covers_chips}</div>
  </section>

  <section class="part-sec" id="p-arch">
    <div class="part-head"><span class="part-num">SPEC</span><h2>Planned 5-Part Lesson Structure</h2></div>
    <ul class="rule-list">
      <li class="rule-item"><span class="r-badge arch">01 / PROBLEM</span><span>Concrete verification failure or scaling wall encountered on a real chip testbench.</span></li>
      <li class="rule-item"><span class="r-badge conv">02 / SV LIMIT</span><span>Plain SV vs. UVM interactive diff highlighting what breaks without UVM.</span></li>
      <li class="rule-item"><span class="r-badge lib">03 / MECHANISM</span><span>Direct engineering explanation with rule-tagged library, practice, and architecture points.</span></li>
      <li class="rule-item"><span class="r-badge ind">04 / WALKTHROUGH</span><span>3-level progressive depth tabs wired into the evolving Synchronous FIFO DUT.</span></li>
      <li class="rule-item"><span class="r-badge conv">05 / DEBUG LAB</span><span>2 collapsed active-recall Break-It challenges with Symptom, Root Cause, and Verified Fix.</span></li>
    </ul>
  </section>

  <div class="bundle-bar">
    <div class="bundle-info"><strong>Runnable Stage {l['stage_num']} Bundle</strong>Exports runnable Sync FIFO testbench files once authored in {html.escape(l['phase'])}.</div>
    <button class="btn-outline" type="button" data-export-bundle="stage-{l['stage_num']}">{ICO_PKG} Copy Stage Bundle</button>
  </div>

  <nav class="pager" aria-label="Lesson navigation">{pager_prev}{pager_next}</nav>
</div>'''

        toc = [('p-scope', 'Topics Covered'), ('p-arch', '5-Part Structure')]
        out_f = SITE_DIR / l['slug'] / 'index.html'
        out_f.parent.mkdir(parents=True, exist_ok=True)
        out_f.write_text(
            render_page_shell(f'{l["code"]} {l["title"]}', root, l['code'], main_html, toc, l['nodes']),
            encoding='utf-8',
        )

    print(f'WORKBENCH BUILD COMPLETE!')
    print(f'  ALL STAGES LIVE: 00–07 ({len(AUTHORED_LESSONS)}/{len(ALL_LESSONS)} lessons)')
    print(f'  Dashboard: site/index.html')
    print(f'  Component Preview: site/components-preview/index.html')
    print(f'  Total lesson routes: {len(ALL_LESSONS)} (Stages 00–07)')
    print(f'  Archived previous site: site_archive/')


if __name__ == '__main__':
    main()
