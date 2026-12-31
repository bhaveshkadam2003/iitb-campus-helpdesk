# Campus Software Helpdesk — IIT Bombay ASC Assignment

A focused campus software helpdesk built for the **Application Software Centre (ASC), IIT Bombay** Software Developer Internship assignment.

```text
React JS (browser)  ──▶  Python API (FastAPI)  ──▶  Frappe Helpdesk (system of record)
```

All browser requests go exclusively through the Python API. Frappe credentials stay strictly on the server side (`.env`). The Python API validates input, enforces workflow transitions (`Open → In Progress → Resolved`), requires non-blank resolution notes, persists history inside Frappe, and returns only the fields React needs.

All Windows terminal commands below are compatible with **Windows PowerShell 5.1**.

---

## Tested Versions vs. Enforced Installation

> **Important distinction:** Upstream `frappe/helpdesk` Docker links track moving branches (`develop`, `version-15`, `main`). The commit IDs below record the **exact versions observed** in the live container used during development and testing — unmodified `init.sh` does **not** enforce those exact commits on future runs. See [frappe/docker-setup.md](frappe/docker-setup.md#4-tested-versions-vs-enforced-installation--reproducibility) for details.

| Component | Tested Version / Commit ID (Observed) | Enforced by Setup Files? |
|---|---|---|
| Frappe Framework | `15.133.1` (`version-15`) — `ca31a75b8167ebee39522e189c6e44015534a615` | No (`init.sh` clones moving `version-15`) |
| Frappe Helpdesk | `1.32.0` (`main`) — `0503116a499ed38fcf290c3f270753f1fdd0c6ad` | No (`init.sh` clones moving `main`) |
| Frappe Telephony (Helpdesk dep) | `0.0.1` — `ce3eed5283b4145c4d9fd9e79f3fc24aff0a5896` | No (`init.sh` clones default branch) |
| Docker / Compose | `29.10.2` / `v5.8.1` (`frappe/bench:latest`, `mariadb:10.8`, `redis:alpine`) | Tags only (not digest-pinned) |
| Python (API runtime) | `3.14.7` (compatible with `3.11+`) | Not enforced (`requirements.txt` specifies Python package dependency ranges only, not the Python interpreter version) |
| Node.js / npm (runtime) | `v26.15.0` / `11.21.3` (compatible with Node `18+`) | Not enforced (`package-lock.json` locks npm package dependencies only, not the Node.js or npm runtime versions) |
| React / Vite (npm packages) | `19.x` / `6.x` (see `frontend/package.json`) | Locked in `frontend/package-lock.json` |

---

## Repository Structure

```text
.
├── .env.example                 # Placeholder env config + private Frappe access instructions
├── README.md                    # Setup, lifecycle, troubleshooting, checklist & demo plan
├── AI_USAGE.md                  # Two documented AI usage examples + manual verification
├── frappe/
│   ├── docker-setup.md          # Docker setup, MariaDB SSL workaround, recovery & version pinning
│   └── setup_frappe_config.py   # Idempotently adds "In Progress" status & campus Ticket Types
├── backend/
│   ├── requirements.txt
│   ├── seed_data.py             # Fictional sample campus tickets loader
│   ├── app/
│   │   ├── main.py              # FastAPI routes & CORS
│   │   ├── config.py            # .env loader
│   │   ├── schemas.py           # Pydantic request/response models
│   │   ├── workflow.py          # State machine rules & history serialization
│   │   └── frappe_client.py     # Frappe REST client + compensating rollback
│   └── tests/
│       └── test_workflow.py     # Unit tests for transitions & rollback behavior
└── frontend/
    ├── package.json
    ├── package-lock.json
    ├── vite.config.js
    └── src/
        ├── api.js               # Browser API client (calls Python API ONLY)
        ├── App.jsx
        └── components/          # TicketForm, TicketList, TicketDetail, StatusBadge
```

---

## Setup & Run (Fresh Clone on Windows PowerShell 5.1)

### 1. Start Frappe Helpdesk (Docker Desktop)

Follow [frappe/docker-setup.md](frappe/docker-setup.md) to:
1. Download and start Frappe Helpdesk via Docker Compose (`http://helpdesk.localhost:8000/helpdesk`).
2. Apply the **local-only** MariaDB `ERROR 2026` workaround (`/home/frappe/.my.cnf` with `[client]` / `ssl=0`, permissions `600`) if you hit a TLS/SSL error during setup.
3. Inspect site directory, `site_config.json`, and MariaDB databases before any manual site initialization (do **not** rely on a missing `site_config.json` alone or overwrite an existing site).
4. Generate an **API Key** and **API Secret** for an **Agent / System Manager** user.

### 2. Configure Environment Variables

From the repository root:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and fill in `FRAPPE_URL`, `FRAPPE_SITE_HOST` (set to `helpdesk.localhost` when hitting `http://localhost:8000`), `FRAPPE_API_KEY`, and `FRAPPE_API_SECRET`. Do **not** commit `.env` or share real secrets.

**Environment variable behavior (verified against code):**
- Read by `backend/app/config.py` (from root `.env`, or `backend/.env` fallback): `FRAPPE_URL`, `FRAPPE_SITE_HOST`, `FRAPPE_API_KEY`, `FRAPPE_API_SECRET`, `FRAPPE_TIMEOUT_SECONDS`, `CORS_ORIGINS`.
- Read by `frontend/src/api.js`: `VITE_API_BASE_URL` only (defaults to `http://127.0.0.1:8001`). Vite reads env files from `frontend/`, **not** the repository root `.env` — create `frontend\.env` if you need to override `VITE_API_BASE_URL`.
- Present in `.env.example` as reference defaults only (**not** read by `backend/app/config.py` or `uvicorn`): `API_HOST`, `API_PORT`. Pass `--host` and `--port` directly to `uvicorn`.

### 3. Install Python Dependencies & Configure Frappe

From the repository root:

```powershell
python -m venv .\backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -r .\backend\requirements.txt

# Idempotently create "In Progress" HD Ticket Status and campus HD Ticket Types
.\backend\.venv\Scripts\python.exe .\frappe\setup_frappe_config.py
```


### 4. Start the Python API (Terminal 1)

Open a new PowerShell terminal at the repository root, then run:

```powershell
Set-Location .\backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8001 --reload
```

**Troubleshooting alternative (without `--reload`):**

If Uvicorn encounters reload issues, stop the running API using
`Ctrl+C`. From the backend directory, run:

```powershell
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8001
```

Verify `http://127.0.0.1:8001/api/health` returns `"frappe_connected": true`.
Interactive API docs are available at `http://127.0.0.1:8001/docs`.

### 5. Load Fictional Sample Tickets

From the repository root (while Frappe and FastAPI are running):

```powershell
.\backend\.venv\Scripts\python.exe .\backend\seed_data.py
```

The loader is idempotent (skips tickets whose title already exists) and creates 6 fictional campus tickets across `Open`, `In Progress`, and `Resolved`, with full status history.

### 6. Install & Start the React Frontend (Terminal 2)

**Working directory:** `.\frontend`

```powershell
Set-Location .\frontend
npm.cmd ci
npm.cmd run dev
```

*(Uses `npm.cmd` because Windows PowerShell 5.1 execution policy often blocks `npm.ps1`. If `package-lock.json` is unavailable or you intentionally update packages, use `npm.cmd install`.)*

Open `http://127.0.0.1:5173`.

To verify a production build (**working directory:** `.\frontend`):

```powershell
Set-Location .\frontend
npm.cmd run build
```

### Optional: Run Backend Unit Tests

From the repository root:

```powershell
.\backend\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
```

---

## Service Lifecycle: Start, Stop & Restart

| Service | Working Directory | Port | Start | Stop | Restart |
|---|---|---|---|---|---|
| **Frappe Helpdesk (Docker)** | Any (uses explicit `-f` path) | `8000` (and `9000` Socket.IO) | `docker compose -f "D:\IIT Project\frappe-helpdesk\docker-compose.yml" start` | `docker compose -f "D:\IIT Project\frappe-helpdesk\docker-compose.yml" stop` | `docker compose -f "D:\IIT Project\frappe-helpdesk\docker-compose.yml" restart frappe` |
| **Python API (FastAPI)** | `.\backend` | `8001` | `.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8001 --reload` *(or omit `--reload`)* | `Ctrl+C` in the FastAPI terminal | Stop with `Ctrl+C`, then from `.\backend` re-run the start command |
| **React UI (Vite)** | `.\frontend` | `5173` | `npm.cmd run dev` | `Ctrl+C` in the Vite terminal | Stop with `Ctrl+C`, then from `.\frontend` re-run `npm.cmd run dev` |

> **Important:** Adjust the path `D:\IIT Project\frappe-helpdesk\docker-compose.yml` to match where you placed your Docker Compose folder. Prefer `docker compose stop` / `start` over `docker compose down` because upstream `docker-compose.yml` does not mount `/home/frappe/frappe-bench` or `/home/frappe/.my.cnf` on a named volume.

---

## Troubleshooting

### MariaDB TLS/SSL Error During Frappe Setup (`ERROR 2026`)

If Frappe setup or MariaDB commands fail with:

```text
ERROR 2026 (HY000): TLS/SSL error: SSL is required, but the server does not support it.
```

Create `/home/frappe/.my.cnf` inside the `frappe` container with `[client]` and `ssl=0` (`chmod 600`), and follow the safe manual site check/recovery steps in [frappe/docker-setup.md](frappe/docker-setup.md#3-known-setup-issue--safe-recovery). This workaround is **only for local Docker development**, never for production.

### FastAPI `--reload` Issues on Windows

If `uvicorn --reload` hangs, fails to detect edits, or leaves a process bound to port `8001`, stop the terminal (`Ctrl+C`) and launch without `--reload`:

```powershell
Set-Location .\backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8001
```

### Port Conflicts (`8000`, `8001`, `5173`)

Inspect which process is listening on any of the three ports in Windows PowerShell 5.1:

```powershell
Get-NetTCPConnection -LocalPort 8000,8001,5173 -State Listen -ErrorAction SilentlyContinue | Select-Object LocalAddress, LocalPort, OwningProcess
```

Inspect a specific PID before taking any action:

```powershell
Get-Process -Id <PID> | Select-Object Id, ProcessName, Path
```

| Port | Expected Owner | If Conflicting |
|---|---|---|
| `8000` | Docker Desktop (`frappe-helpdesk-frappe-1`) | Run `docker compose -f "D:\IIT Project\frappe-helpdesk\docker-compose.yml" ps`. Stop any stray host server occupying `8000` (`Ctrl+C`, or `Stop-Process -Id <PID>` only after confirming the process). |
| `8001` | Python / `uvicorn` (`backend\.venv`) | Stop the duplicate FastAPI terminal (`Ctrl+C`). If you must use another port (e.g., `8002`), pass `--port 8002` to `uvicorn` (`API_PORT` in `.env.example` is not read by `config.py`), and set `VITE_API_BASE_URL=http://127.0.0.1:8002` in `frontend\.env` (root `.env` is not read by Vite). |
| `5173` | Node.js / Vite (`frontend`) | Stop the duplicate Vite terminal (`Ctrl+C`). If you run Vite on another port (e.g., `npm.cmd run dev -- --port 5174`), add that origin to `CORS_ORIGINS` in `.env` and restart FastAPI. |

---

## API Surface (Python Gateway)

| Method & Path | Purpose |
|---|---|
| `GET /api/health` | Verifies Python API & authenticated connection to Frappe |
| `GET /api/meta` | Returns allowed campus categories, statuses, and transition rules |
| `GET /api/tickets?status=&category=` | Lists tickets newest first (`creation desc`), filtered by status/category (`ticket_type`) |
| `POST /api/tickets` | Validates fields & email, creates `HD Ticket` as `Open`, records initial history |
| `GET /api/tickets/{id}` | Returns ticket details, resolution note, allowed next actions, and persisted history |
| `PATCH /api/tickets/{id}/status` | Enforces `Open → In Progress → Resolved` & non-blank resolution note; updates Frappe + history |

---

## How Ticket Status and History Stay Consistent

1. **System of record:** Every status change is persisted in Frappe as a structured `Comment` (`comment_type: "Comment"`, `reference_doctype: "HD Ticket"`, prefixed with `[CAMPUS_HELPDESK_HISTORY]`) alongside the `HD Ticket` record itself. This requires zero custom Frappe app installation for fresh-clone reviewers.
2. **Authoritative reads:** Before every transition, `PATCH /api/tickets/{id}/status` fetches the current `status` and `resolution_details` directly from Frappe — the browser cannot spoof the current state.
3. **Compensating rollback on partial failure:**
   - **On create:** If `HD Ticket` creation succeeds but creating the initial `Open` history `Comment` fails, the API executes a compensating `DELETE /api/resource/HD Ticket/{id}` and returns `502`.
   - **On status change:** If updating `HD Ticket` succeeds but creating the transition `Comment` fails, the API executes a compensating `PUT /api/resource/HD Ticket/{id}` restoring the previous `status` and `resolution_details`, and returns `502` (or `500` with a reconciliation warning if rollback itself also fails).
4. **Automated check:** `backend/tests/test_workflow.py` verifies the rollback sequence with `httpx.MockTransport` by simulating a `500` on `POST /api/resource/Comment` and asserting that `PUT` reverts the ticket back to its prior status.

---

## Verification Scope & Remaining Limitations

### What Was Verified
- **GitHub push:** Repository pushed successfully to GitHub.
- **Fresh-clone application check:** Cloned repository, installed Python dependencies in a fresh virtual environment, passed all **9** backend unit tests (`backend/tests/test_workflow.py`), and completed the React production build (`vite build`).
- **Live integration from fresh clone:** Connected the freshly cloned application to the **existing** local Frappe Helpdesk Docker environment and retrieved **8 tickets**.

### Scope Disclaimer & Limitations
- **Frappe environment was reused during fresh-clone testing:** Fresh-clone verification validated the React and FastAPI application against the already-running Frappe Helpdesk container. A **completely independent, clean-room Frappe container installation** was not tested.
- **Moving upstream Docker setup:** The upstream `docker-compose.yml` and `init.sh` follow moving branches/tags (`develop`, `version-15`, `main`, `frappe/bench:latest`, `redis:alpine`). Exact observed commit IDs are recorded above, **not** a verified reproducible installation procedure for building a brand-new container from those commits.
- **Container persistence:** Upstream `docker-compose.yml` stores MariaDB in `mariadb-data`, not `/home/frappe/frappe-bench` or `/home/frappe/.my.cnf`, so `docker compose down` removes bench files and local client config.
- **Local-only TLS workaround:** The `/home/frappe/.my.cnf` `ssl=0` setting is strictly for local Docker development, not production.
- **Dependency lockfiles & runtimes:** `frontend/package-lock.json` locks npm package dependencies (not Node.js/npm runtime versions); `backend/requirements.txt` specifies Python package dependency ranges (not the Python interpreter version or a frozen lockfile).
- **Two-call consistency model:** Compensating rollback handles application-level history write failures, but is not a single database-level ACID transaction across Frappe REST calls (if the process crashes mid-request or rollback itself fails, manual reconciliation in Frappe is needed).

---

## Manual Verification Checklist (for Reviewers)

- [ ] **Health check:** Open `http://127.0.0.1:5173` and verify the top-right pill reads **Frappe Connected**.
- [ ] **Browser network isolation:** Open DevTools → Network tab. Confirm all XHR/fetch requests go only to `http://127.0.0.1:8001/api/...` and never directly to Frappe (`localhost:8000` with Frappe paths or API tokens).
- [ ] **Input validation:** Submit the **Report Software Issue** form with an invalid email (e.g., `not-an-email`) or blank title → confirm Python API rejects it (`422`) and displays the error.
- [ ] **Create ticket:** Create a ticket with valid title, category (e.g., `Network & VPN`), requester email, and description → confirm it appears at the top of the list with status `Open` and an initial `Created as Open` history entry.
- [ ] **Filter tickets:** Filter by `Status = Open` and `Category = Network & VPN` → confirm only matching tickets appear, newest first.
- [ ] **Reject invalid transition:** Select the `Open` ticket, expand **Demo helper: test rejected actions**, and click **Try Open → Resolved** → confirm Python API returns `400` and ticket status/history remain unchanged.
- [ ] **Move to In Progress:** Click **Move to In Progress** → confirm status becomes `In Progress` and history shows `Open → In Progress` with a timestamp.
- [ ] **Reject blank resolution note:** Click **Resolve Ticket** with an empty/whitespace note (or use the demo helper button) → confirm Python API returns `400` and status stays `In Progress`.
- [ ] **Resolve ticket:** Enter a real resolution note and click **Resolve Ticket** → confirm status becomes `Resolved`, the resolution note appears on the ticket, and history shows `In Progress → Resolved` with timestamp and note.
- [ ] **Persistence check:** Hard-refresh the browser (`Ctrl+Shift+R`) and also open the ticket inside Frappe Helpdesk (`/helpdesk` or `/app/hd-ticket/<id>`) → confirm the status, `ticket_type`, `resolution_details`, and `[CAMPUS_HELPDESK_HISTORY]` comments are all persisted in Frappe.
- [ ] **Reject transition after Resolved:** Expand **Demo helper** on the resolved ticket and attempt `Resolved → Open` or `Resolved → In Progress` → confirm HTTP `400`.
- [ ] **Rollback unit test:** From the repository root, run `.\backend\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v` → confirm all 9 tests pass.

---

## Demo Plan (20-Minute Target; Assignment Rubric Table Totals 25 Minutes)

> **Verified against the original assignment PDF:** Page 1 lists *"Demo and discussion · 20 minutes"*, and page 3 titles the table *"Your 20 - minute demo"* while its row allocations sum to **25 minutes** (`5 + 3 + 3 + 4 + 10`). Both timings are shown below so the walkthrough fits comfortably inside a 20-minute slot.

| Segment | Assignment Table (25 min total) | Suggested 20-Min Pacing |
|---|---|---|
| Showcase setup, pinned/tested versions, `.env` boundary, `In Progress` & `HD Ticket Type` config | 5 min (`0–5`) | 4 min (`0–4`) |
| Create ticket → filter → `Open → In Progress → Resolved` → history + 1 rejected action | 3 min (`5–8`) | 3 min (`4–7`) |
| Trace status update `React → FastAPI → Frappe` in DevTools + `workflow.py` + `frappe_client.py` rollback | 3 min (`8–11`) | 3 min (`7–10`) |
| Walk through the two `AI_USAGE.md` examples and how outputs were verified | 4 min (`11–15`) | 3 min (`10–13`) |
| Q & A | 10 min (`15–25`) | 7 min (`13–20`) |
