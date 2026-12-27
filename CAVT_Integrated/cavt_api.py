"""FastAPI entry point for the CAVT access prototype."""

import argparse
import os
from contextlib import asynccontextmanager, closing
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi import Path as PathParameter
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg import Connection, errors
from psycopg.rows import DictRow
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

import cavt_store as store


Identifier = Annotated[str, PathParameter(min_length=1, max_length=100)]
RoleId = Annotated[int, PathParameter(gt=0, le=2**63 - 1)]
FileRequestId = Annotated[int, PathParameter(gt=0, le=2**63 - 1)]
DocumentVersionId = Annotated[int, PathParameter(gt=0, le=2**63 - 1)]
bearer = HTTPBearer(auto_error=False)


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=256)


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=15, max_length=256)


class FileAccessRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1, max_length=100)


class FileAccessDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject"]


class RoleInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    permissions: list[str] = Field(max_length=30)


class DocumentVersionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    content: str = Field(min_length=1, max_length=1_000_000)


class DocumentInput(DocumentVersionInput):
    folder_id: str = Field(min_length=1, max_length=100)


class DocumentDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject"]


def configured_database_url() -> str:
    database_url = os.environ.get("CAVT_DATABASE_URL")
    if not database_url:
        raise RuntimeError("Set CAVT_DATABASE_URL to your PostgreSQL connection URL")
    return database_url


def create_app(database_url: str | None = None, *, schema: str = "public") -> FastAPI:
    def connect():
        return store.connect(database_url or configured_database_url(), schema=schema)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        with closing(connect()) as db:
            store.initialize_database(db)
            from archive import initialize
            initialize(db)
            import chat_memory
            with db.transaction():
                chat_memory.initialize(db)
        yield

    app = FastAPI(title="CAVT access prototype", lifespan=lifespan)

    def get_db():
        with closing(connect()) as db:
            yield db

    Database = Annotated[Connection[DictRow], Depends(get_db)]
    Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]

    def current_user(credentials: Credentials, db: Database) -> DictRow:
        if credentials:
            user = store.session_user(db, credentials.credentials)
            if user is not None:
                return user
        raise HTTPException(401, "Sign in required", headers={"WWW-Authenticate": "Bearer"})

    User = Annotated[DictRow, Depends(current_user)]

    def require_admin(user: User) -> str:
        if not user["is_admin"]:
            raise HTTPException(403, "Access admin required")
        return user["user_id"]

    Admin = Annotated[str, Depends(require_admin)]

    @app.middleware("http")
    async def prevent_shared_caching(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request, _error):
        # Validation errors can contain login credentials from the request body.
        return JSONResponse(status_code=422, content={"detail": "Invalid request"})

    @app.get("/health")
    def health():
        return {"status": "ok"}

    def verify_password(
        db: Connection[DictRow], request: Request, user_id: str, password: str
    ) -> bytes:
        address = request.client.host if request.client else "unknown"
        retry_after = store.reserve_password_attempt(db, user_id, address)
        if retry_after:
            raise HTTPException(
                429, "Too many password attempts", headers={"Retry-After": str(retry_after)}
            )
        verified_hash = store.verified_password_hash(db, user_id, password)
        if verified_hash is None:
            raise HTTPException(401, "Invalid credentials")
        return verified_hash

    @app.post("/auth/login")
    def login(body: Login, request: Request, db: Database):
        verified_hash = verify_password(db, request, body.user_id, body.password)
        token = store.create_session(db, body.user_id, verified_hash)
        if token is None:
            raise HTTPException(401, "Invalid credentials")
        return {
            "access_token": token,
            "token_type": "bearer",
            "expires_in": store.SESSION_SECONDS,
        }

    @app.get("/auth/me")
    def me(user: User):
        return {"user_id": user["user_id"], "is_admin": bool(user["is_admin"])}

    @app.delete("/auth/session", status_code=204)
    def logout(_user: User, credentials: Credentials, db: Database):
        with db.transaction():
            db.execute(
                "DELETE FROM sessions WHERE token_hash = %s",
                (store.session_hash(credentials.credentials),),
            )
        return Response(status_code=204)

    @app.put("/auth/password", status_code=204)
    def update_password(body: PasswordChange, request: Request, user: User, db: Database):
        verified_hash = verify_password(db, request, user["user_id"], body.current_password)
        if body.current_password == body.new_password:
            raise HTTPException(422, "Choose a different password")
        if not store.change_password(db, user["user_id"], verified_hash, body.new_password):
            raise HTTPException(409, "Password changed. Sign in again.")
        return Response(status_code=204)

    @app.put("/admin/accounts/{account}/rank")
    def rank(account: Identifier, level: Literal["admin", "member"], admin: Admin, db: Database):
        if account == admin:
            raise HTTPException(403, "You cannot change your own administrator access")
        with db.transaction():
            store.lock_operation(db, "account-rank")
            current = db.execute("SELECT is_admin FROM accounts WHERE user_id=%s", (admin,)).fetchone()
            if not current["is_admin"]:
                raise HTTPException(403, "Administrator required")
            target = db.execute("SELECT is_admin FROM accounts WHERE user_id=%s", (account,)).fetchone()
            if not target:
                raise HTTPException(404, "Account not found")
            if bool(target["is_admin"]) != (level == "admin"):
                db.execute("UPDATE accounts SET is_admin=%s WHERE user_id=%s", (level=="admin",account))
                db.execute("DELETE FROM sessions WHERE user_id=%s", (account,))
                store.audit(db, admin, "account."+level, account)
        return {"user_id":account,"level":level}

    @app.get("/admin/catalog", dependencies=[Depends(require_admin)])
    def catalog(db: Database):
        return {
            "permissions": [row["name"] for row in db.execute("SELECT name FROM permissions ORDER BY name")],
            "admins": [r["user_id"] for r in db.execute("SELECT user_id FROM accounts WHERE is_admin")],
            "users": [row["id"] for row in db.execute("SELECT id FROM users ORDER BY id")],
            "folders": [row["id"] for row in db.execute("SELECT id FROM folders ORDER BY id")],
        }

    @app.get("/admin/roles", dependencies=[Depends(require_admin)])
    def list_roles(db: Database):
        roles = {}
        for row in db.execute(
            """
            SELECT roles.id, roles.name, role_permissions.permission
            FROM roles LEFT JOIN role_permissions ON role_permissions.role_id = roles.id
            ORDER BY roles.id, role_permissions.permission
            """
        ):
            role = roles.setdefault(row["id"], {"id": row["id"], "name": row["name"], "permissions": []})
            if row["permission"] is not None:
                role["permissions"].append(row["permission"])
        return list(roles.values())

    def permission_names(db: Connection[DictRow], body: RoleInput) -> list[str]:
        permissions = set(body.permissions)
        known = {row["name"] for row in db.execute("SELECT name FROM permissions")}
        if permissions - known:
            raise HTTPException(422, "Unknown permission")
        return sorted(permissions)

    @app.post("/admin/roles", status_code=201)
    def add_role(body: RoleInput, admin: Admin, db: Database):
        permissions = permission_names(db, body)
        try:
            with db.transaction():
                role_id = store.create_role(db, body.name, permissions)
                store.audit(db, admin, "role.created", str(role_id))
        except errors.UniqueViolation as error:
            raise HTTPException(409, "Role name already exists") from error
        return {"id": role_id, "name": body.name, "permissions": permissions}

    @app.put("/admin/roles/{role_id}")
    def update_role(role_id: RoleId, body: RoleInput, admin: Admin, db: Database):
        permissions = permission_names(db, body)
        try:
            with db.transaction():
                updated = db.execute("UPDATE roles SET name = %s WHERE id = %s", (body.name, role_id))
                if not updated.rowcount:
                    raise HTTPException(404, "Role not found")
                store.replace_permissions(db, role_id, permissions)
                store.audit(db, admin, "role.updated", str(role_id))
        except errors.UniqueViolation as error:
            raise HTTPException(409, "Role name already exists") from error
        return {"id": role_id, "name": body.name, "permissions": permissions}

    @app.get("/admin/assignments", dependencies=[Depends(require_admin)])
    def list_assignments(db: Database):
        return [
            dict(row) for row in db.execute(
                "SELECT user_id, role_id, folder_id FROM role_assignments ORDER BY user_id, role_id, folder_id"
            )
        ]

    @app.put("/admin/assignments/{user_id}/{role_id}/{folder_id}", status_code=204)
    def assign_role(user_id: Identifier, role_id: RoleId, folder_id: Identifier, admin: Admin, db: Database):
        try:
            with db.transaction():
                if store.grant_role(db, user_id, role_id, folder_id):
                    store.audit(db, admin, "role.granted", f"{user_id}/{role_id}/{folder_id}")
        except errors.ForeignKeyViolation as error:
            raise HTTPException(404, "User, role, or folder not found") from error
        return Response(status_code=204)

    @app.delete("/admin/assignments/{user_id}/{role_id}/{folder_id}", status_code=204)
    def remove_assignment(
        user_id: Identifier, role_id: RoleId, folder_id: Identifier, admin: Admin, db: Database
    ):
        with db.transaction():
            if store.revoke_role(db, user_id, role_id, folder_id):
                store.audit(db, admin, "role.revoked", f"{user_id}/{role_id}/{folder_id}")
        return Response(status_code=204)

    @app.get("/admin/audit", dependencies=[Depends(require_admin)])
    def get_audit_events(db: Database):
        return [
            dict(row) for row in db.execute(
                """
                SELECT to_char(occurred_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS') AS occurred_at,
                       actor_id, action, target
                FROM audit_events
                WHERE action NOT LIKE 'file_access.%'
                ORDER BY id DESC
                """
            )
        ]

    @app.post("/file-access/requests", status_code=202)
    def request_file_access(body: FileAccessRequest, user: User, db: Database):
        with db.transaction():
            store.request_file_access(db, user["user_id"], body.document_id)
        return {"status": "received"}

    @app.get("/file-access/review")
    def list_file_access_requests(user: User, db: Database):
        return [dict(row) for row in store.owned_access_requests(db, user["user_id"])]

    @app.post("/file-access/requests/{request_id}/decision")
    def review_file_access(
        request_id: FileRequestId, body: FileAccessDecision, user: User, db: Database
    ):
        owner_id = user["user_id"]
        with db.transaction():
            access = store.owned_access_request(db, owner_id, request_id)
            if access is None:
                raise HTTPException(404, "Access request not found")
            if access["requested_by"] == owner_id:
                raise HTTPException(403, "Another owner must review your request")
            if access["status"] != "pending":
                raise HTTPException(409, "Access request has already been decided")
            status = store.decide_file_access(db, owner_id, request_id, body.decision == "approve")
        return {"id": request_id, "status": status}

    @app.delete("/file-access/requests/{request_id}/grant", status_code=204)
    def revoke_file_access(request_id: FileRequestId, user: User, db: Database):
        owner_id = user["user_id"]
        with db.transaction():
            access = store.owned_access_request(db, owner_id, request_id)
            if access is None:
                raise HTTPException(404, "Access request not found")
            if access["status"] not in {"approved", "revoked"}:
                raise HTTPException(409, "Access request has no active grant")
            if access["status"] == "approved":
                store.revoke_file_access(db, owner_id, request_id)
        return Response(status_code=204)

    @app.get("/documents")
    def documents(user: User, db: Database):
        return [dict(row) for row in store.list_documents(db, user["user_id"])]

    @app.get("/documents/{document_id}")
    def document(document_id: Identifier, user: User, db: Database):
        doc = store.read_document(db, user["user_id"], document_id)
        if doc is None:
            with db.transaction():
                store.audit(db, user["user_id"], "document.unavailable", "document")
            raise HTTPException(404, "Document not found")
        return dict(doc)

    @app.post("/documents", status_code=201)
    def add_document(body: DocumentInput, user: User, db: Database):
        with db.transaction():
            if not store.folder_permission(db, user["user_id"], body.folder_id, store.WRITE_DOCUMENTS):
                raise HTTPException(403, "Document creation requires write permission for the folder")
            document_id = store.create_document(db, body.folder_id, body.title)
            revision = store.add_document_version(
                db, document_id, user["user_id"], body.version, body.title, body.content
            )
        return dict(revision)

    def present(row):
        if row["status"]=="in_review" and row["reviewed_by"]:
            return dict(row,status="awaiting_publication")
        return dict(row)

    @app.get("/documents/{document_id}/versions")
    def versions(document_id: Identifier, user: User, db: Database):
        revisions = store.document_versions(db, user["user_id"], document_id)
        if not revisions:
            raise HTTPException(404, "Document not found")
        return [present(revision) for revision in revisions]

    @app.get("/documents/{document_id}/versions/{version_id}")
    def version(document_id: Identifier, version_id: DocumentVersionId, user: User, db: Database):
        revision = store.document_version(db, user["user_id"], document_id, version_id)
        if revision is None:
            raise HTTPException(404, "Document version not found")
        return present(revision)

    @app.post("/documents/{document_id}/versions", status_code=201)
    def add_version(document_id: Identifier, body: DocumentVersionInput, user: User, db: Database):
        try:
            with db.transaction():
                if store.managed_document(db, user["user_id"], document_id, store.EDIT_DOCUMENTS) is None:
                    raise HTTPException(404, "Document not found")
                revision = store.add_document_version(
                    db, document_id, user["user_id"], body.version, body.title, body.content
                )
        except errors.UniqueViolation as error:
            raise HTTPException(409, "Version label already exists for this document") from error
        return dict(revision)

    def workflow_version(
        db: Connection[DictRow], user_id: str, document_id: str, version_id: int, permission: str
    ) -> DictRow:
        if store.managed_document(db, user_id, document_id, permission) is None:
            raise HTTPException(404, "Document version not found")
        revision = store.document_version(db, user_id, document_id, version_id)
        # A retry by the original reviewer is a conflict even if the job no
        # longer grants visibility after publication. Do not return its contents.
        if revision is None and permission == store.REVIEW_DOCUMENTS and db.execute(
            "SELECT 1 FROM document_versions WHERE id=%s AND document_id=%s AND reviewed_by=%s",
            (version_id,document_id,user_id),
        ).fetchone():
            raise HTTPException(409, "Revision already reviewed")
        if revision is None:
            raise HTTPException(404, "Document version not found")
        return revision

    @app.post("/documents/{document_id}/versions/{version_id}/submit")
    def submit_version(document_id: Identifier, version_id: DocumentVersionId, user: User, db: Database):
        with db.transaction():
            revision = workflow_version(db, user["user_id"], document_id, version_id, store.SUBMIT_DOCUMENTS)
            if revision["status"] != "draft":
                raise HTTPException(409, "Only a draft can be submitted for review")
            revision = store.submit_document_version(db, user["user_id"], version_id)
        return dict(revision)

    @app.get("/document-reviews")
    def document_reviews(user: User, db: Database):
        return [dict(revision) for revision in store.pending_document_reviews(db, user["user_id"])]

    @app.post("/documents/{document_id}/versions/{version_id}/decision")
    def decide_version(
        document_id: Identifier, version_id: DocumentVersionId,
        body: DocumentDecision, user: User, db: Database,
    ):
        with db.transaction():
            revision = workflow_version(db, user["user_id"], document_id, version_id, store.REVIEW_DOCUMENTS)
            if revision["created_by"] == user["user_id"]:
                raise HTTPException(403, "Another reviewer must review your revision")
            if revision["status"] != "in_review" or revision["reviewed_by"] is not None:
                raise HTTPException(409, "Only a submitted revision can be reviewed")
            if body.decision == "approve" and db.execute(
                """
                SELECT 1 FROM document_versions
                WHERE document_id = %s AND status = 'approved' AND ordinal > %s
                """,
                (document_id, revision["ordinal"]),
            ).fetchone():
                raise HTTPException(409, "A newer revision has already been approved")
            if body.decision == "approve" and not store.managed_document(
                db, user["user_id"], document_id, store.PUBLISH_DOCUMENTS
            ):
                revision = db.execute("""UPDATE document_versions
                    SET reviewed_by=%s, reviewed_at=CURRENT_TIMESTAMP WHERE id=%s RETURNING *""",
                    (user["user_id"], version_id)).fetchone()
                store.audit(db, user["user_id"], "document.review_passed", str(version_id))
                return dict(revision, status="awaiting_publication")
            revision = store.decide_document_version(db, user["user_id"], version_id, body.decision == "approve")
            if body.decision == "approve":
                store.audit(db,user["user_id"],"document.published",str(version_id))
        return dict(revision)

    @app.post("/documents/{document_id}/versions/{version_id}/publish")
    def publish(document_id: Identifier, version_id: DocumentVersionId, user: User, db: Database):
        with db.transaction():
            uid=user["user_id"]
            rev=workflow_version(db,uid,document_id,version_id,store.PUBLISH_DOCUMENTS)
            if rev["status"] != "in_review" or not rev["reviewed_by"]:
                raise HTTPException(409,"Independent approval required")
            if db.execute("""SELECT 1 FROM document_versions
                    WHERE document_id=%s AND status='approved' AND ordinal>%s""",
                    (document_id,rev["ordinal"])).fetchone():
                raise HTTPException(409,"A newer revision is already published")
            revision=store.decide_document_version(db,uid,version_id,True)
            store.audit(db,uid,"document.published",str(version_id))
        return dict(revision)

    import organization
    organization.install(app,get_db,require_admin)
    from workspace import install
    install(app, get_db, current_user)
    return app


app = create_app()


def main() -> None:
    parser = argparse.ArgumentParser(description="Local operator commands for CAVT.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init-demo", help="Add the demo accounts and sample records.")
    protect = commands.add_parser("protect-file", help="Restrict a file and add an approval owner.")
    protect.add_argument("document_id")
    protect.add_argument("--owner", required=True)
    args = parser.parse_args()
    try:
        database_url = configured_database_url()
    except RuntimeError as error:
        parser.exit(1, f"{error}\n")
    if args.command == "protect-file":
        try:
            store.protect_file(database_url, args.document_id, args.owner)
        except ValueError as error:
            parser.exit(1, f"{error}\n")
        print("File restriction and approval owner saved.")
        return
    credentials = store.seed_demo(database_url)
    if not credentials:
        print("All demo accounts already exist. Existing passwords were kept.")
        return
    print("Save these generated demo passwords. They are shown only during setup.")
    for user, password in credentials.items():
        print(f"{user}: {password}")


if __name__ == "__main__":
    main()
