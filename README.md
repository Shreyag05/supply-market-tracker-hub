# Supply Market Hub

A full-stack operational intelligence application (Django backend + React frontend) for tracking supply chain and market signals across regional teams, assigning owners, and recording investigation notes.

## Architecture

Clients connect over HTTP to Nginx on EC2, which serves the React frontend and reverse-proxies API/auth traffic to Gunicorn running Django. Persistent relational data lives in Amazon RDS PostgreSQL.

                +-----------------------------------+
                |        Browser / Reviewer         |
                |       [http://3.106.201.101](http://3.106.201.101)        |
                +-----------------+-----------------+
                                  |
                                  v
+-------------------------------------------------------------------+
| AWS EC2 (Ubuntu 24.04)                                            |
|                                                                   |
|  +-----------------------+       +-----------------------------+  |
|  | Nginx                 | ----> | Gunicorn (supply-hub)       |  |
|  | - Static React SPA    |       | - Django REST / Auth        |  |
|  | - Reverse proxy       |       | - Env: /etc/.../backend.env |  |
|  +-----------------------+       +--------------+--------------+  |
+-------------------------------------------------|-----------------+
                                                  |
                                                  v
                                  +-------------------------------+
                                  | AWS RDS (PostgreSQL)          |
                                  | - Users, Teams, Signals, Notes|
                                  +-------------------------------+

```

## Data Model

Core entities seeded by `python manage.py seed_data`:

* **Organisation**: Top-level tenant (e.g., *Apex Global Supply*, `default_currency`).
* **Team**: Regional operating units scoped to an organisation (e.g., *EMEA Freight & FX* in Rotterdam Port, *APAC Sourcing* in Singapore Hub, with coordinates and `target_currency`).
* **User**: Custom user model linked to an `Organisation` and `Team` with role-based access (`ADMIN`, `MANAGER`, `MEMBER`).
* **RawSignal**: Ingested source payloads (e.g., `NEWS` advisories keyed by `source_name` and `external_key`, with JSON `payload` and `is_processed`).
* **ProcessedSignal**: Actionable signals linked to `Organisation`, `Team`, `RawSignal`, and an optional `assigned_to` `User` (`risk_level`, `metric_value`, `summary`).
* **SignalNote**: Investigation notes attached to a `ProcessedSignal` and authored by a `User`.

## Running Locally

### Prerequisites

* Python 3.12+ (tested with Python 3.14 in the deployment venv)
* Node.js & npm
* PostgreSQL (or local DB configuration matching your settings)

### 1. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Configure local environment variables (DB credentials, SECRET_KEY, DEBUG=True)
python manage.py migrate
python manage.py seed_data
python manage.py runserver

```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev

```

Seeded demo accounts created by `seed_data` use the local development password convention in `seed_data.py` (rotate credentials before any shared or non-ephemeral environment).

## Deployment Approach

1. **Provisioning**: Ubuntu 24.04 EC2 instance paired with an RDS PostgreSQL instance.
2. **Application Setup**: Backend deployed under `/srv/supply-market-hub/backend` with an isolated `.venv` and runtime configuration stored outside git at `/etc/supply-market-hub/backend.env`.
3. **Process & Proxy Management**: Gunicorn runs as the `supply-hub` `systemd` service; Nginx handles reverse proxying and forwards `X-Forwarded-Proto`.
4. **Environment-Driven Hardening**: `config/settings.py` reads `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_SSL_REDIRECT`, and `SECURE_HSTS_SECONDS` from environment variables when `DEBUG=False` so cookie flags match the active transport protocol.
5. **Idempotent Seeding**: `seed_data` uses `get_or_create` and leaves `ProcessedSignal.assigned_to` unset (`None`) on fresh seeds so new environments do not inherit pre-assigned test work.

## Known Limitations

* **HTTP-Only Demo Transport**: The live EC2 endpoint currently runs over HTTP (`3.106.201.101`) with `SESSION_COOKIE_SECURE=False`, `CSRF_COOKIE_SECURE=False`, `SECURE_SSL_REDIRECT=False`, and `SECURE_HSTS_SECONDS=0`.
* **Google SSO Deferred**: Google OAuth 2.0 is not enabled in the current deployment because it requires a verified domain name, trusted TLS certificate, and HTTPS callback URLs rather than a raw IP.
* **Non-Destructive Seeding**: Because `seed_data` uses `get_or_create`, existing RDS rows are not automatically reconciled when seed defaults change; targeted updates or Django data migrations are still required for already-seeded environments.
* **Single-Node Compute**: Gunicorn and Nginx run on a single EC2 instance without auto-scaling or multi-AZ app redundancy.

```

### Quick Pre-Publish Checklist
- Confirm your `config/settings.py` (env-driven cookie/HSTS block) and `seed_data.py` (`assigned_to: None` default) are committed to the branch you plan to submit.
- Double-check that `.gitignore` excludes `.env`, `backend.env`, local SQLite files, `venv`/`.venv`, and `node_modules` before pushing to the public GitHub repo.
- Fill in any repo-specific details you haven't pasted here yet (exact frontend build command, API base URL env var, and license).

```
