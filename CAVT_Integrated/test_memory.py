"""Transcript persistence, context, ownership, and permission regression checks."""
import tempfile
import unittest
from contextlib import closing
from unittest.mock import patch,Mock
from fastapi.testclient import TestClient
from cavt_api import create_app
import cavt_store as store
import assistant_service as assistant
import archive


class ChatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.url="sqlite:///"+cls.enterClassContext(tempfile.TemporaryDirectory())+"/history.db"
        cls.passwords=archive.bootstrap(cls.url)
        cls.c=cls.enterClassContext(TestClient(create_app(cls.url)))
        cls.h={uid:cls.login(cls.c,uid) for uid in ("employee","admin","payroll_owner")}

    @classmethod
    def login(cls,c,uid):
        res=c.post("/auth/login",json={"user_id":uid,"password":cls.passwords[uid]})
        return {"Authorization":"Bearer "+res.json()["access_token"]}

    def send(self,cid,q,**kwargs):
        r=self.c.post("/api/chat",headers=self.h["employee"],
                      json={"sessionId":cid,"question":q,**kwargs})
        self.assertEqual(r.status_code,200,r.text[:200])
        return r.json()

    def history(self,cid):
        rows=self.c.get("/api/conversations",headers=self.h["employee"]).json()
        return next(c for c in rows if c["id"]==cid)

    def test_persist(self):
        first=self.send("persist","What is the latest approved procedure for buying equipment?")
        self.assertEqual(first["sources"][0]["id"],"D002")
        self.assertEqual(self.c.patch("/api/conversations/persist",headers=self.h["employee"],
                          json=dict(title="Supplies",pinned=True)).status_code,200)
        with TestClient(create_app(self.url)) as client:
            h=self.login(client,"employee")
            rows=client.get("/api/conversations",headers=h).json()
            item=next(r for r in rows if r["id"]=="persist")
            self.assertTrue(item["pinned"])
            self.assertEqual(item["title"],"Supplies")
            r=client.post("/api/chat",headers=h,json=dict(sessionId="persist",
                          question="What if it's exactly 500?",revision=1))
            self.assertEqual(r.json()["sources"][0]["id"],"D002")
        result=self.send("persist","What about the previous version?")
        self.assertEqual([s["version"] for s in result["sources"]],["v2","v1"])
        self.assertIn("1,000",result["answer"])

    def test_no_cross_chat(self):
        self.send("one","D002")
        self.assertFalse(self.send("different","Explain it in Arabic",previous="D002")["sources"])
        other=self.h["admin"]
        self.assertEqual(self.c.get("/api/conversations",headers=other).json(),[])
        path="/api/conversations/one"
        self.assertEqual(self.c.delete(path,headers=other).status_code,404)
        self.assertEqual(self.c.patch(path,headers=other,json={"title":"Other"}).status_code,404)
        self.assertEqual(self.c.post("/api/chat",headers=other,
            json=dict(sessionId="one",question="Explain it")).status_code,404)
        self.assertEqual(self.c.get("/api/conversations").status_code,401)

    def test_edit_delete(self):
        self.send("edit","D002")
        self.send("edit","D008")
        self.send("edit","D009")
        self.send("edit","Explain it in Arabic",editIndex=1,revision=3)
        turns=self.history("edit")["turns"]
        self.assertEqual(len(turns),2)
        self.assertEqual(turns[1]["sources"][0]["id"],"D002")
        h=self.h["employee"]
        self.assertEqual(self.c.post("/api/chat",headers=h,json=dict(sessionId="edit",
            revision=3,question="Conflict")).status_code,409)
        self.assertEqual(self.c.delete("/api/conversations/edit",headers=h).status_code,200)
        with closing(store.connect(self.url)) as db:
            for table in ("messages","message_sources"):
                self.assertFalse(db.execute(f"SELECT * FROM {table} WHERE chat_id='edit'").fetchall())

    def test_revoke(self):
        self.c.post("/file-access/requests",headers=self.h["employee"],json=dict(document_id="payroll-v1"))
        owner=self.h["payroll_owner"]
        rid=self.c.get("/file-access/review",headers=owner).json()[0]["id"]
        path=f"/file-access/requests/{rid}"
        self.c.post(path+"/decision",headers=owner,json=dict(decision="approve"))
        model=Mock()
        with patch.object(assistant,"cloud",return_value=True),patch.object(assistant,"client",return_value=model):
            model.responses.create.return_value.output_text="PRIVATE_PAYROLL"
            self.send("secure","payroll-v1")
            model.responses.create.return_value.output_text="Next response"
            self.send("secure","D002")
            self.assertIn("PRIVATE_PAYROLL",model.responses.create.call_args.kwargs["input"])
            self.c.delete(path+"/grant",headers=owner)
            chat=self.history("secure")
            self.assertEqual([t["status"] for t in chat["turns"]],["hidden","hidden"])
            self.assertNotIn("PRIVATE_PAYROLL",str(chat))
            self.assertNotIn("payroll-v1",str(chat))
            self.send("secure","D008")
            self.assertNotIn("PRIVATE_PAYROLL",model.responses.create.call_args.kwargs["input"])

    def test_digest(self):
        for i in range(9):
            self.send("long",f"D002 step {i}")
        model=Mock()
        model.responses.create.return_value.output_text="Generated"
        with patch.object(assistant,"cloud",return_value=True),patch.object(assistant,"client",return_value=model):
            self.send("long","Explain it in Arabic")
            prompt=model.responses.create.call_args.kwargs["input"]
            self.assertIn('"topic": "D002 step 0"',prompt)
            self.assertIn('"question": "D002 step 8"',prompt)
            self.assertNotIn('"question": "D002 step 0"',prompt)


    def test_lab_clarification(self):
        self.send("lab","When is the response to LAB-001-002-IN due?")
        result=self.send("lab","tell me about lab 10")
        self.assertEqual(result["mode"],"clarify")
        self.assertEqual([c["source"] for c in result["sources"]],["LAB-001-010","LAB-002-010"])
        self.assertIn("panel assembly",self.send("lab","the second one")["answer"])
        self.assertEqual(self.send("lab","مختبر ١٠")["mode"],"clarify")
        self.assertIn("cable testing",self.send("lab","١")["answer"])
        self.assertFalse(self.send("lab","lab 999")["sources"])
        r=self.c.post("/api/chat",headers=self.h["admin"],json=dict(question="lab 10"))
        self.assertFalse(r.json()["sources"])

    def test_lab_subject(self):
        model=Mock()
        model.responses.create.return_value.output_text="تقييم عملي"
        with patch.object(assistant,"cloud",return_value=True),patch.object(assistant,"client",return_value=model):
            self.send("subject","Tell me about LAB-001-002")
            for q in ["okay tell me about lab 3 solar wiring, in arabic","حدثني عن مختبر ٣ للطاقة الشمسية"]:
                result=self.send("subject",q)
                self.assertEqual(result["mode"],"ai")
                self.assertEqual({s["id"][:11] for s in result["sources"]},{"LAB-002-003"})
                prompt=model.responses.create.call_args.kwargs["input"]
                self.assertIn("roof mounting",prompt)
                self.assertNotIn("LAB-001-002",prompt)
                self.assertNotIn("LAB-001-003",prompt)
            self.assertEqual(self.send("subject","Lab 3")["mode"],"clarify")
            result=self.send("subject","industrial wiring")
            self.assertEqual({s["id"][:11] for s in result["sources"]},{"LAB-001-003"})
