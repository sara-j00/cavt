"""SQLite storage and document authorization for the CAVT prototype."""

import hashlib
import secrets
import sqlite3
import time
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path


READ_DOCUMENTS = "documents.read"
SESSION_SECONDS = 60 * 60
PASSWORD_ATTEMPT_WINDOW = 5 * 60
ACCOUNT_ATTEMPT_LIMIT = 5
ADDRESS_ATTEMPT_LIMIT = 30
DUMMY_SALT = bytes(16)


def connect(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialize_database(db: sqlite3.Connection) -> None:
    db.row_factory = sqlite3.Row
    db.executescript(
        """
        PRAGMA foreign_keys = ON;

        CREATE TABLE IF NOT EXISTS users (
            id TEXT NOT NULL PRIMARY KEY
        );
        CREATE TABLE IF NOT EXISTS folders (
            id TEXT NOT NULL PRIMARY KEY
        );
        CREATE TABLE IF NOT EXISTS documents (
            id TEXT NOT NULL PRIMARY KEY,
            folder_id TEXT NOT NULL REFERENCES folders(id),
            title TEXT NOT NULL,
            version TEXT NOT NULL,
            content TEXT NOT NULL DEFAULT '',
            restricted INTEGER NOT NULL DEFAULT 0 CHECK (restricted IN (0, 1))
        );
        CREATE TABLE IF NOT EXISTS permissions (
            name TEXT NOT NULL PRIMARY KEY
        );
        CREATE TABLE IF NOT EXISTS roles (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL UNIQUE COLLATE NOCASE CHECK (length(trim(name)) > 0)
        );
        CREATE TABLE IF NOT EXISTS role_permissions (
            role_id INTEGER NOT NULL REFERENCES roles(id),
            permission TEXT NOT NULL REFERENCES permissions(name),
            PRIMARY KEY (role_id, permission)
        );
        CREATE TABLE IF NOT EXISTS role_assignments (
            user_id TEXT NOT NULL REFERENCES users(id),
            role_id INTEGER NOT NULL REFERENCES roles(id),
            folder_id TEXT NOT NULL REFERENCES folders(id),
            PRIMARY KEY (user_id, role_id, folder_id)
        );
        CREATE TABLE IF NOT EXISTS accounts (
            user_id TEXT NOT NULL PRIMARY KEY REFERENCES users(id),
            salt BLOB NOT NULL,
            password_hash BLOB NOT NULL,
            is_admin INTEGER NOT NULL CHECK (is_admin IN (0, 1))
        );
        CREATE TABLE IF NOT EXISTS sessions (
            token_hash BLOB NOT NULL PRIMARY KEY,
            user_id TEXT NOT NULL REFERENCES accounts(user_id),
            expires_at INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS audit_events (
            id INTEGER PRIMARY KEY,
            occurred_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            actor_id TEXT NOT NULL REFERENCES users(id),
            action TEXT NOT NULL,
            target TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS document_access_owners (
            document_id TEXT NOT NULL REFERENCES documents(id),
            user_id TEXT NOT NULL REFERENCES accounts(user_id),
            PRIMARY KEY (document_id, user_id)
        );
        CREATE TABLE IF NOT EXISTS file_access_requests (
            id INTEGER PRIMARY KEY,
            document_id TEXT NOT NULL REFERENCES documents(id),
            requested_by TEXT NOT NULL REFERENCES accounts(user_id),
            status TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'approved', 'rejected', 'revoked')),
            requested_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            decided_by TEXT REFERENCES accounts(user_id),
            decided_at TEXT,
            revoked_by TEXT REFERENCES accounts(user_id),
            revoked_at TEXT,
            CHECK (decided_by IS NULL OR decided_by <> requested_by)
        );
        CREATE UNIQUE INDEX IF NOT EXISTS active_file_access_request
            ON file_access_requests(document_id, requested_by)
            WHERE status IN ('pending', 'approved');
        CREATE TABLE IF NOT EXISTS password_attempts (
            key TEXT NOT NULL PRIMARY KEY,
            attempts INTEGER NOT NULL,
            expires_at INTEGER NOT NULL
        );
        """
    )
    with db:
        db.execute("BEGIN IMMEDIATE")
        columns = {row["name"] for row in db.execute("PRAGMA table_info(documents)")}
        if "restricted" not in columns:
            db.execute(
                "ALTER TABLE documents ADD COLUMN restricted INTEGER NOT NULL DEFAULT 0 "
                "CHECK (restricted IN (0, 1))"
            )
        db.execute(
            "INSERT OR IGNORE INTO permissions (name) VALUES (?)", (READ_DOCUMENTS,)
        )


def create_role(
    db: sqlite3.Connection, name: str, permissions: Iterable[str]
) -> int:
    role = db.execute("INSERT INTO roles (name) VALUES (?)", (name.strip(),))
    role_id = int(role.lastrowid)
    replace_permissions(db, role_id, permissions)
    return role_id


def replace_permissions(
    db: sqlite3.Connection, role_id: int, permissions: Iterable[str]
) -> None:
    db.execute("DELETE FROM role_permissions WHERE role_id = ?", (role_id,))
    db.executemany(
        "INSERT INTO role_permissions (role_id, permission) VALUES (?, ?)",
        [(role_id, permission) for permission in sorted(set(permissions))],
    )


def grant_role(
    db: sqlite3.Connection, user_id: str, role_id: int, folder_id: str
) -> bool:
    result = db.execute(
        """
        INSERT INTO role_assignments (user_id, role_id, folder_id)
        VALUES (?, ?, ?)
        ON CONFLICT (user_id, role_id, folder_id) DO NOTHING
        """,
        (user_id, role_id, folder_id),
    )
    return result.rowcount > 0


def revoke_role(
    db: sqlite3.Connection, user_id: str, role_id: int, folder_id: str
) -> bool:
    result = db.execute(
        """
        DELETE FROM role_assignments
        WHERE user_id = ? AND role_id = ? AND folder_id = ?
        """,
        (user_id, role_id, folder_id),
    )
    return result.rowcount > 0


DOCUMENT_ACCESS = """
(
    EXISTS (
        SELECT 1 FROM file_access_requests AS access
        WHERE access.document_id = doc.id
          AND access.requested_by = :user_id
          AND access.status = 'approved'
    )
    OR (
        doc.restricted = 0
        AND EXISTS (
            SELECT 1 FROM role_assignments AS assignment
            JOIN role_permissions AS permission ON permission.role_id = assignment.role_id
            WHERE assignment.user_id = :user_id
              AND assignment.folder_id = doc.folder_id
              AND permission.permission = :permission
        )
    )
)
"""


def list_documents(db: sqlite3.Connection, user_id: str) -> list[sqlite3.Row]:
    return db.execute(
        f"""
        SELECT doc.id, doc.title, doc.version FROM documents AS doc
        WHERE {DOCUMENT_ACCESS}
        ORDER BY doc.id
        """,
        {"user_id": user_id, "permission": READ_DOCUMENTS},
    ).fetchall()


def read_document(
    db: sqlite3.Connection, user_id: str, document_id: str
) -> sqlite3.Row | None:
    return db.execute(
        f"""
        SELECT doc.id, doc.title, doc.version, doc.content FROM documents AS doc
        WHERE doc.id = :document_id AND {DOCUMENT_ACCESS}
        """,
        {"document_id": document_id, "user_id": user_id, "permission": READ_DOCUMENTS},
    ).fetchone()


def request_file_access(db: sqlite3.Connection, user_id: str, document_id: str) -> None:
    # Accept requests only for files with an owner who can independently approve.
    # The HTTP response is the same for unknown, ineligible, and duplicate requests.
    request = db.execute(
        """
        INSERT INTO file_access_requests (document_id, requested_by)
        SELECT ?, ?
        WHERE EXISTS (
            SELECT 1 FROM document_access_owners WHERE document_id = ? AND user_id <> ?
        )
        ON CONFLICT DO NOTHING
        """,
        (document_id, user_id, document_id, user_id),
    )
    if request.rowcount:
        audit(db, user_id, "file_access.requested", str(request.lastrowid))


def owned_access_requests(
    db: sqlite3.Connection, owner_id: str
) -> list[sqlite3.Row]:
    return db.execute(
        """
        SELECT access.id, access.document_id, doc.title, access.requested_by,
               access.status, access.requested_at, access.decided_by, access.decided_at
        FROM file_access_requests AS access
        JOIN documents AS doc ON doc.id = access.document_id
        JOIN document_access_owners AS owner ON owner.document_id = doc.id
        WHERE owner.user_id = ? AND access.status IN ('pending', 'approved')
        ORDER BY access.id
        """,
        (owner_id,),
    ).fetchall()


def owned_access_request(
    db: sqlite3.Connection, owner_id: str, request_id: int
) -> sqlite3.Row | None:
    return db.execute(
        """
        SELECT access.status, access.requested_by
        FROM file_access_requests AS access
        JOIN document_access_owners AS owner ON owner.document_id = access.document_id
        WHERE access.id = ? AND owner.user_id = ?
        """,
        (request_id, owner_id),
    ).fetchone()


def decide_file_access(
    db: sqlite3.Connection, owner_id: str, request_id: int, approved: bool
) -> str:
    status = "approved" if approved else "rejected"
    decided = db.execute(
        """
        UPDATE file_access_requests
        SET status = ?, decided_by = ?, decided_at = CURRENT_TIMESTAMP
        WHERE id = ? AND status = 'pending' AND requested_by <> ?
          AND EXISTS (
              SELECT 1 FROM document_access_owners AS owner
              WHERE owner.document_id = file_access_requests.document_id AND owner.user_id = ?
          )
        """,
        (status, owner_id, request_id, owner_id, owner_id),
    )
    if decided.rowcount:
        audit(db, owner_id, f"file_access.{status}", str(request_id))
    return status


def revoke_file_access(db: sqlite3.Connection, owner_id: str, request_id: int) -> None:
    revoked = db.execute(
        """
        UPDATE file_access_requests
        SET status = 'revoked', revoked_by = ?, revoked_at = CURRENT_TIMESTAMP
        WHERE id = ? AND status = 'approved'
          AND EXISTS (
              SELECT 1 FROM document_access_owners AS owner
              WHERE owner.document_id = file_access_requests.document_id AND owner.user_id = ?
          )
        """,
        (owner_id, request_id, owner_id),
    )
    if revoked.rowcount:
        audit(db, owner_id, "file_access.revoked", str(request_id))


def audit(db: sqlite3.Connection, actor_id: str, action: str, target: str) -> None:
    db.execute(
        "INSERT INTO audit_events (actor_id, action, target) VALUES (?, ?, ?)",
        (actor_id, action, target),
    )


def password_hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode(), salt=salt, n=32768, r=8, p=1, maxmem=64 * 1024 * 1024
    )


def verified_password_hash(
    db: sqlite3.Connection, user_id: str, password: str
) -> bytes | None:
    account = db.execute(
        "SELECT salt, password_hash FROM accounts WHERE user_id = ?", (user_id,)
    ).fetchone()
    salt = account["salt"] if account else DUMMY_SALT
    expected = account["password_hash"] if account else bytes(64)
    matches = secrets.compare_digest(password_hash(password, salt), expected)
    return expected if matches and account is not None else None


def password_attempt_key(user_id: str) -> str:
    return "account:" + hashlib.sha256(user_id.casefold().encode()).hexdigest()


def reserve_password_attempt(db: sqlite3.Connection, user_id: str, address: str) -> int:
    """Reserve an attempt before hashing. Return a retry delay when throttled."""
    now = int(time.time())
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM password_attempts WHERE expires_at <= ?", (now,))
        limits = (
            ("address:" + address, ADDRESS_ATTEMPT_LIMIT),
            (password_attempt_key(user_id), ACCOUNT_ATTEMPT_LIMIT),
        )
        retry_after = 0
        for key, limit in limits:
            counter = db.execute(
                "SELECT attempts, expires_at FROM password_attempts WHERE key = ?", (key,)
            ).fetchone()
            if counter is not None and counter["attempts"] >= limit:
                retry_after = max(retry_after, counter["expires_at"] - now)
        if retry_after:
            return retry_after
        db.executemany(
            """
            INSERT INTO password_attempts (key, attempts, expires_at) VALUES (?, 1, ?)
            ON CONFLICT (key) DO UPDATE SET attempts = attempts + 1
            """,
            [(key, now + PASSWORD_ATTEMPT_WINDOW) for key, _ in limits],
        )
    return 0


def session_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def create_session(db: sqlite3.Connection, user_id: str, verified_hash: bytes) -> str | None:
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    with db:
        db.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        session = db.execute(
            """
            INSERT INTO sessions (token_hash, user_id, expires_at)
            SELECT ?, user_id, ? FROM accounts WHERE user_id = ? AND password_hash = ?
            """,
            (session_hash(token), now + SESSION_SECONDS, user_id, verified_hash),
        )
        if not session.rowcount:
            return None
        db.execute("DELETE FROM password_attempts WHERE key = ?", (password_attempt_key(user_id),))
    return token


def change_password(
    db: sqlite3.Connection, user_id: str, verified_hash: bytes, new_password: str
) -> bool:
    salt = secrets.token_bytes(16)
    new_hash = password_hash(new_password, salt)
    with db:
        updated = db.execute(
            """
            UPDATE accounts SET salt = ?, password_hash = ?
            WHERE user_id = ? AND password_hash = ?
            """,
            (salt, new_hash, user_id, verified_hash),
        )
        if not updated.rowcount:
            return False
        db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        db.execute("DELETE FROM password_attempts WHERE key = ?", (password_attempt_key(user_id),))
        audit(db, user_id, "account.password_changed", user_id)
    return True


def session_user(db: sqlite3.Connection, token: str) -> sqlite3.Row | None:
    return db.execute(
        """
        SELECT accounts.user_id, accounts.is_admin
        FROM sessions JOIN accounts USING (user_id)
        WHERE sessions.token_hash = ? AND sessions.expires_at > ?
        """,
        (session_hash(token), int(time.time())),
    ).fetchone()


def protect_file(path: Path, document_id: str, owner_id: str) -> None:
    """Set the file restriction and add an approval owner from a local operator command."""
    if not path.is_file():
        raise ValueError("Database not found. Set up the demo first.")
    with closing(connect(path)) as db:
        initialize_database(db)
        with db:
            db.execute("BEGIN IMMEDIATE")
            document = db.execute("UPDATE documents SET restricted = 1 WHERE id = ?", (document_id,))
            if not document.rowcount:
                raise ValueError("Document not found.")
            if not db.execute("SELECT 1 FROM accounts WHERE user_id = ?", (owner_id,)).fetchone():
                raise ValueError("Approval owner account not found.")
            db.execute(
                "INSERT OR IGNORE INTO document_access_owners (document_id, user_id) VALUES (?, ?)",
                (document_id, owner_id),
            )


def seed_demo(path: Path) -> dict[str, str]:
    """Add local identities and sample records without resetting existing accounts."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(path)) as db:
        initialize_database(db)
        credentials = {}
        with db:
            db.execute("BEGIN IMMEDIATE")
            accounts = (("admin", True), ("employee", False),
                        ("finance_manager", False), ("payroll_owner", False))
            for user_id, is_admin in accounts:
                if db.execute("SELECT 1 FROM accounts WHERE user_id = ?", (user_id,)).fetchone():
                    continue
                password = secrets.token_urlsafe(24)
                salt = secrets.token_bytes(16)
                db.execute("INSERT OR IGNORE INTO users (id) VALUES (?)", (user_id,))
                db.execute(
                    "INSERT INTO accounts VALUES (?, ?, ?, ?)",
                    (user_id, salt, password_hash(password, salt), is_admin),
                )
                credentials[user_id] = password
            db.execute("INSERT OR IGNORE INTO folders (id) VALUES ('procurement'), ('finance')")
            db.execute(
                """
                INSERT OR IGNORE INTO documents (id, folder_id, title, version, content, restricted) VALUES
                    ('procurement-v2', 'procurement', 'Sample procurement procedure', 'v2',
                     'Synthetic example: purchases require two written quotations.', 0),
                    ('finance-v1', 'finance', 'Sample finance report', 'v1',
                     'Synthetic example: there are no real financial records in this fixture.', 0)
                """
            )
            payroll = db.execute(
                """
                INSERT OR IGNORE INTO documents (id, folder_id, title, version, content, restricted)
                VALUES ('payroll-v1', 'finance', 'Sample payroll summary', 'v1',
                        'Synthetic payroll example. There are no employee salaries in this fixture.', 1)
                """
            )
            if payroll.rowcount:
                db.execute(
                    "INSERT INTO document_access_owners VALUES ('payroll-v1', 'payroll_owner')"
                )
            if "finance_manager" in credentials:
                role = db.execute("SELECT id FROM roles WHERE name = 'Finance Reader'").fetchone()
                role_id = role["id"] if role else create_role(db, "Finance Reader", [READ_DOCUMENTS])
                grant_role(db, "finance_manager", role_id, "finance")
        return credentials
