#!/usr/bin/env python3
"""Live macOS resource and active-task snapshot with an optional inline dashboard."""

from __future__ import annotations

import argparse
import shutil
import platform
import tempfile
import datetime
import html
import json
import os
import re
import subprocess
import sys
import time


def run(cmd: list[str], timeout: int = 8) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if r.returncode:
            raise RuntimeError("command failed")
        return (r.stdout or "").strip()
    except (OSError, subprocess.SubprocessError, RuntimeError):
        return ""


def parse_mem_mb(token: str) -> float:
    t = token.strip().rstrip("+-")
    if t.endswith("G"):
        return float(t[:-1]) * 1024.0
    if t.endswith("M"):
        return float(t[:-1])
    if t.endswith("K"):
        return float(t[:-1]) / 1024.0
    try:
        return float(t) / (1024.0 * 1024.0)
    except ValueError:
        return 0.0


def get_cpu() -> dict:
    ncpu = int(run(["sysctl", "-n", "hw.ncpu"]) or str(os.cpu_count() or 1))
    up = run(["uptime"])
    uptime_str = ""
    m_up = re.search(r"up\s+([^,]+(?:,\s*[^,]+)?),\s+\d+\s+user", up)
    if m_up:
        uptime_str = m_up.group(1).strip()
    loads = ["-", "-", "-"]
    m_ld = re.search(r"load averages?:\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)", up)
    if m_ld:
        loads = [m_ld.group(1), m_ld.group(2), m_ld.group(3)]

    top_hdr = run(["top", "-l", "2", "-n", "0", "-s", "0"])
    cpu_lines = [ln for ln in top_hdr.splitlines() if ln.startswith("CPU usage:")]
    line = cpu_lines[-1] if cpu_lines else ""
    user_p = sys_p = idle_p = 0.0
    m = re.search(r"([\d.]+)%\s*user,\s*([\d.]+)%\s*sys,\s*([\d.]+)%\s*idle", line)
    if m:
        user_p, sys_p, idle_p = float(m.group(1)), float(m.group(2)), float(m.group(3))
    if not m:
        raise RuntimeError("CPU 측정 불가")
    used_p = round(min(100.0, user_p + sys_p), 1)
    return {
        "ncpu": ncpu,
        "used_pct": used_p,
        "user_pct": round(user_p, 1),
        "sys_pct": round(sys_p, 1),
        "idle_pct": round(idle_p, 1),
        "loads": loads,
        "uptime": uptime_str,
    }


def get_ram() -> dict:
    total_bytes = int(run(["sysctl", "-n", "hw.memsize"]) or "0")
    total_gb = total_bytes / (1024**3)
    vm = run(["vm_stat"])
    page_size = os.sysconf("SC_PAGE_SIZE")
    m_ps = re.search(r"page size of (\d+) bytes", vm)
    if m_ps:
        page_size = int(m_ps.group(1))

    def pages(label: str) -> int:
        m = re.search(rf"{re.escape(label)}:\s+(\d+)\.", vm)
        return int(m.group(1)) if m else 0

    anon = pages("Anonymous pages")
    purgeable = pages("Pages purgeable")
    wired = pages("Pages wired down")
    comp = pages("Pages occupied by compressor")
    file_backed = pages("File-backed pages")

    app_gb = max(0, anon - purgeable) * page_size / (1024**3)
    wired_gb = wired * page_size / (1024**3)
    comp_gb = comp * page_size / (1024**3)
    cached_gb = file_backed * page_size / (1024**3)
    used_gb = min(total_gb, app_gb + wired_gb + comp_gb)
    if not total_bytes or not vm:
        raise RuntimeError("RAM 측정 불가")
    used_pct = round(used_gb / total_gb * 100.0, 1)

    swap_out = run(["sysctl", "vm.swapusage"])
    swap_used_gb = swap_total_gb = 0.0
    m_sw = re.search(r"total\s*=\s*([\d.]+)M\s+used\s*=\s*([\d.]+)M", swap_out)
    if m_sw:
        swap_total_gb = float(m_sw.group(1)) / 1024.0
        swap_used_gb = float(m_sw.group(2)) / 1024.0

    mp = run(["memory_pressure", "-Q"])
    free_pct = None
    m_mp = re.search(r"free percentage:\s*(\d+)%", mp)
    if m_mp:
        free_pct = int(m_mp.group(1))

    return {
        "total_gb": round(total_gb, 1),
        "used_gb": round(used_gb, 2),
        "used_pct": used_pct,
        "app_gb": round(app_gb, 2),
        "wired_gb": round(wired_gb, 2),
        "comp_gb": round(comp_gb, 2),
        "cached_gb": round(cached_gb, 2),
        "swap_used_gb": round(swap_used_gb, 2),
        "swap_total_gb": round(swap_total_gb, 2),
        "pressure_free_pct": free_pct,
    }


def get_ssd() -> dict:
    target = "/System/Volumes/Data" if os.path.isdir("/System/Volumes/Data") else "/"
    total, used, available = shutil.disk_usage(target)
    total_gb = total / 1024**3
    avail_gb = available / 1024**3
    used_gb = used / 1024**3
    used_pct = round(used / total * 100, 1)

    return {
        "total_gb": round(total_gb, 1),
        "used_gb": round(used_gb, 1),
        "avail_gb": round(avail_gb, 1),
        "used_pct": used_pct,
    }


def get_top_procs_and_ego() -> tuple[list[dict], dict]:
    out = run(["top", "-l", "1", "-o", "mem", "-stats", "pid,command,cpu,mem"])
    procs = []
    ego_cnt = 0
    ego_mb = 0.0
    in_table = False
    for ln in out.splitlines():
        if ln.startswith("PID "):
            in_table = True
            continue
        if not in_table or not ln.strip():
            continue
        m = re.match(r"^\s*(\d+)\s+(.+?)\s+([\d.]+)\s+([\d.]+[KMG][+-]?)\s*$", ln)
        if not m:
            continue
        pid, cmd, cpu, mem_s = m.group(1), m.group(2).strip(), float(m.group(3)), m.group(4)
        mb = parse_mem_mb(mem_s)
        if "ego lite" in cmd or "ego Helper" in cmd:
            ego_cnt += 1
            ego_mb += mb
        if len(procs) < 6:
            procs.append({"pid": pid, "cmd": cmd, "cpu": cpu, "mem_mb": round(mb, 0)})
    return procs, {"count": ego_cnt, "mem_mb": round(ego_mb, 0)}


def get_docker() -> list[dict]:
    out = run(["docker", "ps", "--format", "{{.Names}}\t{{.Status}}"])
    rows = []
    for ln in out.splitlines():
        if "\t" in ln:
            n, st = ln.split("\t", 1)
            rows.append({"name": n.strip(), "status": st.strip()})
    return rows


def get_orca_items() -> list[dict]:
    orca = os.environ.get("ORCA_CLI_COMMAND") or shutil.which("orca")
    if not orca:
        return None
    out = run([orca, "bot", "item", "list", "--json"], timeout=10)
    try:
        data = json.loads(out)
        items = data.get("result", {}).get("items")
        if not isinstance(items, list):
            return None
    except (ValueError, AttributeError):
        return None
    active = []
    for it in items:
        st = it.get("status", "")
        if st not in ("in_progress", "waiting", "needs_you", "planned"):
            continue
        workers = []
        for lk in it.get("links", []) or []:
            if lk.get("kind") == "dispatch":
                workers.append({
                    "state": lk.get("state", ""),
                    "agent": lk.get("agent", ""),
                    "title": lk.get("title", ""),
                })
        active.append({
            "number": it.get("number"),
            "title": it.get("title", ""),
            "status": st,
            "workers": workers,
        })
    return active


def get_fwt() -> list[dict]:
    fwt_bin = shutil.which("fwt")
    if not fwt_bin:
        return []
    out = run([fwt_bin, "ls"])
    # Strip ANSI codes
    clean = re.sub(r"\x1b\[[0-9;]*m", "", out)
    rows = []
    for ln in clean.splitlines():
        s = ln.strip()
        if not s:
            continue
        parts = s.split()
        slug = parts[0]
        port = next((p for p in parts if p.startswith(":")), "-")
        # Worktrees with a port are shown separately.
        is_feature = port != "-" and port != ":-"
        rows.append({"slug": slug, "port": port, "raw": s, "is_feature": is_feature})
    return rows


def bar(pct: float, width: int = 12) -> str:
    filled = max(0, min(width, round(pct / 100.0 * width)))
    return "█" * filled + "░" * (width - filled)


def level_color(pct: float, warn: float, crit: float) -> str:
    if pct >= crit:
        return "var(--destructive,#ef4444)"
    if pct >= warn:
        return "var(--chart-3,#f59e0b)"
    return "var(--chart-2,#10b981)"


def verdict(cpu: dict, ram: dict, ssd: dict) -> tuple[str, str]:
    pf = ram["pressure_free_pct"]
    if (pf is not None and pf < 25) or ram["swap_used_gb"] > 6.0 or ssd["avail_gb"] < 20.0 or cpu["used_pct"] >= 90:
        return "빠듯", "var(--destructive,#ef4444)"
    if (pf is not None and pf < 50) or ram["swap_used_gb"] > 3.0 or ram["used_pct"] >= 85 or ssd["used_pct"] >= 85 or cpu["used_pct"] >= 70:
        return "주의", "var(--chart-3,#f59e0b)"
    return "여유", "var(--chart-2,#10b981)"


def svg_ring(pct: float, color: str, label: str, sub: str) -> str:
    r = 38
    c = 2 * 3.14159265 * r
    dash = c * (1.0 - max(0.0, min(100.0, pct)) / 100.0)
    return f"""
    <div class="ring-wrap">
      <svg viewBox="0 0 96 96" class="ring">
        <circle cx="48" cy="48" r="{r}" fill="none" stroke="var(--border,#e5e7eb)" stroke-width="9"/>
        <circle cx="48" cy="48" r="{r}" fill="none" stroke="{color}" stroke-width="9"
          stroke-linecap="round" stroke-dasharray="{c:.2f}" stroke-dashoffset="{dash:.2f}"
          transform="rotate(-90 48 48)"/>
      </svg>
      <div class="ring-center">
        <div class="ring-val">{pct:.0f}<span class="pct">%</span></div>
        <div class="ring-sub">{html.escape(sub)}</div>
      </div>
    </div>
    """


def render_html(now_str: str, cpu: dict, ram: dict, ssd: dict, procs: list[dict], ego: dict, dockers: list[dict], items: list[dict], fwts: list[dict]) -> str:
    v_label, v_color = verdict(cpu, ram, ssd)
    cpu_col = level_color(cpu["used_pct"], 70, 90)
    ram_col = level_color(ram["used_pct"], 80, 90)
    ssd_col = level_color(ssd["used_pct"], 80, 90)

    working_items = [i for i in items if i["status"] == "in_progress"]
    feat_fwts = [f for f in fwts if f["is_feature"]]

    # Segmented bar widths
    ram_app_w = ram["app_gb"] / ram["total_gb"] * 100.0
    ram_wir_w = ram["wired_gb"] / ram["total_gb"] * 100.0
    ram_cmp_w = ram["comp_gb"] / ram["total_gb"] * 100.0

    # Active tasks rows
    if working_items:
        task_rows = []
        for it in working_items:
            w_info = ""
            if it["workers"]:
                w = it["workers"][-1]
                st_cls = "dot-run" if w["state"] == "working" else "dot-idle"
                w_info = f'<span class="pill"><span class="dot {st_cls}"></span>{html.escape(w["agent"] or "worker")} · {html.escape(w["state"] or "running")}</span>'
            task_rows.append(
                f'<div class="task-row">'
                f'<div class="task-title">#{it["number"]} {html.escape(it["title"])}</div>'
                f'<div class="task-meta">{w_info}</div>'
                f'</div>'
            )
        tasks_html = "".join(task_rows)
    else:
        tasks_html = '<div class="empty">현재 실행 중인 작업 없음</div>'

    fwt_chips = "".join(
        f'<span class="chip">{html.escape(f["slug"])} <span class="muted">{html.escape(f["port"])}</span></span>'
        for f in feat_fwts
    ) or '<span class="muted">열린 작업 폴더 없음</span>'

    docker_chips = "".join(
        f'<span class="chip">{html.escape(d["name"])} <span class="muted">{html.escape(d["status"])}</span></span>'
        for d in dockers
    ) or '<span class="muted">실행 중인 컨테이너 없음</span>'

    ego_str = f'{ego["count"]}개 프로세스, 약 {ego["mem_mb"]:.0f} MB' if ego["count"] > 0 else "실행 안 됨"

    max_proc_mb = max([p["mem_mb"] for p in procs] + [1.0])
    proc_rows = []
    for p in procs[:5]:
        w = min(100.0, p["mem_mb"] / max_proc_mb * 100.0)
        proc_rows.append(
            f'<tr>'
            f'<td class="mono">{html.escape(p["cmd"])}</td>'
            f'<td class="num muted">{p["cpu"]:.1f}%</td>'
            f'<td class="bar-cell"><div class="mini-track"><div class="mini-fill" style="width:{w:.0f}%"></div></div></td>'
            f'<td class="num mono">{p["mem_mb"]:.0f} MB</td>'
            f'</tr>'
        )
    procs_html = "".join(proc_rows)
    pf_text = f'{ram["pressure_free_pct"]}%' if ram["pressure_free_pct"] is not None else "-"

    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0; padding: 0;
    background: var(--background, #ffffff);
    color: var(--foreground, #171717);
    font-family: var(--font-sans, -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", sans-serif);
    font-size: 13px;
    line-height: 1.45;
  }}
  .wrap {{ display: flex; flex-direction: column; gap: 12px; }}
  .hdr {{
    display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px;
    padding: 12px 16px;
    background: var(--card, #f8fafc);
    border: 1px solid var(--border, #e5e7eb);
    border-radius: var(--radius, 10px);
  }}
  .hdr-title {{ font-weight: 600; font-size: 14px; display: flex; align-items: center; gap: 8px; }}
  .hdr-sub {{ color: var(--muted-foreground, #64748b); font-size: 12px; }}
  .badge {{
    display: inline-flex; align-items: center; gap: 6px;
    padding: 2px 9px; border-radius: 999px; font-size: 12px; font-weight: 600;
    background: var(--secondary, #f1f5f9); color: var(--secondary-foreground, #0f172a);
  }}
  .badge-dot {{ width: 8px; height: 8px; border-radius: 50%; background: {v_color}; display: inline-block; }}
  .grid-3 {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }}
  @media (max-width: 620px) {{ .grid-3 {{ grid-template-columns: 1fr; }} }}
  .card {{
    background: var(--card, #f8fafc);
    border: 1px solid var(--border, #e5e7eb);
    border-radius: var(--radius, 10px);
    padding: 16px;
    display: flex; flex-direction: column; gap: 10px;
  }}
  .card-head {{ display: flex; justify-content: space-between; align-items: baseline; }}
  .card-title {{ font-weight: 600; font-size: 13px; }}
  .card-meta {{ font-size: 11px; color: var(--muted-foreground, #64748b); font-family: var(--font-mono, ui-monospace, monospace); }}
  .ring-wrap {{ position: relative; width: 96px; height: 96px; margin: 2px auto; }}
  .ring {{ width: 96px; height: 96px; display: block; }}
  .ring-center {{
    position: absolute; inset: 0; display: flex; flex-direction: column;
    align-items: center; justify-content: center; text-align: center;
  }}
  .ring-val {{ font-size: 22px; font-weight: 700; letter-spacing: -0.02em; font-family: var(--font-mono, ui-monospace, monospace); }}
  .ring-val .pct {{ font-size: 12px; font-weight: 500; color: var(--muted-foreground, #64748b); }}
  .ring-sub {{ font-size: 10px; color: var(--muted-foreground, #64748b); }}
  .seg-bar {{
    height: 7px; border-radius: 999px; overflow: hidden; display: flex;
    background: var(--secondary, #e2e8f0);
  }}
  .kv {{ display: flex; justify-content: space-between; font-size: 12px; }}
  .muted {{ color: var(--muted-foreground, #64748b); }}
  .mono {{ font-family: var(--font-mono, ui-monospace, monospace); font-size: 12px; }}
  .legend {{ display: flex; gap: 10px; flex-wrap: wrap; font-size: 11px; color: var(--muted-foreground, #64748b); }}
  .lg-item {{ display: inline-flex; align-items: center; gap: 4px; }}
  .sw {{ width: 8px; height: 8px; border-radius: 2px; display: inline-block; }}
  .task-row {{
    display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap;
    padding: 8px 10px; border-radius: 8px;
    background: var(--background, #ffffff); border: 1px solid var(--border, #e5e7eb);
  }}
  .task-title {{ font-weight: 500; font-size: 12.5px; }}
  .pill {{
    display: inline-flex; align-items: center; gap: 5px;
    padding: 2px 8px; border-radius: 999px; font-size: 11px;
    background: var(--secondary, #f1f5f9); color: var(--secondary-foreground, #0f172a);
    font-family: var(--font-mono, ui-monospace, monospace);
  }}
  .dot {{ width: 7px; height: 7px; border-radius: 50%; display: inline-block; }}
  .dot-run {{ background: var(--chart-2, #10b981); }}
  .dot-idle {{ background: var(--muted-foreground, #94a3b8); }}
  .chips {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .chip {{
    font-size: 11.5px; padding: 3px 8px; border-radius: 6px;
    background: var(--background, #ffffff); border: 1px solid var(--border, #e5e7eb);
    font-family: var(--font-mono, ui-monospace, monospace);
  }}
  .empty {{ color: var(--muted-foreground, #64748b); font-size: 12px; padding: 4px 0; }}
  table {{ width: 100%; border-collapse: collapse; }}
  td {{ padding: 5px 4px; border-top: 1px solid var(--border, #e5e7eb); font-size: 12px; }}
  tr:first-child td {{ border-top: none; }}
  .num {{ text-align: right; white-space: nowrap; }}
  .bar-cell {{ width: 32%; padding-left: 10px; padding-right: 10px; }}
  .mini-track {{ height: 6px; border-radius: 999px; background: var(--secondary, #e2e8f0); overflow: hidden; }}
  .mini-fill {{ height: 100%; border-radius: 999px; background: var(--chart-1, #2563eb); }}
  .grid-2 {{ display: grid; grid-template-columns: 1.2fr 1fr; gap: 12px; }}
  @media (max-width: 680px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hdr">
    <div class="hdr-title">
      <span>Mac ({cpu["ncpu"]}코어, {ram["total_gb"]:.0f}GB)</span>
      <span class="badge"><span class="badge-dot"></span>{v_label}</span>
    </div>
    <div class="hdr-sub">{html.escape(now_str)}  |  가동 {html.escape(cpu["uptime"] or "-")}</div>
  </div>

  <div class="grid-3">
    <div class="card">
      <div class="card-head"><span class="card-title">CPU</span><span class="card-meta">{cpu["ncpu"]} cores</span></div>
      {svg_ring(cpu["used_pct"], cpu_col, "CPU", f'유휴 {cpu["idle_pct"]:.0f}%')}
      <div class="seg-bar">
        <div style="width:{cpu['user_pct']:.1f}%;background:var(--chart-1,#2563eb)"></div>
        <div style="width:{cpu['sys_pct']:.1f}%;background:var(--destructive,#ef4444)"></div>
      </div>
      <div class="legend">
        <span class="lg-item"><span class="sw" style="background:var(--chart-1,#2563eb)"></span>사용자 {cpu["user_pct"]:.1f}%</span>
        <span class="lg-item"><span class="sw" style="background:var(--destructive,#ef4444)"></span>시스템 {cpu["sys_pct"]:.1f}%</span>
      </div>
      <div class="kv"><span class="muted">부하 (1/5/15m)</span><span class="mono">{' / '.join(cpu["loads"])}</span></div>
    </div>

    <div class="card">
      <div class="card-head"><span class="card-title">RAM</span><span class="card-meta">{ram["used_gb"]:.1f} / {ram["total_gb"]:.0f} GB</span></div>
      {svg_ring(ram["used_pct"], ram_col, "RAM", f'압박 여유 {pf_text}')}
      <div class="seg-bar">
        <div style="width:{ram_app_w:.1f}%;background:var(--chart-1,#2563eb)"></div>
        <div style="width:{ram_wir_w:.1f}%;background:var(--chart-3,#f59e0b)"></div>
        <div style="width:{ram_cmp_w:.1f}%;background:var(--chart-4,#8b5cf6)"></div>
      </div>
      <div class="legend">
        <span class="lg-item"><span class="sw" style="background:var(--chart-1,#2563eb)"></span>앱 {ram["app_gb"]:.1f}G</span>
        <span class="lg-item"><span class="sw" style="background:var(--chart-3,#f59e0b)"></span>와이어 {ram["wired_gb"]:.1f}G</span>
        <span class="lg-item"><span class="sw" style="background:var(--chart-4,#8b5cf6)"></span>압축 {ram["comp_gb"]:.1f}G</span>
      </div>
      <div class="kv"><span class="muted">스왑</span><span class="mono">{ram["swap_used_gb"]:.2f} / {ram["swap_total_gb"]:.1f} GB</span></div>
    </div>

    <div class="card">
      <div class="card-head"><span class="card-title">SSD</span><span class="card-meta">{ssd["used_gb"]:.0f} / {ssd["total_gb"]:.0f} GB</span></div>
      {svg_ring(ssd["used_pct"], ssd_col, "SSD", f'{ssd["avail_gb"]:.0f} GB 남음')}
      <div class="seg-bar">
        <div style="width:{ssd['used_pct']:.1f}%;background:{ssd_col}"></div>
      </div>
      <div class="legend">
        <span class="lg-item"><span class="sw" style="background:{ssd_col}"></span>사용 {ssd["used_gb"]:.1f} GB</span>
        <span class="lg-item"><span class="sw" style="background:var(--secondary,#e2e8f0)"></span>여유 {ssd["avail_gb"]:.1f} GB</span>
      </div>
      <div class="kv"><span class="muted">Ego Lite</span><span class="mono">{html.escape(ego_str)}</span></div>
    </div>
  </div>

  <div class="grid-2">
    <div class="card">
      <div class="card-head">
        <span class="card-title">실행 중인 작업</span>
        <span class="card-meta">진행 {len(working_items)}</span>
      </div>
      {tasks_html}
      <div style="margin-top:4px">
        <div class="muted" style="font-size:11px;margin-bottom:5px">작업 폴더 (fwt)</div>
        <div class="chips">{fwt_chips}</div>
      </div>
      <div>
        <div class="muted" style="font-size:11px;margin-bottom:5px">Docker 컨테이너</div>
        <div class="chips">{docker_chips}</div>
      </div>
    </div>

    <div class="card">
      <div class="card-head"><span class="card-title">상위 메모리 프로세스</span><span class="card-meta">실메모리 기준</span></div>
      <table>{procs_html}</table>
    </div>
  </div>
</div>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--text", action="store_true", help="HTML 없이 텍스트만 출력")
    args = parser.parse_args()
    if platform.system() != "Darwin":
        parser.exit(1, "macOS에서 실행하세요.\n")
    now = datetime.datetime.now()
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")
    cpu = get_cpu()
    ram = get_ram()
    ssd = get_ssd()
    procs, ego = get_top_procs_and_ego()
    dockers = get_docker()
    items = get_orca_items()
    tasks_available = items is not None
    items = items or []
    fwts = get_fwt()
    v_label, _ = verdict(cpu, ram, ssd)

    scratch = os.environ.get("ORCA_CHAT_SCRATCH_DIR", "").strip()
    visual_file = ""
    try:
        if not args.text and scratch and os.path.isdir(scratch):
            fd, fpath = tempfile.mkstemp(prefix="stats-", suffix=".html", dir=scratch)
            os.close(fd)
            fname = os.path.basename(fpath)
            with open(fpath, "w", encoding="utf-8") as f:
                dashboard = render_html(now_str, cpu, ram, ssd, procs, ego, dockers, items, fwts)
                if not tasks_available:
                    dashboard = dashboard.replace("현재 실행 중인 작업 없음", "Orca 작업 조회 불가").replace("진행 0</span>", "조회 불가</span>")
                f.write(dashboard)
            visual_file = fname
    except OSError:
        print("HTML 생성 불가: 텍스트 요약을 사용합니다.", file=sys.stderr)

    working_items = [i for i in items if i["status"] == "in_progress"]
    feat_fwts = [f for f in fwts if f["is_feature"]]

    if visual_file:
        print(f"VISUAL_FILE={visual_file}")
    print(f"STATUS={v_label} | TIME={now_str} | UPTIME={cpu['uptime']}")
    print(f"CPU  {bar(cpu['used_pct'])}  {cpu['used_pct']:5.1f}%  (user {cpu['user_pct']:.1f}%, sys {cpu['sys_pct']:.1f}%, load {'/'.join(cpu['loads'])})")
    print(f"RAM  {bar(ram['used_pct'])}  {ram['used_pct']:5.1f}%  ({ram['used_gb']:.1f}/{ram['total_gb']:.0f}GB, app {ram['app_gb']:.1f}G, wired {ram['wired_gb']:.1f}G, comp {ram['comp_gb']:.1f}G, swap {ram['swap_used_gb']:.2f}G, free {ram['pressure_free_pct']}%)")
    print(f"SSD  {bar(ssd['used_pct'])}  {ssd['used_pct']:5.1f}%  ({ssd['used_gb']:.1f}/{ssd['total_gb']:.0f}GB, avail {ssd['avail_gb']:.1f}GB)")
    print(f"EGO  {ego['count']} procs, ~{ego['mem_mb']:.0f} MB")
    print(f"WORKERS  {len(working_items)} active:" if tasks_available else "WORKERS  Orca 작업 조회 불가")
    for it in working_items:
        w = it["workers"][-1] if it["workers"] else {}
        print(f"  - #{it['number']} {it['title']} [{w.get('agent', '?')} {w.get('state', '?')}]")
    if not working_items and tasks_available:
        print("  - none")
    print(f"FWT  {', '.join(f['slug'] + '(' + f['port'] + ')' for f in feat_fwts) or 'none'}")
    print(f"DOCKER  {', '.join(d['name'] + '(' + d['status'] + ')' for d in dockers) or 'none'}")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError) as error:
        sys.exit(str(error))
