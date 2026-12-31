# Frappe Helpdesk Local Setup (Docker Desktop)

> **Why pinning versions matters:** Upstream `frappe/helpdesk` setup links track moving branches (`develop` / `main`). After your first working launch, record the exact Frappe and Helpdesk versions / commit IDs in the root `README.md`.

## 1. Prerequisites
- Install **Docker Desktop for Windows** (with WSL2 backend enabled) and verify it is running:
  ```powershell
  docker --version
  docker compose version
  ```

## 2. Download & Start Frappe Helpdesk
Create a folder outside this repo (or under `frappe/docker-runtime/`, which you should keep untracked if it holds runtime data):

```powershell
mkdir frappe-helpdesk
cd frappe-helpdesk
curl.exe -L -o docker-compose.yml https://raw.githubusercontent.com/frappe/helpdesk/develop/docker/docker-compose.yml
curl.exe -L -o init.sh https://raw.githubusercontent.com/frappe/helpdesk/develop/docker/init.sh
docker compose up -d
```

First startup can take 5–10 minutes while images pull and the site initializes. Monitor logs with:
```powershell
docker compose logs -f
```
> **Important (stopping & restarting):** The upstream `docker-compose.yml` persists MariaDB in the `mariadb-data` volume, **not** `/home/frappe/frappe-bench`. Use `docker compose stop` / `docker compose start` (instead of `docker compose down`) when pausing between sessions so your bench and API keys are preserved.

When ready:
- URL: `http://helpdesk.localhost:8000/helpdesk` (or `http://localhost:8000/helpdesk` with `Host: helpdesk.localhost`)
- Default login: `Administrator` / `admin`
- Health check: `curl.exe -H "Host: helpdesk.localhost" http://localhost:8000/api/method/ping` → `{"message":"pong"}`

## 3. Record Exact Versions & Commit IDs
Once the container is up, run:
```powershell
docker compose exec frappe bash -c "cd /home/frappe/frappe-bench/apps/frappe && git rev-parse HEAD && cd ../helpdesk && git rev-parse HEAD"
docker compose exec frappe bash -c "cd /home/frappe/frappe-bench && bench version"
```
Paste those exact outputs into the root `README.md` under **Pinned Versions**.

## 4. Generate Private API Key & Secret
1. Open `http://helpdesk.localhost:8000/app/user` as `Administrator`.
2. Open the **Administrator** user (or create a dedicated Agent / System Manager user).
3. Scroll to **API Access** -> click **Generate Keys**.
4. Copy the API Key and API Secret into `.env` at the repo root:
   - `FRAPPE_API_KEY=...`
   - `FRAPPE_API_SECRET=...`

*(Why Agent/System Manager? Updating `resolution_details` on `HD Ticket` requires permission level 8 in Frappe Helpdesk.)*

## 5. Configure `In Progress` Status & Campus Categories
From the repository root (with `.env` configured):
```powershell
python frappe/setup_frappe_config.py
```
This idempotently verifies/creates:
- `HD Ticket Status`: **In Progress** (`category: Open`)
- `HD Ticket Type`: `Software Installation`, `Account & Access`, `Network & VPN`, `Academic Portal`, `Bug Report`, `Other`

*(You can also verify them manually in Frappe Desk at `/app/hd-ticket-status` and `/app/hd-ticket-type`.)*
