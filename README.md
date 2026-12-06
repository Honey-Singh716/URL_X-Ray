# URL X-RAY

**See what happens behind every URL.**

URL X-RAY is a full-stack website network intelligence and diagnostic platform. Given a public HTTP or HTTPS URL, the backend executes real server-side network operations to inspect DNS resolution, TCP connectivity, TLS handshakes and certificate validity, HTTP responses and redirect chains, security response headers, and independent monotonic stage timings, persisting sanitized diagnostic history in SQLite.

---

## Architecture Overview

- **Frontend (`frontend/`)**: React 19, Vite, TypeScript, Tailwind CSS v4, React Router, TanStack Query, React Hook Form + Zod, Lucide React, and Recharts.
- **Backend (`backend/`)**: Python 3.12+, FastAPI, Pydantic v2, HTTPX / httpcore, SQLAlchemy 2.0 (async) + SQLite (`aiosqlite`), and Pytest.

### Diagnostic Pipeline

1. **URL Validation**: Enforces `http`/`https` schemes, approved ports (`80`, `443` by default), valid domain syntax, and blocks embedded credentials, localhost, local suffixes, and metadata hostnames.
2. **DNS Resolution**: Resolves IPv4 (`A`) and IPv6 (`AAAA`) records asynchronously via `socket.getaddrinfo` in a thread pool and validates every resolved IP against private, loopback, link-local, multicast, reserved, CGNAT, unspecified, and cloud metadata ranges.
3. **TCP Connection**: Connects directly to the validated destination IP/port with a bounded timeout and measures handshake time independently.
4. **TLS Handshake (HTTPS)**: Performs a strict verified TLS handshake (`CERT_REQUIRED`, hostname check enabled, SNI preserved) on the validated IP and measures only `do_handshake()`.
5. **HTTP Request & Redirects**: Issues a bounded `GET` request via a custom IP-pinned `httpcore` network backend (`PinnedIPNetworkBackend`) so connections never re-resolve DNS after validation. Redirect hops are followed manually and validated independently. Response bodies are bounded (`MAX_RESPONSE_BYTES`) and never stored, and sensitive headers (`Authorization`, `Cookie`, `Set-Cookie`, API keys, tokens) are redacted before display or persistence.
6. **Security Header Inspection**: Inspects `Strict-Transport-Security`, `Content-Security-Policy`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`, and `X-Frame-Options` with informational recommendations and an explicit scope disclaimer.
7. **Timing Breakdown**: Reports independent `time.perf_counter()` measurements for each completed stage and explicitly marks uncollected stages as unavailable without deriving or fabricating timings.

---

## Prerequisites

- **Python**: 3.12 or higher
- **Node.js**: 20+ (with `npm`)

---

## Running the Backend

### Windows (PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Linux / macOS

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend API will be available at `http://127.0.0.1:8000` (health check: `GET http://127.0.0.1:8000/api/health`, interactive docs: `http://127.0.0.1:8000/docs`).

---

## Running the Frontend

### Windows (PowerShell)

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

### Linux / macOS

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Frontend will be available at `http://localhost:5173`.

---

## Running Tests & Production Build

### Backend Tests (Pytest)

```powershell
cd backend
python -m pytest -v
```

### Frontend Production Build

```powershell
cd frontend
npm run build
```

---

## API Endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Backend health and version metadata |
| `POST` | `/api/investigate` | Run a live SSRF-safe investigation for `{"url": "..."}` |
| `GET` | `/api/history` | List saved investigations (`search`, `status`, `sort`, `limit`, `offset`) |
| `GET` | `/api/history/{id}` | Retrieve full details for a single investigation |
| `DELETE` | `/api/history/{id}` | Delete a saved investigation |
| `POST` | `/api/history/{id}/rerun` | Re-run a previously investigated URL |

---

## Security Notes

- **SSRF Defense**: Arbitrary user URLs are validated before DNS, after DNS on all resolved IPs, inside TCP/TLS/HTTP connection layers, and across every redirect hop. Connections are pinned to the validated IP via `PinnedIPNetworkBackend` to prevent DNS-rebinding/TOCTOU attacks while preserving `Host` and TLS SNI.
- **Header Redaction**: Credentials, cookies, and token headers are replaced with `[REDACTED]` prior to response serialization and database storage.
- **Security Header Scope**: Security header inspection is informational only and does not constitute a complete security audit or vulnerability scan.
