"""Independent checks for split workflow, delegation and account boundaries."""
from tempfile import TemporaryDirectory
import unittest
from contextlib import closing
from fastapi.testclient import TestClient
from cavt_api import create_app
import cavt_store as store


class RoleTests(unittest.TestCase):
    def setUp(cls):
        cls.url="sqlite:///"+cls.enterContext(TemporaryDirectory())+"/roles.db"
        cls.passwords=store.seed_demo(cls.url)
        cls.c=cls.enterContext(TestClient(create_app(cls.url)))
        cls.h={}
        for user,pw in cls.passwords.items():
            token=cls.c.post("/auth/login",json={"user_id":user,"password":pw}).json()["access_token"]
            cls.h[user]={"Authorization":"Bearer "+token}
        cls.admin=cls.h["admin"]

    def role(self,name,uid,perms):
        r=self.c.post("/admin/roles",headers=self.admin,json=dict(name=name,permissions=perms))
        self.assertEqual(r.status_code,201)
        role=r.json()["id"]
        self.assertEqual(self.c.put(f"/admin/assignments/{uid}/{role}/procurement",headers=self.admin).status_code,204)
        return role

    def test_split(self):
        c=self.c
        writer=self.h["employee"]
        review=self.h["finance_manager"]
        publisher=self.h["payroll_owner"]
        self.role("Draft creator","employee",["documents.write"])
        self.role("Approver","finance_manager",["documents.review"])
        self.role("Publisher","payroll_owner",["documents.publish"])
        draft=dict(title="Draft",content="Confidential example",version="v1")
        r=c.post("/documents",json=dict(draft,folder_id="procurement"),headers=writer).json()
        path="/documents/"+r["document_id"]
        rev=path+"/versions/"+str(r["id"])
        self.assertEqual(c.post(path+"/versions",json=dict(draft,version="v2"),headers=writer).status_code,404)
        self.assertEqual(c.post(rev+"/submit",headers=writer).status_code,404)
        self.assertEqual(c.get(rev,headers=review).status_code,404)
        self.role("Submitter","employee",["documents.submit"])
        self.assertEqual(c.post(rev+"/submit",headers=writer).status_code,200)
        self.assertNotEqual(c.post(rev+"/publish",headers=publisher).status_code,200)
        r=c.post(rev+"/decision",json=dict(decision="approve"),headers=review)
        self.assertEqual(r.json()["status"],"awaiting_publication")
        self.assertEqual(c.post(rev+"/publish",headers=review).status_code,404)
        self.assertEqual(c.get(rev,headers=publisher).json()["status"],"awaiting_publication")
        self.assertEqual(c.post(rev+"/publish",headers=publisher).json()["reviewed_by"],"finance_manager")
        self.assertNotEqual(c.post(rev+"/publish",headers=publisher).status_code,200)
        with closing(store.connect(self.url)) as db:
            self.assertTrue(db.execute("SELECT published FROM documents WHERE id=%s",(path.split("/")[-1],)).fetchone()["published"])

    def test_profile(self):
        p=dict(display_name="Name",phone="",email="a@example.org",department="IT",job_title="Admin")
        h=self.h["employee"]
        self.assertEqual(self.c.put("/auth/profile",json=dict(p,is_admin=True),headers=h).status_code,422)
        self.assertEqual(self.c.put("/auth/profile",json=p,headers=h).status_code,200)
        self.assertEqual(self.c.get("/api/workspace",headers=h).json()["profile"],p)
        self.assertFalse(self.c.get("/auth/me",headers=h).json()["is_admin"])
        self.assertFalse(self.c.get("/api/workspace",headers=self.admin).json()["profile"])

    def test_delegation(self):
        h=self.h["employee"]
        manager=self.role("Coordinator","employee",["roles.assign","documents.read"])
        reader=self.role("Visitor","employee",["documents.read"])
        for uid,role,folder,status in [
                ("employee",reader,"procurement",403),("payroll_owner",manager,"procurement",403),
                ("payroll_owner",reader,"finance",403),("payroll_owner",reader,"procurement",200)]:
            self.assertEqual(self.c.put(f"/api/delegate/{uid}/{role}/{folder}",headers=h).status_code,status)

    def test_upgrade(self):
        h=self.h["employee"]
        r="/admin/accounts/employee/rank?level=admin"
        self.assertEqual(self.c.put(r,headers=h).status_code,403)
        self.assertEqual(self.c.put("/admin/accounts/admin/rank?level=member",headers=self.admin).status_code,403)
        self.assertEqual(self.c.put(r,headers=self.admin).status_code,200)
        self.assertEqual(self.c.get("/auth/me",headers=h).status_code,401)
        self.assertEqual(self.c.put(r.replace("level=admin","level=member"),headers=self.admin).status_code,200)

