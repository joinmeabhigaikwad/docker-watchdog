# 🐋 Docker Watchdog

Monitors all Docker containers on your server and sends **HTML email alerts** via SMTP whenever a container changes state (running → stopped, restarting, exited, etc.).

---

## Features

- ✅ Polls **all containers** (running + stopped) via Docker daemon socket
- 🚨 Detects state changes and **emails alerts instantly**
- 📋 Sends **periodic full-status reports** on a configurable schedule
- 💌 Beautiful **HTML email** with color-coded status badges
- 🐳 Runs as a **Docker container** itself (or plain Python)
- 💾 Persists state to disk — survives restarts

---

## Quick Start

### Option A — Run as a Docker container (recommended)

1. **Edit `docker-compose.yml`** — fill in your SMTP credentials and email addresses.

2. **Build and start:**
   ```bash
   docker compose up -d --build
   ```

3. **View logs:**
   ```bash
   docker compose logs -f
   ```

---

### Option B — Run as a plain Python script

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Edit `config.py`** — fill in SMTP credentials.

3. **Run:**
   ```bash
   python watchdog.py
   ```

---

## Configuration

All settings live in `config.py` or can be overridden with **environment variables**.

| Variable            | Default                    | Description                              |
|---------------------|----------------------------|------------------------------------------|
| `SERVER_NAME`       | `my-server`                | Label shown in email alerts              |
| `POLL_INTERVAL`     | `60`                       | Seconds between Docker checks            |
| `REPORT_INTERVAL`   | `60`                       | Send full report every N ticks (0=off)   |
| `SMTP_HOST`         | `smtp.gmail.com`           | SMTP server hostname                     |
| `SMTP_PORT`         | `465`                      | SMTP port (465=SSL, 587=STARTTLS)        |
| `SMTP_USE_SSL`      | `true`                     | Use SSL (true) or STARTTLS (false)       |
| `SMTP_USER`         | —                          | SMTP login username                      |
| `SMTP_PASSWORD`     | —                          | SMTP password / app password             |
| `SMTP_FROM`         | —                          | Sender address shown in email            |
| `SMTP_TO`           | —                          | Recipient email address                  |
| `IGNORE_CONTAINERS` | _(empty)_                  | Comma-separated names to skip            |

---

## Gmail Setup

Gmail requires an **App Password** (not your main password):

1. Go to [myaccount.google.com/security](https://myaccount.google.com/security)
2. Enable **2-Step Verification**
3. Go to **App Passwords** → generate one for "Mail"
4. Use that 16-character password as `SMTP_PASSWORD`

---

## Email Types

| Trigger                     | Subject prefix   |
|-----------------------------|------------------|
| Container state changed     | `🚨 Docker Alert` |
| Periodic full status report | `📋 Docker Report` |

---

## State Tracking

The watchdog saves container states to `container_state.json`. This means:
- On first run it sends a **baseline report** with all current containers.
- After restart it picks up from where it left off — **no false alerts**.

---

## Project Structure

```
docker-watchdog/
├── watchdog.py          # Main monitoring loop
├── config.py            # All configuration
├── requirements.txt     # Python dependencies
├── Dockerfile           # Build watchdog as a container
├── docker-compose.yml   # Easy deployment
└── README.md
```
