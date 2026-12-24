import unittest
from app import create_app, db
from app.users.models import User


class AuthCookiesTestCase(unittest.TestCase):

    def setUp(self):
        self.app = create_app("testing")
        with self.app.app_context():
            db.create_all()
            db.session.add(User(username="tester", email="tester@ex.com", password=User.hash_password("test-pass")))
            db.session.commit()
        self.client = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def login(self):
        return self.client.post("/users/login", data={"email": "tester@ex.com", "password": "test-pass"},
                                follow_redirects=True)

    def test_profile_shows_username(self):
        self.login()
        response = self.client.get("/users/profile")
        self.assertIn("Ласкаво просимо до сторінки, <strong>tester</strong>".encode(), response.data)

    def test_add_and_delete_cookie(self):
        self.login()
        response = self.client.post("/users/cookies/add",
                                    data={"key": "fruit", "value": "apple", "max_age": "60"},
                                    follow_redirects=True)
        self.assertIn("успішно додано".encode(), response.data)
        self.assertIsNotNone(self.client.get_cookie("fruit"))
        self.assertIn(b"apple", response.data)

        response = self.client.post("/users/cookies/delete", data={"key": "fruit"}, follow_redirects=True)
        self.assertIn("«fruit» видалено".encode(), response.data)
        self.assertIsNone(self.client.get_cookie("fruit"))

    def test_delete_all_cookies_keeps_session(self):
        self.login()
        self.client.set_cookie("a", "1")
        self.client.set_cookie("b", "2")
        response = self.client.post("/users/cookies/delete_all", follow_redirects=True)
        self.assertIn("Видалено всі кукі".encode(), response.data)
        self.assertIsNone(self.client.get_cookie("a"))
        self.assertIsNone(self.client.get_cookie("b"))
        self.assertIsNotNone(self.client.get_cookie("session"))

    def test_cookie_actions_require_login(self):
        self.client.post("/users/cookies/add", data={"key": "x", "value": "y"})
        self.assertIsNone(self.client.get_cookie("x"))

    def test_theme_switch(self):
        self.login()
        response = self.client.get("/users/theme/dark", follow_redirects=True)
        self.assertIn(b"theme-dark", response.data)
        self.assertEqual(self.client.get_cookie("color_scheme").value, "dark")
        response = self.client.get("/users/theme/light", follow_redirects=True)
        self.assertIn(b"theme-light", response.data)


if __name__ == "__main__":
    unittest.main()
