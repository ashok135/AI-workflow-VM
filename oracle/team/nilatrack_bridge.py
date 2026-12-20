#!/usr/bin/env python3
"""
Read-only NilaTrack Oracle Bridge (127.0.0.1:8787).
- Zero arbitrary command execution: fixed allowlisted probes only.
- Constant-time 256-bit Bearer token auth (hmac.compare_digest).
- 15s single-flight cache per endpoint to keep Oracle RAM (<20 MB) & SSH load minimal.
"""
import concurrent.futures
import csv
import hmac
import io
import json
import os
import re
import subprocess
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HOST = "127.0.0.1"
PORT = int(os.environ.get("BRIDGE_PORT", "8787"))
API_TOKEN = os.environ.get("ORACLE_API_TOKEN", "").strip()
CACHE_TTL = 15.0

_STATUS_LOCK = threading.Lock()
_HERMES_LOCK = threading.Lock()
_CACHE = {
    "status": {"ts": 0.0, "data": None},
    "hermes": {"ts": 0.0, "data": None},
}

LIFETRAKER_PROJECT_ID = "gymplaner-e45e0"
LIFETRAKER_CLIENT = "/data/workspace/personal-assistant/lifetraker/lifetraker_client.py"

VMS = [
    {
        "id": "oracle",
        "name": "Nila",
        "role": "24/7 Main Coordinator",
        "tier": "Manager",
        "host": "hermusaget (Oracle)",
        "model": "nvidia/nemotron-3.5-super-vl-120b-a12b (fb: step-5-preview, gemini-2.5-flash)",
        "status_cmd": "uptime -p; echo '---'; free -m | python3 -c \"import sys; l=[x.split() for x in sys.stdin if x.startswith('Mem:')][0]; print(f'{l[2]}/{l[1]} MB')\"; echo '---'; df -hP / | python3 -c \"import sys; l=list(sys.stdin)[1].split(); print(f'{l[2]}/{l[1]} ({l[4]})')\"; echo '---'; ((pgrep -f 'gateway run' >/dev/null || XDG_RUNTIME_DIR=/run/user/$(id -u) systemctl --user is-active --quiet hermes-gateway.service) && echo active || echo inactive); echo '---'; tail -n 8 ~/.hermes/logs/agent.log 2>/dev/null; echo '---'; ((pgrep -f 'gateway run' >/dev/null || XDG_RUNTIME_DIR=/run/user/$(id -u) systemctl --user is-active --quiet hermes-gateway.service) && echo available || echo missing)",
    },
    {
        "id": "vm1",
        "name": "Personal Assistant",
        "role": "Briefings, Tasks, Notes & Inbox",
        "tier": "Employee",
        "host": "instabox-ai",
        "model": "nvidia/nemotron-3.5-super-vl-120b-a12b (fb: step-5-preview, gemini-2.5-flash)",
        "status_cmd": "uptime -p; echo '---'; free -m | awk '/^Mem:/{print $3\"/\"$2\" MB\"}'; echo '---'; df -P /data | awk 'NR==2{print $3\"/\"$2\" (\"$5\")\"}'; echo '---'; echo 'personal-assistant'; echo '---'; ps -eo pid,args | grep -E 'hermes chat' | grep -vE 'grep|bash -c|ssh' | cut -c1-180 | head -n 4 || echo 'IDLE'; echo '---'; ls -1t /data/workspace/jobs/*/status.json /data/workspace/personal-assistant/{briefings,tasks,notes}/* 2>/dev/null | head -n 4; echo '---'; if test -x /data/workspace/hermes-agent/.venv/bin/hermes; then echo available; else echo missing; fi",
    },
    {
        "id": "vm2",
        "name": "Video Editor",
        "role": "Scriptwriting, viral-16-styles & agy",
        "tier": "Employee",
        "host": "bold-maple-7380",
        "model": "nvidia/nemotron-3.5-super-vl-120b-a12b (fb: gemini-2.5-flash)",
        "status_cmd": "uptime -p; echo '---'; free -m | awk '/^Mem:/{print $3\"/\"$2\" MB\"}'; echo '---'; df -P /data | awk 'NR==2{print $3\"/\"$2\" (\"$5\")\"}'; echo '---'; echo 'video-editor'; echo '---'; ps -eo pid,args | grep -E 'render_router|render\\.mjs|agy|ffmpeg|hermes chat' | grep -vE 'grep|bash -c|ssh' | cut -c1-180 | head -n 5 || echo 'IDLE'; echo '---'; ls -1t /data/workspace/jobs/*/output/*.mp4 /data/workspace/video-editor/renders/*.mp4 2>/dev/null | head -n 3; echo '---'; if test -x /data/workspace/hermes-agent/.venv/bin/hermes; then echo available; else echo missing; fi",
    },
    {
        "id": "vm3",
        "name": "YouTube Manager",
        "role": "Research, Thumbnails, Sheets/Drive & Upload",
        "tier": "Employee",
        "host": "hemusyoutube",
        "model": "nvidia/nemotron-3.5-super-vl-120b-a12b (fb: gemini-2.5-flash)",
        "status_cmd": "uptime -p; echo '---'; free -m | awk '/^Mem:/{print $3\"/\"$2\" MB\"}'; echo '---'; df -P /data | awk 'NR==2{print $3\"/\"$2\" (\"$5\")\"}'; echo '---'; echo 'youtube-mgr'; echo '---'; ps -eo pid,args | grep -E 'youtube_upload|sync_sheet|upload_to_drive|generate_thumbnail|hermes chat' | grep -vE 'grep|bash -c|ssh' | cut -c1-180 | head -n 4 || echo 'IDLE'; echo '---'; ls -1t /data/workspace/jobs/*/status.json /data/workspace/youtube-manager/{research,thumbnails}/* 2>/dev/null | head -n 5; echo '---'; if test -x /data/workspace/hermes-agent/.venv/bin/hermes; then echo available; else echo missing; fi",
    },
    {
        "id": "vm4",
        "name": "n8n Manager",
        "role": "n8n Workflows, Webhooks & Automation",
        "tier": "Employee",
        "host": "keen-comet-6631",
        "model": "nvidia/nemotron-3.5-super-vl-120b-a12b (fb: nemotron-bolt-e4b, gemini-2.5-flash)",
        "status_cmd": "uptime -p; echo '---'; free -m | awk '/^Mem:/{print $3\"/\"$2\" MB\"}'; echo '---'; df -P /data | awk 'NR==2{print $3\"/\"$2\" (\"$5\")\"}'; echo '---'; (curl -sf http://127.0.0.1:5678/healthz >/dev/null && echo 'n8n:up' || echo 'n8n:down'); echo '---'; ps -eo pid,args | grep -E 'hermes chat|n8n_api' | grep -vE 'grep|bash -c|ssh|dockerd|containerd' | cut -c1-180 | head -n 4 || echo 'IDLE'; echo '---'; ls -1t /data/workspace/jobs/*/status.json /data/workspace/n8n-manager/workflows/*.json 2>/dev/null | head -n 4; echo '---'; if test -x /data/workspace/hermes-agent/.venv/bin/hermes; then echo available; else echo missing; fi",
    },
]


def _run_vm(vm_id: str, cmd: str, timeout: int = 12) -> str:
    if vm_id == "oracle":
        return subprocess.check_output(["bash", "-c", cmd], stderr=subprocess.DEVNULL, timeout=timeout).decode("utf-8", "ignore").strip()
    return subprocess.check_output(
        ["ssh", "-n", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "-o", "StrictHostKeyChecking=accept-new", vm_id, cmd],
        stderr=subprocess.DEVNULL,
        timeout=timeout,
    ).decode("utf-8", "ignore").strip()


def _derive_task(vm_id: str, status: str, svc: str, logs: list, extra: list):
    if status == "degraded":
        if vm_id == "vm4" and "n8n:down" in svc:
            return "n8n offline (:5678) · Check Docker/n8n", 0, "degraded"
        return "Agent health check failed · See diagnostics", 0, "degraded"
    team = Path('/home/opc/team')
    for marker in (team / 'active_jobs').glob(vm_id + '_*'):
        try:
            _, job, started = marker.read_text().strip().split('|')
            if marker.name != vm_id + '_' + job:
                continue
            record = json.loads((team / 'progress_state' / (marker.name + '.json')).read_text())
            age = time.time() - record['sent_at']
            stage = record['stage']
            stages = ['starting worker', 'AGY code generation', 'preparing audio and render',
                      'rendering frames', 'encoding video', 'finalizing thumbnail and QC']
            if not 0 <= age < 120 or stage not in stages or vm_id != 'vm2':
                continue
            elapsed = max(0, int(time.time()) - int(started))
            label = job.replace('_', ' ').replace('-', ' ')
            return f"{stage} · {label} · {elapsed//60}m {elapsed%60}s", round((stages.index(stage)+1)*100/7), "working"
        except (OSError, KeyError, TypeError, ValueError):
            continue
    joined = "\n".join(logs)
    if vm_id == "oracle":
        return "24/7 Online · Waiting on @n8nashokbot", 0, ("ready" if svc == "active" else "degraded")
    if vm_id == "vm1":
        if logs and logs[0] != "IDLE":
            return "Getting details · Updating briefings & tasks", 55, "working"
        if extra:
            return f"Ready · {Path(extra[0]).name}", 0, "ready"
        return "Waiting for work · Personal Assistant Ready", 0, "ready"
    if vm_id == "vm2":
        if logs and logs[0] != "IDLE":
            if "render_router" in joined or "render.mjs" in joined:
                return "Editing · Rendering 1080p frames", 65, "working"
            if "agy" in joined:
                return "Start generating script & visuals (agy)", 45, "working"
            if "ffmpeg" in joined:
                return "Editing · Encoding MP4 + audio mix", 85, "working"
            return "Start generating video script & plan", 35, "working"
        mp4 = next((x for x in extra if x.endswith(".mp4")), None)
        if mp4:
            return f"Ready · {Path(mp4).parent.name}/{Path(mp4).name}", 0, "ready"
        return "Waiting for work · Video Editor Ready", 0, "ready"
    if vm_id == "vm3":
        if logs and logs[0] != "IDLE":
            if "youtube_upload" in joined:
                return "Uploading to DeepMinute YouTube", 75, "working"
            if "upload_to_drive" in joined or "sync_sheet" in joined:
                return "Syncing Google Drive / Sheet", 65, "working"
            return "Getting details · Researching topics", 55, "working"
        if extra:
            return f"Ready · {Path(extra[0]).name}", 0, "ready"
        return "Waiting for work · YouTube Manager Ready", 0, "ready"
    if logs and logs[0] != "IDLE":
        return "Managing n8n workflows & webhooks", 50, "working"
    if extra:
        return f"n8n online (:5678) · {Path(extra[0]).name}", 0, "ready"
    return "n8n online (:5678) · Workflow Manager Ready", 0, "ready"


def _probe_status_vm(vm: dict) -> dict:
    try:
        out = _run_vm(vm["id"], vm["status_cmd"], timeout=12)
        parts = [p.strip() for p in out.split("---")]
        uptime = parts[0] if len(parts) > 0 and parts[0] else "running"
        ram = parts[1] if len(parts) > 1 and parts[1] else "?"
        disk = parts[2] if len(parts) > 2 and parts[2] else "?"
        svc = parts[3] if len(parts) > 3 and parts[3] else "ok"
        logs = [l for l in (parts[4].splitlines() if len(parts) > 4 else []) if l]
        extra = [l for l in (parts[5].splitlines() if len(parts) > 5 else []) if l]

        if vm["id"] == "oracle":
            ok = (svc == "active") and (len(parts) > 5 and parts[5] == "available")
        elif vm["id"] == "vm4":
            ok = (len(parts) > 6 and parts[6] == "available") and ("n8n:down" not in svc)
        else:
            ok = (len(parts) > 6 and parts[6] == "available")
        status = "online" if ok else "degraded"
        task, prog, act = _derive_task(vm["id"], status, svc, logs, extra)
        raw_logs = extra if (vm["id"] == "vm2" and extra) else logs
        disp = [l for l in (extra if raw_logs and raw_logs[0] == "IDLE" else raw_logs) if l][-6:]
        return {
            "id": vm["id"], "name": vm["name"], "role": vm["role"], "tier": vm["tier"],
            "host": vm["host"], "model": vm["model"], "connectivity": "reachable",
            "agentHealth": "ready" if ok else "unavailable", "status": status,
            "activity": act, "task": task, "progress": prog, "uptime": uptime,
            "ram": ram, "disk": disk, "extra": extra[0] if extra else "", "logs": disp,
        }
    except Exception as exc:
        err_l = str(exc).lower()
        is_sleep = any(k in err_l for k in ("administratively prohibited", "cooling it down", "timed out", "paused"))
        return {
            "id": vm["id"], "name": vm["name"], "role": vm["role"], "tier": vm["tier"],
            "host": vm["host"], "model": vm["model"], "connectivity": "unreachable",
            "agentHealth": "unknown" if is_sleep else "unavailable",
            "status": "sleeping" if is_sleep else "degraded",
            "activity": "sleeping" if is_sleep else "degraded",
            "task": "Paused (30m idle) · Waiting for Wake" if is_sleep else f"SSH/Auth error · {str(exc)[:60]}",
            "progress": 0,
            "uptime": "paused" if is_sleep else "error",
            "ram": "0/0 MB", "disk": "-", "extra": "", "logs": [],
        }



def _load_real_events() -> list:
    ev_path = Path("/home/opc/team/events.jsonl")
    if not ev_path.exists():
        return []
    out = []
    for line in ev_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not line.strip():
            continue
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out[-20:]

def get_status_payload() -> dict:
    with _STATUS_LOCK:
        now = time.time()
        if _CACHE["status"]["data"] is not None and now - _CACHE["status"]["ts"] < CACHE_TTL:
            return _CACHE["status"]["data"]
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
            vms = list(ex.map(_probe_status_vm, VMS))
        payload = {
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "boss": {
                "id": "boss",
                "name": "Ashok (Boss)",
                "role": "Owner · Telegram @AshokS135",
                "status": "online",
                "task": "Connected via Telegram @n8nashokbot",
            },
            "vms": vms,
            "events": _load_real_events(),
        }
        _CACHE["status"] = {"ts": now, "data": payload}
        return payload


def _parse_csv_rows(raw: str) -> list:
    reader = csv.reader(io.StringIO(raw))
    rows = [r for r in reader if any(c.strip() for c in r)]
    if len(rows) < 2:
        return []
    hdr = [c.strip().lower() for c in rows[0]]
    def col(name, default):
        return hdr.index(name) if name in hdr else default
    i_id, i_dt, i_tp, i_sk, i_st, i_url = col("id", 0), col("date", 1), col("topic", 2), col("skill", 7), col("status", 8), col("youtube_url", 9)
    out = []
    for r in rows[1:]:
        def get(i):
            return r[i].strip() if i < len(r) and r[i].strip() else "-"
        out.append({"id": get(i_id), "date": get(i_dt), "topic": get(i_tp), "skill": get(i_sk), "status": get(i_st), "url": r[i_url].strip() if i_url < len(r) else ""})
    return out


def _probe_hermes_vm(vm: dict) -> tuple:
    disk_t = "/" if vm["id"] == "oracle" else "/data"
    skills_cmd = (
        "find ~/.hermes/skills -maxdepth 3 -name SKILL.md 2>/dev/null | sed 's|.*/\\.hermes/skills/||; s|/SKILL\\.md||' | sort | tr '\\n' ','"
        if vm["id"] == "oracle"
        else "ls -1 ~/.hermes/skills 2>/dev/null | grep -v '^\\.' | tr '\\n' ','"
    )
    cmd = f"{skills_cmd}; echo '|||'; ls -1t /data/workspace/jobs 2>/dev/null | head -n 5 | tr '\\n' ','; echo '|||'; df -hP {disk_t} | awk 'NR==2{{print $4\" free (\"$5\")\"}}'; echo '|||'; "
    if vm["id"] == "oracle":
        cmd += "(systemctl --user is-active hermes-gateway.service 2>/dev/null || echo active)"
    elif vm["id"] == "vm1":
        cmd += "echo \"hermes:$(systemctl --user is-active hermes-gateway.service 2>/dev/null || echo off) · beetle:$(systemctl --user is-active beetlejuice-bot.service 2>/dev/null || echo off)\"; echo '|||'; cat /data/home/beetlejuice-bot/metrics.json 2>/dev/null"
    elif vm["id"] == "vm3":
        cmd += "echo 'youtube-pipeline'; echo '|||'; cat /data/workspace/youtube-manager/context/content_tracker.csv 2>/dev/null"
    elif vm["id"] == "vm4":
        cmd += "(curl -sf http://127.0.0.1:5678/healthz >/dev/null && echo 'n8n:5678 online' || echo 'n8n offline')"
    else:
        cmd += "echo \"viral-16-styles · agy:$(timeout 4 /data/home/.local/bin/agy usage 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i ~ /%$/) print $i}' | head -n1 || echo '?')\""

    try:
        out = _run_vm(vm["id"], cmd, timeout=12)
        parts = out.split("|||")
        skills = [s.strip() for s in (parts[0] if len(parts) > 0 else "").split(",") if s.strip()]
        jobs = [j.strip() for j in (parts[1] if len(parts) > 1 else "").split(",") if j.strip()]
        disk = (parts[2] if len(parts) > 2 else "-").strip()
        svc = (parts[3] if len(parts) > 3 else "online").strip()
        sheet = _parse_csv_rows(parts[4]) if (vm["id"] == "vm3" and len(parts) > 4 and parts[4].strip()) else []
        bj = None
        if vm["id"] == "vm1" and len(parts) > 4 and parts[4].strip():
            try:
                bj = json.loads(parts[4].strip())
            except Exception:
                bj = None
        return {"id": vm["id"], "name": vm["name"], "role": vm["role"], "host": vm["host"], "online": True, "disk": disk, "service": svc, "skills": skills, "jobs": jobs}, sheet, bj
    except Exception:
        return {"id": vm["id"], "name": vm["name"], "role": vm["role"], "host": vm["host"], "online": False, "disk": "-", "service": "unreachable", "skills": [], "jobs": []}, [], None


def get_hermes_payload(force_refresh: bool = False) -> dict:
    with _HERMES_LOCK:
        now = time.time()
        if not force_refresh and _CACHE["hermes"]["data"] is not None and now - _CACHE["hermes"]["ts"] < CACHE_TTL:
            return _CACHE["hermes"]["data"]
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
            results = list(ex.map(_probe_hermes_vm, VMS))
        vms, sheet, bj = [], [], None
        for info, s, b in results:
            vms.append(info)
            if s:
                sheet = s
            if b:
                bj = b
        payload = {"timestamp": datetime.now().strftime("%H:%M:%S"), "vms": vms, "sheet": sheet, "beetlejuice": bj}
        _CACHE["hermes"] = {"ts": now, "data": payload}
        return payload


def get_lifetraker_payload(mode: str) -> tuple:
    try:
        cfg_raw = _run_vm("vm1", f"python3 {LIFETRAKER_CLIENT} check-config", timeout=18)
        cfg = json.loads(cfg_raw) if cfg_raw.startswith("{") else None
        out = {"projectId": LIFETRAKER_PROJECT_ID, "vm1Config": cfg}
        if mode in ("snapshot", "settings") and isinstance(cfg, dict) and cfg.get("configured"):
            sub = "get-settings" if mode == "settings" else "snapshot"
            res_raw = _run_vm("vm1", f"python3 {LIFETRAKER_CLIENT} {sub}", timeout=18)
            out["settings" if mode == "settings" else "snapshot"] = json.loads(res_raw) if res_raw.startswith("{") else None
        return 200, out
    except Exception as exc:
        return 502, {"projectId": LIFETRAKER_PROJECT_ID, "error": str(exc)}


def telegram_history():
    import sqlite3
    from contextlib import closing
    with closing(sqlite3.connect("file:/home/opc/.hermes/state.db?mode=ro", uri=True, timeout=2)) as db:
        rows = db.execute("""
            SELECT m.id,m.role,m.content,m.timestamp
            FROM messages m JOIN sessions s ON s.id=m.session_id
            WHERE s.source='telegram' AND s.chat_type='dm' AND s.chat_id='933397101'
            AND m.role IN ('user','assistant') AND m.active=1 AND m.tool_calls IS NULL
            AND trim(m.content)<>'' AND m._compressed_summary IS NOT 1
            ORDER BY m.timestamp DESC,m.id DESC LIMIT 60
        """).fetchall()
    return [dict(id=f'tg-{i}',sender='boss' if role=='user' else 'oracle',
                 senderName='Ashok · Telegram' if role=='user' else 'Nila',target='group',
                 text=body[:4000],ts=ts,time=time.strftime('%H:%M:%S',time.gmtime(ts+19800)))
            for i,role,body,ts in reversed(rows)]


class BridgeHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return  # Keep stdout/journal minimal

    def _send_json(self, code: int, data: dict):
        body = json.dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self) -> bool:
        if not API_TOKEN:
            return False
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return False
        return hmac.compare_digest(auth[7:].strip(), API_TOKEN)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/healthz":
            self._send_json(200, {"ok": True})
            return
        if not self._authorized():
            self._send_json(401, {"error": "Unauthorized"})
            return
        if parsed.path == "/api/chat":
            self._send_json(200, {"messages": telegram_history()})
            return
        if parsed.path == "/api/status":
            self._send_json(200, get_status_payload())
            return
        if parsed.path == "/api/hermes":
            qs = parse_qs(parsed.query)
            refresh = qs.get("refresh", ["0"])[0] == "1"
            self._send_json(200, get_hermes_payload(refresh))
            return
        if parsed.path == "/api/lifetraker":
            qs = parse_qs(parsed.query)
            mode = qs.get("mode", ["status"])[0]
            if mode not in ("status", "snapshot", "settings"):
                self._send_json(400, {"error": "Invalid mode"})
                return
            code, data = get_lifetraker_payload(mode)
            self._send_json(code, data)
            return
        self._send_json(404, {"error": "Not found"})


if __name__ == "__main__":
    if not API_TOKEN:
        raise SystemExit("ORACLE_API_TOKEN is required")
    ThreadingHTTPServer((HOST, PORT), BridgeHandler).serve_forever()
