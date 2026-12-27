import json
from contextlib import closing
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch,Mock
from fastapi.testclient import TestClient
import archive
import assistant_service as service
from cavt_api import create_app
import cavt_store as store


class IntegratedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.url="sqlite:///"+cls.tmp.name+"/test.db"
        cls.passwords=archive.bootstrap(cls.url)
        cls.client=cls.enterClassContext(TestClient(create_app(cls.url)))
        cls.auth={}
        for uid,password in cls.passwords.items():
            token=cls.client.post("/auth/login",json=dict(user_id=uid,password=password)).json()["access_token"]
            cls.auth[uid]={"Authorization":"Bearer "+token}

    def ask(self,q,user="employee"):
        r=self.client.post("/api/chat",json={"question":q},headers=self.auth[user])
        self.assertEqual(r.status_code,200)
        return r.json()

    def test_live_permissions(self):
        c=self.client
        self.assertEqual(c.post("/api/chat",json={"question":"D007"}).status_code,401)
        self.assertFalse(self.ask("D007")["sources"])
        self.assertFalse(self.ask("ما هو راتب المدرب؟")["sources"])
        self.assertIn("٦٠٠",self.ask("ما هو راتب المدرب؟","finance_manager")["answer"])
        self.assertFalse(self.ask("D007","admin")["sources"])
        self.assertFalse(self.ask("LAB-001-001-COST")["sources"])
        self.assertIn("2626",self.ask("LAB-001-001-COST","finance_manager")["answer"])
        self.assertFalse(self.ask("payroll-v1")["sources"])
        c.post("/file-access/requests",headers=self.auth["employee"],json={"document_id":"payroll-v1"})
        owner=self.auth["payroll_owner"]
        item=c.get("/file-access/review",headers=owner).json()[0]
        path=f"/file-access/requests/{item['id']}"
        c.post(path+"/decision",headers=owner,json={"decision":"approve"})
        self.assertTrue(self.ask("payroll-v1")["sources"])
        c.delete(path+"/grant",headers=owner)
        self.assertFalse(self.ask("payroll-v1")["sources"])

    def test_queries(self):
        self.assertFalse(self.ask("D003")["sources"])
        self.assertEqual(self.ask("كم عرض سعر نحتاج لشراء جهاز جديد؟")["sources"][0]["id"],"D002")
        self.assertEqual({s["id"] for s in self.ask("Which items need follow-up?")["sources"]},{"D006","D010"})
        self.assertEqual(self.ask("Where should the welding training report be filed?")["sources"][0]["id"],"D009")
        self.assertFalse(self.ask("zyxwvut987")["sources"])
        self.assertEqual(archive.bootstrap(self.url),{})

    def test_cloud_boundary(self):
        mock=Mock()
        mock.responses.create.return_value.output_text="3 price offers [D002]"
        with patch.object(service,"cloud",return_value=True),patch.object(service,"client",return_value=mock):
            self.assertFalse(self.ask("D007")["sources"])
            mock.responses.create.assert_not_called()
            self.assertEqual(self.ask("D002")["mode"],"ai")
            self.assertIn("JOD 500",mock.responses.create.call_args.kwargs["input"])
            mock.responses.create.side_effect=RuntimeError()
            self.assertEqual(self.ask("D002")["mode"],"fallback")

    def test_translation_rechecks_sources(self):
        q="explain it to me in arabic"
        mock=Mock()
        mock.responses.create.return_value.output_text="test"
        def ask(key,version):
            body=dict(question=q,previous=key,priorSources=[dict(id=key,version=version)])
            return self.client.post("/api/chat",json=body,headers=self.auth["employee"]).json()
        with patch.object(service,"cloud",return_value=True),patch.object(service,"client",return_value=mock):
            result=ask("D002","v2")
            self.assertEqual([s["id"] for s in result["sources"]],["D002"])
            prompt=mock.responses.create.call_args.kwargs["input"]
            self.assertIn("JOD 500",prompt)
            self.assertIn(q,prompt)
            self.assertNotIn("LAB-002",prompt)
            self.assertFalse(ask("D007","v1")["sources"])
            self.assertFalse(ask("D002","v3")["sources"])
            mock.responses.create.assert_called_once()

    def test_upload(self):
        c=self.client
        self.assertEqual(c.post("/api/ingest?suffix=.txt",headers=self.auth["reviewer"],content=b"Test").status_code,403)
        for suffix in ["pdf","txt","xlsx","docx"]:
            f=next(Path("generated").rglob("*."+suffix))
            r=c.post("/api/ingest?suffix=."+suffix,headers=self.auth["employee"],content=f.read_bytes())
            self.assertEqual(r.status_code,200)
            self.assertTrue(r.json()["content"])

    def test_archive_retrieval(self):
        with closing(store.connect(self.url)) as db:
            records={role:archive.authorized(db,uid,True) for role,uid in
                     [("reviewer","reviewer"),("staff","employee"),("finance","finance_manager")]}
        errors=[]
        total=0
        for path in Path("generated").glob("*/evaluation/answers.json"):
            for case in json.loads(path.read_text("utf8")):
                total+=1
                q=case["question"]
                results=service.rank(q,records[case["user"]])
                citation=case["citation"]
                if not citation:
                    if results:errors.append(q)
                elif not any(p["card"]["id"]==citation.split()[0] and
                             str(case["expected"]) in service.excerpt(q,p) for p in results[:3]):
                    errors.append(q)
        print(f"Archive checks {total-len(errors)}/{total}",errors[:3],flush=True)
        self.assertFalse(errors)
