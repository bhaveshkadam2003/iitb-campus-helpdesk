# AI Usage Log

This document records two real ways AI was used during this assignment: **one programming task** and **one non-programming (architecture/setup documentation) task**, including what was accepted, changed, or rejected, how each result was verified, and where human judgment changed the outcome.

---

## Entry 1 — Programming Task: Ticket Status & History Consistency Layer

**Task area:** Backend integration & data consistency (`backend/app/frappe_client.py`, `backend/app/workflow.py`, `backend/tests/test_workflow.py`)

**Representative prompt:**
> "Design the Python FastAPI client methods to create an `HD Ticket` in Frappe Helpdesk and update its status (`Open → In Progress → Resolved`) while persisting every status change, timestamp, and resolution note inside Frappe so ticket status and history stay consistent if a write fails. Avoid requiring a custom Frappe app install."

**What I accepted, changed, or rejected:**
- **Accepted:** Storing structured status-change events as Frappe `Comment` documents (`comment_type: "Comment"`, `reference_doctype: "HD Ticket"`) with a parseable prefix (`[CAMPUS_HELPDESK_HISTORY]`) and enforcing the allowed transition map (`ALLOWED_TRANSITIONS`) inside `backend/app/workflow.py` after reading the authoritative current status from Frappe.
- **Changed (judgment changed the outcome):** The initial draft only wrote the ticket status `PUT` first and returned a warning if the history `Comment` `POST` failed, leaving the database in a split state (`Resolved` ticket with no resolution history). I changed `apply_status_change` and `create_ticket` to perform **compensating rollback** (`PUT` restoring both `status` and previous `resolution_details` on update failure; `DELETE` on create failure) and return HTTP `502` if rolled back (or `500` with a clear reconciliation message if rollback also fails).
- **Rejected:** Putting a `SIMULATE_HISTORY_FAILURE=1` toggle directly inside the FastAPI request path (`main.py`). Instead, I kept production endpoints clean and verified rollback determinism with a mocked `httpx.MockTransport` unit test.

**How I verified the result:**
- Ran `python -m unittest discover -s backend/tests -v` to confirm:
  - Invalid transitions (`Open → Resolved`, `In Progress → Open`, `Resolved → In Progress`) and blank resolution notes raise `WorkflowValidationError`.
  - Simulated HTTP `500` on `POST /api/resource/Comment` triggers the 3-step sequence: `PUT` to `Resolved` → `POST Comment` fails → compensating `PUT` back to `In Progress` restoring prior `resolution_details`.
- Verified live end-to-end against Frappe Helpdesk `1.32.0` (`ca31a75b` / `0503116a`):
  - `setup_frappe_config.py` created `In Progress` (`HD Ticket Status`, `category=Open`) and all 6 `HD Ticket Type` records cleanly.
  - `seed_data.py` populated 6 fictional campus tickets (`0002`–`0007`) with persisted `[CAMPUS_HELPDESK_HISTORY]` `Comment` records.
  - Full 11-check live smoke test verified `/api/health`, newest-first ordering, `status` + `category` filtering, HTTP `422` on invalid email, HTTP `400` on `Open → Resolved`, HTTP `400` on blank resolution note, HTTP `400` on `Resolved → Open`, and persisted 3-entry history re-fetched from Frappe.

---

## Entry 2 — Non-Programming Task: Windows Setup Strategy & Reproducible Documentation

**Task area:** Setup instructions, fresh-clone reproducibility, and Frappe configuration docs (`frappe/docker-setup.md`, `.env.example`, `README.md`)

**Representative prompt:**
> "I am on Windows with Git, Node.js, and Python installed, but no Docker Desktop or WSL Linux distro yet. Draft reproducible setup instructions for running Frappe Helpdesk locally, exposing private API access safely to FastAPI, and documenting exact Frappe/Helpdesk versions for reviewers."

**What I accepted, changed, or rejected:**
- **Accepted:** Documenting the `docker-compose.yml` + `init.sh` workflow for Frappe Helpdesk, adding explicit commands to record `git rev-parse HEAD` for both `apps/frappe` and `apps/helpdesk` in `README.md`, and adding a `Host: helpdesk.localhost` option (`FRAPPE_SITE_HOST`) in `.env.example` so reviewers can connect via `http://localhost:8000` without editing Windows' `hosts` file.
- **Changed:**
  - Updated the `npm` commands in `README.md` to `npm.cmd` after discovering PowerShell's execution policy on Windows blocks `npm.ps1`.
  - Caught and fixed a port collision during requirement review: both Frappe Helpdesk (Docker) and the initial FastAPI config defaulted to port `8000`. Moved the Python API to port `8001` across `.env.example`, `frontend/src/api.js`, `backend/seed_data.py`, and `README.md`.
  - Added a note explaining why the Frappe API key must belong to an **Agent / System Manager** user (`resolution_details` on `HD Ticket` is permission level 8, confirmed against live Helpdesk `1.32.0` metadata).
  - Documented using `docker compose stop` / `start` (instead of `down`) because upstream `docker-compose.yml` does not mount a named volume for `/home/frappe/frappe-bench`.
- **Rejected:** Hardcoding upstream `develop` branch download links as "version pinning" — recorded exact commit hashes (`ca31a75b...` for Frappe `15.133.1`, `0503116a...` for Helpdesk `1.32.0`, `ce3eed52...` for Telephony `0.0.1`).

**How I verified the result:**
- Checked local tooling directly (`git --version`, `node -v`, `npm.cmd -v`, `python --version`, `docker --version`, `docker compose version`).
- Inspected the downloaded `docker-compose.yml` and `init.sh` (verified LF line endings and caught the missing bench volume).
- Confirmed exact live `HD Ticket`, `HD Ticket Status`, and `HD Ticket Type` metadata inside the running container and validated all 6 `HD Ticket Type` records and `In Progress` status were created cleanly.
- Verified the application from a fresh GitHub clone using
  the existing local Frappe instance. Installed Python
  dependencies, passed all 9 backend unit tests, installed
  frontend dependencies using npm.cmd ci, and successfully
  built and ran the React application.
- Manually verified browser API requests through Chrome
  Developer Tools, confirming that the recorded application
  requests went through FastAPI on port 8001.
- Checked tracked files and local Git history for the current
  Frappe API credentials. Neither credential was found.
- Clarified that recorded Frappe commit IDs identify the
  tested environment but are not automatically enforced by
  the upstream installation scripts. A completely independent
  fresh Frappe installation was not tested.