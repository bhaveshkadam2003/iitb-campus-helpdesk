"""Idempotently configure Frappe Helpdesk statuses & ticket types for this demo.

Creates (if missing):
  - HD Ticket Status: "In Progress" (category: "Open" so SLA timers stay active)
  - HD Ticket Type records matching CAMPUS_CATEGORIES in backend/app/workflow.py

Usage:
    python frappe/setup_frappe_config.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import quote

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.config import get_settings
from app.workflow import CAMPUS_CATEGORIES


def _headers(api_key: str, api_secret: str, site_host: str | None) -> dict[str, str]:
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Authorization": f"token {api_key}:{api_secret}",
    }
    if site_host:
        headers["Host"] = site_host
    return headers


def ensure_ticket_status(
    client: httpx.Client,
    base_url: str,
    headers: dict[str, str],
    status_name: str,
    category: str = "Open",
    color: str = "Blue",
) -> None:
    encoded = quote(status_name, safe="")
    check = client.get(f"{base_url}/api/resource/HD%20Ticket%20Status/{encoded}", headers=headers)
    if check.status_code == 200:
        print(f"OK (exists) HD Ticket Status: {status_name}")
        return

    payload = {
        "label_agent": status_name,
        "label_customer": status_name,
        "category": category,
        "color": color,
        "order": 2,
    }
    create = client.post(
        f"{base_url}/api/resource/HD%20Ticket%20Status",
        headers=headers,
        json=payload,
    )
    if create.status_code >= 400:
        raise RuntimeError(
            f"Failed to create HD Ticket Status '{status_name}': "
            f"HTTP {create.status_code} {create.text}"
        )
    print(f"CREATED HD Ticket Status: {status_name} (category={category})")


def ensure_ticket_type(
    client: httpx.Client,
    base_url: str,
    headers: dict[str, str],
    type_name: str,
) -> None:
    encoded = quote(type_name, safe="")
    check = client.get(f"{base_url}/api/resource/HD%20Ticket%20Type/{encoded}", headers=headers)
    if check.status_code == 200:
        print(f"OK (exists) HD Ticket Type: {type_name}")
        return

    create = client.post(
        f"{base_url}/api/resource/HD%20Ticket%20Type",
        headers=headers,
        json={"name": type_name},
    )
    if create.status_code >= 400:
        raise RuntimeError(
            f"Failed to create HD Ticket Type '{type_name}': "
            f"HTTP {create.status_code} {create.text}"
        )
    print(f"CREATED HD Ticket Type: {type_name}")


def main() -> None:
    settings = get_settings()
    if not settings.is_frappe_configured:
        print(
            "ERROR: Configure FRAPPE_URL, FRAPPE_API_KEY, and FRAPPE_API_SECRET in .env first.",
            file=sys.stderr,
        )
        sys.exit(1)

    headers = _headers(settings.frappe_api_key, settings.frappe_api_secret, settings.frappe_site_host)
    with httpx.Client(timeout=settings.frappe_timeout_seconds) as client:
        ensure_ticket_status(client, settings.frappe_url, headers, "In Progress", category="Open", color="Blue")
        for category in CAMPUS_CATEGORIES:
            ensure_ticket_type(client, settings.frappe_url, headers, category)

    print("\nFrappe Helpdesk configuration complete.")


if __name__ == "__main__":
    main()
