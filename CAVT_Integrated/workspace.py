from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Literal
from zipfile import ZipFile
from fastapi import Depends, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
import cavt_store as store
import chat_memory
import assistant_service as assistant
from ai_search import read_pieces
from ocr import extract_image

ROOT=Path(__file__).resolve().parent
LIMIT=8*1024*1024


class Profile(BaseModel):
    model_config={"extra":"forbid","str_strip_whitespace":True}
    display_name: str = Field(max_length=90)
    email: str = Field(max_length=160,pattern=r"^$|^[^@\s]+@[^@\s]+\.[^@\s]+$")
    phone: str = Field(max_length=32)
    department: str = Field(max_length=90)
    job_title: str = Field(max_length=90)


class CitationRef(BaseModel):
    id: str = Field(min_length=1,max_length=100)
    version: str = Field(min_length=1,max_length=80)


class Question(BaseModel):
    question: str = Field(min_length=1,max_length=2000)
    sessionId: str = Field(default="",max_length=100,pattern=r"^[A-Za-z0-9_.-]*$")
    revision: int | None = Field(default=None,ge=0)
    editIndex: int | None = Field(default=None,ge=0)
    priorSources: list[CitationRef] = Field(default_factory=list,max_length=12)
    previous: str | None = Field(default=None,max_length=100)


def extract(data, suffix):
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/("input"+suffix)
        path.write_bytes(data)
        if suffix in {".png",".jpg",".jpeg"}:
            if not assistant.cloud():
                raise HTTPException(422,"Enable cloud OCR to read an image.")
            return extract_image(path,assistant.client())
        if suffix in {".xlsx",".docx"}:
            with ZipFile(path) as z:
                if sum(x.file_size for x in z.infolist())>32*1024*1024:
                    raise HTTPException(413,"Expanded file too large")
        if suffix==".md":
            return data.decode("utf-8-sig")
        return "\n\n".join(part for loc,part in read_pieces(path))


def install(app,get_db,current_user):
    DB=Annotated[object,Depends(get_db)]
    User=Annotated[dict,Depends(current_user)]

    def permissions(db,uid):
        return db.execute("""SELECT DISTINCT folder_id,permission FROM effective_roles
          JOIN role_permissions USING(role_id) WHERE user_id=%s ORDER BY folder_id,permission""",(uid,)).fetchall()

    @app.put("/auth/profile")
    def update_profile(body:Profile,db:DB,user:User):
        uid=user["user_id"]
        with db.transaction():
            db.execute("""INSERT INTO profiles(user_id,display_name,email,phone,department,job_title)
                VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT(user_id) DO UPDATE SET
                display_name=excluded.display_name,email=excluded.email,phone=excluded.phone,
                department=excluded.department,job_title=excluded.job_title""",
                (uid,body.display_name,body.email,body.phone,body.department,body.job_title))
            store.audit(db,uid,"profile.updated",uid)
        return body

    def delegation(db,uid):
        held={}
        for r in permissions(db,uid):
            held.setdefault(r["folder_id"],set()).add(r["permission"])
        folders={k:v for k,v in held.items() if "roles.assign" in v}
        if not folders:
            return None
        roles={}
        for row in db.execute("""SELECT id,name,permission FROM roles
                JOIN role_permissions ON roles.id=role_id ORDER BY id"""):
            item=roles.setdefault(row["id"],dict(id=row["id"],name=row["name"],permissions=[]))
            item["permissions"].append(row["permission"])
        choices=[dict(folder=f,role_id=r["id"],name=r["name"]) for f,perms in folders.items()
                 for r in roles.values() if set(r["permissions"]) <= (perms-{"roles.assign"})]
        users=[r["user_id"] for r in db.execute(
            "SELECT user_id FROM accounts WHERE user_id<>%s ORDER BY user_id",(uid,))]
        return dict(choices=choices,users=users)

    @app.put("/api/delegate/{account}/{role_id}/{folder}")
    def delegate(account:str,role_id:int,folder:str,user:User,db:DB):
        uid=user["user_id"]
        with db.transaction():
            choices=delegation(db,uid)
            if not choices or account not in choices["users"] or not any(
                c["role_id"]==role_id and c["folder"]==folder for c in choices["choices"]
            ):
                raise HTTPException(403,"Role cannot be assigned in this folder")
            if store.grant_role(db,account,role_id,folder):
                store.audit(db,uid,"role.delegated",f"{account}/{role_id}/{folder}")
        return {"status":"assigned"}

    @app.get("/api/workspace")
    def workspace(db:DB,user:User):
        uid=user["user_id"]
        pending=db.execute(f"""SELECT v.id,v.document_id,v.title,v.version,
           CASE WHEN v.status='in_review' AND v.reviewed_by IS NOT NULL THEN 'awaiting_publication'
           ELSE v.status END AS status,doc.folder_id
           FROM document_versions v JOIN documents doc ON doc.id=v.document_id
           WHERE v.status!='approved' AND {store.visible_work("v")}
           ORDER BY v.id DESC""",{"user_id":uid,"permission":store.READ_DOCUMENTS,
                                   "workflow_permissions":store.WORKFLOW}).fetchall()
        requests=db.execute("""SELECT document_id,status FROM file_access_requests
                               WHERE requested_by=%s ORDER BY id DESC""",(uid,)).fetchall()
        def allowed(permission):
            return [r["id"] for r in db.execute(f"""SELECT doc.id FROM documents doc
                WHERE {store.DOCUMENT_MANAGEMENT}""",{"user_id":uid,"permission":store.READ_DOCUMENTS,
                                                    "workflow_permissions":[permission]})]
        profile=db.execute("SELECT display_name,email,phone,department,job_title FROM profiles WHERE user_id=%s",(uid,)).fetchone()
        roles=db.execute("""SELECT name,folder_id FROM roles JOIN effective_roles ON role_id=roles.id
                            WHERE user_id=%s ORDER BY name,folder_id""",(uid,)).fetchall()
        memberships=[r["name"] for r in db.execute("""SELECT d.name FROM departments d
            JOIN department_members m ON m.dept=d.id WHERE m.user_id=%s ORDER BY d.name""",(uid,))]
        return dict(departments=memberships,delegation=delegation(db,uid),editable=allowed(store.EDIT_DOCUMENTS),submittable=allowed(store.SUBMIT_DOCUMENTS),
                    publishable=allowed(store.PUBLISH_DOCUMENTS),permissions=permissions(db,uid),roles=roles,
                    profile=profile or {},pending=pending,requests=requests,cloud=assistant.cloud())

    @app.get("/api/conversations")
    def conversations(db:DB,user:User):
        return chat_memory.public_history(db,user["user_id"])

    @app.patch("/api/conversations/{cid}")
    def update_conversation(cid:str,body:chat_memory.Changes,db:DB,user:User):
        return chat_memory.update(db,user["user_id"],cid,body)

    @app.delete("/api/conversations/{cid}")
    def delete_conversation(cid:str,db:DB,user:User):
        return chat_memory.remove(db,user["user_id"],cid)

    @app.post("/api/chat")
    def chat(body:Question,db:DB,user:User):
        if not body.question.strip():
            raise HTTPException(422,"Enter a question")
        if body.sessionId:
            return chat_memory.send(db,user["user_id"],body)
        return assistant.respond(db,user["user_id"],body.question.strip(),body.previous,
                                 [(ref.id,ref.version) for ref in body.priorSources])

    @app.post("/api/feedback")
    def feedback(vote:Literal["helpful","unhelpful"],db:DB,user:User):
        store.audit(db,user["user_id"],"answer.feedback",vote)
        return {"status":"recorded"}

    @app.post("/api/ingest")
    async def ingest(request:Request,suffix:str,db:DB,user:User):
        folders=[r["folder_id"] for r in permissions(db,user["user_id"]) if r["permission"] in (store.WRITE_DOCUMENTS,store.EDIT_DOCUMENTS)]
        if not folders:
            raise HTTPException(403,"A document editor account is required.")
        if suffix not in {".txt",".md",".pdf",".docx",".xlsx",".png",".jpg",".jpeg"}:
            raise HTTPException(422,"Unsupported file format")
        data=bytearray()
        async for chunk in request.stream():
            if len(data)+len(chunk)>LIMIT:
                raise HTTPException(413,"Maximum upload size is 8 MiB")
            data.extend(chunk)
        try:
            text=await run_in_threadpool(extract,bytes(data),suffix)
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(422,"Could not extract this file. Check the format or OCR settings.")
        if not text.strip() or len(text)>1_000_000 or "\x00" in text:
            raise HTTPException(422,"Expected 1 to 1,000,000 characters of readable text.")
        suggestion=await run_in_threadpool(assistant.filing,text[:6000],folders)
        return {"content":text,**suggestion}

    dist=ROOT/"diwan-frontend"/"dist"
    if dist.is_dir():
        app.mount("/",StaticFiles(directory=dist,html=True),name="diwan")
