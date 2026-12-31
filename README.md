# Campus Software Helpdesk — IIT Bombay ASC Assignment

A focused campus software helpdesk built for the **Application Software Centre (ASC), IIT Bombay** Software Developer Internship assignment.

```text
React JS (browser)  ──▶  Python API (FastAPI)  ──▶  Frappe Helpdesk (system of record)
```

All browser requests go exclusively through the Python API. Frappe credentials stay strictly on the server side (`.env`). The Python API validates input, enforces workflow transitions (`Open → In Progress → Resolved`), requires non-blank resolution notes, persists history inside Frappe, and returns only the fields React needs.

---

## Pinned Versions & Environment

> **Pinned & verified:** All versions and commit IDs below were captured from the live running Docker stack used for this submission. Upstream `frappe/helpdesk` setup links follow moving branches (`develop` / `main`), so these commit IDs uniquely identify the tested stack.

| Component | Version / Commit ID |
|---|---|
| Frappe Framework | `15.133.1` (`version-15`) — commit `ca31a75b8167ebee39522e189c6e44015534a615` |
| Frappe Helpdesk | `1.32.0` (`main`) — commit `0503116a499ed38fcf290c3f270753f1fdd0c6ad` |
| Frappe Telephony (Helpdesk dep) | `0.0.1` — commit `ce3eed5283b4145c4d9fd9e79f3fc24aff0a5896` |
| Docker / Compose | `29.10.2` / `v5.8.1` (`frappe/bench:latest`, `mariadb:10.8`, `redis:alpine`) |
| Python (API) | `3.14.7` (compatible with `3.11+`) |
| Node.js / npm | `v26.15.0` / `11.21.3` (compatible with Node `18+`) |
| FastAPI / Pydantic / httpx | See `backend/requirements.txt` |
| React / Vite | `19.x` / `6.x` (see `frontend/package.json`) |

---

## Repository Structure

```text
.
├── .env.example                 # Placeholder env config + private Frappe access instructions
├── README.md                    # Setup, run commands, consistency design, manual checklist
├── AI_USAGE.md                  # Two documented AI usage examples + manual verification
├── frappe/
│   ├── docker-setup.md          # Docker Desktop setup, commit pinning & API key steps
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
    ├── vite.config.js
    └── src/
        ├── api.js               # Browser API client (calls Python API ONLY)
        ├── App.jsx
        └── components/          # TicketForm, TicketList, TicketDetail, StatusBadge
```

---

## Setup & Run (Fresh Clone)

### 1. Start Frappe Helpdesk (Docker Desktop)
Follow [frappe/docker-setup.md](frappe/docker-setup.md) to:
1. Launch Frappe Helpdesk via Docker Compose (`http://helpdesk.localhost:8000/helpdesk`).
2. Record the exact `frappe` and `helpdesk` commit IDs above.
3. Generate an **API Key** and **API Secret** for an **Agent / System Manager** user.

### 2. Configure Environment Variables
```powershell
Copy-Item .env.example .env
```
Edit `.env` and fill in `FRAPPE_URL`, `FRAPPE_SITE_HOST` (if hitting `localhost`), `FRAPPE_API_KEY`, and `FRAPPE_API_SECRET`.

### 3. Install Python Dependencies & Configure Frappe
```powershell
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# Idempotently create "In Progress" HD Ticket Status and campus HD Ticket Types
backend\.venv\Scripts\python.exe frappe\setup_frappe_config.py
```

### 4. Start the Python API (Terminal 1)
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8001 --reload
```
*(Port `8001` avoids colliding with Frappe Helpdesk running on port `8000`.)*

Wait until `http://127.0.0.1:8001/api/health` reports `"frappe_connected": true`.

*(Interactive API docs: `http://127.0.0.1:8001/docs`)*

### 5. Load Fictional Sample Tickets
```powershell
backend\.venv\Scripts\python.exe backend\seed_data.py
```
The loader is idempotent (skips tickets whose title already exists) and creates 6 fictional campus tickets across `Open`, `In Progress`, and `Resolved`, with full status history.

### 6. Start the React Frontend (Terminal 2)
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```
Open `http://127.0.0.1:5173`.

### Optional: Run Unit Tests
```powershell
backend\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
```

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
- [ ] **Rollback unit test:** Run `python -m unittest discover -s backend/tests -v` → confirm all tests pass.

---

## Demo Plan (20 Minutes)

| Time | Segment |
|---|---|
| 0–5 min | Setup, pinned versions, `.env` boundary, `In Progress` status & `HD Ticket Type` config in Frappe |
| 5–8 min | Create ticket → filter → `Open → In Progress → Resolved` → show persisted history + 1 rejected action |
| 8–11 min | Trace status update `React → FastAPI → Frappe` in DevTools + `workflow.py` + `frappe_client.py` rollback |
| 11–15 min | Walk through the two `AI_USAGE.md` examples and how outputs were verified |
| 15–25 min | Q & A *(rubric table lists 25 min total; keep the first 4 sections tight)* |
