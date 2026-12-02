#!/usr/bin/env python3
"""Minimal UX Motion Guard — Zero-Dependency E2E Experience Probe & Log Compiler.

Subcommands:
  python3 scripts/ux_e2e.py audit <url> [--ledger <path>] [--json]
      Launches headless Chromium via raw stdlib CDP, injects ux_probe.js, and verifies:
      1) Resting-state blind scan + executable Living Ledger Tombstone assertions (TB-*)
      2) Action-triggered on-demand appearance (Delta-DOM diff on empty/unconfigured primary action)
      3) Motion, CLS, AXTree naming, 320px overflow, and coarse touch-target gates
  python3 scripts/ux_e2e.py log <episodes.jsonl> [--ledger <path>] [--json]
      Compiles raw interaction episode logs into a plain-Chinese UX scorecard and evaluates HYP-* thresholds.
  python3 scripts/ux_e2e.py compare <before.jsonl> <after.jsonl> [--json]
      Quantifies Before vs After experience improvements (direct hit rate, recovery rate, friction delta).
  python3 scripts/ux_e2e.py check-assets <css_path> [--json]
      Verifies self-contained CSS asset integrity (no undefined var(--*) references, no orphaned @keyframes).
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

SCRIPT_DIR = Path(__file__).resolve().parent
PROBE_JS_PATH = SCRIPT_DIR / "ux_probe.js"

INFRA_CODES = frozenset({"ssh_timeout", "network_offline", "tc_api_error", "server_5xx"})


# ---------------------------------------------------------------------------
# 1. Minimal Pure-Stdlib RFC 6455 Loopback WebSocket Client for Chrome CDP
# ---------------------------------------------------------------------------
class _CDPClient:
    def __init__(self, ws_url: str, timeout: float = 10.0) -> None:
        parsed = urllib.parse.urlsplit(ws_url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 80
        path = parsed.path + (("?" + parsed.query) if parsed.query else "")
        self.sock = socket.create_connection((host, port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode("ascii"))
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("CDP WebSocket handshake EOF")
            buf += chunk
        header, self._leftover = buf.split(b"\r\n\r\n", 1)
        expect = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
        if b"101" not in header.splitlines()[0] or expect.encode() not in header:
            raise RuntimeError("CDP WebSocket handshake rejected")
        self._next_id = 0

    def _recv_exact(self, n: int) -> bytes:
        out = bytearray()
        if self._leftover:
            take = min(len(self._leftover), n)
            out.extend(self._leftover[:take])
            self._leftover = self._leftover[take:]
        while len(out) < n:
            chunk = self.sock.recv(n - len(out))
            if not chunk:
                raise RuntimeError("CDP socket closed")
            out.extend(chunk)
        return bytes(out)

    def _send_frame(self, text: str) -> None:
        payload = text.encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        ln = len(payload)
        if ln < 126:
            header.append(0x80 | ln)
        elif ln < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", ln))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", ln))
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(header) + masked)

    def _recv_frame(self) -> str:
        while True:
            b1, b2 = self._recv_exact(2)
            opcode = b1 & 0x0F
            masked = bool(b2 & 0x80)
            ln = b2 & 0x7F
            if ln == 126:
                ln = struct.unpack("!H", self._recv_exact(2))[0]
            elif ln == 127:
                ln = struct.unpack("!Q", self._recv_exact(8))[0]
            mask = self._recv_exact(4) if masked else b""
            data = self._recv_exact(ln)
            if masked:
                data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            if opcode == 0x8:
                raise RuntimeError("CDP closed connection")
            if opcode == 0x9:
                # Pong
                pong = bytearray([0x8A, 0x80]) + os.urandom(4)
                self.sock.sendall(bytes(pong))
                continue
            if opcode in (0x1, 0x2):
                return data.decode("utf-8", errors="replace")

    def call(self, method: str, params: Optional[Dict[str, Any]] = None, session_id: Optional[str] = None) -> Dict[str, Any]:
        self._next_id += 1
        cid = self._next_id
        msg: Dict[str, Any] = {"id": cid, "method": method, "params": params or {}}
        if session_id:
            msg["sessionId"] = session_id
        self._send_frame(json.dumps(msg))
        while True:
            raw = json.loads(self._recv_frame())
            if raw.get("id") == cid:
                if "error" in raw:
                    raise RuntimeError(f"CDP {method} error: {raw['error']}")
                return raw.get("result") or {}

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass


def _find_chromium_binary() -> Optional[str]:
    env_bin = os.environ.get("CHROME_BIN", "").strip()
    if env_bin and os.path.isfile(env_bin) and os.access(env_bin, os.X_OK):
        return env_bin
    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    ]
    for name in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge", "brave-browser"):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    for path in candidates:
        if path and os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


# ---------------------------------------------------------------------------
# 2. Executable Living Ledger Parser (Tombstones & Hypothesis Thresholds)
# ---------------------------------------------------------------------------
_TOMBSTONE_RE = re.compile(
    r"`?(borderless_shell|rest_hidden|primary_enabled|form_novalidate|prompt_guard|dirty_input_pinned|single_stroke_border):([^`\s|]+)`?"
)
_HYPOTHESIS_RE = re.compile(r"`?([a-z0-9_]+)\s*>=\s*([0-9]+(?:\.[0-9]+)?)\s*\(min_([a-z0-9_]+)=(\d+)\)`?")


def parse_ledger(ledger_path: Path) -> Dict[str, Any]:
    """Extract executable Anti-Pattern Tombstones (TB-*) and Hypothesis Thresholds (HYP-*)."""
    text = Path(ledger_path).read_text(encoding="utf-8")
    tombstones: List[Dict[str, Any]] = []
    hypotheses: List[Dict[str, Any]] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if not cells:
            continue
        first = cells[0].strip("`").strip()
        if re.fullmatch(r"TB-\d+", first) and len(cells) >= 4:
            m = _TOMBSTONE_RE.search(cells[3])
            if m:
                selectors = [s.strip() for s in m.group(2).split(",") if s.strip()]
                tombstones.append({
                    "id": first,
                    "title": cells[1],
                    "verb": m.group(1),
                    "selectors": selectors,
                })
        elif re.fullmatch(r"HYP-\d+", first) and len(cells) >= 5:
            m = _HYPOTHESIS_RE.search(cells[4])
            if m:
                hypotheses.append({
                    "id": first,
                    "decision": cells[1],
                    "metric": m.group(1),
                    "threshold": float(m.group(2)),
                    "min_unit": m.group(3),
                    "min_count": int(m.group(4)),
                })

    return {"tombstones": tombstones, "hypotheses": hypotheses}


# ---------------------------------------------------------------------------
# 3. Live Browser E2E Experience & Delta-DOM Audit
# ---------------------------------------------------------------------------
def audit_url(url: str, ledger_path: Optional[Path] = None) -> Dict[str, Any]:
    chrome = _find_chromium_binary()
    if not chrome:
        raise RuntimeError("未找到本机 Chrome / Chromium / Edge 浏览器可执行文件，可通过 CHROME_BIN 指定路径。")
    probe_src = PROBE_JS_PATH.read_text(encoding="utf-8")
    ledger_spec = parse_ledger(ledger_path) if ledger_path is not None else {"tombstones": [], "hypotheses": []}
    tombstones = ledger_spec["tombstones"]

    with tempfile.TemporaryDirectory(prefix="ux-guard-cdp-") as profile_dir:
        proc = subprocess.Popen(
            [
                chrome,
                "--headless=new",
                "--disable-gpu",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-background-networking",
                "--disable-sync",
                f"--user-data-dir={profile_dir}",
                "--remote-debugging-port=0",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        cdp: Optional[_CDPClient] = None
        try:
            ws_url = None
            deadline = time.time() + 10.0
            while time.time() < deadline:
                line = proc.stderr.readline() if proc.stderr else ""
                if not line:
                    if proc.poll() is not None:
                        break
                    continue
                m = re.search(r"ws://127\.0\.0\.1:\d+/devtools/browser/\S+", line)
                if m:
                    ws_url = m.group(0)
                    break
            if not ws_url:
                raise RuntimeError("无法启动无头浏览器 CDP 调试端口。")

            cdp = _CDPClient(ws_url)
            target_id = cdp.call("Target.createTarget", {"url": "about:blank"})["targetId"]
            sid = cdp.call("Target.attachToTarget", {"targetId": target_id, "flatten": True})["sessionId"]

            cdp.call("Page.enable", {}, sid)
            cdp.call("Runtime.enable", {}, sid)
            cdp.call("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 800, "deviceScaleFactor": 2, "mobile": False}, sid)
            cdp.call("Page.addScriptToEvaluateOnNewDocument", {"source": probe_src}, sid)
            cdp.call("Page.navigate", {"url": url}, sid)
            time.sleep(0.45)

            def eval_js(expr: str) -> Any:
                res = cdp.call("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True}, sid)
                return (res.get("result") or {}).get("value")

            # Ensure probe is injected even if page loaded fast
            eval_js(f"if (!window.__UX_GUARD__) {{ {probe_src} }}")

            # Scan stylesheet transitions for duration > 240ms (allowing linear() transform/opacity <= 450ms) or layout thrashing
            css_violations = eval_js(
                """(() => {
                  const bad = [];
                  const layoutRe = /\\b(height|width|margin|padding|top|left)\\b/;
                  const splitTop = (s) => {
                    const out = []; let cur = ''; let depth = 0;
                    for (const ch of String(s || '')) {
                      if (ch === '(') depth++;
                      else if (ch === ')') depth = Math.max(0, depth - 1);
                      if (ch === ',' && depth === 0) { out.push(cur.trim()); cur = ''; }
                      else cur += ch;
                    }
                    if (cur.trim()) out.push(cur.trim());
                    return out;
                  };
                  for (const sheet of Array.from(document.styleSheets || [])) {
                    let rules = [];
                    try { rules = Array.from(sheet.cssRules || []); } catch (_) { continue; }
                    for (const r of rules) {
                      if (!r.style) continue;
                      const cssText = r.cssText || '';
                      if (/transition:\\s*all\\b/.test(cssText)) {
                        bad.push({ selector: r.selectorText || 'rule', reason: 'transition_all' });
                      }
                      const prop = r.style.transitionProperty || '';
                      if (layoutRe.test(prop)) {
                        bad.push({ selector: r.selectorText || 'rule', reason: 'layout_transition_' + prop });
                      }
                      const props = splitTop(prop);
                      const durs = splitTop(r.style.transitionDuration || '');
                      const tfs = splitTop(r.style.transitionTimingFunction || '');
                      for (let i = 0; i < durs.length; i += 1) {
                        const s = durs[i];
                        const ms = s.endsWith('ms') ? parseFloat(s) : (s.endsWith('s') ? parseFloat(s) * 1000 : 0);
                        const p = (props[i % Math.max(1, props.length)] || '').toLowerCase();
                        const tf = tfs[i % Math.max(1, tfs.length)] || '';
                        const allowedSpring = tf.startsWith('linear(') && (p === 'transform' || p === 'opacity') && ms <= 450;
                        if (ms > 240 && !allowedSpring) {
                          bad.push({ selector: r.selectorText || 'rule', reason: 'duration_gt_240ms', ms });
                        }
                      }
                    }
                  }
                  return bad;
                })()"""
            ) or []

            resting = eval_js("window.__UX_GUARD__.snapshot()") or {}
            ledger_violations = []
            if tombstones:
                ledger_violations = eval_js(
                    f"window.__UX_GUARD__.checkTombstones({json.dumps(tombstones, ensure_ascii=False)})"
                ) or []

            # Pass B: Synthetic Persona #2 — Click primary action / submit empty form & measure Delta-DOM
            action_probe = eval_js(
                """(async () => {
                  const before = window.__UX_GUARD__.snapshot();
                  const fakeEl = document.querySelector('.fake-btn, [data-clickable]');
                  if (fakeEl) fakeEl.click();
                  const primary = document.querySelector('button[type="submit"], button.primary, main button, button');
                  if (!primary) return { hasPrimary: false, disabledDeadlock: false, delta: null };
                  if (primary.disabled || primary.getAttribute('aria-disabled') === 'true') {
                    primary.click();
                    return {
                      hasPrimary: true,
                      primarySelector: primary.id ? ('#' + primary.id) : 'button',
                      disabledDeadlock: true,
                      delta: null,
                      postClickDeadClicks: window.__UX_GUARD__.state.deadClicks.slice()
                    };
                  }
                  primary.click();
                  await new Promise(r => setTimeout(r, 220));
                  const after = window.__UX_GUARD__.snapshot();
                  const delta = window.__UX_GUARD__.diff(before, after);
                  return {
                    hasPrimary: true,
                    primarySelector: primary.id ? ('#' + primary.id) : primary.tagName.toLowerCase(),
                    disabledDeadlock: false,
                    delta,
                    postClickDeadClicks: after.physics.deadClicks
                  };
                })()"""
            ) or {}

            # Pass C: Narrow 320px viewport overflow & touch-target gate
            cdp.call("Emulation.setDeviceMetricsOverride", {"width": 320, "height": 640, "deviceScaleFactor": 2, "mobile": False}, sid)
            time.sleep(0.15)
            mobile = eval_js("window.__UX_GUARD__.snapshot()") or {}

            violations: List[Dict[str, Any]] = list(ledger_violations)
            if resting.get("staticGuides"):
                for g in resting["staticGuides"]:
                    violations.append({
                        "rule": "RULE2_STATIC_GUIDANCE_AT_REST",
                        "selector": g["selector"],
                        "message": f"静息态首屏裸露了常驻教程或预警文案（「{g['sample']}」），应改为由人的行为自动触发显现。",
                    })
            if action_probe.get("disabledDeadlock"):
                violations.append({
                    "rule": "RULE2_PRIMARY_DISABLED_DEADLOCK",
                    "selector": action_probe.get("primarySelector", "button"),
                    "message": "主行动按钮处于 disabled 锁死状态，用户无法通过点击触发缺项补齐引导。",
                })
            if resting.get("unguardedForms"):
                for fsel in resting["unguardedForms"]:
                    violations.append({
                        "rule": "GOTCHA_FORM_MISSING_NOVALIDATE",
                        "selector": fsel,
                        "message": f"表单 {fsel} 含 required 字段但未声明 novalidate，浏览器原生气泡将截胡自定义按需补齐引导。",
                    })
            if (action_probe.get("postClickDeadClicks") or resting.get("physics", {}).get("deadClicks")):
                dcs = action_probe.get("postClickDeadClicks") or resting.get("physics", {}).get("deadClicks") or []
                violations.append({
                    "rule": "PHYSICS_DEAD_CLICK_TRAP",
                    "selector": dcs[0],
                    "message": f"控件 {dcs[0]} 呈现可点击视觉暗示但无真实交互响应（Dead Click）。",
                })
            for cv in css_violations:
                violations.append({
                    "rule": "RULE3_MOTION_VIOLATION",
                    "selector": cv["selector"],
                    "message": f"样式规则 {cv['selector']} 违背合成层与 <=240ms 物理基线（{cv['reason']}）。",
                })
            for av in (resting.get("badAnimations") or []):
                violations.append({
                    "rule": "RULE3_RUNTIME_ANIMATION_VIOLATION",
                    "selector": av["selector"],
                    "message": f"运行态动画 {av['selector']} 越界（{av['reason']}）。",
                })
            for dt in (resting.get("degradedTransitions") or []):
                violations.append({
                    "rule": "RULE3_DEGRADED_TRANSITION",
                    "selector": dt["selector"],
                    "message": f"控件 {dt['selector']} 在非减弱动效下过渡退化为 {dt.get('transitionDuration', '0s')}（疑似缺失时长 Token）。",
                })
            for ss in (resting.get("singleStrokeViolations") or []):
                violations.append({
                    "rule": "OPTICS_SINGLE_STROKE_BORDER",
                    "selector": ss["selector"],
                    "message": f"单闭合容器 {ss['container']} 内嵌子按钮 {ss['selector']} 存在多余边框（{ss['borderWidth']}px）。",
                })
            for mt in (resting.get("missingTabularNums") or []):
                violations.append({
                    "rule": "OPTICS_MISSING_TABULAR_NUMS",
                    "selector": mt["selector"],
                    "message": f"动态读数元素 {mt['selector']} 缺失 font-variant-numeric: tabular-nums。",
                })
            if (resting.get("cls") or 0) >= 0.05:
                violations.append({
                    "rule": "RULE3_CLS_SHIFT",
                    "selector": (resting.get("clsSources") or ["body"])[0],
                    "message": f"页面加载发生可感知布局偏移 CLS={resting['cls']}。",
                })
            if resting.get("unnamedControls"):
                violations.append({
                    "rule": "A11Y_UNNAMED_CONTROL",
                    "selector": resting["unnamedControls"][0],
                    "message": f"存在无障碍树未具名的可交互控件：{', '.join(resting['unnamedControls'][:3])}。",
                })
            if resting.get("hasEmoji"):
                violations.append({
                    "rule": "RULE4_EMOJI_FORBIDDEN",
                    "selector": "body",
                    "message": "界面文本包含 Emoji 表情符号，违背第 4 条极简克制红线。",
                })
            if resting.get("unsafePrompts"):
                for up in resting["unsafePrompts"]:
                    violations.append({
                        "rule": "AGENT_PROMPT_UNSAFE",
                        "selector": up["selector"],
                        "message": f"AI 提示词模板 {up['selector']} 存在安全隐患（{up['reason']}），必须包含禁明文凭据护栏且禁止泄露密钥。",
                    })
            if mobile.get("horizontalOverflow"):
                violations.append({
                    "rule": "RULE3_MOBILE_OVERFLOW",
                    "selector": "html",
                    "message": f"320px 窄视口发生横向溢出（scrollWidth={mobile.get('scrollWidth')}px > 320px）。",
                })
            if mobile.get("smallTargets"):
                st0 = mobile["smallTargets"][0]
                violations.append({
                    "rule": "A11Y_SMALL_TOUCH_TARGET",
                    "selector": st0["selector"],
                    "message": f"移动端触控区过小：{st0['selector']} 仅 {st0['w']}x{st0['h']}px（要求 >=36px，推荐 >=44px）。",
                })

            return {
                "ok": len(violations) == 0,
                "url": url,
                "ledger_checked": str(ledger_path) if ledger_path else None,
                "tombstones_checked": len(tombstones),
                "resting_interactive_count": len(resting.get("interactive") or []),
                "cls": resting.get("cls", 0),
                "on_demand_delta": action_probe.get("delta"),
                "degraded_transitions": resting.get("degradedTransitions") or [],
                "single_stroke_violations": resting.get("singleStrokeViolations") or [],
                "missing_tabular_nums": resting.get("missingTabularNums") or [],
                "violations": violations,
            }
        finally:
            if cdp:
                cdp.close()
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


# ---------------------------------------------------------------------------
# 3. Standalone Frontend Episode Log Compiler & Before/After Comparator
# ---------------------------------------------------------------------------
def _load_episodes(path: Path) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue
        ep = obj.get("detail") if obj.get("event") == "ux_episode_recorded" and isinstance(obj.get("detail"), dict) else obj
        if "episode" in ep and "outcome" in ep:
            out.append(ep)
    return out


def _evaluate_hypotheses(
    ledger_path: Optional[Path],
    metrics: Dict[str, float],
    unit_counts: Dict[str, int],
) -> List[Dict[str, Any]]:
    if ledger_path is None:
        return []
    hyps = parse_ledger(ledger_path).get("hypotheses") or []
    evals: List[Dict[str, Any]] = []
    for hyp in hyps:
        metric = hyp["metric"]
        val = float(metrics.get(metric, 0.0))
        thr = float(hyp["threshold"])
        unit = hyp["min_unit"]
        sample_n = int(unit_counts.get(unit, unit_counts.get("episodes", 0)))
        min_n = int(hyp["min_count"])
        if sample_n < min_n:
            status = "HOLD_INSUFFICIENT_SAMPLE"
            verdict = f"样本积累中（{sample_n}/{min_n}），保持当前极简设计勿动"
        elif val >= thr:
            status = "FALSIFIED"
            verdict = f"真实数据已越过翻案线（{val:.2f} >= {thr:.2f}），允许启动定向迭代"
        else:
            status = "HOLD"
            verdict = f"指标健康（{val:.2f} < {thr:.2f}），假设成立，禁止回退"
        evals.append({
            "id": hyp["id"],
            "decision": hyp["decision"],
            "metric": metric,
            "value": round(val, 3),
            "threshold": thr,
            "sample_n": sample_n,
            "min_count": min_n,
            "status": status,
            "verdict": verdict,
        })
    return evals


def compile_episodes(episodes: List[Dict[str, Any]], ledger_path: Optional[Path] = None) -> Dict[str, Any]:
    total = len(episodes)
    if total == 0:
        hyps = _evaluate_hypotheses(
            ledger_path,
            {
                "fast_pierce_rate": 0.0,
                "scheme_fallback_rate": 0.0,
                "ui_abandon_rate": 0.0,
                "ai_abandon_rate": 0.0,
                "repeat_manual_count": 0.0,
                "dead_click_count": 0.0,
            },
            {"episodes": 0, "attempts": 0, "triggers": 0, "ai_copied": 0},
        )
        return {
            "episode_count": 0,
            "direct_hit_rate": 1.0,
            "recovery_rate": 1.0,
            "ai_assisted_count": 0,
            "ai_recovery_rate": 1.0,
            "friction_count": 0,
            "repeat_tax_count": 0,
            "headline": "暂无交互日志样本。",
            "human_lines": ["尚未采集到用户操作回合。"],
            "prescriptions": [],
            "hypothesis_evaluations": hyps,
        }

    def_eps = [e for e in episodes if e.get("default_attempt", "none") != "none"]
    def_hits = sum(
        1 for e in def_eps
        if e.get("outcome") == "direct_hit"
        and "scheme_timeout_hub" not in (e.get("triggers") or [])
        and "clipboard_manual_fallback" not in (e.get("triggers") or [])
    )
    direct_rate = round(def_hits / len(def_eps), 3) if def_eps else 1.0

    home_eps = [e for e in episodes if e.get("episode") in ("connect_device", "ops_workspace")] or episodes
    fast_pierce_hits = sum(1 for e in episodes if "fast_pierce_ops" in (e.get("frictions") or []))
    fast_pierce_rate = round(fast_pierce_hits / len(home_eps), 3) if home_eps else 0.0

    scheme_eps = [e for e in episodes if str(e.get("default_attempt", "")).startswith("scheme_")]
    scheme_fb = sum(
        1 for e in scheme_eps
        if "scheme_timeout_hub" in (e.get("triggers") or []) or e.get("outcome") == "fallback_used"
    )
    scheme_fallback_rate = round(scheme_fb / len(scheme_eps), 3) if scheme_eps else 0.0

    trig_eps = [e for e in episodes if (e.get("triggers") or [])]
    rec_hits = sum(1 for e in trig_eps if e.get("outcome") in ("recovered", "fallback_used", "direct_hit", "completed"))
    ui_abandons = sum(
        1 for e in trig_eps
        if e.get("outcome") in ("abandoned", "cancelled") and e.get("infra_code", "none") not in INFRA_CODES
    )
    rec_rate = round(rec_hits / len(trig_eps), 3) if trig_eps else 1.0
    ui_abandon_rate = round(ui_abandons / len(trig_eps), 3) if trig_eps else 0.0

    ai_eps = [e for e in episodes if "ai_prompt_copied" in (e.get("triggers") or [])]
    ai_rec = sum(1 for e in ai_eps if e.get("outcome") in ("recovered", "fallback_used", "direct_hit", "completed"))
    ai_ui_ab = sum(
        1 for e in ai_eps
        if e.get("outcome") in ("abandoned", "cancelled") and e.get("infra_code", "none") not in INFRA_CODES
    )
    ai_recovery_rate = round(ai_rec / len(ai_eps), 3) if ai_eps else 1.0
    ai_abandon_rate = round(ai_ui_ab / len(ai_eps), 3) if ai_eps else 0.0

    friction_count = 0
    repeat_tax = 0
    dead_click_count = 0
    for e in episodes:
        fs = set(e.get("frictions") or [])
        if e.get("hesitation_ms", 0) > 3000:
            fs.add("hesitation_3s")
        if "rage_click" in fs and e.get("infra_code", "none") in INFRA_CODES:
            fs.discard("rage_click")
        friction_count += len(fs)
        if "repeat_manual_toggle" in fs:
            repeat_tax += 1
        if "dead_click" in fs:
            dead_click_count += 1

    prescriptions: List[str] = []
    if def_eps and direct_rate < 0.6:
        prescriptions.append(f"一步直达率仅 {int(round(direct_rate * 100))}%：检查高频平台的默认直拉策略，减少用户手动兜底。")
    if trig_eps and ui_abandons > 0 and rec_rate < 0.7:
        prescriptions.append(f"按需显现后仍有 {ui_abandons} 次纯交互放弃：精简缺项补齐步骤或优化一键 AI 代办提示词。")
    if len(ai_eps) >= 2 and ai_abandon_rate >= 0.5:
        prescriptions.append(f"复制 AI 代办提示词后纯交互放弃率达 {int(round(ai_abandon_rate * 100))}%（{ai_ui_ab}/{len(ai_eps)}）：需注入更明确的现场参数或收窄步骤。")
    if repeat_tax >= 2:
        prescriptions.append(f"检测到 {repeat_tax} 次重复手动切换同一非红线控件：应升级为系统自动记忆或默认策略。")
    if friction_count >= 2 and not prescriptions:
        prescriptions.append(f"累计出现 {friction_count} 次寻路或误触摩擦（秒开秒关 / 直穿次级区 / 犹疑）：复核首屏与抽屉动词清晰度。")

    hyps = _evaluate_hypotheses(
        ledger_path,
        {
            "fast_pierce_rate": fast_pierce_rate,
            "scheme_fallback_rate": scheme_fallback_rate,
            "ui_abandon_rate": ui_abandon_rate,
            "ai_abandon_rate": ai_abandon_rate,
            "repeat_manual_count": float(repeat_tax),
            "dead_click_count": float(dead_click_count),
        },
        {
            "episodes": total,
            "attempts": len(scheme_eps) if scheme_eps else len(def_eps),
            "triggers": len(trig_eps),
            "ai_copied": len(ai_eps),
        },
    )

    human_lines = [
        f"样本规模：共 {total} 次真实操作回合",
        f"一步直达：{int(round(direct_rate * 100))}%（{def_hits}/{len(def_eps)} 次默认动作直接成功）" if def_eps else "一步直达：无默认直拉样本",
        f"受阻自愈：{int(round(rec_rate * 100))}%（{rec_hits}/{len(trig_eps)} 次触发按需显现后顺利闭环）" if trig_eps else "受阻自愈：全程顺畅未遇阻",
        f"注意力损耗：共 {friction_count} 次认知摩擦 · {repeat_tax} 次重复手动税",
    ]
    if ai_eps:
        human_lines.append(f"AI 协同自愈：{int(round(ai_recovery_rate * 100))}%（{ai_rec}/{len(ai_eps)} 次复制 AI 指令后顺利完成）")
    headline = (
        f"共分析 {total} 次操作 · 提炼出 {len(prescriptions)} 条产品体验改造建议"
        if prescriptions
        else f"共分析 {total} 次操作 · 体验顺滑，四项核心指标全部达标"
    )
    return {
        "episode_count": total,
        "direct_hit_rate": direct_rate,
        "recovery_rate": rec_rate,
        "ai_assisted_count": len(ai_eps),
        "ai_recovery_rate": ai_recovery_rate,
        "friction_count": friction_count,
        "repeat_tax_count": repeat_tax,
        "headline": headline,
        "human_lines": human_lines,
        "prescriptions": prescriptions,
        "hypothesis_evaluations": hyps,
    }


def compare_logs(before_path: Path, after_path: Path) -> Dict[str, Any]:
    b = compile_episodes(_load_episodes(before_path))
    a = compile_episodes(_load_episodes(after_path))
    return {
        "before": b,
        "after": a,
        "delta": {
            "direct_hit_rate_delta": round(a["direct_hit_rate"] - b["direct_hit_rate"], 3),
            "recovery_rate_delta": round(a["recovery_rate"] - b["recovery_rate"], 3),
            "friction_delta": a["friction_count"] - b["friction_count"],
            "repeat_tax_delta": a["repeat_tax_count"] - b["repeat_tax_count"],
            "improved": (
                a["direct_hit_rate"] >= b["direct_hit_rate"]
                and a["recovery_rate"] >= b["recovery_rate"]
                and a["friction_count"] <= b["friction_count"]
                and (
                    a["direct_hit_rate"] > b["direct_hit_rate"]
                    or a["recovery_rate"] > b["recovery_rate"]
                    or a["friction_count"] < b["friction_count"]
                )
            ),
        },
    }


def _print_audit_human(res: Dict[str, Any]) -> None:
    status = "通过" if res["ok"] else f"未通过（发现 {len(res['violations'])} 项体验缺陷）"
    print(f"=== Minimal UX Motion Guard · E2E 体验体检 [{status}] ===")
    print(f"- 目标地址：{res['url']}")
    if res.get("ledger_checked"):
        print(f"- 活账本墓碑校验：{res['ledger_checked']}（已核验 {res.get('tombstones_checked', 0)} 条禁令）")
    print(f"- 首屏可见交互控件数：{res['resting_interactive_count']} · 布局偏移 CLS：{res['cls']}")
    delta = res.get("on_demand_delta") or {}
    if delta:
        print(f"- 按需显现物理差分（Delta-DOM）：{'已触发就地显现' if delta.get('onDemandTriggered') else '无新增弹层（直接执行或静默完成）'}")
    if res["violations"]:
        print("\n待修复体验病灶（可直接发给 AI 定位修改）：")
        for idx, v in enumerate(res["violations"], 1):
            print(f"  {idx}. [{v['rule']}] ({v['selector']}) {v['message']}")


def _print_log_human(rep: Dict[str, Any]) -> None:
    print(f"=== 用户体验体检单 · {rep['headline']} ===")
    for ln in rep["human_lines"]:
        print(f"- {ln}")
    hyps = rep.get("hypothesis_evaluations") or []
    if hyps:
        print("\n账本假设对账结果（Hold vs Falsified）：")
        for h in hyps:
            print(f"  - [{h['id']} · {h['status']}] {h['decision']} -> {h['verdict']}")
    if rep["prescriptions"]:
        print("\n下一步产品体验改造建议：")
        for idx, rx in enumerate(rep["prescriptions"], 1):
            print(f"  {idx}. {rx}")


def _strip_keyframes_blocks(css_no_comments: str) -> str:
    out: List[str] = []
    i = 0
    n = len(css_no_comments)
    kf_pat = re.compile(r"@keyframes\s+[a-zA-Z0-9_-]+[^{]*\{")
    while i < n:
        m = kf_pat.search(css_no_comments, i)
        if not m:
            out.append(css_no_comments[i:])
            break
        out.append(css_no_comments[i:m.start()])
        depth = 1
        j = m.end()
        while j < n and depth > 0:
            ch = css_no_comments[j]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
            j += 1
        i = j
    return "".join(out)


def check_assets(css_path: Path) -> Dict[str, Any]:
    if not css_path.is_file():
        return {
            "ok": False,
            "path": str(css_path),
            "error": f"CSS file not found: {css_path}",
            "defined_vars_count": 0,
            "referenced_vars_count": 0,
            "undefined_vars": [],
            "keyframes_count": 0,
            "orphaned_keyframes": [],
        }
    raw = css_path.read_text(encoding="utf-8")
    stripped = re.sub(r"/\*[\s\S]*?\*/", "", raw)

    defined_vars = set(re.findall(r"(?<![a-zA-Z0-9_-])(--[a-zA-Z0-9_-]+)\s*:", stripped))
    defined_vars.update(re.findall(r"@property\s+(--[a-zA-Z0-9_-]+)\b", stripped))
    referenced_vars = list(dict.fromkeys(re.findall(r"var\(\s*(--[a-zA-Z0-9_-]+)", stripped)))
    undefined_vars = sorted({v for v in referenced_vars if v not in defined_vars})

    keyframes = list(dict.fromkeys(re.findall(r"@keyframes\s+([a-zA-Z0-9_-]+)", stripped)))
    without_kf = _strip_keyframes_blocks(stripped)
    orphaned_keyframes: List[str] = []
    for kf in keyframes:
        pat = re.compile(
            rf"animation(?:-name)?\s*:[^;}}]*(?<![a-zA-Z0-9_-]){re.escape(kf)}(?![a-zA-Z0-9_-])"
        )
        if not pat.search(without_kf):
            orphaned_keyframes.append(kf)

    ok = len(undefined_vars) == 0 and len(orphaned_keyframes) == 0
    return {
        "ok": ok,
        "path": str(css_path),
        "defined_vars_count": len(defined_vars),
        "referenced_vars_count": len(referenced_vars),
        "undefined_vars": undefined_vars,
        "keyframes_count": len(keyframes),
        "orphaned_keyframes": orphaned_keyframes,
    }


def _print_check_assets_human(res: Dict[str, Any]) -> None:
    status = "通过" if res["ok"] else "未通过"
    print(f"=== Minimal UX Motion Guard · CSS 资产自检 [{status}] ===")
    print(f"- 目标文件：{res['path']}")
    if res.get("error"):
        print(f"- 错误：{res['error']}")
        return
    print(
        f"- 变量检查：已定义 {res['defined_vars_count']} 个，"
        f"引用 {res['referenced_vars_count']} 个，未定义 {len(res['undefined_vars'])} 个"
    )
    if res["undefined_vars"]:
        print(f"  未定义变量：{', '.join(res['undefined_vars'])}")
    print(
        f"- 关键帧检查：共 {res['keyframes_count']} 个 @keyframes，"
        f"孤立 {len(res['orphaned_keyframes'])} 个"
    )
    if res["orphaned_keyframes"]:
        print(f"  孤立关键帧：{', '.join(res['orphaned_keyframes'])}")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Minimal UX Motion Guard E2E & Log Tool")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_audit = sub.add_parser("audit", help="Run zero-dependency headless Chromium E2E UX audit on a URL")
    p_audit.add_argument("url")
    p_audit.add_argument("--ledger", default=None, help="Path to Living Interaction Ledger (.md)")
    p_audit.add_argument("--json", action="store_true")

    p_log = sub.add_parser("log", help="Compile episode JSONL log into plain-Chinese UX scorecard")
    p_log.add_argument("path")
    p_log.add_argument("--ledger", default=None, help="Path to Living Interaction Ledger (.md)")
    p_log.add_argument("--json", action="store_true")

    p_cmp = sub.add_parser("compare", help="Compare Before vs After episode JSONL logs")
    p_cmp.add_argument("before")
    p_cmp.add_argument("after")
    p_cmp.add_argument("--json", action="store_true")

    p_assets = sub.add_parser("check-assets", help="Verify CSS custom properties and @keyframes consumption")
    p_assets.add_argument("css_path")
    p_assets.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    if args.cmd == "audit":
        ledger_p = Path(args.ledger) if args.ledger else None
        res = audit_url(args.url, ledger_path=ledger_p)
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            _print_audit_human(res)
        return 0 if res["ok"] else 1
    if args.cmd == "log":
        ledger_p = Path(args.ledger) if args.ledger else None
        rep = compile_episodes(_load_episodes(Path(args.path)), ledger_path=ledger_p)
        if args.json:
            print(json.dumps(rep, ensure_ascii=False, indent=2))
        else:
            _print_log_human(rep)
        return 0
    if args.cmd == "compare":
        cmp_res = compare_logs(Path(args.before), Path(args.after))
        if args.json:
            print(json.dumps(cmp_res, ensure_ascii=False, indent=2))
        else:
            d = cmp_res["delta"]
            print(f"=== 体验迭代前后对比（{'体验已改善' if d['improved'] else '无显著改善'}）===")
            print(f"- 一步直达率变化：{d['direct_hit_rate_delta']:+.1%}")
            print(f"- 受阻自愈率变化：{d['recovery_rate_delta']:+.1%}")
            print(f"- 认知摩擦次数变化：{d['friction_delta']:+d} 次")
            print(f"- 重复手动税变化：{d['repeat_tax_delta']:+d} 次")
        return 0
    if args.cmd == "check-assets":
        asset_res = check_assets(Path(args.css_path))
        if args.json:
            print(json.dumps(asset_res, ensure_ascii=False, indent=2))
        else:
            _print_check_assets_human(asset_res)
        return 0 if asset_res["ok"] else 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
