"""Administrative directory and effective permissions shared by the API and retrieval."""
from contextlib import contextmanager
import secrets
from typing import Annotated, Literal
from fastapi import Depends, HTTPException
from psycopg import errors
from pydantic import BaseModel, ConfigDict, Field, StringConstraints


def initialize(db,sqlite):
    for statement in (
        "CREATE TABLE IF NOT EXISTS departments(id TEXT PRIMARY KEY,name TEXT NOT NULL)",
        "CREATE UNIQUE INDEX IF NOT EXISTS department_names ON departments(lower(name))",
        """CREATE TABLE IF NOT EXISTS department_members(
             dept TEXT REFERENCES departments(id) ON DELETE CASCADE,
             user_id TEXT REFERENCES accounts(user_id), PRIMARY KEY(dept,user_id))""",
        """CREATE TABLE IF NOT EXISTS department_folders(
             dept TEXT NOT NULL REFERENCES departments(id) ON DELETE CASCADE,
             folder_id TEXT PRIMARY KEY REFERENCES folders(id))""",
        """CREATE TABLE IF NOT EXISTS department_roles(
             dept TEXT REFERENCES departments(id) ON DELETE CASCADE,
             role_id BIGINT REFERENCES roles(id) ON DELETE CASCADE,
             PRIMARY KEY(dept,role_id))""",
        """CREATE TABLE IF NOT EXISTS member_roles(
             dept TEXT NOT NULL, user_id TEXT NOT NULL,
             role_id BIGINT REFERENCES roles(id) ON DELETE CASCADE,
             PRIMARY KEY(dept,user_id,role_id),
             FOREIGN KEY(dept,user_id) REFERENCES department_members(dept,user_id) ON DELETE CASCADE)""",
    ):
        db.execute(statement)
    # A view keeps new folders, new members and revoked access in sync without copying grants.
    prefix="CREATE VIEW IF NOT EXISTS" if sqlite else "CREATE OR REPLACE VIEW"
    db.execute(prefix+""" effective_roles AS
        SELECT user_id,role_id,folder_id FROM role_assignments
        UNION
        SELECT m.user_id,r.role_id,f.folder_id FROM department_members m
          JOIN department_roles r ON r.dept=m.dept JOIN department_folders f ON f.dept=m.dept
        UNION
        SELECT m.user_id,m.role_id,f.folder_id FROM member_roles m
          JOIN department_folders f ON f.dept=m.dept""")


Name=Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=80,pattern=r"^[^/\\\x00-\x1f]+$")]
class Input(BaseModel):
    model_config=ConfigDict(extra="forbid")

class Named(Input):
    name: Name

class Account(Input):
    user_id: str=Field(pattern=r"^[A-Za-z0-9_-][A-Za-z0-9_.-]{0,63}$")
    password: str=Field(min_length=15,max_length=256)

class Move(Input):
    ids: list[Name]=Field(min_length=1,max_length=500)
    folder: Name

class FilePolicy(Input):
    document_id: Name
    restricted: bool
    owners: list[Name]=Field(max_length=100)

class Grant(Input):
    document_id: Name
    user_id: Name


def install(app,get_db,require_admin):
    import cavt_store as store
    DB=Annotated[object,Depends(get_db)]
    Admin=Annotated[str,Depends(require_admin)]

    @contextmanager
    def change(db,actor,action,target):
        try:
            with db.transaction():
                store.lock_operation(db,"directory")
                if not db.execute("SELECT 1 FROM accounts WHERE user_id=%s AND is_admin",(actor,)).fetchone():
                    raise HTTPException(403,"Admin access required")
                yield
                store.audit(db,actor,action,target)
        except errors.UniqueViolation as exc:
            raise HTTPException(409,"That name or assignment already exists") from exc
        except errors.ForeignKeyViolation as exc:
            raise HTTPException(409,"Check the account, department, role and folder, then refresh") from exc

    def require_row(cursor):
        if not cursor.rowcount:
            raise HTTPException(404,"Entry no longer exists. Refresh the list.")

    @app.get("/admin/directory")
    def directory(db:DB,actor:Admin):
        queries={
            "departments":"SELECT id,name FROM departments ORDER BY lower(name)",
            "members":"SELECT * FROM department_members ORDER BY user_id",
            "folders":"SELECT * FROM department_folders ORDER BY folder_id",
            "shared":"SELECT * FROM department_roles ORDER BY role_id",
            "personal":"SELECT * FROM member_roles ORDER BY user_id",
            "effective":"SELECT * FROM effective_roles ORDER BY user_id,folder_id,role_id",
            "owners":"SELECT * FROM document_access_owners ORDER BY user_id",
            "requests":"""SELECT id,document_id,requested_by,status FROM file_access_requests
                            WHERE status IN ('pending','approved') ORDER BY id DESC""",
            # Administration requires identifiers and classifications, never file contents.
            "files":"""SELECT id,folder_id,restricted,published,
                       CASE WHEN restricted THEN NULL ELSE title END AS title FROM documents ORDER BY id""",
        }
        return {key:db.execute(sql).fetchall() for key,sql in queries.items()}

    @app.post("/admin/accounts",status_code=201)
    def account(body:Account,db:DB,actor:Admin):
        salt=secrets.token_bytes(16)
        hashed=store.password_hash(body.password,salt)
        with change(db,actor,"account.created",body.user_id):
            db.execute("INSERT INTO users(id) VALUES(%s)",(body.user_id,))
            db.execute("""INSERT INTO accounts(user_id,salt,password_hash,is_admin)
                          VALUES(%s,%s,%s,FALSE)""",(body.user_id,salt,hashed))
        return {"user_id":body.user_id}

    @app.post("/admin/departments",status_code=201)
    def create_department(body:Named,db:DB,actor:Admin):
        dept=secrets.token_hex(10)
        with change(db,actor,"department.created",body.name):
            db.execute("INSERT INTO departments(id,name) VALUES(%s,%s)",(dept,body.name))
        return {"id":dept,"name":body.name}

    @app.put("/admin/departments/{dept}")
    def rename(dept:str,body:Named,db:DB,actor:Admin):
        with change(db,actor,"department.renamed",dept+"/"+body.name):
            require_row(db.execute("UPDATE departments SET name=%s WHERE id=%s",(body.name,dept)))
        return {"name":body.name}

    @app.delete("/admin/departments/{dept}")
    def delete_department(dept:str,db:DB,actor:Admin):
        with change(db,actor,"department.removed",dept):
            require_row(db.execute("DELETE FROM departments WHERE id=%s",(dept,)))
        return {"removed":dept}

    @app.post("/admin/folders",status_code=201)
    def new_folder(body:Named,db:DB,actor:Admin,dept:str|None=None):
        if body.name in {".",".."}:
            raise HTTPException(422,"Invalid folder name")
        with change(db,actor,"folder.created",body.name):
            if db.execute("SELECT 1 FROM folders WHERE lower(id)=lower(%s)",(body.name,)).fetchone():
                raise HTTPException(409,"Folder already exists")
            db.execute("INSERT INTO folders(id) VALUES(%s)",(body.name,))
            if dept:
                db.execute("INSERT INTO department_folders VALUES(%s,%s)",(dept,body.name))
        return {"id":body.name}

    @app.delete("/admin/roles/{role}")
    def remove_role(role:int,db:DB,actor:Admin):
        with change(db,actor,"role.deleted",str(role)):
            db.execute("DELETE FROM role_assignments WHERE role_id=%s",(role,))
            db.execute("DELETE FROM role_permissions WHERE role_id=%s",(role,))
            require_row(db.execute("DELETE FROM roles WHERE id=%s",(role,)))
        return {"removed":role}

    @app.put("/admin/departments/{dept}/links/{kind}")
    def link(dept:str,kind:Literal["members","folders","shared","personal"],enabled:bool,
             db:DB,actor:Admin,user_id:str="",folder:str="",role:int=0):
        # Identifiers are fixed by the server. Request values are bound separately.
        table,cols,values={
            "members":("department_members",["dept","user_id"],(dept,user_id)),
            "folders":("department_folders",["dept","folder_id"],(dept,folder)),
            "shared":("department_roles",["dept","role_id"],(dept,role)),
            "personal":("member_roles",["dept","user_id","role_id"],(dept,user_id,role)),
        }[kind]
        action="linked" if enabled else "unlinked"
        with change(db,actor,f"department.{kind}.{action}","/".join(map(str,values))):
            if enabled:
                fields=",".join(cols)
                slots=",".join(["%s"]*len(values))
                db.execute(f"INSERT INTO {table}({fields}) VALUES({slots})",values)
            else:
                condition=" AND ".join(f"{c}=%s" for c in cols)
                require_row(db.execute(f"DELETE FROM {table} WHERE {condition}",values))
        return {"enabled":enabled}

    @app.put("/admin/documents/move")
    def move(body:Move,db:DB,actor:Admin):
        ids=sorted(set(body.ids))
        with change(db,actor,"documents.moved",body.folder):
            for key in ids:
                require_row(db.execute("UPDATE documents SET folder_id=%s WHERE id=%s",(body.folder,key)))
                store.audit(db,actor,"document.moved",key+"/"+body.folder)
        return {"moved":len(ids)}

    @app.put("/admin/documents/policy")
    def policy(body:FilePolicy,db:DB,actor:Admin):
        key=body.document_id
        if body.restricted and not body.owners:
            raise HTTPException(422,"Choose an approval owner for restricted files")
        with change(db,actor,"document.policy",key+"/"+str(body.restricted)+"/"+",".join(body.owners)):
            require_row(db.execute("UPDATE documents SET restricted=%s WHERE id=%s",(body.restricted,key)))
            db.execute("DELETE FROM document_access_owners WHERE document_id=%s",(key,))
            for uid in set(body.owners):
                db.execute("INSERT INTO document_access_owners VALUES(%s,%s)",(key,uid))
        return {"id":key}

    @app.post("/admin/file-grants")
    def grant(body:Grant,db:DB,actor:Admin):
        if body.user_id==actor:
            raise HTTPException(403,"Another administrator must grant you individual access")
        with change(db,actor,"document.granted",body.document_id+"/"+body.user_id):
            db.execute("""INSERT INTO file_access_requests(document_id,requested_by,status,decided_by,decided_at)
                          VALUES(%s,%s,'approved',%s,CURRENT_TIMESTAMP)""",
                       (body.document_id,body.user_id,actor))
        return {"status":"approved"}

    @app.put("/admin/requests/{rid}")
    def decide(rid:int,decision:Literal["approve","reject","revoke"],db:DB,actor:Admin):
        with change(db,actor,"document.access_"+decision,str(rid)):
            if decision=="revoke":
                result=db.execute("""UPDATE file_access_requests SET status='revoked',revoked_by=%s,
                           revoked_at=CURRENT_TIMESTAMP WHERE id=%s AND status='approved'""",(actor,rid))
            else:
                result=db.execute("""UPDATE file_access_requests SET status=%s,decided_by=%s,
                          decided_at=CURRENT_TIMESTAMP WHERE id=%s AND status='pending' AND requested_by<>%s""",
                          ("approved" if decision=="approve" else "rejected",actor,rid,actor))
            if not result.rowcount:
                raise HTTPException(409,"A different administrator must decide an active request")
        return {"decision":decision}

