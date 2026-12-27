"""Account-owned transcripts. Permission checks apply to direct and inherited evidence."""
import json
import time

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
import cavt_store as store
import assistant_service as assistant


class Changes(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str | None = Field(default=None, min_length=1, max_length=80)
    pinned: bool | None = None


def initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS conversations(
        id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES accounts(user_id),
        title TEXT NOT NULL, pinned BOOLEAN NOT NULL DEFAULT FALSE,
        revision BIGINT NOT NULL, updated_at BIGINT NOT NULL)""")
    db.execute("""CREATE INDEX IF NOT EXISTS conversations_owner
        ON conversations(owner, updated_at)""")
    db.execute("""CREATE TABLE IF NOT EXISTS messages(
        chat_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
        position INTEGER NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL,
        mode TEXT NOT NULL, created_at BIGINT NOT NULL,
        PRIMARY KEY(chat_id,position))""")
    db.execute("""CREATE TABLE IF NOT EXISTS message_sources(
        chat_id TEXT NOT NULL, position INTEGER NOT NULL, document_id TEXT NOT NULL,
        version TEXT NOT NULL, source_order INTEGER NOT NULL, citation TEXT,
        PRIMARY KEY(chat_id,position,document_id,version),
        FOREIGN KEY(chat_id,position) REFERENCES messages(chat_id,position) ON DELETE CASCADE)""")


def owner_row(db,uid,cid,required=True):
    row=db.execute("SELECT * FROM conversations WHERE owner=%s AND id=%s",(uid,cid)).fetchone()
    if required and not row:
        raise HTTPException(404,"Conversation not found")
    return row


def accessible(db,uid):
    # Read the same version policy as the document viewer, including approved history.
    return {(r["document_id"],r["version"]) for r in db.execute(f"""
        SELECT v.document_id,v.version FROM document_versions v
        JOIN documents doc ON doc.id=v.document_id
        WHERE (v.status='approved' AND {store.DOCUMENT_ACCESS})
           OR (v.status<>'approved' AND {store.visible_work("v")})
    """,{"user_id":uid,"permission":store.READ_DOCUMENTS,"workflow_permissions":store.WORKFLOW})}


def load(db,uid,cid=None):
    """Read messages and evidence together so a concurrent edit cannot detach a guard."""
    sql="""SELECT c.id,c.title,c.pinned,c.revision,m.position,m.question,m.answer,m.mode,
                  s.document_id,s.version,s.citation
           FROM conversations c JOIN messages m ON m.chat_id=c.id
           LEFT JOIN message_sources s ON s.chat_id=c.id AND s.position=m.position
           WHERE c.owner=%s"""
    args=(uid,)
    if cid is not None:
        sql+=" AND c.id=%s"
        args+=(cid,)
    sql+=" ORDER BY c.updated_at DESC,c.id,m.position,s.source_order"
    rows=db.execute(sql,args).fetchall()
    if not rows:
        return []
    allowed=accessible(db,uid)
    chats={}
    for r in rows:
        chat=chats.setdefault(r["id"],dict(id=r["id"],title=r["title"],pinned=bool(r["pinned"]),
                                           revision=r["revision"],turns=[]))
        turns=chat["turns"]
        if len(turns)==r["position"]:
            turns.append(dict(question=r["question"],answer=r["answer"],mode=r["mode"],
                              status="done",sources=[],guards=set()))
        turn=turns[-1]
        if r["document_id"] is None or turn["status"]=="hidden":
            continue
        key=(r["document_id"],r["version"])
        if key not in allowed:
            turns[-1]=dict(question="",answer="",mode="hidden",status="hidden",sources=[],guards=set())
            if r["position"]==0:
                chat["title"]="Private conversation"
        else:
            turn["guards"].add(key)
            if r["citation"]:
                turn["sources"].append(json.loads(r["citation"]))
    return list(chats.values())


def public_history(db,uid):
    chats=load(db,uid)
    for chat in chats:
        for turn in chat["turns"]:
            turn.pop("guards")
    return chats


def context(turns):
    """Bound the prompt and rebuild the digest after edits and access changes."""
    usable=[]
    for t in reversed(turns):
        if t["status"]=="hidden":
            break
        if t["sources"]:
            usable.append(t)
    usable.reverse()
    compact=[]
    guards=set()
    # Short extractive digest, retaining the original topic even in long chats.
    older=usable[:-6]
    if len(older)>12:
        older=older[:1]+older[-11:]
    for t in older:
        compact.append({"topic":t["question"][:150],"key_point":t["answer"][:180],
                        "references":[s["id"] for s in t["sources"][:4]]})
        guards.update(t["guards"])
    recent=[]
    for t in usable[-6:]:
        recent.append({"question":t["question"][:600],"answer":t["answer"][:1200]})
        guards.update(t["guards"])
    return dict(earlier=compact,recent=recent),guards,usable


def conflict():
    raise HTTPException(409,"Conversation changed. Reopen it before sending again.")


def send(db,uid,body):
    cid=body.sessionId
    question=body.question.strip()
    rows=load(db,uid,cid)
    chat=rows[0] if rows else None
    revision=chat["revision"] if chat else 0
    if body.revision is not None and body.revision!=revision:
        conflict()
    if not chat and db.execute("SELECT 1 FROM conversations WHERE id=%s",(cid,)).fetchone():
        raise HTTPException(404,"Conversation not found")
    turns=chat["turns"] if chat else []
    pos=len(turns)
    if body.editIndex is not None:
        pos=body.editIndex
        if pos>=len(turns) or turns[pos]["status"]=="hidden":
            raise HTTPException(404,"Message not found")
        turns=turns[:pos]
    memory,guards,usable=context(turns)
    previous=usable[-1]["sources"] if usable else []
    refs=[(s["id"],s["version"]) for s in previous]
    # Never trust the browser's suggested evidence for a saved chat.
    result=assistant.respond(db,uid,question,refs[0][0] if refs else None,refs,
                             memory=memory,prior_turns=usable)
    # A model answer may repeat information from any of its prompt inputs.
    if result["mode"]!="ai":
        guards=set()
    evidence={(s["id"],s["version"]):json.dumps(s,ensure_ascii=False) for s in result["sources"]}
    for key in sorted(guards):
        evidence.setdefault(key,None)
    # Model calls can be slow. No database write lock is held across a network call.
    with db.transaction():
        store.lock_operation(db,"chat:"+cid)
        if not set(evidence).issubset(accessible(db,uid)):
            conflict()
        now=time.time_ns()
        if chat:
            updated=db.execute("""UPDATE conversations SET revision=revision+1,updated_at=%s
                   WHERE owner=%s AND id=%s AND revision=%s""",(now,uid,cid,revision))
            if not updated.rowcount:
                conflict()
            if body.editIndex is not None:
                db.execute("DELETE FROM messages WHERE chat_id=%s AND position>=%s",(cid,pos))
                if pos==0 and chat["title"]==chat["turns"][0]["question"][:60]:
                    db.execute("UPDATE conversations SET title=%s WHERE id=%s",(question[:60],cid))
        else:
            created=db.execute("""INSERT INTO conversations(id,owner,title,revision,updated_at)
                       VALUES (%s,%s,%s,1,%s) ON CONFLICT DO NOTHING""",(cid,uid,question[:60],now))
            if not created.rowcount:
                conflict()
        db.execute("""INSERT INTO messages(chat_id,position,question,answer,mode,created_at)
                    VALUES (%s,%s,%s,%s,%s,%s)""",(cid,pos,question,result["answer"],result["mode"],now))
        for n,((doc,version),citation) in enumerate(evidence.items()):
            db.execute("""INSERT INTO message_sources(chat_id,position,document_id,version,source_order,citation)
                        VALUES (%s,%s,%s,%s,%s,%s)""",(cid,pos,doc,version,n,citation))
    return dict(result,revision=revision+1)


def update(db,uid,cid,body):
    with db.transaction():
        store.lock_operation(db,"chat:"+cid)
        owner_row(db,uid,cid)
        db.execute("""UPDATE conversations SET title=COALESCE(%s,title),
                      pinned=COALESCE(%s,pinned) WHERE id=%s AND owner=%s""",
                   (body.title,body.pinned,cid,uid))
    return {"status":"saved"}


def remove(db,uid,cid):
    with db.transaction():
        store.lock_operation(db,"chat:"+cid)
        if not db.execute("DELETE FROM conversations WHERE owner=%s AND id=%s",(uid,cid)).rowcount:
            raise HTTPException(404,"Conversation not found")
    return {"status":"deleted"}
