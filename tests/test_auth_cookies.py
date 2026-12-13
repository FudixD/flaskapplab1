import unittest
from app import create_app

app = create_app("testing")


class AuthCookiesTestCase(unittest.TestCase):

    def setUp(self):
        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        self.client = app.test_client()

    def login(self, username="admin", password="admin123"):
        return self.client.post("/users/login", data={"username": username, "password": password},
                                follow_redirects=True)

    def test_login_page(self):
        response = self.client.get("/users/login")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Login".encode(), response.data)

    def test_login_success(self):
        response = self.login()
        self.assertIn("Ви успішно увійшли".encode(), response.data)
        self.assertIn("Ласкаво просимо до сторінки".encode(), response.data)
        with self.client.session_transaction() as sess:
            self.assertEqual(sess["username"], "admin")

    def test_login_wrong_password(self):
        response = self.login(password="wrong")
        self.assertIn("Невірні дані".encode(), response.data)
        with self.client.session_transaction() as sess:
            self.assertNotIn("username", sess)

    def test_profile_requires_login(self):
        response = self.client.get("/users/profile", follow_redirects=True)
        self.assertIn("Спершу увійдіть".encode(), response.data)
        self.assertIn(b"Sign in", response.data)

    def test_logout(self):
        self.login()
        response = self.client.post("/users/logout", follow_redirects=True)
        self.assertIn("Ви вийшли з системи".encode(), response.data)
        with self.client.session_transaction() as sess:
            self.assertNotIn("username", sess)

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
