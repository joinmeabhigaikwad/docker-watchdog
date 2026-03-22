#!/usr/bin/env python3
"""
Docker Watchdog - Monitors container status and sends email alerts.
"""

import docker
import smtplib
import time
import logging
import json
import os
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from config import Config

# ── Logging Setup ────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("watchdog.log"),
    ],
)
log = logging.getLogger("docker-watchdog")

# ── State File ───────────────────────────────────────────────────────────────
STATE_FILE = "container_state.json"


def load_state() -> dict:
    """Load previously saved container states from disk."""
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r") as f:
            return json.load(f)
    return {}


def save_state(state: dict):
    """Persist container states to disk."""
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


# ── Docker Helpers ───────────────────────────────────────────────────────────
def get_container_snapshot(client: docker.DockerClient) -> dict:
    """
    Returns a dict of { container_name: { status, image, id, started_at } }
    for ALL containers (running + stopped).
    """
    snapshot = {}
    for c in client.containers.list(all=True):
        c.reload()
        attrs = c.attrs
        snapshot[c.name] = {
            "id":         c.short_id,
            "status":     c.status,          # running / exited / restarting / paused / created
            "image":      c.image.tags[0] if c.image.tags else c.image.short_id,
            "started_at": attrs["State"].get("StartedAt", "N/A"),
            "finished_at": attrs["State"].get("FinishedAt", "N/A"),
            "exit_code":  attrs["State"].get("ExitCode", None),
            "restart_count": attrs["RestartCount"],
        }
    return snapshot


# ── Email Builder ────────────────────────────────────────────────────────────
STATUS_COLOR = {
    "running":    "#22c55e",   # green
    "exited":     "#ef4444",   # red
    "restarting": "#f59e0b",   # amber
    "paused":     "#a78bfa",   # purple
    "created":    "#60a5fa",   # blue
    "dead":       "#6b7280",   # gray
}

STATUS_ICON = {
    "running":    "✅",
    "exited":     "🔴",
    "restarting": "🔄",
    "paused":     "⏸️",
    "created":    "🆕",
    "dead":       "💀",
}


def build_change_rows(changes: list[dict]) -> str:
    rows = ""
    for ch in changes:
        old_color = STATUS_COLOR.get(ch["old_status"], "#6b7280")
        new_color = STATUS_COLOR.get(ch["new_status"], "#6b7280")
        old_icon  = STATUS_ICON.get(ch["old_status"], "❓")
        new_icon  = STATUS_ICON.get(ch["new_status"], "❓")
        rows += f"""
        <tr>
          <td style="padding:10px 14px;font-family:monospace;font-size:13px;color:#e2e8f0">{ch['name']}</td>
          <td style="padding:10px 14px;font-size:12px;color:#94a3b8">{ch['image']}</td>
          <td style="padding:10px 14px;text-align:center">
            <span style="background:{old_color}22;color:{old_color};border:1px solid {old_color};
                         border-radius:4px;padding:2px 8px;font-size:12px;font-weight:600">
              {old_icon} {ch['old_status'].upper()}
            </span>
          </td>
          <td style="padding:10px 14px;text-align:center;font-size:18px;color:#64748b">→</td>
          <td style="padding:10px 14px;text-align:center">
            <span style="background:{new_color}22;color:{new_color};border:1px solid {new_color};
                         border-radius:4px;padding:2px 8px;font-size:12px;font-weight:600">
              {new_icon} {ch['new_status'].upper()}
            </span>
          </td>
          <td style="padding:10px 14px;font-size:12px;color:#94a3b8">{ch.get('exit_code','—')}</td>
        </tr>"""
    return rows


def build_summary_rows(snapshot: dict) -> str:
    rows = ""
    for name, info in sorted(snapshot.items()):
        color = STATUS_COLOR.get(info["status"], "#6b7280")
        icon  = STATUS_ICON.get(info["status"], "❓")
        rows += f"""
        <tr>
          <td style="padding:8px 14px;font-family:monospace;font-size:13px;color:#e2e8f0">{name}</td>
          <td style="padding:8px 14px;font-size:12px;color:#94a3b8">{info['id']}</td>
          <td style="padding:8px 14px;font-size:12px;color:#94a3b8">{info['image']}</td>
          <td style="padding:8px 14px;text-align:center">
            <span style="background:{color}22;color:{color};border:1px solid {color};
                         border-radius:4px;padding:2px 8px;font-size:12px;font-weight:600">
              {icon} {info['status'].upper()}
            </span>
          </td>
          <td style="padding:8px 14px;font-size:11px;color:#64748b">{info['restart_count']}</td>
        </tr>"""
    return rows


def build_email_html(changes: list[dict], snapshot: dict, server_name: str) -> str:
    now       = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    n_running = sum(1 for v in snapshot.values() if v["status"] == "running")
    n_stopped = sum(1 for v in snapshot.values() if v["status"] == "exited")
    n_restart = sum(1 for v in snapshot.values() if v["status"] == "restarting")
    n_total   = len(snapshot)

    change_section = ""
    if changes:
        change_section = f"""
        <h2 style="font-size:15px;color:#f59e0b;margin:28px 0 12px;letter-spacing:.05em;text-transform:uppercase">
          ⚠️ State Changes Detected ({len(changes)})
        </h2>
        <table width="100%" cellpadding="0" cellspacing="0"
               style="border-collapse:collapse;background:#0f172a;border-radius:8px;overflow:hidden">
          <thead>
            <tr style="background:#1e293b">
              <th style="padding:10px 14px;text-align:left;font-size:11px;color:#64748b;text-transform:uppercase">Container</th>
              <th style="padding:10px 14px;text-align:left;font-size:11px;color:#64748b;text-transform:uppercase">Image</th>
              <th style="padding:10px 14px;text-align:center;font-size:11px;color:#64748b;text-transform:uppercase">Previous</th>
              <th style="padding:10px 14px;text-align:center;font-size:11px;color:#64748b"></th>
              <th style="padding:10px 14px;text-align:center;font-size:11px;color:#64748b;text-transform:uppercase">Current</th>
              <th style="padding:10px 14px;text-align:left;font-size:11px;color:#64748b;text-transform:uppercase">Exit Code</th>
            </tr>
          </thead>
          <tbody>
            {build_change_rows(changes)}
          </tbody>
        </table>"""

    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="margin:0;padding:0;background:#020817;font-family:'Segoe UI',Arial,sans-serif">
  <div style="max-width:720px;margin:32px auto;border-radius:12px;overflow:hidden;
              border:1px solid #1e293b;box-shadow:0 0 40px #0ea5e920">

    <!-- Header -->
    <div style="background:linear-gradient(135deg,#0f172a 0%,#0d1a2e 100%);
                padding:28px 32px;border-bottom:1px solid #1e293b">
      <div style="display:flex;align-items:center;gap:12px">
        <span style="font-size:28px">🐋</span>
        <div>
          <h1 style="margin:0;font-size:20px;font-weight:700;color:#e2e8f0;letter-spacing:-.02em">
            Docker Watchdog
          </h1>
          <p style="margin:2px 0 0;font-size:13px;color:#64748b">
            {server_name} &nbsp;·&nbsp; {now}
          </p>
        </div>
      </div>
    </div>

    <!-- Body -->
    <div style="background:#0d1117;padding:28px 32px">

      <!-- Stats -->
      <div style="display:flex;gap:12px;margin-bottom:24px">
        <div style="flex:1;background:#0f172a;border:1px solid #1e293b;border-radius:8px;padding:16px;text-align:center">
          <div style="font-size:24px;font-weight:700;color:#e2e8f0">{n_total}</div>
          <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:.08em;margin-top:2px">Total</div>
        </div>
        <div style="flex:1;background:#0f172a;border:1px solid #22c55e44;border-radius:8px;padding:16px;text-align:center">
          <div style="font-size:24px;font-weight:700;color:#22c55e">{n_running}</div>
          <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:.08em;margin-top:2px">Running</div>
        </div>
        <div style="flex:1;background:#0f172a;border:1px solid #ef444444;border-radius:8px;padding:16px;text-align:center">
          <div style="font-size:24px;font-weight:700;color:#ef4444">{n_stopped}</div>
          <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:.08em;margin-top:2px">Stopped</div>
        </div>
        <div style="flex:1;background:#0f172a;border:1px solid #f59e0b44;border-radius:8px;padding:16px;text-align:center">
          <div style="font-size:24px;font-weight:700;color:#f59e0b">{n_restart}</div>
          <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:.08em;margin-top:2px">Restarting</div>
        </div>
      </div>

      {change_section}

      <!-- Full Summary -->
      <h2 style="font-size:15px;color:#94a3b8;margin:28px 0 12px;letter-spacing:.05em;text-transform:uppercase">
        📋 All Containers
      </h2>
      <table width="100%" cellpadding="0" cellspacing="0"
             style="border-collapse:collapse;background:#0f172a;border-radius:8px;overflow:hidden">
        <thead>
          <tr style="background:#1e293b">
            <th style="padding:10px 14px;text-align:left;font-size:11px;color:#64748b;text-transform:uppercase">Name</th>
            <th style="padding:10px 14px;text-align:left;font-size:11px;color:#64748b;text-transform:uppercase">ID</th>
            <th style="padding:10px 14px;text-align:left;font-size:11px;color:#64748b;text-transform:uppercase">Image</th>
            <th style="padding:10px 14px;text-align:center;font-size:11px;color:#64748b;text-transform:uppercase">Status</th>
            <th style="padding:10px 14px;text-align:left;font-size:11px;color:#64748b;text-transform:uppercase">Restarts</th>
          </tr>
        </thead>
        <tbody>
          {build_summary_rows(snapshot)}
        </tbody>
      </table>

    </div>

    <!-- Footer -->
    <div style="background:#0f172a;padding:16px 32px;border-top:1px solid #1e293b;
                font-size:12px;color:#334155;text-align:center">
      Docker Watchdog &nbsp;·&nbsp; Polling every {Config.POLL_INTERVAL}s &nbsp;·&nbsp;
      <a href="#" style="color:#0ea5e9;text-decoration:none">Manage Alerts</a>
    </div>
  </div>
</body>
</html>"""


# ── SMTP Sender ──────────────────────────────────────────────────────────────
def send_email(subject: str, html_body: str):
    cfg = Config
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = cfg.SMTP_FROM
    msg["To"]      = cfg.SMTP_TO
    msg.attach(MIMEText(html_body, "html"))

    try:
        if cfg.SMTP_USE_SSL:
            server = smtplib.SMTP_SSL(cfg.SMTP_HOST, cfg.SMTP_PORT, timeout=10)
        else:
            server = smtplib.SMTP(cfg.SMTP_HOST, cfg.SMTP_PORT, timeout=10)
            server.starttls()

        if cfg.SMTP_USER and cfg.SMTP_PASSWORD:
            server.login(cfg.SMTP_USER, cfg.SMTP_PASSWORD)

        server.sendmail(cfg.SMTP_FROM, cfg.SMTP_TO, msg.as_string())
        server.quit()
        log.info(f"✉️  Email sent → {cfg.SMTP_TO}  |  Subject: {subject}")
    except Exception as e:
        log.error(f"❌ Failed to send email: {e}")


# ── Core Loop ────────────────────────────────────────────────────────────────
def detect_changes(old: dict, new: dict) -> list[dict]:
    """Compare old vs new snapshots and return list of changed containers."""
    changes = []
    all_names = set(old) | set(new)
    for name in all_names:
        if name not in old:
            changes.append({**new[name], "name": name, "old_status": "new", "new_status": new[name]["status"]})
        elif name not in new:
            changes.append({**old[name], "name": name, "old_status": old[name]["status"], "new_status": "removed"})
        elif old[name]["status"] != new[name]["status"]:
            changes.append({
                **new[name],
                "name":       name,
                "old_status": old[name]["status"],
                "new_status": new[name]["status"],
            })
    return changes


def run():
    log.info("🐋 Docker Watchdog starting…")
    client = docker.from_env()
    prev_state = load_state()
    tick = 0

    while True:
        try:
            current = get_container_snapshot(client)
            changes = detect_changes(prev_state, current)

            if changes:
                names = ", ".join(c["name"] for c in changes)
                subject = f"🚨 Docker Alert [{Config.SERVER_NAME}]: {len(changes)} container(s) changed — {names}"
                log.warning(f"State change detected: {names}")
                html = build_email_html(changes, current, Config.SERVER_NAME)
                send_email(subject, html)
            else:
                log.info(f"Tick #{tick}: All {len(current)} container(s) stable.")

            # Periodic full report
            tick += 1
            if Config.REPORT_INTERVAL and tick % Config.REPORT_INTERVAL == 0:
                subject = f"📋 Docker Report [{Config.SERVER_NAME}]: {len(current)} container(s)"
                html = build_email_html([], current, Config.SERVER_NAME)
                send_email(subject, html)
                log.info("Periodic report sent.")

            save_state(current)
            prev_state = current

        except docker.errors.DockerException as e:
            log.error(f"Docker error: {e}")
        except Exception as e:
            log.error(f"Unexpected error: {e}", exc_info=True)

        time.sleep(Config.POLL_INTERVAL)


if __name__ == "__main__":
    run()
