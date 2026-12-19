# CAVT access API

A Python backend for signing in, managing folder roles, opening permitted document records, and approving access to individual files. It uses FastAPI, PostgreSQL 17, and pgvector. The local demo uses synthetic records.

## Start a local copy

You need Python 3.12 and Docker with Compose. On Windows, open Docker Desktop and wait for the engine to start. Run the following from the repo root in one PowerShell window.

### 1. Install the Python dependencies

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Configure and start PostgreSQL

```powershell
if (-not (Test-Path -LiteralPath .env)) {
    $password = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(24))"
    "CAVT_DB_PASSWORD=$password" | Set-Content -LiteralPath .env -Encoding ascii
}
$setting = Select-String -LiteralPath .env -Pattern '^CAVT_DB_PASSWORD=' | Select-Object -First 1
if (-not $setting) { throw 'Add CAVT_DB_PASSWORD to your local .env file.' }
$env:CAVT_DB_PASSWORD = $setting.Line.Split('=', 2)[1]
$port = if ($env:CAVT_DB_PORT) { $env:CAVT_DB_PORT } else { '5433' }
$env:CAVT_DATABASE_URL = "postgresql://cavt:${env:CAVT_DB_PASSWORD}@127.0.0.1:$port/cavt"
docker compose up -d --wait db
```

Keep the generated `.env`. PostgreSQL uses its password when the database volume is first created, and reuses that volume on later starts. The password here belongs to PostgreSQL. The demo users get their own passwords in the next step.

### 3. Create the demo users and start the API

```powershell
.\.venv\Scripts\python.exe -m cavt_api init-demo
.\.venv\Scripts\python.exe -m uvicorn cavt_api:app --host 127.0.0.1 --port 8000
```

Save the passwords printed for `admin`, `employee`, `finance_manager`, and `payroll_owner` locally. Setup prints credentials only for accounts it creates. Open [the interactive API docs](http://127.0.0.1:8000/docs) when Uvicorn starts. [API health check](http://127.0.0.1:8000/health) · [OpenAPI schema](http://127.0.0.1:8000/openapi.json)

In a fresh terminal, repeat the configuration block in step 2 to set `CAVT_DATABASE_URL` there. Start Uvicorn again when you need the API. Use **Ctrl+C** to stop Uvicorn and `docker compose down` to stop the database while keeping its data.

<details>
<summary>macOS or Linux commands</summary>

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
if [ ! -f .env ]; then
  password=$(.venv/bin/python -c 'import secrets; print(secrets.token_hex(24))')
  printf 'CAVT_DB_PASSWORD=%s\n' "$password" > .env
fi
CAVT_DB_PASSWORD=$(sed -n 's/^CAVT_DB_PASSWORD=//p' .env | head -n 1)
test -n "$CAVT_DB_PASSWORD" || exit 1
export CAVT_DB_PASSWORD
export CAVT_DATABASE_URL="postgresql://cavt:$CAVT_DB_PASSWORD@127.0.0.1:${CAVT_DB_PORT:-5433}/cavt"
docker compose up -d --wait db
.venv/bin/python -m cavt_api init-demo
.venv/bin/python -m uvicorn cavt_api:app --host 127.0.0.1 --port 8000
```

</details>

## Try it before building a screen

1. In Swagger, run `POST /auth/login` with `{"user_id":"finance_manager","password":"<your generated password>"}`.
2. Copy `access_token` from the response into **Authorize**.
3. Run `GET /documents`. Expect the Finance report. Open it with `GET /documents/{document_id}` and `finance-v1`. The same endpoint returns `404` for `payroll-v1`.
4. For the approval demo, run `POST /file-access/requests` with `{"document_id":"payroll-v1"}`. Sign in as `payroll_owner`, replace the token in **Authorize**, and find the request ID with `GET /file-access/review`. Call its decision endpoint with `{"decision":"approve"}`. Switch back to the Finance manager and open payroll. The owner can revoke the grant, and the manager's next read returns `404` again.

Try folder roles separately. As `admin`, create a role with `{"name":"Procurement Reader","permissions":["documents.read"]}`. Assign the returned role ID to `employee` for the `procurement` folder. Confirm the employee can read `procurement-v2`, then revoke the assignment and retry the same URL.

## Connect your part

**Frontend.** Use `POST /auth/login` to get the token, `GET /auth/me` for the current user, and `GET /documents` for the initial list. Include `Authorization: Bearer <access_token>` on protected requests. A one-hour session expires automatically. If your dev server runs on another port, proxy `/api` to `http://127.0.0.1:8000` and strip the `/api` prefix. For example, a browser request to `/api/documents` should reach the backend as `/documents`. Every teammate runs their own local backend unless the team has a shared development URL.

**AI.** The list returns `id`, `title`, and `version`. Opening an authorized record also returns `content`. Use the requesting user's allowed documents as the retrieval scope. PostgreSQL already enables pgvector. The next AI slice adds passage embeddings, permission-filtered retrieval, and an answer endpoint once a multilingual model and its vector size are chosen. [pgvector overview](https://github.com/pgvector/pgvector)

## Endpoint reference

| Method and path | What to send or expect |
|---|---|
| `GET /health` | Public check. Returns `{"status":"ok"}`. |
| `POST /auth/login` | Send `user_id` and `password`. Returns `access_token`, `token_type`, and `expires_in`. |
| `GET /auth/me` | Returns the signed-in user's `user_id` and `is_admin`. |
| `PUT /auth/password` | Send `current_password` and `new_password`. Success ends the account's existing sessions. |
| `DELETE /auth/session` | Signs out the supplied session. |
| `GET /documents` | Lists readable document metadata. |
| `GET /documents/{document_id}` | Returns metadata and synthetic text if the user can read the file. |
| `GET /admin/catalog` | Admin. Returns valid permission names, user IDs, and folder IDs for forms. |
| `GET /admin/roles` | Admin. Lists roles and their permissions. |
| `POST /admin/roles` | Admin. Send `name` and `permissions`. Returns the new role ID. |
| `PUT /admin/roles/{role_id}` | Admin. Replaces the role name and permission list. |
| `GET /admin/assignments` | Admin. Lists user, role, and folder assignments. |
| `PUT /admin/assignments/{user_id}/{role_id}/{folder_id}` | Admin. Grants a role for one folder. |
| `DELETE /admin/assignments/{user_id}/{role_id}/{folder_id}` | Admin. Revokes that folder assignment. |
| `GET /admin/audit` | Admin. Returns recent general audit events. |
| `POST /file-access/requests` | Send `document_id`. Returns a generic `202` receipt. |
| `GET /file-access/review` | Lists active requests and grants for files the caller is assigned to review. |
| `POST /file-access/requests/{request_id}/decision` | Designated owner. Send `{"decision":"approve"}` or `{"decision":"reject"}`. |
| `DELETE /file-access/requests/{request_id}/grant` | Designated owner. Revokes an approved grant. |

For frontend error handling, `401` means sign in again, `403` means the action requires different authority, and `404` for a document means it is unavailable to the caller. A `204` response has no JSON body. On `429`, honor the `Retry-After` header.

## Code, tests, and common setup issues

- `cavt_api.py` validates HTTP inputs and handles routes and session checks.
- `cavt_store.py` handles SQL, permissions, file approval transactions, and passwords.
- `compose.yaml` runs PostgreSQL locally with the pgvector image.
- `test_cavt_api.py` runs integration tests in disposable PostgreSQL schemas.

With the local database running, install the test dependencies and explicitly point the tests at that development database:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:CAVT_TEST_DATABASE_URL = $env:CAVT_DATABASE_URL
.\.venv\Scripts\python.exe -m unittest -v test_cavt_api
```

- **Docker connection error.** Start Docker Desktop and retry step 2.
- **`CAVT_DATABASE_URL` missing.** Run the step 2 configuration in the terminal from which you launch Uvicorn.
- **Port 5433 already in use.** Set `$env:CAVT_DB_PORT = '5434'` before step 2 so Compose and the API use the same port.
- **Setup prints no new demo passwords.** That database already has the accounts. Use the passwords saved on first setup. For a separate fresh demo, choose an unused port and a new Compose project name with `COMPOSE_PROJECT_NAME`, then repeat the setup.

Use synthetic documents with these local accounts. Real CAVT records require organizational sign-in, HTTPS, and enforcement of source repository permissions.
