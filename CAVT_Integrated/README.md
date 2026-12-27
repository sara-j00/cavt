# Diwan · CAVT Integrated

This is a standalone copy of the three local Git snapshots. The original branches stay separate.

**Working on React?** See the [frontend handoff](diwan-frontend/README.md) for live reload, the component map, API contracts, design notes and browser tests.

| Source | Snapshot | Integrated work |
| --- | --- | --- |
| main | 17f5b9b | FastAPI, PostgreSQL, authorization and revision workflow |
| Diwan | 37cc5e6 | React, bilingual sign-in, conversations and evidence cards |
| aya-ai | 09d3ec6 | Document parsers, archive, search, answer rules, filing, follow-ups and OCR |

## Start on Windows

Double-click **Start-Diwan.cmd**. Leave the terminal open. The browser opens at http://127.0.0.1:8000/ after the archive import. Stop with Ctrl+C. Set CAVT_PORT before launch if 8000 is in use. The compiled frontend is included. Neither npm nor Docker is needed for local mode.

The launcher tries .venv in this folder and then the parent folder. On a fresh machine install Python 3.12 and allow the first run to install requirements into a local .venv. The equivalent command from this folder on Sara's machine is:

~~~powershell
..\.venv\Scripts\python.exe -X utf8 run.py
~~~

Open **.cavt-data/demo-passwords.txt** after initialization. Each new account gets a random initial password. Keep that file and the database private. Password changes do not update the initial list. Use a different browser profile or an incognito window for each account. Reloading clears the in-memory login. Sign back in to resume saved chats. Sign out to invalidate the session immediately.

| User | Workflow |
| --- | --- |
| employee | General archive, draft creation and submission |
| reviewer | General archive and independent review |
| finance_manager | General archive and finance editing, including draft cost estimates |
| finance_reviewer | Finance review |
| payroll_owner | Decides individual requests for payroll-v1 |
| admin | Role definitions, assignments and audit history. No automatic document access |

## Windows cloud launcher

Stop the existing server with Ctrl+C. Install the openai package in the Python environment used by the launcher. Run Start-Diwan-Cloud.cmd from this folder and enter the key at the hidden terminal prompt if requested. It reuses existing environment settings, defaults OPENAI_MODEL to gpt-4.1-mini, and keeps a prompted key in the running process only. Use a model available to your API project. Use the same port and database to see your saved chats. The header shows configuration. Each message labels its actual answer mode. Saved replies do not regenerate automatically. Resend a question to get a new answer.

## Five-minute demo

1. Sign in as employee. Ask “What is the latest approved procedure for buying equipment?” Open D002 to compare the v2 answer with its history. The draft v3 is excluded from current answers.
2. Ask “Which items need follow-up?” Check the two pending items and the warning about missing statuses. Ask “ما موعد الرد على LAB-001-001-IN؟” and open the source.
3. Ask for LAB-001-001-COST as employee, then as finance_manager. Only authorized finance editors or reviewers see unpublished estimates, explicitly marked as drafts.
4. As employee open Upload document. Import a training report or type a unique sentence. Confirm a writable folder, title and version. Save the draft. Open it in Reviews and submit. As reviewer, open Reviews, read the document and approve it. Ask about the unique sentence from the employee account. Only the approved version is searchable.
5. In Access, request payroll-v1. As payroll_owner approve the request. Ask for payroll-v1 from the employee account, revoke access as owner and ask again. An already open tab can still display text until history refreshes. On reload, the server hides exchanges that depend on revoked sources. Opening a citation or asking again checks current permissions.

## Data and AI modes

- The importer reads the four tracked generated batches once. The 315 source records include 100 draft estimates and five existing scan transcripts. D001, D002 and D003 become three revisions of D002. The untracked CAVT_500 folder and ZIP are outside this import. The DIWAN and shared-folder sources are local snapshots.
- Local mode performs bilingual keyword and identifier search and returns verbatim excerpts, including original language and numbers. It uses metadata for follow-ups and local rules for filing. It does not run a generative model. References to a previous case use the last source on simple follow-up questions.
- Uploaded TXT, MD, text PDF, DOCX and XLSX files are extracted for review. The app saves text, not the original binary. The limit is 8 MiB and one million extracted characters. Download returns text. Only trusted demo files should be used.
- To enable the AI branch's optional semantic search, install requirements-ai.txt in the active Python environment and set CAVT_EMBEDDINGS to a local SentenceTransformer model directory or BAAI/bge-m3. This can require a large download. Vectors are cached in memory. Database authorization runs before selection.
- For generated answers, cloud filing and JPG/PNG OCR, install the openai package and configure OPENAI_API_KEY and OPENAI_MODEL in the launch environment. Choose a model supporting Responses and image input. Set CAVT_CLOUD to 1 and restart. This sends questions, recent context from the current conversation, selected document text, filing inputs or images to OpenAI. Only enable for data approved for external processing. Do not store keys in source files. A generation failure is marked in chat and falls back to excerpts. Scanned PDFs require page images for OCR.
- Cloud and semantic search are independent. The evaluation suite uses default local mode and mocks the external model call. Do not enable cloud settings when running tests.

## Private conversations

Restart the launcher to create the conversations, messages and message_sources tables automatically. Existing browser-only conversations from before this upgrade cannot be imported. The first completed exchange saves a new chat. Saved conversations remain in this database until deleted. Protect the database and backups because they include text, answers and evidence snippets.

- Reopen a chat by signing in with the same account against the same server and database. Search covers visible questions, answers and titles. Pin, rename or delete a saved conversation in the sidebar. Editing and resending replaces that answer and all later exchanges after a successful request.
- Each chat is independent. New conversation starts without earlier context. Chat access belongs to the account that created it, including when the signed-in user has admin privileges.
- For generation, the app uses up to six recent evidence-backed exchanges plus an extractive digest of up to twelve earlier exchanges. Both are length-limited and recalculated on demand. Unavailable exchanges break the context chain. New answers are grounded against the archive. Local mode uses prior source references for follow-ups without generating prose.
- The server checks source access when loading and using a transcript. A revoked document hides the exchange and dependent generated answers, including their evidence. Already-rendered tabs refresh history on focus and periodically while chat is active. A revocation cannot retract downloaded or previously copied text.
- To test, ask about buying equipment, sign out, sign in and ask “What if it costs exactly 500 JOD?” Then ask “What about the previous version?” Open a new chat and ask “Explain it” to verify the context is separate.

## Storage and verification

Default storage is .cavt-data/diwan.db. For PostgreSQL use a dedicated empty database with pgvector available and set CAVT_INTEGRATED_URL to its connection string. The launcher intentionally ignores the original project's CAVT_DATABASE_URL. It seeds demo accounts and synthetic records, so never point it at a live database. The included compose.yaml can run a separate development service with a distinct project name and port. Use a fresh folder for separate test setups to avoid mixing local password lists.

~~~powershell
..\.venv\Scripts\python.exe -X utf8 -m unittest -v
..\.venv\Scripts\python.exe -X utf8 browser_test.py
~~~

Tests require requirements-dev.txt and the browser test uses installed Chrome. PostgreSQL tests use CAVT_TEST_DATABASE_URL and isolated schemas. Alternatively run pg_check.py with the path to a Windows PostgreSQL bin directory containing initdb and pg_ctl with pgvector installed. It creates and removes a disposable cluster. FastAPI's interactive documentation is at /docs.

For React changes follow diwan-frontend/README.md. For integration changes see workspace.py (routes), archive.py (import and access filtering), assistant_service.py (retrieval), cavt_store.py (policy), and diwan-frontend/src/Workspace.jsx (workflow screens).

This is a loopback hackathon build. It does not connect to live institutional systems or send email alerts. Do not expose it to the public network or use real payroll data.

## Custom roles and personal profiles

Restart the launcher after updating. The database automatically adds profiles and upgrades legacy roles once. Existing writers retain edit and submit permissions. Existing reviewers retain publishing rights.

Under Admin Dashboard, create a role using any combination of the following permissions. Assign it in Departments for inherited access or in Folder access for an individual, direct grant. Multiple assignments add permissions together.

| Permission | Meaning |
| --- | --- |
| documents.read | Read published documents and use them in chat |
| documents.write | Create a new document as a draft |
| documents.edit | Add a new revision. Include read to browse published originals |
| documents.submit | Send a draft to review |
| documents.review | Review another person's submitted revision |
| documents.publish | Publish a revision that has already passed review |
| roles.assign | Grant another person a folder role within the grantor's own scope |

An independent reviewer who can also publish sees Approve & publish. For a two-person handoff, give one user review only and another publish only. Remove overlapping assignments with additional privileges before testing. File-specific restrictions still require owner authorization.

Delegated assignment lives under Access. A delegate cannot assign roles to themselves, transfer delegation rights, or promote an account to administrator. Only administrators can change another user's account rank. Rank changes revoke that account's sessions.

My profile manages display name, email, phone, department, job title and password. These contact details are self-reported. They never determine permissions. The profile also lists assigned roles. Pagination is client-side and appears when a list exceeds one page.


## Admin dashboard walkthrough

1. In Roles create a role such as Training Reader with View published files. A role has no effect until assigned.
2. In People create an account if needed. Give the user their initial credentials privately. New accounts start without any document access. Promotion to administrator is separate.
3. In Departments create Training, add members and link the existing Training folder or create another folder. A folder belongs to one department at a time. An account can belong to several. Add a shared role for all current and future members, or grant an extra role to an individual member.
4. In Documents search by ID or title. Select files and move them to the department folder. Moving preserves version history, original archive metadata, restrictions, individual file grants and approval owners. The destination folder's permissions apply immediately. To manage a single file, use Manage to configure restrictions, approval owners or individual grants.
5. In People select a user to inspect their effective roles, including direct and department grants. In Requests approve or reject a request or revoke a grant. Removing a membership removes its personal department roles. Removing a direct role or a file grant does not override access inherited elsewhere.
6. In Audit review administrative changes. Deleting a role removes its assignments. Deleting a department removes memberships and inherited permissions but leaves files, folders, direct grants and accounts in place.

New departments start empty. The system does not use profile labels to authorize users or automatically redistribute old records. No existing accounts or files are assigned to a department on upgrade. The admin directory lists document IDs, folders and nonrestricted titles for organization. Viewing contents still requires the corresponding grant.
