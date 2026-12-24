import unittest

from app import create_app, db
from app.users.models import User


class UsersTestCase(unittest.TestCase):

    def setUp(self):
        self.app = create_app("testing")
        with self.app.app_context():
            db.create_all()
        self.client = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def register(self, **kwargs):
        data = {
            "username": "tester",
            "email": "tester@ex.com",
            "password": "test-pass",
            "confirm_password": "test-pass",
        }
        data.update(kwargs)
        return self.client.post("/users/register", data=data, follow_redirects=True)

    def login(self, url="/users/login", **kwargs):
        data = {"email": "tester@ex.com", "password": "test-pass"}
        data.update(kwargs)
        return self.client.post(url, data=data)

    def count_users(self):
        with self.app.app_context():
            return db.session.scalar(db.select(db.func.count(User.id)))

    def test_register_page_loads(self):
        response = self.client.get("/users/register")
        self.assertEqual(response.status_code, 200)
        for name in ("username", "email", "password", "confirm_password"):
            self.assertIn(f'name="{name}"'.encode(), response.data)

    def test_login_page_loads(self):
        response = self.client.get("/users/login")
        self.assertEqual(response.status_code, 200)
        for name in ("email", "password", "remember"):
            self.assertIn(f'name="{name}"'.encode(), response.data)

    def test_register_saves_user_with_hashed_password(self):
        response = self.register()
        self.assertEqual(response.request.path, "/users/login")
        self.assertIn("Акаунт для tester створено".encode(), response.data)

        with self.app.app_context():
            user = db.session.scalar(db.select(User).filter_by(username="tester"))
            self.assertEqual(user.email, "tester@ex.com")
            self.assertTrue(user.password.startswith("$2b$"))
            self.assertTrue(user.check_password("test-pass"))
            self.assertFalse(user.check_password("wrong"))

    def test_register_rejects_existing_user(self):
        self.register()
        response = self.register(username="TESTER", email="Tester@ex.com")
        self.assertIn("Користувач з іменем TESTER вже існує".encode(), response.data)
        self.assertIn("Користувач з email Tester@ex.com вже існує".encode(), response.data)
        self.assertEqual(self.count_users(), 1)

    def test_register_validation(self):
        cases = {
            "short username": {"username": "abc"},
            "bad username": {"username": "1 name!"},
            "bad email": {"email": "not-an-email"},
            "short password": {"password": "12345", "confirm_password": "12345"},
            "long password": {"password": "ї" * 40, "confirm_password": "ї" * 40},
            "different passwords": {"confirm_password": "other-pass"},
        }
        for name, data in cases.items():
            with self.subTest(name):
                response = self.register(**data)
                self.assertIn(b"invalid-feedback", response.data)
                self.assertEqual(self.count_users(), 0)

    def test_login_and_logout(self):
        self.register()
        response = self.login()
        self.assertEqual(response.location, "/users/account")
        with self.client.session_transaction() as session:
            self.assertEqual(session["_user_id"], "1")

        response = self.client.get("/users/account")
        self.assertIn("Вітаємо, tester!".encode(), response.data)
        self.assertIn(b"tester@ex.com", response.data)

        response = self.client.post("/users/logout", follow_redirects=True)
        self.assertIn("Ви вийшли з системи".encode(), response.data)
        with self.client.session_transaction() as session:
            self.assertNotIn("_user_id", session)
        self.assertEqual(self.client.get("/users/account").status_code, 302)

    def test_login_with_wrong_data(self):
        self.register()
        for data in ({"password": "wrong"}, {"password": "x" * 100}, {"email": "nobody@ex.com"}):
            with self.subTest(data=data):
                response = self.login(**data)
                self.assertIn("Невірний email або пароль".encode(), response.data)
                self.assertEqual(self.client.get("/users/account").status_code, 302)

    def test_remember_me_sets_cookie(self):
        self.register()
        self.login()
        self.assertIsNone(self.client.get_cookie("remember_token"))
        self.client.post("/users/logout")
        self.login(remember="y")
        self.assertIsNotNone(self.client.get_cookie("remember_token"))

    def test_protected_pages_redirect_to_login(self):
        for url in ("/users/account", "/users/list", "/users/profile"):
            with self.subTest(url):
                response = self.client.get(url, follow_redirects=True)
                self.assertEqual(response.request.path, "/users/login")
                self.assertIn("Спершу увійдіть".encode(), response.data)

    def test_login_redirects_to_next_only_inside_site(self):
        self.register()
        self.assertEqual(self.login("/users/login?next=/users/list").location, "/users/list")
        for target in ("https://example.com", "//example.com", "/\\example.com"):
            with self.subTest(target):
                self.client.post("/users/logout")
                response = self.client.post("/users/login", query_string={"next": target},
                                            data={"email": "tester@ex.com", "password": "test-pass"})
                self.assertEqual(response.location, "/users/account")

    def test_users_list(self):
        self.register()
        self.register(username="second", email="second@ex.com")
        self.login()
        body = self.client.get("/users/list").data.decode()
        self.assertIn("Список користувачів (2)", body)
        self.assertIn("tester@ex.com", body)
        self.assertIn("second@ex.com", body)

    def test_authenticated_user_skips_register_and_login(self):
        self.register()
        self.login()
        for url in ("/users/register", "/users/login"):
            with self.subTest(url):
                self.assertEqual(self.client.get(url).location, "/users/account")

    def test_menu_depends_on_login(self):
        self.register()
        body = self.client.get("/homepage").data.decode()
        self.assertIn('href="/users/login"', body)
        self.assertIn('href="/users/register"', body)
        self.assertNotIn('href="/users/account"', body)

        self.login()
        body = self.client.get("/homepage").data.decode()
        self.assertNotIn('href="/users/login"', body)
        self.assertNotIn('href="/users/register"', body)
        self.assertIn('href="/users/account"', body)
        self.assertIn('action="/users/logout"', body)


if __name__ == "__main__":
    unittest.main()
