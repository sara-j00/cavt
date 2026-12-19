# CAVT access API

Python 3.12 backend using FastAPI and SQLite. It provides test accounts, sign-in, configurable roles, folder-scoped permissions, and individual file approvals. It serves synthetic document records for the first integration demo.

## Start the backend

From the repo root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m cavt_api init-demo
.\.venv\Scripts\python.exe -m uvicorn cavt_api:app --host 127.0.0.1 --port 8000
```

On macOS or Linux, the virtual environment's Python command is `.venv/bin/python`.

- **Base URL** is `http://127.0.0.1:8000`. [Interactive API docs](http://127.0.0.1:8000/docs) · [OpenAPI schema](http://127.0.0.1:8000/openapi.json)
- **Demo accounts** are `admin`, `employee`, `finance_manager`, and `payroll_owner`. Setup prints generated passwords only for accounts it creates. Keep them locally. Each teammate runs their own setup.
- **Database** defaults to `.cavt-data/cavt.sqlite3`. It holds synthetic documents, accounts, roles, folder assignments, approvals, sessions, and audit events. To use a different local database, set `CAVT_DB_PATH` for both setup and the server.

## Connect a frontend

1. Send `POST /auth/login` with JSON `{"user_id":"finance_manager","password":"<local demo password>"}`.
2. Read `access_token` from the response. Send `Authorization: Bearer <access_token>` on subsequent API requests. The session expires after one hour. In Swagger, paste the token into **Authorize**.
3. Call `GET /auth/me` for the signed-in user and admin flag. Call `GET /documents` for the allowed document list and `GET /documents/{document_id}` when the user opens an item. Fetch a document with the same authorization header.
4. If the frontend uses a separate dev server, configure a dev proxy from `/api` to `http://127.0.0.1:8000` that strips the prefix. The frontend calls `/api/auth/login`, and the proxy forwards it to `/auth/login`. Each person's loopback URL points to the backend running on their own machine.

The document list returns `id`, `title`, and `version`. The detail route also returns `content`. For AI integration, use these authorized document records for the current user's retrieval scope. The current API has access and document endpoints, and RAG answering is the next integration.

## Endpoint reference

| Method and path | Access and behavior |
|---|---|
| `GET /health` | Public health response. |
| `POST /auth/login` | Takes `user_id` and `password`. Returns a bearer token and expiry. |
| `GET /auth/me` | Returns the current user's ID and admin flag. |
| `PUT /auth/password` | Takes `current_password` and `new_password` and revokes existing sessions after a successful change. |
| `DELETE /auth/session` | Signs out the current token. |
| `GET /documents` | Lists only the document records the signed-in user can read. |
| `GET /documents/{document_id}` | Opens an allowed record, including its synthetic text. |
| `GET /admin/catalog` | Admin only. Returns available permission names, user IDs, and folder IDs. |
| `GET /admin/roles` | Admin only. Lists saved roles and their permissions. |
| `POST /admin/roles` | Admin only. Takes `name` and `permissions`, and returns the new role ID. |
| `PUT /admin/roles/{role_id}` | Admin only. Replaces the role name and permission list. |
| `GET /admin/assignments` | Admin only. Lists current folder grants. |
| `PUT /admin/assignments/{user_id}/{role_id}/{folder_id}` | Admin only. Assigns the role to that user for the folder. |
| `DELETE /admin/assignments/{user_id}/{role_id}/{folder_id}` | Admin only. Removes that assignment. |
| `GET /admin/audit` | Admin only. Returns recent general audit events. |
| `POST /file-access/requests` | Takes `document_id` from a signed-in requester and returns a generic receipt. |
| `GET /file-access/review` | Returns the active requests and grants for files the signed-in user is assigned to review. |
| `POST /file-access/requests/{request_id}/decision` | Designated file owner only. Takes `decision` equal to `approve` or `reject`. |
| `DELETE /file-access/requests/{request_id}/grant` | Designated file owner only. Revokes an approved file grant. |

A missing or expired session returns `401`. Missing authority for an admin operation returns `403`. An unreadable document and an unknown document both return `404`. A successful mutation returning `204` has an empty response body. Repeated password attempts can return `429` with `Retry-After`.

## Try the permissions demo

- **Folder role.** As `admin`, post `{"name":"Procurement Reader","permissions":["documents.read"]}` to `/admin/roles`. Use its returned ID in `PUT /admin/assignments/employee/{role_id}/procurement`. As `employee`, open `GET /documents/procurement-v2`. Removing that assignment blocks the next read using the same token.
- **Individual approval.** As `finance_manager`, open `GET /documents/finance-v1`, then check that `GET /documents/payroll-v1` returns `404`. Post `{"document_id":"payroll-v1"}` to `/file-access/requests`. As `payroll_owner`, get the request ID from the review queue and approve it. The Finance manager can then open Payroll. Revoking the individual grant blocks the next read.
- **Access policy.** Folder grants cover ordinary records. A restricted record requires a file-specific approval. An API admin cannot bypass that requirement. A file owner cannot approve their own request. The trusted local operator can configure approval ownership with `python -m cavt_api protect-file <document_id> --owner <user_id>`.

## Code and tests

- `cavt_api.py` defines the routes, input validation, session checks, and HTTP responses.
- `cavt_store.py` defines the SQLite schema, role and file checks, approval transactions, password hashing, and session storage.
- `test_cavt_api.py` tests the API against temporary SQLite databases.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest -v test_cavt_api
```
