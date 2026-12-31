"""Load fictional sample campus tickets through the running Python API.

Usage (with Frappe Helpdesk and the Python API already running):
    python backend/seed_data.py
    python backend/seed_data.py --api-url http://127.0.0.1:8001
"""

from __future__ import annotations

import argparse
import sys

import httpx

SAMPLE_TICKETS = [
    {
        "title": "MATLAB license check fails in Hostel 5 lab",
        "description": (
            "Students trying to launch MATLAB R2025b on lab workstations receive "
            "license manager error -96 after the campus subnet restart."
        ),
        "category": "Software Installation",
        "requester_email": "arjun.mehta@campus.example.edu",
        "target_status": "Open",
    },
    {
        "title": "Unable to connect to campus VPN from Ubuntu 24.04",
        "description": (
            "OpenVPN client stalls at TLS handshake timeout when connecting from "
            "off-campus broadband. Credentials work on webmail."
        ),
        "category": "Network & VPN",
        "requester_email": "priya.nair@campus.example.edu",
        "target_status": "In Progress",
    },
    {
        "title": "ASC course registration page throws 500 on elective drop",
        "description": (
            "Clicking 'Drop Elective' for CS 601 shows an internal server error "
            "banner. Issue reproduces in Chrome and Firefox."
        ),
        "category": "Academic Portal",
        "requester_email": "rohan.kulkarni@campus.example.edu",
        "target_status": "In Progress",
    },
    {
        "title": "SSO password reset email not arriving for new TA account",
        "description": (
            "Newly provisioned teaching assistant account cannot complete first-time "
            "password setup; no reset link received after 20 minutes."
        ),
        "category": "Account & Access",
        "requester_email": "neha.sharma@campus.example.edu",
        "target_status": "Resolved",
        "resolution_note": (
            "Verified the secondary recovery address in LDAP directory, updated the "
            "typo, and confirmed the user completed password reset and SSO login."
        ),
    },
    {
        "title": "PDF timetable export cuts off Friday afternoon slots",
        "description": (
            "When downloading the semester timetable PDF from the student portal, "
            "classes scheduled between 16:00 and 18:30 on Friday are clipped."
        ),
        "category": "Bug Report",
        "requester_email": "kavya.iyer@campus.example.edu",
        "target_status": "Resolved",
        "resolution_note": (
            "Adjusted print stylesheet page margin and row height in the timetable "
            "export template; verified Friday 16:00-18:30 slots render cleanly."
        ),
    },
    {
        "title": "Request for VS Code remote SSH extension offline package",
        "description": (
            "Department seminar machines have restricted outbound internet access; "
            "requesting the approved offline VSIX bundle for lab setup."
        ),
        "category": "Other",
        "requester_email": "dr.deshmukh@campus.example.edu",
        "target_status": "Open",
    },
]


def seed(api_url: str) -> None:
    base = api_url.rstrip("/")
    with httpx.Client(timeout=20.0) as client:
        health = client.get(f"{base}/api/health")
        if health.status_code != 200 or not health.json().get("frappe_connected"):
            print(f"ERROR: API/Frappe not ready at {base}/api/health -> {health.text}", file=sys.stderr)
            sys.exit(1)

        existing = client.get(f"{base}/api/tickets")
        existing.raise_for_status()
        existing_titles = {row["title"] for row in existing.json()}

        created_count = 0
        skipped_count = 0

        for item in SAMPLE_TICKETS:
            if item["title"] in existing_titles:
                print(f"SKIP (already exists): {item['title']}")
                skipped_count += 1
                continue

            resp = client.post(
                f"{base}/api/tickets",
                json={
                    "title": item["title"],
                    "description": item["description"],
                    "category": item["category"],
                    "requester_email": item["requester_email"],
                },
            )
            resp.raise_for_status()
            ticket = resp.json()
            ticket_id = ticket["id"]
            print(f"CREATED {ticket_id} [Open]: {item['title']}")
            created_count += 1

            target = item["target_status"]
            if target in ("In Progress", "Resolved"):
                r = client.patch(
                    f"{base}/api/tickets/{ticket_id}/status",
                    json={"status": "In Progress"},
                )
                r.raise_for_status()
                print(f"  -> {ticket_id} moved to [In Progress]")

            if target == "Resolved":
                r = client.patch(
                    f"{base}/api/tickets/{ticket_id}/status",
                    json={
                        "status": "Resolved",
                        "resolution_note": item["resolution_note"],
                    },
                )
                r.raise_for_status()
                print(f"  -> {ticket_id} moved to [Resolved]")

        print(f"\nDone. Created {created_count} sample ticket(s), skipped {skipped_count}.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed fictional campus helpdesk tickets.")
    parser.add_argument("--api-url", default="http://127.0.0.1:8001", help="Python API base URL")
    args = parser.parse_args()
    seed(args.api_url)


if __name__ == "__main__":
    main()
