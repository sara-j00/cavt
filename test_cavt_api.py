import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from uuid import uuid4

from fastapi.testclient import TestClient
from psycopg import sql

import cavt_store as store
from cavt_api import create_app


class AccessApiTests(unittest.TestCase):
    def setUp(self):
        self.database_url = os.environ.get("CAVT_TEST_DATABASE_URL")
        if not self.database_url:
            self.skipTest("Set CAVT_TEST_DATABASE_URL to a PostgreSQL test database")
        self.schema = f"cavt_test_{uuid4().hex}"
        with closing(store.connect(self.database_url)) as db:
            db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(self.schema)))
        self.addCleanup(self.drop_schema)
        self.passwords = store.seed_demo(self.database_url, schema=self.schema)
        self.client = self.enterContext(
            TestClient(create_app(self.database_url, schema=self.schema))
        )
        self.admin = self.login("admin")
        self.employee = self.login("employee")

    def drop_schema(self):
        with closing(store.connect(self.database_url)) as db:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(self.schema)))

    def connect(self):
        return store.connect(self.database_url, schema=self.schema)

    def login(self, user):
        response = self.client.post(
            "/auth/login", json={"user_id": user, "password": self.passwords[user]}
        )
        self.assertEqual(response.status_code, 200)
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    def create_reader(self):
        response = self.client.post(
            "/admin/roles",
            headers=self.admin,
            json={"name": "Custom procurement reader", "permissions": [store.READ_DOCUMENTS]},
        )
        self.assertEqual(response.status_code, 201)
        return response.json()["id"]

    def test_document_access_follows_grants_and_revocations(self):
        procurement = "/documents/procurement-v2"
        finance = "/documents/finance-v1"
        role_id = self.create_reader()
        assignment = f"/admin/assignments/employee/{role_id}/procurement"

        self.assertEqual(self.client.get("/documents").status_code, 401)
        self.assertEqual(self.client.get("/documents", headers=self.employee).json(), [])
        denied = self.client.get(procurement, headers=self.employee)
        missing = self.client.get("/documents/missing", headers=self.employee)
        self.assertEqual((denied.status_code, denied.json()), (missing.status_code, missing.json()))
        self.assertEqual(denied.status_code, 404)
        self.assertEqual(self.client.get(procurement, headers=self.admin).status_code, 404)
        self.assertEqual(self.client.put(assignment, headers=self.employee).status_code, 403)

        self.assertEqual(self.client.put(assignment, headers=self.admin).status_code, 204)
        self.assertEqual(self.client.put(assignment, headers=self.admin).status_code, 204)
        listed = self.client.get("/documents", headers=self.employee).json()
        self.assertEqual([record["id"] for record in listed], ["procurement-v2"])
        self.assertNotIn("content", listed[0])
        doc = self.client.get(procurement, headers=self.employee)
        self.assertEqual(doc.status_code, 200)
        self.assertIn("two written quotations", doc.json()["content"])
        self.assertEqual(doc.headers["Cache-Control"], "no-store")
        self.assertEqual(self.client.get(finance, headers=self.employee).status_code, 404)

        self.assertEqual(self.client.delete(assignment, headers=self.admin).status_code, 204)
        self.assertEqual(self.client.get(procurement, headers=self.employee).status_code, 404)
        self.assertEqual(self.client.get("/documents", headers=self.employee).json(), [])
        events = self.client.get("/admin/audit", headers=self.admin).json()
        actions = [event["action"] for event in events]
        self.assertEqual(actions.count("role.granted"), 1)
        self.assertEqual(actions.count("role.revoked"), 1)
        self.assertIn("document.unavailable", actions)

    def test_role_permissions_are_persistent_and_editable(self):
        role_id = self.create_reader()
        assignment = f"/admin/assignments/employee/{role_id}/procurement"
        self.assertEqual(self.client.put(assignment, headers=self.admin).status_code, 204)
        with TestClient(create_app(self.database_url, schema=self.schema)) as second_app:
            self.assertEqual(second_app.get("/documents/procurement-v2", headers=self.employee).status_code, 200)
        updated = self.client.put(
            f"/admin/roles/{role_id}", headers=self.admin,
            json={"name": "Procurement trainee", "permissions": []},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(self.client.get("/documents/procurement-v2", headers=self.employee).status_code, 404)

    def test_admin_routes_require_an_admin_and_known_permissions(self):
        data = {"name": "A new role", "permissions": [store.READ_DOCUMENTS]}
        original_roles = self.client.get("/admin/roles", headers=self.admin).json()
        self.assertEqual(self.client.post("/admin/roles", json=data).status_code, 401)
        self.assertEqual(self.client.post("/admin/roles", headers=self.employee, json=data).status_code, 403)
        self.assertEqual(self.client.get("/admin/catalog", headers=self.employee).status_code, 403)
        self.assertEqual(self.client.get("/admin/audit", headers=self.employee).status_code, 403)
        response = self.client.post(
            "/admin/roles", headers=self.admin,
            json={"name": "Unexpected role", "permissions": ["admin.escalate"]},
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.client.get("/admin/roles", headers=self.admin).json(), original_roles)

    def test_login_validation_and_session_revocation(self):
        password = "secret" * 60
        invalid = self.client.post("/auth/login", json={"user_id": "employee", "password": password})
        self.assertEqual(invalid.status_code, 422)
        self.assertNotIn(password, invalid.text)
        self.assertEqual(self.client.get("/auth/me", headers=self.employee).json()["user_id"], "employee")
        self.assertEqual(self.client.delete("/auth/session", headers=self.employee).status_code, 204)
        self.assertEqual(self.client.get("/documents", headers=self.employee).status_code, 401)

    def test_expired_sessions_are_rejected(self):
        token = self.employee["Authorization"].removeprefix("Bearer ")
        with closing(self.connect()) as db, db.transaction():
            db.execute(
                "UPDATE sessions SET expires_at = 0 WHERE token_hash = %s",
                (store.session_hash(token),),
            )
        self.assertEqual(self.client.get("/auth/me", headers=self.employee).status_code, 401)

    def test_payroll_requires_an_independent_file_approval(self):
        finance_manager = self.login("finance_manager")
        owner = self.login("payroll_owner")
        payroll = "/documents/payroll-v1"
        request_body = {"document_id": "payroll-v1"}
        self.assertEqual(self.client.get("/documents/finance-v1", headers=finance_manager).status_code, 200)
        self.assertEqual(self.client.get(payroll, headers=finance_manager).status_code, 404)
        before = self.client.get("/documents", headers=finance_manager).json()
        self.assertEqual([doc["id"] for doc in before], ["finance-v1"])

        reader = self.create_reader()
        self.assertEqual(
            self.client.put(f"/admin/assignments/admin/{reader}/finance", headers=self.admin).status_code,
            204,
        )
        self.assertEqual(self.client.get("/documents/finance-v1", headers=self.admin).status_code, 200)
        self.assertEqual(self.client.get(payroll, headers=self.admin).status_code, 404)
        for headers in (finance_manager, finance_manager, self.admin):
            response = self.client.post("/file-access/requests", headers=headers, json=request_body)
            self.assertEqual((response.status_code, response.json()), (202, {"status": "received"}))
        unknown = self.client.post(
            "/file-access/requests", headers=self.admin, json={"document_id": "unknown"}
        )
        self.assertEqual((unknown.status_code, unknown.json()), (202, {"status": "received"}))
        self.assertEqual(self.client.get("/file-access/review", headers=self.admin).json(), [])
        queue = self.client.get("/file-access/review", headers=owner).json()
        self.assertEqual(len(queue), 2)
        ids = {row["requested_by"]: row["id"] for row in queue}
        for request_id in ids.values():
            result = self.client.post(
                f"/file-access/requests/{request_id}/decision",
                headers=self.admin, json={"decision": "approve"},
            )
            self.assertEqual(result.status_code, 404)

        manager_request = f"/file-access/requests/{ids['finance_manager']}"
        def approve(_):
            return self.client.post(
                f"{manager_request}/decision", headers=owner, json={"decision": "approve"}
            )

        with ThreadPoolExecutor(max_workers=2) as executor:
            decisions = list(executor.map(approve, range(2)))
        self.assertEqual(sorted(response.status_code for response in decisions), [200, 409])
        self.assertEqual(
            next(response for response in decisions if response.status_code == 200).json()["status"],
            "approved",
        )
        self.assertEqual(self.client.get(payroll, headers=finance_manager).status_code, 200)
        self.assertEqual(self.client.get(payroll, headers=self.admin).status_code, 404)
        self.assertEqual(self.client.delete(f"{manager_request}/grant", headers=owner).status_code, 204)
        self.assertEqual(self.client.get(payroll, headers=finance_manager).status_code, 404)
        self.assertEqual(self.client.get("/documents/finance-v1", headers=finance_manager).status_code, 200)
        with closing(self.connect()) as db:
            actions = {row["action"] for row in db.execute("SELECT action FROM audit_events")}
        self.assertTrue({"file_access.requested", "file_access.approved", "file_access.revoked"} <= actions)

    def test_file_owner_cannot_approve_their_own_request(self):
        with closing(self.connect()) as db, db.transaction():
            db.execute("INSERT INTO document_access_owners VALUES ('payroll-v1', 'employee')")
        self.client.post(
            "/file-access/requests", headers=self.employee, json={"document_id": "payroll-v1"}
        )
        request_id = self.client.get("/file-access/review", headers=self.employee).json()[0]["id"]
        decision = f"/file-access/requests/{request_id}/decision"
        self.assertEqual(
            self.client.post(decision, headers=self.employee, json={"decision": "approve"}).status_code,
            403,
        )
        self.assertEqual(self.client.get("/documents/payroll-v1", headers=self.employee).status_code, 404)
        owner = self.login("payroll_owner")
        self.assertEqual(
            self.client.post(decision, headers=owner, json={"decision": "approve"}).status_code, 200
        )
        self.assertEqual(self.client.get("/documents/payroll-v1", headers=self.employee).status_code, 200)
        self.assertEqual(self.client.get("/documents/finance-v1", headers=self.employee).status_code, 404)

    def test_password_change_revokes_all_sessions_and_rejects_old_password(self):
        second_session = self.login("employee")
        old_password = self.passwords["employee"]
        new_password = "a long synthetic test passphrase"
        change = {"current_password": old_password, "new_password": new_password}
        self.assertEqual(
            self.client.put("/auth/password", headers=self.employee,
                            json={**change, "new_password": "short"}).status_code, 422
        )
        self.assertEqual(
            self.client.put("/auth/password", headers=self.employee,
                            json={**change, "current_password": "wrong"}).status_code, 401
        )
        self.assertEqual(
            self.client.put("/auth/password", headers=self.employee, json=change).status_code, 204
        )
        for headers in (self.employee, second_session):
            self.assertEqual(self.client.get("/auth/me", headers=headers).status_code, 401)
        self.assertEqual(
            self.client.post("/auth/login", json={"user_id": "employee", "password": old_password}).status_code,
            401,
        )
        self.passwords["employee"] = new_password
        replacement = self.login("employee")
        self.assertEqual(self.client.get("/auth/me", headers=replacement).status_code, 200)

    def test_login_is_throttled_per_account(self):
        for _ in range(store.ACCOUNT_ATTEMPT_LIMIT):
            attempted = self.client.post(
                "/auth/login", json={"user_id": "employee", "password": "incorrect"}
            )
            self.assertEqual(attempted.status_code, 401)
        throttled = self.client.post(
            "/auth/login", json={"user_id": "employee", "password": self.passwords["employee"]}
        )
        self.assertEqual(throttled.status_code, 429)
        self.assertGreater(int(throttled.headers["Retry-After"]), 0)
        self.login("finance_manager")

    def test_existing_demo_accounts_are_preserved_when_setup_runs_again(self):
        self.assertEqual(store.seed_demo(self.database_url, schema=self.schema), {})
        self.login("employee")

    def test_pgvector_is_available_in_the_application_database(self):
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT '[1,2,3]'::vector <-> '[1,2,4]'::vector AS distance"
            ).fetchone()
        self.assertEqual(row["distance"], 1.0)
        finance = self.login("finance_manager")
        self.assertEqual(self.client.get("/documents/finance-v1", headers=finance).status_code, 200)

    def test_trusted_operator_can_protect_an_existing_file(self):
        manager = self.login("finance_manager")
        path = "/documents/finance-v1"
        self.assertEqual(self.client.get(path, headers=manager).status_code, 200)
        with self.assertRaisesRegex(ValueError, "Approval owner account not found"):
            store.protect_file(self.database_url, "finance-v1", "missing-user", schema=self.schema)
        self.assertEqual(self.client.get(path, headers=manager).status_code, 200)
        store.protect_file(self.database_url, "finance-v1", "payroll_owner", schema=self.schema)
        self.assertEqual(self.client.get(path, headers=manager).status_code, 404)
        self.client.post(
            "/file-access/requests", headers=manager, json={"document_id": "finance-v1"}
        )
        owner = self.login("payroll_owner")
        request = self.client.get("/file-access/review", headers=owner).json()[0]
        endpoint = f"/file-access/requests/{request['id']}/decision"
        self.assertEqual(self.client.post(endpoint, headers=owner, json={"decision": "reject"}).json()["status"], "rejected")
        self.assertEqual(self.client.get(path, headers=manager).status_code, 404)


if __name__ == "__main__":
    unittest.main()
