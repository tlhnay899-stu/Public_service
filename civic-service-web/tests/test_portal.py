"""在临时 SQLite 数据库中验收主要网页流程及写入结果。"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app import booking_store, create_app
from app.database import get_db, write_transaction


PASSWORD = "Local-demo-2026"


class PortalTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.clock = datetime(2026, 11, 29, 8)
        self.config = {
            "TESTING": True,
            "DATABASE": Path(self.temp.name) / "test.sqlite3",
            "SECRET_KEY": "tests-only-key",
            "NOW_PROVIDER": lambda: self.clock,
        }
        self.app = create_app(self.config)
        self.citizen = self.app.test_client()
        self.admin = self.app.test_client()
        result = self.app.test_cli_runner().invoke(
            args=["create-admin", "operator", "--display-name", "大厅管理员"],
            input=f"{PASSWORD}\n{PASSWORD}\n",
        )
        self.assertEqual(result.exit_code, 0, result.output)
        self.admin.get("/login")
        self.assertEqual(self.login(self.admin, "operator").status_code, 302)

    def post(self, client, url, **fields):
        with client.session_transaction() as session:
            fields["csrf_token"] = session.get("_csrf", "")
        return client.post(url, data=fields)

    def register(self, client, username, **changes):
        client.get("/register")
        fields = {
            "username": username,
            "display_name": "预约市民",
            "password": PASSWORD,
            "confirm_password": PASSWORD,
        }
        fields.update(changes)
        return self.post(client, "/register", **fields)

    def login(self, client, username, **changes):
        client.get("/login")
        return self.post(client, "/login", username=username, password=PASSWORD, **changes)

    def sign_in_citizen(self, username="resident"):
        self.assertEqual(self.register(self.citizen, username).status_code, 302)
        self.assertEqual(self.login(self.citizen, username).status_code, 302)

    def booking_request(self, user=None, **changes):
        client = user if user is not None else self.citizen
        fields = {
            "service_id": "registration",
            "visit_date": "2026-11-30",
            "slot": "08:30",
            "contact": "林先生",
            "phone": "13800000000",
            "department": "全科门诊",
            "visitType": "初诊",
        }
        fields.update(changes)
        return self.post(client, "/bookings/new", **fields)

    def start_booking(self):
        self.sign_in_citizen()
        self.assertEqual(self.citizen.get("/bookings/new?service_id=registration").status_code, 200)
        response = self.booking_request()
        self.assertEqual(response.status_code, 302, response.get_data(as_text=True))
        return response.location.rsplit("/", 1)[1]

    def item(self, sql, *params):
        with self.app.app_context():
            return get_db().execute(sql, params).fetchone()

    def test_public_directory_and_announcements(self):
        for url in ("/", "/services", "/notices"):
            response = self.citizen.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertIn("便民服务大厅", response.get_data(as_text=True))
        response = self.citizen.get("/services?q=挂号&category=健康医疗&method=book")
        self.assertIn("门诊预约挂号", response.get_data(as_text=True))
        self.assertNotIn("公交出行查询", response.get_data(as_text=True))
        self.assertEqual(self.citizen.get("/services/registration").status_code, 200)
        self.assertEqual(self.citizen.get("/services/missing").status_code, 404)

    def test_login_permission_csrf_and_duplicate_registration(self):
        response = self.citizen.get("/bookings/new?service_id=registration")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login?next=", response.location)
        self.assertEqual(self.citizen.post("/register", data={"username": "x"}).status_code, 400)
        self.assertEqual(self.register(self.citizen, "resident", role="admin").status_code, 302)
        self.assertEqual(self.register(self.citizen, "RESIDENT").status_code, 422)
        user = self.item("SELECT password_hash, role FROM users WHERE username = ?", "resident")
        self.assertEqual(user["role"], "citizen")
        self.assertNotEqual(user["password_hash"], PASSWORD)
        response = self.login(self.citizen, "resident", next="//example.test")
        self.assertEqual(response.location, "/account")
        self.assertEqual(self.citizen.get("/admin/").status_code, 403)
        self.assertEqual(self.post(self.citizen, "/logout").status_code, 302)
        self.assertEqual(self.citizen.get("/account").status_code, 302)

    def test_complete_booking_review_and_admin_moderation(self):
        number = self.start_booking()
        receipt = f"/bookings/{number}"
        admin_booking = f"/admin/bookings/{number}"
        self.assertIn("待确认", self.citizen.get(receipt).get_data(as_text=True))
        self.assertEqual(self.booking_request().status_code, 422)
        self.assertEqual(self.post(self.citizen, receipt + "/review", rating="5", body="提前评价").status_code, 302)
        self.assertIsNone(self.item("SELECT id FROM reviews LIMIT 1"))
        self.assertEqual(self.admin.get(admin_booking).status_code, 200)
        self.post(self.admin, admin_booking + "/action", action="confirm")
        self.assertIn("已确认", self.citizen.get(receipt).get_data(as_text=True))
        self.post(self.admin, admin_booking + "/action", action="complete")
        self.assertEqual(self.item("SELECT status FROM bookings WHERE number = ?", number)["status"], "已确认")
        self.clock = datetime(2026, 11, 30, 9)
        self.post(self.admin, admin_booking + "/action", action="complete")
        self.assertIn("已完成", self.citizen.get(receipt).get_data(as_text=True))
        self.assertEqual(self.post(self.citizen, receipt + "/review", rating="7", body="无效评分").status_code, 422)
        self.assertEqual(self.post(self.citizen, receipt + "/review", rating="5", body="办理顺畅").status_code, 302)
        self.post(self.citizen, receipt + "/review", rating="3", body="重复提交")
        review = self.item("SELECT id, rating, body, is_visible FROM reviews")
        self.assertEqual(tuple(review)[1:], (5, "办理顺畅", 1))
        url = f"/admin/reviews/{review['id']}"
        self.assertEqual(self.admin.get(url).status_code, 200)
        self.post(self.admin, url + "/visibility", is_visible="0")
        self.assertEqual(self.item("SELECT is_visible FROM reviews")["is_visible"], 0)
        self.assertNotIn("办理顺畅", self.citizen.get("/services/registration").get_data(as_text=True))
        self.post(self.admin, url + "/visibility", is_visible="1")
        self.assertEqual(self.item("SELECT is_visible FROM reviews")["is_visible"], 1)
        self.assertIn("办理顺畅", self.citizen.get("/services/registration").get_data(as_text=True))
        self.assertEqual(self.item("SELECT COUNT(*) FROM booking_events")[0], 3)

    def test_receipt_ownership_cancel_and_restart(self):
        number = self.start_booking()
        other = self.app.test_client()
        self.register(other, "another")
        self.login(other, "another")
        receipt = f"/bookings/{number}"
        self.assertEqual(other.get(receipt).status_code, 404)
        self.assertEqual(self.post(other, receipt + "/cancel").status_code, 404)
        self.assertIn(number, self.citizen.get("/account").get_data(as_text=True))
        self.post(self.citizen, receipt + "/cancel")
        restart = create_app(self.config)
        client = restart.test_client()
        self.assertEqual(self.login(client, "resident").status_code, 302)
        html = client.get(receipt).get_data(as_text=True)
        self.assertIn(number, html)
        self.assertIn("已取消", html)
        self.assertEqual(self.booking_request().status_code, 422)
        accepted = self.booking_request(other)
        self.assertEqual(accepted.status_code, 302, accepted.get_data(as_text=True))

    def test_admin_service_and_announcement_lifecycle(self):
        for url in ("/admin/", "/admin/services", "/admin/users", "/admin/notices", "/admin/bookings", "/admin/reviews"):
            self.assertEqual(self.admin.get(url).status_code, 200, url)
        self.assertEqual(self.admin.get("/admin/services/new").status_code, 200)
        response = self.post(
            self.admin, "/admin/services/new", name="社区开具证明", category="公共事务",
            description="办理社区证明的指南。", location="办事大厅", requirements="身份证", steps="到窗口登记",
        )
        self.assertEqual(response.status_code, 302, response.get_data(as_text=True))
        service_id = self.item("SELECT id FROM services WHERE name = ?", "社区开具证明")["id"]
        self.assertEqual(self.citizen.get(f"/services/{service_id}").status_code, 200)
        self.post(self.admin, f"/admin/services/{service_id}/visibility", is_active="0")
        self.assertEqual(self.citizen.get(f"/services/{service_id}").status_code, 404)
        self.post(self.admin, f"/admin/services/{service_id}/visibility", is_active="1")
        self.assertEqual(self.citizen.get(f"/services/{service_id}").status_code, 200)
        self.assertEqual(self.admin.get("/admin/notices/new").status_code, 200)
        response = self.post(self.admin, "/admin/notices/new", title="办事通知", body="请带好办事材料。", publication="draft")
        self.assertEqual(response.status_code, 302, response.get_data(as_text=True))
        notice = self.item("SELECT id FROM notices WHERE title = ?", "办事通知")["id"]
        self.assertEqual(self.citizen.get(f"/notices/{notice}").status_code, 404)
        self.post(self.admin, f"/admin/notices/{notice}/publication", publication="published")
        self.assertIn("请带好办事材料", self.citizen.get(f"/notices/{notice}").get_data(as_text=True))
        self.post(self.admin, f"/admin/notices/{notice}/publication", publication="draft")
        self.assertEqual(self.citizen.get(f"/notices/{notice}").status_code, 404)

    def test_admin_user_changes_have_immediate_effect(self):
        self.sign_in_citizen()
        user_id = self.item("SELECT id FROM users WHERE username = 'resident'")["id"]
        admin_id = self.item("SELECT id FROM users WHERE username = 'operator'")["id"]
        self.assertEqual(self.admin.get(f"/admin/users/{user_id}/edit").status_code, 200)
        self.post(self.admin, f"/admin/users/{admin_id}/edit", display_name="管理员", role="citizen", is_active="0")
        self.assertEqual(tuple(self.item("SELECT role, is_active FROM users WHERE id = ?", admin_id)), ("admin", 1))
        self.post(self.admin, f"/admin/users/{user_id}/edit", display_name="已停用用户", role="citizen", is_active="0")
        self.assertEqual(self.item("SELECT is_active FROM users WHERE id = ?", user_id)["is_active"], 0)
        self.assertEqual(self.citizen.get("/account").status_code, 302)



    def test_sqlite_capacity_under_concurrent_bookings(self):
        with self.app.app_context(), write_transaction() as db:
            for n in range(6):
                db.execute(
                    "INSERT INTO users (username, password_hash, display_name, role) VALUES (?, ?, ?, 'citizen')",
                    (f"racer{n}", "unused-test-hash", f"市民{n}"),
                )
            user_ids = [row["id"] for row in db.execute(
                "SELECT id FROM users WHERE role = 'citizen'"
            )]

        def submit(user_id):
            with self.app.app_context():
                try:
                    return booking_store.submit(
                        user_id, "registration", "2026-11-30", "08:30", "林先生",
                        "13800000000", {"department": "全科门诊", "visitType": "初诊"},
                    )
                except booking_store.BookingError as error:
                    return error.code

        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(submit, user_ids))

        self.assertEqual(results.count("slot_full"), 3)
        self.assertEqual(len({value for value in results if value.startswith("YM-")}), 3)
        self.assertEqual(self.item("SELECT COUNT(*) FROM bookings")[0], 3)


if __name__ == "__main__":
    unittest.main()


