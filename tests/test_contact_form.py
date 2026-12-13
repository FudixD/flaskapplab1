import os
import unittest

from app import create_app

app = create_app("testing")



class ContactFormTestCase(unittest.TestCase):

    def setUp(self):
        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        self.client = app.test_client()
        self.valid = {
            "name": "Mark",
            "email": "mark@example.com",
            "phone": "+380501234567",
            "subject": "question",
            "message": "Тестове повідомлення",
        }

    def test_contact_page(self):
        response = self.client.get("/contact")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Надіслати повідомлення".encode(), response.data)

    def test_valid_submission_redirects_and_logs(self):
        response = self.client.post("/contact", data=self.valid)
        self.assertEqual(response.status_code, 302)
        response = self.client.get(response.headers["Location"])
        self.assertIn("успішно надіслано".encode(), response.data)
        with open(os.path.join(app.config["LOG_DIR"], "contacts.log"), encoding="utf-8") as f:
            self.assertIn("email=mark@example.com", f.read())

    def test_invalid_submission_shows_errors(self):
        data = dict(self.valid, name="Ab", email="bad", phone="0501234567", subject="", message="")
        response = self.client.post("/contact", data=data)
        self.assertEqual(response.status_code, 200)
        body = response.data.decode()
        self.assertIn("не надіслано", body)
        self.assertIn("від 4 до 10 символів", body)
        self.assertIn("Некоректна адреса", body)
        self.assertIn("+380XXXXXXXXX.", body)
        self.assertIn("Оберіть тему звернення", body)
        self.assertIn("Напишіть повідомлення", body)

    def test_message_too_long(self):
        response = self.client.post("/contact", data=dict(self.valid, message="x" * 501))
        self.assertIn("довшим за 500".encode(), response.data)

    def test_csrf_required(self):
        app.config["WTF_CSRF_ENABLED"] = True
        try:
            response = self.client.post("/contact", data=self.valid)
            self.assertNotEqual(response.status_code, 302)
        finally:
            app.config["WTF_CSRF_ENABLED"] = False


if __name__ == "__main__":
    unittest.main()
