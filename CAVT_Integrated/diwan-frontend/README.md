# Diwan frontend handoff

**Start here if you own the React UI.** On the `Diwan` branch, edit `CAVT_Integrated/diwan-frontend/src/`. The repository also has an older `diwan-frontend/` at the top level. Changes there will never appear in the integrated app.

The integrated folder combines the React UI from `Diwan`, the FastAPI backend from `main` and the document and AI work from `aya-ai`. You can run everything from this checkout. See the [integration guide](../README.md) for the source snapshots, database setup and admin walkthrough.

## Run it on Windows

Start each terminal at the repository root. The commands below use PowerShell.

### Try the compiled app

Use Python 3.12. The launcher looks for a working virtual environment in `CAVT_Integrated` and then its parent. On a clean machine it creates one locally and installs the Python requirements. Allow time for the first archive import. The compiled UI is included, so local mode needs neither npm nor Docker.

```powershell
Set-Location .\CAVT_Integrated
.\Start-Diwan.cmd
```

Keep this terminal open. Visit [Diwan](http://127.0.0.1:8000/) or the [interactive API docs](http://127.0.0.1:8000/docs). Stop the server with Ctrl+C.

Initial passwords are generated in `.cavt-data/demo-passwords.txt` under the integrated folder. Read yours locally. A password change leaves the initial list unchanged. Use separate browser profiles for simultaneous accounts.

| Demo account | What to try |
| --- | --- |
| `employee` | Search, open citations, upload a draft and submit it |
| `reviewer` | Independently review and publish the employee's draft |
| `admin` | Configure people, departments, folder access, roles and file policies |
| `finance_manager` / `finance_reviewer` | Check authorized finance drafts and review actions |
| `payroll_owner` | Decide individual access requests for `payroll-v1` |

### Edit the UI with live reload

Leave FastAPI running. In a **second terminal** with Node.js 22 or newer and npm installed, run the following.

```powershell
Set-Location .\CAVT_Integrated\diwan-frontend
node --version
npm.cmd --version
npm.cmd ci
npm.cmd run dev
```

Open the **Local** URL printed by Vite, usually [127.0.0.1:5173](http://127.0.0.1:5173/). Run `ci` on first setup and after lockfile changes. Calling `npm.cmd` directly avoids PowerShell's `npm.ps1` execution policy error.

| Where you open the app | What it serves |
| --- | --- |
| FastAPI on port 8000 | The last build in `dist/` plus the API |
| Vite's dev URL | Live React source with API requests proxied to FastAPI |

If npm is missing, install Node with npm, reopen PowerShell and check both version commands. If port 8000 is busy, stop the old server or set `$env:CAVT_PORT = '8001'` before launch and update the proxy target in [vite.config.js](vite.config.js) for that session. Restore the default before sharing. The Vite preview script has no dedicated API proxy configured.

### Build and hand off

From `CAVT_Integrated/diwan-frontend` run `npm.cmd run build`. Open port 8000 and press Ctrl+F5. Sign in again after a full reload. The launcher and browser tests both use this compiled copy.

Commit the changed source and regenerated `dist/index.html` **together with its matching hashed assets**, including removal of obsolete build files. Keep [package-lock.json](package-lock.json) in sync with [package.json](package.json). Never hand-edit the bundle. Exclude `node_modules/`, virtual environments, `.cavt-data/`, passwords, keys, environment files and local databases.

## What to preserve

- **Visual direction.** Keep the single collapsible sidebar, charcoal and burgundy palette, warm white surfaces, red actions and small color accents. Preserve the Amman illustration, the book on the empty chat and the original red star welcome animation. The intro lasts about 1.5 seconds, supports Skip and respects reduced motion.
- **Arabic and English.** Update both languages for new copy. The app sets document language and direction. Use logical CSS properties and isolate mixed-direction content such as Arabic answers, dates and `LAB-001-010-IN`. Check the mobile drawer at 880 px and below, plus a 390 px phone layout.
- **Performance.** Keep keystrokes inside `Composer`. The draft ref preserves unsent text when visiting another page and returning. Keep the skyline paths grouped, avoid full-screen blur, and fetch page-specific data only where needed. Profile needs one workspace request. The earlier three-run Chrome typing check measured a median of 39 ms of scripting before these changes and 22 ms afterward for one sample question. This measures typing work only.
- **Search.** Ctrl+K or Cmd+K opens workspace search. Use arrows, Enter and Escape. An exact document ID comes first, even when a conversation mentions the same ID. Search matches pages, chat titles and visible messages, and document IDs and titles. Searching inside document content goes through chat.
- **Browsing.** Keep detailed list and medium icon views, title sorting, 12/24/48 items per page and the current page when returning from a document. Shared pagination also covers conversations, exchanges, citations, reviews and admin lists. Pagination currently happens in the browser.

## Where changes belong

| File | Responsibility |
| --- | --- |
| [main.jsx](src/main.jsx) | Login, language, navigation, sidebar, conversation state, composer, message actions, citations and edit dialog |
| [api.js](src/api.js) | Relative API requests, in-memory bearer token, JSON, file upload handling, errors and sign-out |
| [QuickSearch.jsx](src/QuickSearch.jsx) | Search dialog, matching, result order and keyboard controls |
| [Workspace.jsx](src/Workspace.jsx) | Page data, document versions, uploads, reviews, profile, permissions and admin tabs |
| [Directory.jsx](src/Directory.jsx) | Accounts, departments, folder membership, document moves, policies and file grants |
| [Library.jsx](src/Library.jsx) and [Paged.jsx](src/Paged.jsx) | Library filtering, sorting and pagination, then the shared pager used on other screens |
| [Artwork.jsx](src/Artwork.jsx) and [icons.jsx](src/icons.jsx) | Inline SVG brand, skyline, book and interface icons |
| [style.css](src/style.css), [workspace.css](src/workspace.css), [polish.css](src/polish.css) | Shell, sign-in, chat, responsive rules, forms, profile and shared controls |
| [Library.css](src/Library.css) and [directory.css](src/directory.css) | Document browser and administration styles |

Navigation uses React state. There are no separate URLs for each screen. Check CSS import order in `main.jsx` before adding overrides. Keep filename casing exact for teammates on Linux.

## How the frontend talks to the backend

Use the shared `api()` helper. New route prefixes must also be covered by Vite's proxy. The server enforces permissions on each request. Hiding an action in React is only a usability measure.

| Flow | Contract and expected behavior |
| --- | --- |
| Sign-in | `POST /auth/login` returns the token. `GET /auth/me` and `GET /api/workspace` load account details and permissions in parallel. A reload clears the in-memory token. Sign-out calls `DELETE /auth/session`. |
| Chat | `POST /api/chat` sends `question`, `sessionId`, `revision` and optional zero-based `editIndex`. The question limit is 2,000 characters. Enter sends, Shift+Enter adds a line. Starter cards fill the input for editing. |
| History | `GET /api/conversations` returns the signed-in user's saved conversations. Pin and rename use `PATCH`, deletion uses `DELETE` on `/api/conversations/{id}`. Reopen the conversation on HTTP 409 before retrying. |
| Documents | `GET /documents` lists visible publications. `/documents/{id}/versions` lists versions. Open the cited version by matching its label, then use its version ID to fetch the content. |
| Upload | `POST /api/ingest?suffix=.txt` takes a raw File body with the actual extension. Review the extracted text and suggested folder. Save via `POST /documents` or post a revision to the versions endpoint. |
| Review | `/document-reviews` and workspace data drive the queue. Version actions include `/submit`, `/decision` and `/publish`. Keep approval and publishing separate when assigned to different people. |
| Profile and access | `PUT /auth/profile`, `PUT /auth/password`, `/file-access/requests`, `/file-access/review` and `/api/delegate/…` support personal settings and scoped delegation. |
| Administration | `/admin/directory`, `/admin/catalog`, `/admin/roles`, `/admin/assignments` and `/admin/audit` populate the dashboard. See [organization.py](../organization.py) and [cavt_store.py](../cavt_store.py) for policy. |

**State ownership matters.** The browser stores only UI preferences under `diwan.lang`, `diwan.view` and `diwan.size` in local storage. Saved chats belong to the account in the backend database. A new conversation starts with no previous chat context. The first successful exchange saves it. Editing and resending replaces that answer and removes subsequent exchanges on success. Keep the warning visible.

History refreshes after sending, on focus and about every 30 seconds while chat is active and idle. Access is checked again when history loads. Revoked sources can hide earlier exchanges and dependent answers. Previously rendered text can remain visible until refresh. See [chat_memory.py](../chat_memory.py) and [workspace.py](../workspace.py).

### Roles, folders and existing documents

Creating a role alone grants nothing. An admin can combine `documents.read`, `documents.write`, `documents.edit`, `documents.submit`, `documents.review`, `documents.publish` and `roles.assign`. Assign the role directly in **Folder access** or through **Departments**. Existing documents in the covered folder use the new permissions. An admin can move documents between folders without losing version history.

Individual restrictions still apply. Direct and inherited grants can overlap. Admin rank does not automatically give document access. Editing a profile's department label does not change membership. Check **People** for effective assignments before diagnosing a missing button.

### AI, OCR and storage

- **Local search** returns source extracts in the original language. An Arabic follow-up can retrieve the right English document without translating it.
- **Cloud AI** indicates configuration. Check each reply's mode. `ai` means generated text, `fallback` means generation failed and extracts were used, `local` means local handling, and `clarify` presents choices. Preserve the label, feedback buttons and collapsible sources.
- For cloud mode, stop the current server, install `openai` in the launcher's Python environment and run `.\Start-Diwan-Cloud.cmd` from the integrated folder. Enter the key at the hidden prompt. Keep it out of React, `VITE_*`, commits and screenshots. The launcher defaults to `gpt-4.1-mini` and accepts an `OPENAI_MODEL` override. Only use approved demo data. Questions, relevant history, text and images may leave the machine.
- **Files** support TXT, MD, text PDF, DOCX and XLSX. JPG/JPEG/PNG require cloud OCR. Convert scanned PDF pages to images first. The limit is 8 MiB and 1,000,000 extracted characters. Saved revisions and downloads contain text. The app does not retain the original uploaded binary.
- **Storage** defaults to SQLite at `.cavt-data/diwan.db`. A dedicated PostgreSQL demo database is optional. The integrated app's optional `CAVT_EMBEDDINGS` search uses a Python model and an in-memory vector cache. Cloud generation does not enable embeddings. There is no separate vector service for the UI to call. See [assistant_service.py](../assistant_service.py).

## Verify a change

Rebuild first. Run from `CAVT_Integrated` in a local-mode terminal with Chrome installed. The script starts FastAPI on a temporary port and uses a disposable SQLite database. Its results do not verify live OpenAI calls.

```powershell
$python = if (Test-Path .\.venv\Scripts\python.exe) { '.\.venv\Scripts\python.exe' } else { '..\.venv\Scripts\python.exe' }
& $python -m pip install -r requirements-dev.txt
& $python -X utf8 browser_test.py
```

### Manual smoke test

1. Sign in as `employee`. Check the welcome animation, collapse the sidebar, toggle Arabic and return to English. Try a phone width and reduced motion.
2. Ask “What is the latest approved procedure for buying equipment?” Open the citation for **D002 v2**. The draft v3 should stay out of the approved answer. Search for `D002` with Ctrl+K and press Enter.
3. In the same chat ask “What if it costs exactly 500 JOD?” Verify the source stays on D002. Try “اشرحها بالعربية” in cloud mode. Check the mode before treating an extract as a translation. Start a new conversation to test isolation.
4. Ask “Tell me about lab 10” and select **Industrial wiring**. Check that the source matches the chosen case. Try a rename, pin and sign-out/sign-in cycle.
5. Upload a small training text with a unique phrase. Save and submit it as `employee`. Review and publish as `reviewer`. Search for the phrase as the employee. Verify an unauthorized account cannot retrieve restricted finance material.

### Quick diagnosis

| Symptom | First check |
| --- | --- |
| Changes missing after saving a component | Confirm the integrated source path, then check whether you opened Vite or the compiled app. |
| Login works on 8000 but fails in Vite | Check the proxy target, then inspect `/auth/login` and `/api/workspace` in the Network tab. |
| Chats missing after restart | Verify the same user, server and database. `CAVT_INTEGRATED_URL` overrides the default database. |
| Cloud AI shows an old extract | Saved messages keep their original answer. Ask again in a new turn to avoid replacing later exchanges. |
| Wrong document or language | Record the exact question, preceding turn, reply mode, account role, source ID and version. Use synthetic examples and omit tokens. |
| Welcome animation missing | Check the device's reduced-motion preference and test a successful login. |

### Known limitations and next priorities

- **Large archives.** Lists and chat history are fetched before browser pagination. Quick search requests the accessible document list each time it opens. If performance drops with more data, measure network payload sizes and add permission-aware server pagination and search.
- **Unsaved work.** A chat draft survives switching pages within a session. The upload form can lose edits on navigation. A leave-page warning would help. Avoid persisting sensitive drafts in browser storage.
- **Deployment.** This is a loopback demo with synthetic records and local archive snapshots. Live institutional connectors, email alerts and production deployment are outside this build. Avoid real payroll data. Do not point the demo seeder at a production database.
