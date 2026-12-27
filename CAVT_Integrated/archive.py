"""One-time import of the two archive sources and demo assignments."""
import json
import secrets
from pathlib import Path
from contextlib import closing
import cavt_store as store
from ai_search import read_pieces

ROOT = Path(__file__).resolve().parent
PUBLIC = ("DIWAN", "Shared", "Training", "Purchasing", "procurement")


def initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS archive_cards(
        document_id TEXT PRIMARY KEY REFERENCES documents(id), metadata TEXT NOT NULL)""")
    db.execute("CREATE TABLE IF NOT EXISTS imports (name TEXT PRIMARY KEY)")


def bootstrap(url):
    credentials = store.seed_demo(url)
    with closing(store.connect(url)) as db, db.transaction():
        store.lock_operation(db, "import")
        initialize(db)
        if db.execute("SELECT 1 FROM imports WHERE name='archive-1'").fetchone():
            return credentials
        for uid in ("reviewer", "finance_reviewer"):
            salt = secrets.token_bytes(16)
            password = secrets.token_urlsafe(16)
            db.execute("INSERT INTO users VALUES (%s)", (uid,))
            db.execute("INSERT INTO accounts VALUES (%s,%s,%s,FALSE)",
                       (uid, salt, store.password_hash(password, salt)))
            credentials[uid] = password
        for folder in PUBLIC:
            db.execute("INSERT INTO folders VALUES (%s) ON CONFLICT DO NOTHING", (folder,))
        for name, permission, uid, folders in [
            ("Editor", store.WRITE_DOCUMENTS, "employee", PUBLIC),
            ("Reviewer", store.REVIEW_DOCUMENTS, "reviewer", PUBLIC),
            ("Finance editor", store.WRITE_DOCUMENTS, "finance_manager", ["finance"]),
            ("Finance reviewer", store.REVIEW_DOCUMENTS, "finance_reviewer", ["finance"]),
        ]:
            extra = ([store.EDIT_DOCUMENTS, store.SUBMIT_DOCUMENTS] if permission == store.WRITE_DOCUMENTS
                     else [store.PUBLISH_DOCUMENTS])
            role = store.create_role(db, name, [store.READ_DOCUMENTS, permission, *extra])
            for folder in folders:
                store.grant_role(db, uid, role, folder)
        reader = store.create_role(db, "Archive reader", [store.READ_DOCUMENTS])
        for folder in PUBLIC:
            store.grant_role(db, "finance_manager", reader, folder)
        for meta in sorted((ROOT / "generated").glob("*/metadata.json")):
            for card in json.loads(meta.read_text("utf8")):
                uid = card["id"]
                roles = set(card["allowed_roles"])
                if roles == {"finance"}:
                    folder = "finance"
                elif roles == {"staff","reviewer","finance"}:
                    folder = "DIWAN" if card["source"].upper() == "DIWAN" else "Shared"
                else:
                    raise ValueError(f"Unmapped permissions for {uid}")
                text = "\n\n".join(f"[{loc}]\n{part.strip()}" for loc, part in read_pieces(meta.parent/card["path"]))
                published = card["status"] in ("approved","issued")
                if card["status"] == "superseded":
                    continue  # attached below to the current record's history
                if uid == "D003":
                    db.execute("""INSERT INTO document_versions(document_id,ordinal,version,title,content,status,created_by)
                                  VALUES ('D002',3,'v3',%s,%s,'draft','employee')""",(card["title"],text))
                    continue
                version = "v" + str(card["version"])
                db.execute("""INSERT INTO documents (id,folder_id,title,version,content,published)
                              VALUES (%s,%s,%s,%s,%s,%s)""",
                           (uid,folder,card["title"],version if published else "",text if published else "",published))
                db.execute("INSERT INTO archive_cards VALUES (%s,%s)",(uid,json.dumps(card)))
                if uid == "D002":
                    previous = (meta.parent/"docs/D001.txt").read_text("utf8")
                    db.execute("""INSERT INTO document_versions(document_id, ordinal, version,title,content,status)
                                  VALUES ('D002',1,'v1','How to Buy Equipment (v1)',%s,'approved')""",(previous,))
                db.execute("""INSERT INTO document_versions(document_id,ordinal,version,title,content,status,created_by)
                              VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                           (uid,2 if uid=="D002" else 1,version,card["title"],text,
                            "approved" if published else "draft",
                            None if published else ("finance_manager" if folder=="finance" else "employee")))
        db.execute("INSERT INTO imports VALUES ('archive-1')")
    return credentials


def authorized(db, uid, estimates=False):
    # Snapshot is evaluated again for every question. No global role or index.
    rows = db.execute(f"""SELECT doc.*, card.metadata FROM documents doc
        LEFT JOIN archive_cards card ON doc.id=card.document_id
        WHERE doc.published AND {store.DOCUMENT_ACCESS} ORDER BY doc.id""",
        {"user_id":uid,"permission":store.READ_DOCUMENTS}).fetchall()
    if estimates:
        rows += db.execute(f"""SELECT doc.id, v.version,v.title,v.content,card.metadata,doc.published
          FROM documents doc JOIN document_versions v ON v.document_id=doc.id
          JOIN archive_cards card ON card.document_id=doc.id
          WHERE NOT doc.published AND v.status='draft' AND v.ordinal=1
            AND doc.folder_id='finance' AND {store.visible_work("v")}""",
          {"user_id":uid,"permission":store.READ_DOCUMENTS,
           "workflow_permissions":store.WORKFLOW}).fetchall()
    pieces=[]
    for row in rows:
        card=json.loads(row["metadata"] or "{}")
        imported_version = "v"+str(card.get("version"))
        card.update(id=row["id"], title=row["title"], version=row["version"],
                    status="approved" if row["published"] else "draft", allowed_roles=["authorized"])
        card.setdefault("type","document")
        card.setdefault("case_id",row["id"])
        card.setdefault("date","")
        if not row["published"] and card["type"]!="estimate":
            continue
        if row["version"] != imported_version:
            card.pop("follow_up",None)
        pieces.append({"card":card,"location":row["version"],"text":row["content"]})
    return pieces
