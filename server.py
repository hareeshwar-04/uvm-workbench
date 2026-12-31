#!/usr/bin/env python3
"""Local dark-theme UVM Verification Guide server with live Vivado XSIM integration."""

import functools
import http.server
import json
import os
import re
import shutil
import signal
import socketserver
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE_DIR = Path(__file__).resolve().parent
SITE_DIR = BASE_DIR / 'site'
RUNS_DIR = Path(tempfile.gettempdir()) / 'vg_vivado_runs'
RUNS_DIR.mkdir(parents=True, exist_ok=True)

HOST = '127.0.0.1'
PORT = int(os.environ.get('VG_PORT', '8765'))
SIM_TIMEOUT_SEC = 60
MAX_STORED_RUNS = 5

# Locate Vivado binaries once at startup
XVLOG = shutil.which('xvlog') or '/home/hareeshwar/AMDDesignTools/2025.2/Vivado/bin/xvlog'
XELAB = shutil.which('xelab') or '/home/hareeshwar/AMDDesignTools/2025.2/Vivado/bin/xelab'
XSIM = shutil.which('xsim') or '/home/hareeshwar/AMDDesignTools/2025.2/Vivado/bin/xsim'

_VIVADO_INFO = None
_ACTIVE_LOCK = threading.Lock()
_ACTIVE_PROC = None
_RUN_REGISTRY = {}


def get_vivado_info() -> dict:
    global _VIVADO_INFO
    if _VIVADO_INFO is not None:
        return _VIVADO_INFO
    exists = all(Path(b).is_file() and os.access(b, os.X_OK) for b in (XVLOG, XELAB, XSIM))
    version = 'Unavailable'
    if exists:
        try:
            r = subprocess.run([XVLOG, '--version'], capture_output=True, text=True, timeout=15)
            version = (r.stdout or r.stderr).strip().splitlines()[0] if (r.stdout or r.stderr).strip() else 'Vivado Simulator'
        except Exception as e:
            version = f'Error: {e}'
    _VIVADO_INFO = {
        'available': exists,
        'version': version,
        'xvlog': XVLOG,
        'xelab': XELAB,
        'xsim': XSIM,
    }
    return _VIVADO_INFO


def sanitize_filename(name: str, fallback: str = 'snippet.sv') -> str:
    name = (name or '').strip()
    name = os.path.basename(name)
    name = re.sub(r'[^A-Za-z0-9_.\-]', '_', name)
    if not name or name in ('.', '..'):
        return fallback
    if not re.search(r'\.(sv|svh|v|vh)$', name, re.I):
        name += '.sv'
    return name


def detect_top_modules(files: list[dict]) -> list[str]:
    mods = []
    for f in files:
        content = f.get('content', '')
        # strip comments before regex
        clean = re.sub(r'//[^\n]*|/\*[\s\S]*?\*/', '', content)
        for m in re.finditer(r'\bmodule\s+([A-Za-z_]\w*)\b', clean):
            name = m.group(1)
            if name not in mods:
                mods.append(name)
    # Sort likely testbench tops first
    def score(n: str):
        nl = n.lower()
        if nl in ('tbench_top', 'tb_top', 'top', 'tb'):
            return 0
        if 'tb' in nl or 'testbench' in nl or 'top' in nl:
            return 1
        return 2
    return sorted(mods, key=score)


def parse_diagnostics(log: str) -> list[dict]:
    diags = []
    seen = set()
    # ERROR: [VRFC 10-2063] ... [/path/file.sv:12]
    for m in re.finditer(r'^(ERROR|WARNING|CRITICAL WARNING):\s*(?:\[[^\]]+\]\s*)?(.+?)(?:\s+\[([^\]\s:]+):(\d+)\])?$', log, re.M):
        sev, msg, fpath, ln = m.group(1), m.group(2).strip(), m.group(3) or '', int(m.group(4)) if m.group(4) else 0
        fname = os.path.basename(fpath) if fpath else ''
        key = (sev, fname, ln, msg)
        if key not in seen:
            seen.add(key)
            diags.append({'severity': sev, 'file': fname, 'line': ln, 'message': msg})
    # UVM_ERROR / UVM_FATAL lines
    for m in re.finditer(r'^(UVM_ERROR|UVM_FATAL)\s+([^\s(]+)\((\d+)\)\s*@\s*[^:]+:\s*(.+)$', log, re.M):
        sev, fpath, ln, msg = m.group(1), m.group(2), int(m.group(3)), m.group(4).strip()
        fname = os.path.basename(fpath)
        key = (sev, fname, ln, msg)
        if key not in seen:
            seen.add(key)
            diags.append({'severity': sev, 'file': fname, 'line': ln, 'message': msg})
    return diags[:80]


def count_uvm_messages(log: str) -> dict:
    # Prefer authoritative counts from "--- UVM Report Summary ---" when present
    sm = re.search(
        r'UVM_INFO\s*:\s*(\d+)\s*\nUVM_WARNING\s*:\s*(\d+)\s*\nUVM_ERROR\s*:\s*(\d+)\s*\nUVM_FATAL\s*:\s*(\d+)',
        log,
    )
    if sm:
        return {
            'info': int(sm.group(1)),
            'warning': int(sm.group(2)),
            'error': int(sm.group(3)),
            'fatal': int(sm.group(4)),
        }
    return {
        'info': len(re.findall(r'^UVM_INFO\s+[^:\s]', log, re.M)),
        'warning': len(re.findall(r'^UVM_WARNING\s+[^:\s]', log, re.M)),
        'error': len(re.findall(r'^UVM_ERROR\s+[^:\s]', log, re.M)),
        'fatal': len(re.findall(r'^UVM_FATAL\s+[^:\s]', log, re.M)),
    }


def parse_vcd(vcd_path: Path, max_signals: int = 40, max_changes: int = 400) -> dict:
    text = vcd_path.read_text(encoding='utf-8', errors='replace')
    timescale = '1ns'
    ts_m = re.search(r'\$timescale\s+([\s\S]*?)\$end', text)
    if ts_m:
        timescale = re.sub(r'\s+', '', ts_m.group(1))

    scope = []
    id_to_sigs = {}
    signals_meta = []
    seen_short = set()
    end_def = text.find('$enddefinitions')
    header = text[:end_def] if end_def >= 0 else text
    body = text[end_def:] if end_def >= 0 else ''

    for line in header.splitlines():
        line = line.strip()
        if line.startswith('$scope'):
            parts = line.split()
            if len(parts) >= 3:
                scope.append(parts[2])
        elif line.startswith('$upscope'):
            if scope:
                scope.pop()
        elif line.startswith('$var'):
            parts = line.split()
            # $var wire 1 ! clk $end
            if len(parts) >= 5:
                width = int(parts[2]) if parts[2].isdigit() else 1
                sym = parts[3]
                name = parts[4]
                # Deduplicate identical port mirrors (e.g., tb_top.clk vs tb_top.vif.clk vs tb_top.dut.clk)
                dedup_key = (name, width)
                if dedup_key in seen_short:
                    continue
                full = '.'.join(scope + [name])
                if len(signals_meta) < max_signals:
                    seen_short.add(dedup_key)
                    sig_idx = len(signals_meta)
                    signals_meta.append({'name': full, 'short': name, 'width': width, 'changes': []})
                    id_to_sigs.setdefault(sym, []).append(sig_idx)

    cur_time = 0
    end_time = 0
    for line in body.splitlines():
        line = line.strip()
        if not line or line.startswith('$'):
            continue
        if line.startswith('#'):
            try:
                cur_time = int(line[1:])
                if cur_time > end_time:
                    end_time = cur_time
            except ValueError:
                pass
        elif line[0] in '01xXzZ':
            val = line[0]
            sym = line[1:]
            for idx in id_to_sigs.get(sym, ()):
                ch = signals_meta[idx]['changes']
                if len(ch) < max_changes:
                    if not ch or ch[-1][1] != val:
                        ch.append([cur_time, val])
        elif line[0] in 'bBrR':
            parts = line.split()
            if len(parts) == 2:
                raw_v, sym = parts[0][1:].strip(), parts[1].strip()
                for idx in id_to_sigs.get(sym, ()):
                    w = signals_meta[idx]['width']
                    if line[0] in 'bB' and re.fullmatch(r'[01]+', raw_v):
                        iv = int(raw_v, 2)
                        hex_digits = max(1, (w + 3) // 4)
                        val = f'0x{iv:0{hex_digits}X}' if w > 4 else f'0x{iv:X}'
                    elif line[0] in 'bB' and raw_v.lower() == 'x':
                        val = 'X'
                    elif line[0] in 'bB' and raw_v.lower() == 'z':
                        val = 'Z'
                    else:
                        val = raw_v.upper() if line[0] in 'bB' else raw_v
                    ch = signals_meta[idx]['changes']
                    if len(ch) < max_changes:
                        if not ch or ch[-1][1] != val:
                            ch.append([cur_time, val])

    return {
        'timescale': timescale,
        'end_time': max(end_time, 1),
        'signals': [s for s in signals_meta if s['changes']],
    }


def prune_old_runs():
    while len(_RUN_REGISTRY) > MAX_STORED_RUNS:
        oldest_id = next(iter(_RUN_REGISTRY))
        info = _RUN_REGISTRY.pop(oldest_id, None)
        if info:
            shutil.rmtree(info['dir'], ignore_errors=True)


def run_step(cmd: list[str], cwd: Path, timeout: int) -> tuple[int, str, bool]:
    global _ACTIVE_PROC
    with _ACTIVE_LOCK:
        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding='utf-8',
            errors='replace',
            start_new_session=True,
        )
        _ACTIVE_PROC = proc
    timed_out = False
    try:
        out, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except Exception:
            pass
        out, _ = proc.communicate()
    finally:
        with _ACTIVE_LOCK:
            if _ACTIVE_PROC is proc:
                _ACTIVE_PROC = None
    return proc.returncode, out or '', timed_out


def stop_active_run() -> bool:
    with _ACTIVE_LOCK:
        proc = _ACTIVE_PROC
        if proc and proc.poll() is None:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                return True
            except Exception:
                return False
    return False


def execute_vivado_run(payload: dict) -> dict:
    info = get_vivado_info()
    if not info['available']:
        return {'ok': False, 'stage': 'env', 'log': 'Vivado Simulator (xvlog/xelab/xsim) was not found on this device.', 'diagnostics': [], 'uvm': {'info': 0, 'warning': 0, 'error': 0, 'fatal': 0}}

    files = payload.get('files') or []
    if not files:
        code = payload.get('code', '')
        files = [{'name': payload.get('filename', 'snippet.sv'), 'content': code}]

    # Sanitize & write files
    sim_id = uuid.uuid4().hex[:12]
    run_dir = RUNS_DIR / sim_id
    run_dir.mkdir(parents=True, exist_ok=True)

    used_names = set()
    clean_files = []
    file_paths = []
    for i, f in enumerate(files):
        fname = sanitize_filename(f.get('name', f'file_{i+1}.sv'), f'file_{i+1}.sv')
        base, ext = os.path.splitext(fname)
        n = 2
        while fname in used_names:
            fname = f'{base}_{n}{ext}'
            n += 1
        used_names.add(fname)
        content = str(f.get('content', ''))
        # Optional wrap if requested
        (run_dir / fname).write_text(content, encoding='utf-8')
        clean_files.append({'name': fname, 'content': content})
        file_paths.append(fname)

    auto_tops = detect_top_modules(clean_files)
    requested_top = (payload.get('top') or '').strip()
    top_module = requested_top if re.fullmatch(r'[A-Za-z_]\w*', requested_top) else (auto_tops[0] if auto_tops else '')

    uvm_test = (payload.get('uvm_test') or '').strip()
    hide_relnotes = bool(payload.get('hide_relnotes', True))
    auto_uvm = bool(payload.get('auto_uvm', True))
    extra_plusargs = (payload.get('plusargs') or '').strip()
    use_uvm = bool(payload.get('use_uvm', True))

    full_log = []
    t_start = time.monotonic()

    # Stage 1: xvlog
    # Exclude .svh header files from direct compilation list (they're `include'd)
    compile_files = [fn for fn in file_paths if not fn.lower().endswith(('.svh', '.vh'))]
    if not compile_files:
        compile_files = file_paths

    # Auto UVM Prelude: if none of the files include uvm_macros.svh / import uvm_pkg::*,
    # compile them in a single compilation unit with a lightweight wrapper so EDA Playground
    # snippets from verificationguide.com work cleanly in Vivado XSIM!
    combined_src = '\n'.join(f['content'] for f in clean_files)
    uses_uvm_syntax = bool(re.search(r'(`uvm_|\buvm_[a-z_]+\b)', combined_src))
    has_uvm_hdr = ('uvm_macros.svh' in combined_src) or ('import uvm_pkg' in combined_src)
    if use_uvm and auto_uvm and uses_uvm_syntax and not has_uvm_hdr:
        prelude_lines = ['`include "uvm_macros.svh"', 'import uvm_pkg::*;']
        for fn in compile_files:
            prelude_lines.append(f'`include "{fn}"')
        (run_dir / '__vg_unit.sv').write_text('\n'.join(prelude_lines) + '\n', encoding='utf-8')
        compile_files = ['__vg_unit.sv']
        full_log.append('INFO: [VG-XSIM] Auto UVM prelude active (injected uvm_macros.svh + import uvm_pkg::* and ordered includes).')

    cmd_vlog = [XVLOG, '-sv'] + (['-L', 'uvm'] if use_uvm else []) + ['-i', str(run_dir)] + compile_files
    rc, out, timed_out = run_step(cmd_vlog, run_dir, SIM_TIMEOUT_SEC)
    full_log.append(f'=== [1/3] COMPILE: xvlog {" ".join(cmd_vlog[1:])} ===\n{out.strip()}')
    if timed_out or rc != 0:
        combined = '\n\n'.join(full_log)
        if timed_out:
            combined += f'\n\nERROR: Compilation timed out after {SIM_TIMEOUT_SEC}s.'
        shutil.rmtree(run_dir, ignore_errors=True)
        return {
            'ok': False,
            'stage': 'compile',
            'sim_id': sim_id,
            'duration_ms': int((time.monotonic() - t_start) * 1000),
            'top_module': top_module,
            'top_candidates': auto_tops,
            'files_used': compile_files,
            'log': combined,
            'uvm': count_uvm_messages(combined),
            'diagnostics': parse_diagnostics(combined),
            'has_vcd': False,
        }

    # Check we have a top module to elaborate
    if not top_module:
        combined = '\n\n'.join(full_log) + (
            '\n\nINFO: Compilation succeeded! No `module ... endmodule` found to elaborate/simulate.\n'
            'Tip: Click "Wrap in UVM Harness" or "Load All Page Snippets" to run partial class/snippet code.'
        )
        shutil.rmtree(run_dir, ignore_errors=True)
        return {
            'ok': True,
            'stage': 'compile_only',
            'sim_id': sim_id,
            'duration_ms': int((time.monotonic() - t_start) * 1000),
            'top_module': '',
            'top_candidates': auto_tops,
            'files_used': compile_files,
            'log': combined,
            'uvm': count_uvm_messages(combined),
            'diagnostics': parse_diagnostics(combined),
            'has_vcd': False,
        }

    # Stage 2: xelab
    snap = 'vg_sim'
    cmd_elab = [XELAB, '-debug', 'typical'] + (['-L', 'uvm'] if use_uvm else []) + [top_module, '-s', snap]
    rc, out, timed_out = run_step(cmd_elab, run_dir, SIM_TIMEOUT_SEC)
    full_log.append(f'=== [2/3] ELABORATE: xelab {" ".join(cmd_elab[1:])} ===\n{out.strip()}')
    if timed_out or rc != 0:
        combined = '\n\n'.join(full_log)
        if timed_out:
            combined += f'\n\nERROR: Elaboration timed out after {SIM_TIMEOUT_SEC}s.'
        shutil.rmtree(run_dir, ignore_errors=True)
        return {
            'ok': False,
            'stage': 'elab',
            'sim_id': sim_id,
            'duration_ms': int((time.monotonic() - t_start) * 1000),
            'top_module': top_module,
            'top_candidates': auto_tops,
            'files_used': compile_files,
            'log': combined,
            'uvm': count_uvm_messages(combined),
            'diagnostics': parse_diagnostics(combined),
            'has_vcd': False,
        }

    # Stage 3: xsim
    cmd_sim = [XSIM, snap, '-R']
    if hide_relnotes and use_uvm:
        cmd_sim += ['-testplusarg', 'UVM_NO_RELNOTES']
    if uvm_test and re.fullmatch(r'[A-Za-z_]\w*', uvm_test):
        cmd_sim += ['-testplusarg', f'UVM_TESTNAME={uvm_test}']
    if extra_plusargs:
        for tok in extra_plusargs.split():
            tok_clean = tok.lstrip('+')
            if re.fullmatch(r'[A-Za-z0-9_=.,:-]+', tok_clean):
                cmd_sim += ['-testplusarg', tok_clean]

    rc, out, timed_out = run_step(cmd_sim, run_dir, SIM_TIMEOUT_SEC)
    if hide_relnotes and use_uvm:
        # XSIM 2025.2 still emits UVM/RELNOTES notice despite +UVM_NO_RELNOTES on some builds
        out = re.sub(
            r'UVM_INFO\s+[^\n]*\[UVM/RELNOTES\][\s\S]*?\(Specify \+UVM_NO_RELNOTES to turn off this notice\)\s*\n?',
            '',
            out,
        )
    full_log.append(f'=== [3/3] SIMULATE: xsim {" ".join(cmd_sim[1:])} ===\n{out.strip()}')
    combined = '\n\n'.join(full_log)
    if timed_out:
        combined += f'\n\nERROR: Simulation timed out after {SIM_TIMEOUT_SEC}s (infinite loop guard).'

    vcds = sorted(run_dir.glob('*.vcd'))
    has_vcd = bool(vcds)

    _RUN_REGISTRY[sim_id] = {
        'dir': run_dir,
        'snap': snap,
        'vcd': vcds[0] if has_vcd else None,
        'created': time.time(),
    }
    prune_old_runs()

    uvm_counts = count_uvm_messages(combined)
    ok = (not timed_out) and rc == 0 and uvm_counts['fatal'] == 0
    return {
        'ok': ok,
        'stage': 'sim',
        'sim_id': sim_id,
        'duration_ms': int((time.monotonic() - t_start) * 1000),
        'top_module': top_module,
        'top_candidates': auto_tops,
        'files_used': compile_files,
        'log': combined,
        'uvm': uvm_counts,
        'diagnostics': parse_diagnostics(combined),
        'has_vcd': has_vcd,
        'vcd_name': vcds[0].name if has_vcd else '',
    }


class VGHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        first = str(args[0]) if args else ''
        if '/api/' in first or 'code ' in fmt:
            super().log_message(fmt, *args)

    def _send_json(self, obj: dict, status: int = 200):
        body = json.dumps(obj).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == '/favicon.ico':
            self.send_response(204)
            self.end_headers()
            return
        if parsed.path == '/api/status':
            return self._send_json(get_vivado_info())
        if parsed.path == '/api/vcd':
            qs = parse_qs(parsed.query)
            sim_id = (qs.get('id') or [''])[0]
            rec = _RUN_REGISTRY.get(sim_id)
            if not rec or not rec['vcd'] or not rec['vcd'].is_file():
                return self._send_json({'ok': False, 'error': 'No VCD waveform file found for this run.'}, 404)
            try:
                return self._send_json({'ok': True, 'name': rec['vcd'].name, **parse_vcd(rec['vcd'])})
            except Exception as e:
                return self._send_json({'ok': False, 'error': str(e)}, 500)
        return super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        length = int(self.headers.get('Content-Length') or '0')
        if length > 2 * 1024 * 1024:
            return self._send_json({'ok': False, 'error': 'Payload too large (max 2 MB).'}, 413)
        raw = self.rfile.read(length) if length else b'{}'
        try:
            payload = json.loads(raw.decode('utf-8'))
        except Exception:
            return self._send_json({'ok': False, 'error': 'Invalid JSON payload.'}, 400)

        if parsed.path == '/api/run':
            res = execute_vivado_run(payload)
            return self._send_json(res)

        if parsed.path == '/api/stop':
            stopped = stop_active_run()
            return self._send_json({'ok': True, 'stopped': stopped})

        if parsed.path == '/api/open-gui':
            sim_id = payload.get('sim_id', '')
            rec = _RUN_REGISTRY.get(sim_id)
            if not rec or not Path(rec['dir']).is_dir():
                return self._send_json({'ok': False, 'error': 'Simulation snapshot expired. Re-run first.'}, 404)
            try:
                subprocess.Popen([XSIM, rec['snap'], '-gui'], cwd=str(rec['dir']), start_new_session=True,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return self._send_json({'ok': True, 'message': 'Launching Vivado Simulator GUI…'})
            except Exception as e:
                return self._send_json({'ok': False, 'error': str(e)}, 500)

        return self._send_json({'ok': False, 'error': 'Unknown API endpoint.'}, 404)


class ThreadedTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    handler = functools.partial(VGHandler, directory=str(SITE_DIR))
    info = get_vivado_info()
    print(f'Serving Verification Guide (UVM Dark) at http://{HOST}:{PORT}/')
    print(f'Vivado status: {"READY" if info["available"] else "NOT FOUND"} — {info["version"]}')
    with ThreadedTCPServer((HOST, PORT), handler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print('\nShutting down.')


if __name__ == '__main__':
    main()
