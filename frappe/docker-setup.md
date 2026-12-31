# Frappe Helpdesk Local Setup (Docker Desktop on Windows)

> **Important (version reproducibility):** Upstream `frappe/helpdesk` setup links follow moving branches (`develop` / `main`). Running the unmodified upstream `init.sh` installs whatever commits are currently at the tips of those branches, not necessarily the exact commits tested for this submission. See [Section 4](#4-tested-versions-vs-enforced-installation--reproducibility) below.

> **Verification scope note:** Fresh-clone verification for this submission tested the cloned React and Python FastAPI application against the **existing** local Frappe Helpdesk Docker environment (retrieving 8 tickets). A completely independent clean-room Frappe container installation was **not** re-run during fresh-clone verification.

All commands in this guide are compatible with **Windows PowerShell 5.1**.

---

## 1. Prerequisites

- Install **Docker Desktop for Windows** with the **WSL2** backend enabled and wait until the engine reports **Engine running**.
- Verify the CLI tools in Windows PowerShell 5.1:

```powershell
docker --version
docker compose version
```

---

## 2. Download & Start Frappe Helpdesk

Create a runtime folder **outside** this Git repository (for example, `D:\IIT Project\frappe-helpdesk`) so container files stay separate from your source tree:

```powershell
New-Item -ItemType Directory -Force -Path "D:\IIT Project\frappe-helpdesk" | Out-Null
Set-Location "D:\IIT Project\frappe-helpdesk"

curl.exe -fsSL -o docker-compose.yml "https://raw.githubusercontent.com/frappe/helpdesk/develop/docker/docker-compose.yml"
curl.exe -fsSL -o init.sh "https://raw.githubusercontent.com/frappe/helpdesk/develop/docker/init.sh"

docker compose up -d
```

First startup can take 5–10 minutes while images pull and `init.sh` initializes the bench and site. Monitor progress with:

```powershell
docker compose logs -f frappe
```

*(Note: Docker Compose v5 may warn that `version: "3.7"` in the upstream file is obsolete. That warning is harmless.)*

> **Important (preserving your bench & credentials):** The upstream `docker-compose.yml` persists MariaDB in the `mariadb-data` volume, **not** `/home/frappe/frappe-bench` or `/home/frappe/.my.cnf`. Use `docker compose stop`, `docker compose start`, and `docker compose restart` between sessions — avoid `docker compose down`, which deletes the container filesystem (including the bench, API config, and any local `.my.cnf` file).

When ready:
- **Helpdesk URL:** `http://helpdesk.localhost:8000/helpdesk` (or `http://localhost:8000/helpdesk` with header `Host: helpdesk.localhost`)
- **Login:** `Administrator` (password is the dev value defined in your local `init.sh`; do **not** commit or share real credentials)
- **Health check:**
  ```powershell
  curl.exe -sS -H "Host: helpdesk.localhost" http://localhost:8000/api/method/ping
  ```
  Expected response: `{"message":"pong"}`

---

## 3. Known Setup Issue & Safe Recovery

### 3.1 MariaDB TLS/SSL Error (`ERROR 2026`)

During bench setup or MariaDB client operations inside the `frappe` container, the following error can occur when the MariaDB client shipped in `frappe/bench:latest` requires TLS while the local `mariadb:10.8` container does not serve TLS:

```text
ERROR 2026 (HY000): TLS/SSL error: SSL is required, but the server does not support it.
```

#### Local Docker Development Workaround (NOT for Production)

Create `/home/frappe/.my.cnf` inside the `frappe` container with a `[client]` section setting `ssl=0`, and restrict file permissions to `600`:

```powershell
Set-Location "D:\IIT Project\frappe-helpdesk"

@'
[client]
ssl=0
'@ | docker compose exec -T frappe bash -c 'tr -d \\r > /home/frappe/.my.cnf && chmod 600 /home/frappe/.my.cnf'
```

Verify permissions (`-rw-------`) and contents:

```powershell
docker compose exec -T frappe bash -c 'ls -la /home/frappe/.my.cnf && cat /home/frappe/.my.cnf'
```

Expected contents:

```ini
[client]
ssl=0
```

> **Security warning — local development only:** Disabling client TLS (`ssl=0`) is strictly a workaround for the isolated local Docker Compose network between the `frappe` and `mariadb` containers. **Do not use `ssl=0` in production.** In production deployments, configure TLS with valid certificates on MariaDB and keep SSL enforcement enabled on clients.

*(Because `/home/frappe/.my.cnf` lives inside the container filesystem rather than a named volume, recreating the `frappe` container removes this file.)*

---

### 3.2 Safe Manual Site Initialization & Recovery (Do NOT Overwrite an Existing Site)

If automatic initialization in `init.sh` fails (for example, because of `ERROR 2026` above), **always check whether the site already exists before running any initialization command**.

#### Step A: Inspect existing site, directory, and database state (read-only)

> **Important:** A missing `site_config.json` does **not** prove that a site or its MariaDB database does not exist. A failed or interrupted initialization can leave behind a partial site directory or an already-created database.

```powershell
Set-Location "D:\IIT Project\frappe-helpdesk"

# 1. Check both the site directory and site_config.json
docker compose exec -T frappe bash -c 'test -d /home/frappe/frappe-bench/sites/helpdesk.localhost && echo SITE_DIR_EXISTS || echo SITE_DIR_MISSING'
docker compose exec -T frappe bash -c 'test -f /home/frappe/frappe-bench/sites/helpdesk.localhost/site_config.json && echo SITE_CONFIG_EXISTS || echo SITE_CONFIG_MISSING'

# 2. List sites directory and check installed apps (if site_config.json exists)
docker compose exec -T frappe bash -c 'ls -la /home/frappe/frappe-bench/sites'
docker compose exec -T frappe bash -c 'cd /home/frappe/frappe-bench && bench --site helpdesk.localhost list-apps'
```

Also inspect MariaDB directly (open an interactive container shell so the password prompt does not enter command history; ensure `/home/frappe/.my.cnf` from Section 3.1 is in place first if you hit `ERROR 2026`):

```powershell
docker compose exec frappe bash
```

Inside the container shell:

```bash
mariadb -h mariadb -u root -p -e "SHOW DATABASES;"
```

- **If `SITE_CONFIG_EXISTS`:** **Do NOT run `bench new-site` (and never use `--force`).** If `helpdesk` is listed under `list-apps`, review logs (`docker compose logs --tail 50 frappe`), run `bench --site helpdesk.localhost clear-cache` if needed, and confirm `bench use helpdesk.localhost`. If `helpdesk` or `telephony` is missing, install only the missing app(s).
- **If `SITE_DIR_EXISTS` is true, a matching database already appears in `SHOW DATABASES;`, or database state is uncertain:** **STOP recovery here** and inspect the existing directory/database manually. Do **not** run `bench new-site` on top of partial or uncertain state.

#### Step B: Initialize only when site directory, `site_config.json`, AND database are all confirmed absent

First ensure the local `/home/frappe/.my.cnf` workaround from Section 3.1 is in place if you hit `ERROR 2026`. Then open an **interactive** container shell (omit `-T`) so `bench new-site` can prompt for passwords instead of placing credentials in command history:

```powershell
Set-Location "D:\IIT Project\frappe-helpdesk"
docker compose exec frappe bash
```

Inside the container shell (without `--force`, so Bench refuses to overwrite an existing database):

```bash
cd /home/frappe/frappe-bench

# Prefer interactive prompts (omit --mariadb-root-password and --admin-password where supported).
# Note: upstream init.sh passes --no-mariadb-socket, which is DEPRECATED in Frappe;
# use --mariadb-user-host-login-scope=% instead for Docker container TCP connections.
bench new-site helpdesk.localhost --mariadb-user-host-login-scope=%

# Install required apps (skip any already installed)
bench --site helpdesk.localhost install-app telephony
bench --site helpdesk.localhost install-app helpdesk

# Development site configuration matching upstream init.sh
bench --site helpdesk.localhost set-config developer_mode 1
bench --site helpdesk.localhost set-config mute_emails 1
bench --site helpdesk.localhost clear-cache
bench use helpdesk.localhost
```

*(Note: Upstream `init.sh` also sets `server_script_enabled 1`. This application uses Frappe's built-in REST API and `Comment` records with zero Server Scripts, so enabling `server_script_enabled` is not required by this project. Also note: `--no-mariadb-socket` in upstream `init.sh` is deprecated in favor of `--mariadb-user-host-login-scope=%`; running this manual recovery sequence was not independently re-tested.)*

If Bench is not already running inside the container, start it via `docker compose restart frappe` and check `docker compose logs -f frappe` (or run `bench start` interactively inside `docker compose exec frappe bash` if debugging).

---

## 4. Tested Versions vs. Enforced Installation & Reproducibility

It is important to distinguish the exact versions observed in the tested container from what the unmodified upstream `init.sh` script enforces:

| Component | Tested Version / Commit ID (Observed) | Enforced by Unmodified `init.sh` / `docker-compose.yml`? |
|---|---|---|
| Frappe Framework | `15.133.1` (`version-15`) — `ca31a75b8167ebee39522e189c6e44015534a615` | **No** — clones moving branch `version-15` (`--depth 1`) |
| Frappe Helpdesk | `1.32.0` (`main`) — `0503116a499ed38fcf290c3f270753f1fdd0c6ad` | **No** — clones moving branch `main` (`--depth 1`) |
| Frappe Telephony | `0.0.1` — `ce3eed5283b4145c4d9fd9e79f3fc24aff0a5896` | **No** — clones default branch |
| `frappe/bench` image | `frappe/bench:latest` (not digest-pinned) | **No** — moving `:latest` tag |
| `mariadb` image | `mariadb:10.8` | Minor/patch tag only (not digest-pinned) |
| `redis` image | `redis:alpine` | **No** — moving `:alpine` tag |
| `docker-compose.yml` & `init.sh` URLs | Downloaded from `frappe/helpdesk/develop/docker/` | **No** — moving `develop` branch |

### Checking Versions in Your Running Container

```powershell
Set-Location "D:\IIT Project\frappe-helpdesk"

docker compose exec -T frappe bash -c 'cd /home/frappe/frappe-bench && bench version'
docker compose exec -T frappe bash -c 'git -C /home/frappe/frappe-bench/apps/frappe rev-parse HEAD'
docker compose exec -T frappe bash -c 'git -C /home/frappe/frappe-bench/apps/helpdesk rev-parse HEAD'
docker compose exec -T frappe bash -c 'git -C /home/frappe/frappe-bench/apps/telephony rev-parse HEAD'
```

### Recorded Commits vs. Verified Reproducible Procedure

The commit IDs in the table above are **recorded tested commits observed in the running container**, **not** a verified reproducible installation procedure:

- **Do NOT downgrade an already-initialized site:** Checking out older Frappe, Helpdesk, or Telephony commits and running `bench migrate` against an initialized site/database can fail or corrupt schema/migrations.
- Upstream `init.sh` uses shallow `--depth 1` clones and moving branches (`version-15`, `main`, default branch), so it does not automatically reproduce the observed commits.
- A reproducible pinned build would require configuring exact commit SHAs **before** creating any site in a fresh, uninitialized environment (for example, by maintaining a custom Docker image or locked `apps.json` in `frappe_docker`). That procedure was **not** implemented or tested for this submission.

---

## 5. Generate Private API Key & Secret

1. Open `http://helpdesk.localhost:8000/app/user` and sign in as `Administrator` (or another Helpdesk Agent / System Manager user).
2. Open the user record (or create a dedicated API service user with **Agent / System Manager** permissions).
3. Scroll to **API Access** → click **Generate Keys**.
4. Copy the generated values into `.env` at the repository root (never commit `.env` or paste real keys into docs):
   - `FRAPPE_API_KEY=<YOUR_API_KEY>`
   - `FRAPPE_API_SECRET=<YOUR_API_SECRET>`

*(Why Agent / System Manager? In Helpdesk `1.32.0`, `resolution_details` on `HD Ticket` has `permlevel=8`, while `ticket_type` and `raised_by` have `permlevel=7`. Unprivileged/Guest users cannot update these fields.)*

---

## 6. Configure `In Progress` Status & Campus Categories

From the **repository root** (`D:\IIT Project\iitb-campus-helpdesk`), with `.env` configured and the backend virtual environment created:

```powershell
.\backend\.venv\Scripts\python.exe .\frappe\setup_frappe_config.py
```

This script idempotently checks and creates (if missing):
- `HD Ticket Status`: **`In Progress`** (`category: Open`, `color: Blue`, `order: 2`)
- `HD Ticket Type`: `Software Installation`, `Account & Access`, `Network & VPN`, `Academic Portal`, `Bug Report`, `Other`

You can also verify them in Frappe Desk at `/app/hd-ticket-status` and `/app/hd-ticket-type`.

---

## 7. Start, Stop & Restart Frappe Containers

Run from Windows PowerShell 5.1:

```powershell
# Start existing containers (preserves bench & /home/frappe/.my.cnf)
docker compose -f "D:\IIT Project\frappe-helpdesk\docker-compose.yml" start

# Stop containers cleanly without removing them
docker compose -f "D:\IIT Project\frappe-helpdesk\docker-compose.yml" stop

# Restart only the Frappe service
docker compose -f "D:\IIT Project\frappe-helpdesk\docker-compose.yml" restart frappe

# Check container status & published ports
docker compose -f "D:\IIT Project\frappe-helpdesk\docker-compose.yml" ps
```

---

## 8. Port `8000` Conflict Troubleshooting

Frappe publishes port **`8000`** (and Socket.IO on **`9000`**). If another process is already bound to port `8000` on Windows PowerShell 5.1:

```powershell
Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | Select-Object LocalAddress, LocalPort, OwningProcess
Get-Process -Id <PID> | Select-Object Id, ProcessName, Path
```

- If `<PID>` belongs to Docker Desktop, confirm it is the intended `frappe-helpdesk-frappe-1` container (`docker ps`).
- If `<PID>` belongs to another local server (such as a stray Uvicorn or Django process), stop that process in its terminal (`Ctrl+C`) or run `Stop-Process -Id <PID>` only after verifying what it is.
- Remember: this project's FastAPI gateway intentionally uses port **`8001`** to avoid conflicting with Frappe on port **`8000`**.
