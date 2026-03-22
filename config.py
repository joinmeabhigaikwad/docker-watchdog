"""
Docker Watchdog Configuration
Edit this file OR set environment variables (env vars take priority).
"""

import os


class Config:
    # ── Server Identity ──────────────────────────────────────────────────────
    SERVER_NAME: str = os.getenv("SERVER_NAME", "my-server")

    # ── Docker ───────────────────────────────────────────────────────────────
    # Path to Docker socket. Default works for Linux.
    # For Windows: 'tcp://localhost:2375'
    DOCKER_SOCKET: str = os.getenv("DOCKER_SOCKET", "unix:///var/run/docker.sock")

    # ── Polling ──────────────────────────────────────────────────────────────
    # How often (seconds) to check container states
    POLL_INTERVAL: int = int(os.getenv("POLL_INTERVAL", "60"))

    # Send a full status report every N ticks (0 = disabled)
    # Example: POLL_INTERVAL=60, REPORT_INTERVAL=60 → report every 60 min
    REPORT_INTERVAL: int = int(os.getenv("REPORT_INTERVAL", "60"))

    # ── SMTP ─────────────────────────────────────────────────────────────────
    SMTP_HOST: str     = os.getenv("SMTP_HOST",     "smtp.gmail.com")
    SMTP_PORT: int     = int(os.getenv("SMTP_PORT", "465"))
    SMTP_USE_SSL: bool = os.getenv("SMTP_USE_SSL", "true").lower() == "true"

    SMTP_USER: str     = os.getenv("SMTP_USER",     "your-email@gmail.com")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "your-app-password")

    SMTP_FROM: str     = os.getenv("SMTP_FROM", "Docker Watchdog <your-email@gmail.com>")
    SMTP_TO: str       = os.getenv("SMTP_TO",   "alerts@yourcompany.com")

    # ── Filters (optional) ───────────────────────────────────────────────────
    # Comma-separated container names to IGNORE (leave blank to watch all)
    IGNORE_CONTAINERS: list[str] = [
        c.strip() for c in os.getenv("IGNORE_CONTAINERS", "").split(",") if c.strip()
    ]
