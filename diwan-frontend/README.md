# Diwan | CAVT Frontend (RAG API Integration)

A bilingual Arabic/English React + Vite frontend inspired by CAVT branding. It preserves the four main pages agreed for Diwan:

1. Login
2. AI Chatbot
3. Admin Dashboard
4. Manager Dashboard

## Integration status

| Feature | Status |
| --- | --- |
| Chat questions | **Integrated** with the supplied .NET backend's `POST /api/chat` |
| Answer and source snippets | **Integrated** using `{ answer, sources: [{ source, score, preview }] }` |
| Session context | **Integrated** via a stable unique `sessionId` per conversation |
| Arabic / English interface | Implemented (RTL / LTR) |
| Arabic / English RAG responses and cross-language retrieval | Depends on the backend and indexed documents; must be tested |
| Login | **Demo only**, accepts any input, not authenticated |
| Roles / Admin / Manager / permission grants / access requests | **UI demo only**; backend API does not yet exist |
| Chat history | Local React state only, reset on refresh |
| Document preview | Shows the source snippet returned by RAG, **not the original document** |
| Document download | Disabled until a secured document endpoint exists |
| File ingestion | API client helper included, but no upload UI is enabled until server-side upload authorization exists |

> **SECURITY:** The supplied backend does not enforce authentication or document permissions on `/api/chat` or `/api/ingest`. Do not connect this to confidential institutional data or deploy it publicly until backend authorization is implemented. Frontend role controls are not security controls.

## Run locally

Prerequisites: Node.js/npm and the ASP.NET Core RAG backend running with valid OpenAI and Qdrant configuration.

```bash
npm install
cp .env.example .env
npm run dev
```

Open the Vite URL shown in the terminal. On Windows PowerShell, copy `.env.example` to `.env` manually or use `Copy-Item .env.example .env`.

By default, the API base is `http://localhost:5133`, matching the provided `launchSettings.json` HTTP profile. If the backend runs at another URL, change `VITE_API_BASE_URL` in `.env`, then restart Vite. For HTTPS, `https://localhost:7082` is in the backend's HTTPS launch profile; the local development certificate must be trusted.

**CORS:** Vite and ASP.NET Core run on different origins. Ask the backend team to enable CORS for your Vite origin (often `http://localhost:5173`) or configure a development proxy. Do not use unrestricted origins with credentialed production APIs.

## Actual chat contract

Request:

```http
POST /api/chat
Content-Type: application/json
```

```json
{"question":"ما هي أهداف التدريب؟","sessionId":"unique-session-id"}
```

Response:

```json
{"answer":"...","sources":[{"source":"training.md","score":0.7,"preview":"..."}]}
```

This matches `RagController.cs` and `ChatRequest.cs`. The score and text above are **illustrative**, not live data. The backend currently falls back to a shared `default` session if `sessionId` is missing, so Diwan always sends one. `ConversationMemory.cs` retains only the most recent five turns in server memory, and resets on server restart.

## Files

- `src/main.jsx`: four-page UI, conversation state, language toggle, dashboards and source panel.
- `src/api.js`: actual API adapter and optional ingestion helper.
- `src/style.css`: CAVT-inspired burgundy/gray/white responsive design.
- `.env.example`: backend URL.

## Backend handoff checklist

The following **proposed** APIs are not present in the provided RAG repo and need design with the backend team:

- `POST /auth/login`, `GET /me` for real authentication and user capabilities.
- `GET /documents`, `GET /documents/{id}`, and an authenticated preview/download endpoint with stable document IDs.
- `GET /me/permissions`, `GET /resources`, and grant/revoke endpoints supporting fine-grained scope and permanent/temporary expiration.
- Access-request submission, review, approval and rejection endpoints.
- Users, roles, audit log, notifications, and feedback endpoints.
- Persistent chat history and session ownership, including server-side isolation between users.
- **Mandatory:** authorization filtering in the Qdrant retrieval pipeline *before* passing source chunks to the model, and validation on all source previews/downloads.
- **Mandatory:** server-side restrictions for `POST /api/ingest` and data-source management.
- Multilingual search and response-language tests (Arabic→English documents and English→Arabic documents).

### Note about the original backend

The supplied RAG project has `POST /api/chat` and `POST /api/ingest`; it does **not** yet have the earlier proposed `POST /auth/login` or `GET /documents`. Its source references contain names and text snippets, not file IDs or URLs. Do not fabricate download URLs from source filenames.

## Branding

Diwan is the assistant name. The letter D is a custom placeholder, not the official CAVT logo. Institutional reference: https://www.cavt.jo/.
