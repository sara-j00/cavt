import tempfile
import unittest
from fastapi.testclient import TestClient
import cavt_store as store
from cavt_api import create_app


class OrganizationTests(unittest.TestCase):
    def setUp(self):
        self.url="sqlite:///"+self.enterContext(tempfile.TemporaryDirectory())+"/org.db"
        pw=store.seed_demo(self.url)
        self.c=self.enterContext(TestClient(create_app(self.url)))
        def login(uid):
            token=self.c.post("/auth/login",json=dict(user_id=uid,password=pw[uid])).json()["access_token"]
            return {"Authorization":"Bearer "+token}
        self.admin=login("admin")
        self.staff=login("employee")

    def call(self,method,path,code=200,**data):
        r=self.c.request(method,"/admin/"+path,headers=self.admin,json=data or None)
        self.assertEqual(r.status_code,code,r.text[:250])
        return r.json() if r.content else None

    def test_scope(self):
        self.assertEqual(self.c.get("/admin/directory",headers=self.staff).status_code,403)
        self.assertEqual(self.c.post("/admin/departments",headers=self.staff,json=dict(name="IT")).status_code,403)
        dept=self.call("POST","departments",201,name="IT")["id"]
        role=self.call("POST","roles",201,name="Office",permissions=["documents.read"])["id"]
        base=f"departments/{dept}/links/"
        self.call("PUT",base+"members?enabled=true&user_id=employee")
        self.call("PUT",base+"folders?enabled=true&folder=procurement")
        self.call("PUT",base+f"shared?enabled=true&role={role}")
        def docs():
            return [d["id"] for d in self.c.get("/documents",headers=self.staff).json()]
        self.assertEqual(docs(),["procurement-v2"])
        self.call("POST","folders?dept="+dept,201,name="New files")
        self.call("PUT","documents/move",ids=["finance-v1"],folder="New files")
        self.assertIn("finance-v1",docs())
        chat=self.c.post("/api/chat",headers=self.staff,json=dict(question="finance-v1",sessionId="test")).json()
        self.assertEqual(chat["sources"][0]["id"],"finance-v1")
        self.call("PUT",base+f"shared?enabled=false&role={role}")
        self.assertFalse(docs())
        self.assertEqual(self.c.get("/api/conversations",headers=self.staff).json()[0]["turns"][0]["status"],"hidden")
        self.call("PUT",base+f"personal?enabled=true&role={role}&user_id=employee")
        self.assertIn("finance-v1",docs())
        self.call("PUT",base+"members?enabled=false&user_id=employee")
        self.assertFalse(docs())
        self.call("PUT",base+"members?enabled=true&user_id=employee")
        self.assertFalse(docs())
        self.call("PUT",base+f"shared?enabled=true&role={role}")
        self.call("PUT",f"assignments/employee/{role}/procurement",204)
        self.call("DELETE","departments/"+dept)
        self.assertEqual(docs(),["procurement-v2"])
        self.call("DELETE","roles/"+str(role))
        self.assertFalse(docs())

    def test_admin_files(self):
        self.call("POST","accounts",201,user_id="sara",password="Temporary passphrase!")
        self.call("POST","accounts",409,user_id="sara",password="Another passphrase!")
        self.call("PUT","documents/policy",document_id="procurement-v2",restricted=True,owners=["payroll_owner"])
        self.call("POST","file-grants",403,user_id="admin",document_id="procurement-v2")
        self.call("POST","file-grants",user_id="employee",document_id="procurement-v2")
        self.assertTrue(self.c.get("/documents",headers=self.staff).json())
        rid=self.call("GET","directory")["requests"][0]["id"]
        self.call("PUT",f"requests/{rid}?decision=revoke")
        self.assertFalse(self.c.get("/documents",headers=self.staff).json())
        self.c.post("/file-access/requests",headers=self.staff,json={"document_id":"procurement-v2"})
        rid=self.call("GET","directory")["requests"][0]["id"]
        self.call("PUT",f"requests/{rid}?decision=approve")
        self.assertTrue(self.c.get("/documents",headers=self.staff).json())
        self.call("PUT","documents/move",404,ids=["finance-v1","zzzzz"],folder="procurement")
        self.assertEqual(next(f for f in self.call("GET","directory")["files"] if f["id"]=="finance-v1")["folder_id"],"finance")

