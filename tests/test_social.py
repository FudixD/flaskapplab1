import io
import os
import re
import shutil
import tempfile
import unittest

from PIL import Image

from app import create_app, db, mail
from app.html import sanitize
from app.posts.models import Comment, Post, Tag, post_bookmarks, post_likes
from app.users.models import Notification, User, follows


def picture(image_format="PNG", size=(40, 20)):
    stream = io.BytesIO()
    Image.new("RGB", size, "red").save(stream, image_format)
    stream.seek(0)
    return stream


class SocialTestCase(unittest.TestCase):

    def setUp(self):
        self.app = create_app("testing")
        self.uploads = tempfile.mkdtemp()
        self.app.config["UPLOAD_FOLDER"] = self.uploads
        with self.app.app_context():
            db.create_all()
            password = User.hash_password("test-pass")
            users = [User(username=name, email=f"{name}@ex.com", password=password) for name in ("anna", "bohdan", "admin")]
            users[2].role = "admin"
            db.session.add_all(users)
            db.session.flush()
            db.session.add(Post(title="Пост Анни", content="<p>Про Міграції</p>", user=users[0]))
            db.session.commit()
        self.guest = self.app.test_client()
        self.anna, self.bohdan, self.admin = (self.client_for(user_id) for user_id in (1, 2, 3))

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()
        shutil.rmtree(self.uploads)

    def client_for(self, user_id):
        client = self.app.test_client()
        with client.session_transaction() as session:
            session["_user_id"] = str(user_id)
            session["_fresh"] = True
        return client

    def count(self, target):
        with self.app.app_context():
            return db.session.scalar(db.select(db.func.count()).select_from(target))

    def comment(self, client, content="Привіт", **extra):
        return client.post("/api/v1/posts/1/comments", json={"content": content, **extra})

    def post_data(self, **extra):
        return {"title": "Новий", "content": "<p>Текст</p>", "is_active": "y",
                "publish_date": "2026-12-01T10:30", "category": "news", **extra}

    def test_guest_is_sent_to_login(self):
        for url in ("/post/create", "/post/feed", "/post/bookmarks", "/post/1/update", "/post/1/delete",
                    "/users/notifications", "/users/account/edit", "/admin/"):
            with self.subTest(url):
                self.assertIn("/users/login", self.guest.get(url).location)
        for method, url in (("put", "/api/v1/posts/1/like"), ("put", "/api/v1/users/1/follow"),
                            ("post", "/api/v1/posts/1/comments")):
            with self.subTest(url):
                response = getattr(self.guest, method)(url, json={"content": "x"})
                self.assertEqual(response.status_code, 401)
                self.assertIn("error", response.json)

    def test_only_author_or_admin_manages_post(self):
        self.assertEqual(self.bohdan.get("/post/1/update").status_code, 403)
        self.assertEqual(self.bohdan.post("/post/1/delete").status_code, 403)
        self.assertNotIn(b"/post/1/update", self.bohdan.get("/post/1").data)
        self.assertEqual(self.anna.get("/post/1/update").status_code, 200)
        self.assertEqual(self.admin.post("/post/1/delete").status_code, 302)
        self.assertEqual(self.count(Post), 0)

    def test_hidden_post_is_visible_only_to_author_and_admin(self):
        self.admin.post("/admin/posts/1/toggle")
        for client, status in ((self.guest, 404), (self.bohdan, 404), (self.anna, 200), (self.admin, 200)):
            self.assertEqual(client.get("/post/1").status_code, status)
            self.assertEqual(client.get("/api/v1/posts/1").status_code, status)

    def test_like_and_bookmark(self):
        for _ in range(2):
            self.assertEqual(self.bohdan.put("/api/v1/posts/1/like").json, {"active": True, "count": 1})
        self.assertEqual(self.count(post_likes), 1)
        self.assertEqual(self.count(Notification), 1)
        self.assertEqual(self.bohdan.delete("/api/v1/posts/1/like").json, {"active": False, "count": 0})

        self.bohdan.put("/api/v1/posts/1/bookmark")
        self.assertIn("Пост Анни", self.bohdan.get("/post/bookmarks").data.decode())
        self.assertNotIn("Пост Анни", self.anna.get("/post/bookmarks").data.decode())
        self.assertEqual(self.count(post_bookmarks), 1)

    def test_follow_and_feed(self):
        self.assertNotIn("Пост Анни", self.bohdan.get("/post/feed").data.decode())
        with mail.record_messages() as outbox:
            response = self.bohdan.put("/api/v1/users/1/follow")
        self.assertEqual(response.json, {"active": True, "count": 1})
        self.assertEqual(outbox[0].recipients, ["anna@ex.com"])
        self.assertIn("bohdan", outbox[0].body)

        self.assertIn("Пост Анни", self.bohdan.get("/post/feed").data.decode())
        self.assertIn("bohdan", self.guest.get("/users/u/anna/followers").data.decode())
        self.assertIn("anna", self.guest.get("/users/u/bohdan/following").data.decode())
        self.assertEqual(self.bohdan.put("/api/v1/users/2/follow").status_code, 422)
        self.assertEqual(self.bohdan.delete("/api/v1/users/1/follow").json["count"], 0)
        self.assertEqual(self.count(follows), 0)

    def test_comments_crud_and_rights(self):
        with mail.record_messages() as outbox:
            response = self.comment(self.bohdan, "<b>Привіт</b>")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["content"], "<b>Привіт</b>")
        self.assertEqual(outbox[0].recipients, ["anna@ex.com"])

        self.assertEqual(self.anna.patch("/api/v1/comments/1", json={"content": "x"}).status_code, 403)
        response = self.bohdan.patch("/api/v1/comments/1", json={"content": "Змінено"})
        self.assertTrue(response.json["edited"])

        item = self.guest.get("/api/v1/posts/1/comments").json["items"][0]
        self.assertEqual((item["content"], item["can_edit"], item["can_delete"]), ("Змінено", False, False))
        self.assertEqual(self.anna.delete("/api/v1/comments/1").status_code, 204)
        self.assertEqual(self.count(Comment), 0)

    def test_other_user_cannot_delete_comment(self):
        self.comment(self.anna)
        self.assertEqual(self.bohdan.delete("/api/v1/comments/1").status_code, 403)
        self.assertEqual(self.admin.delete("/api/v1/comments/1").status_code, 204)

    def test_replies_stay_one_level_deep(self):
        self.comment(self.bohdan)
        self.comment(self.anna, "Відповідь", parent_id=1)
        response = self.comment(self.bohdan, "Ще одна", parent_id=2)
        self.assertEqual(response.json["parent_id"], 1)
        data = self.guest.get("/api/v1/posts/1/comments").json
        self.assertEqual(data["total"], 1)
        self.assertEqual(len(data["items"][0]["replies"]), 2)
        self.bohdan.delete("/api/v1/comments/1")
        self.assertEqual(self.count(Comment), 0)

    def test_comment_validation(self):
        for body in ({"content": "  "}, {"content": "x" * 1001}, {"content": 5}, [], {"content": "x", "parent_id": 99}):
            with self.subTest(body=str(body)[:30]):
                self.assertEqual(self.bohdan.post("/api/v1/posts/1/comments", json=body).status_code, 422)
        self.assertEqual(self.count(Comment), 0)

    def test_email_can_be_turned_off(self):
        self.anna.post("/users/account/edit", data={"bio": "Привіт", "location": "Київ"})
        with mail.record_messages() as outbox:
            self.comment(self.bohdan)
        self.assertEqual(outbox, [])
        self.assertEqual(self.anna.get("/api/v1/notifications/unread").json["count"], 1)

    def test_notifications_page(self):
        self.comment(self.bohdan)
        self.assertIn("bohdan", self.anna.get("/users/notifications").data.decode())
        self.anna.post("/users/notifications")
        self.assertEqual(self.anna.get("/api/v1/notifications/unread").json["count"], 0)

    def test_search_ignores_case_and_markup(self):
        self.assertIn("Пост Анни", self.guest.get("/search?q=міграції").data.decode())
        self.assertNotIn("Пост Анни", self.guest.get("/search?q=strong").data.decode())
        self.assertNotIn("Пост Анни", self.guest.get("/search?q=%25").data.decode())
        body = self.guest.get("/search?q=ANN&type=users").data.decode()
        self.assertIn("/users/u/anna", body)
        self.assertNotIn("/users/u/bohdan", body)

    def test_pagination(self):
        with self.app.app_context():
            db.session.add_all([Post(title=f"Номер {n}", content="<p>x</p>", user_id=2) for n in range(8)])
            db.session.commit()
        for url in ("/post?", "/search?q=x&", "/users/u/bohdan?"):
            with self.subTest(url):
                first, second = (self.guest.get(f"{url}page={page}").data.decode() for page in (1, 2))
                self.assertIn("page=2", first)
                self.assertFalse(set(re.findall(r"Номер \d", first)) & set(re.findall(r"Номер \d", second)))
        data = self.guest.get("/api/v1/posts").json
        self.assertEqual((data["total"], data["pages"], len(data["items"])), (9, 2, 6))

    def test_content_is_sanitized(self):
        dirty = '<p onclick="x()">Ок</p><script>alert(1)</script><a href="javascript:alert(1)">тут</a><img src=x onerror=y>'
        self.anna.post("/post/create", data=self.post_data(content=dirty))
        body = self.guest.get("/post/2").data.decode()
        self.assertIn("<p>Ок</p>", body)
        for bad in ("onclick", "alert(1)", "javascript:", "onerror"):
            self.assertNotIn(bad, body)
        self.assertIn("<strong>", sanitize("<strong>x</strong>"))
        self.anna.post("/post/create", data=self.post_data(content="<p> </p>"))
        self.assertEqual(self.count(Post), 2)

    def test_post_image(self):
        self.anna.post("/post/create", data=self.post_data(image=(picture(), "photo.png")))
        with self.app.app_context():
            name = db.session.get(Post, 2).image
        self.assertTrue(name.endswith(".jpg"))
        response = self.guest.get(f"/uploads/{name}")
        self.assertEqual(response.mimetype, "image/jpeg")
        response.close()

        self.anna.post("/post/2/update", data=self.post_data(title="Без змін фото"))
        self.assertTrue(os.path.exists(os.path.join(self.uploads, name)))
        self.anna.post("/post/2/delete")
        self.assertFalse(os.path.exists(os.path.join(self.uploads, name)))

    def test_fake_image_is_rejected(self):
        for stream, name in ((io.BytesIO(b"<script>"), "x.png"), (picture(), "x.svg")):
            with self.subTest(name):
                response = self.anna.post("/post/create", data=self.post_data(image=(stream, name)))
                self.assertIn(b"invalid-feedback", response.data)
        self.assertEqual(self.count(Post), 1)

    def test_profile_edit_with_avatar(self):
        data = {"bio": "Про мене", "location": "Львів", "email_notifications": "y", "avatar": (picture("JPEG"), "me.jpg")}
        response = self.anna.post("/users/account/edit", data=data, follow_redirects=True)
        body = response.data.decode()
        self.assertIn("Про мене", body)
        self.assertIn("/uploads/avatars/", body)
        self.assertEqual(self.anna.post("/users/account/edit", data={"bio": "Нове"}).status_code, 302)
        self.assertIn("/uploads/avatars/", self.guest.get("/users/u/anna").data.decode())

    def test_admin_access(self):
        self.comment(self.bohdan)
        for url in ("/admin/", "/admin/users", "/admin/posts", "/admin/comments", "/admin/users?q=ANN"):
            with self.subTest(url):
                self.assertEqual(self.bohdan.get(url).status_code, 403)
                self.assertEqual(self.admin.get(url).status_code, 200)
        self.assertEqual(self.bohdan.post("/admin/users/1/delete").status_code, 403)
        self.admin.post("/admin/comments/1/delete")
        self.assertEqual(self.count(Comment), 0)

    def test_admin_blocks_user(self):
        self.admin.post("/admin/users/2/block")
        self.assertEqual(self.bohdan.get("/users/account").status_code, 302)
        response = self.guest.post("/users/login", data={"email": "bohdan@ex.com", "password": "test-pass"},
                                   follow_redirects=True)
        self.assertIn("заблоковано", response.data.decode())
        self.assertEqual(self.guest.get("/users/u/bohdan").status_code, 404)

    def test_admin_changes_role_but_not_own(self):
        self.admin.post("/admin/users/2/role")
        self.assertEqual(self.bohdan.get("/admin/").status_code, 200)
        self.admin.post("/admin/users/3/delete")
        self.admin.post("/admin/users/3/role")
        self.assertEqual(self.admin.get("/admin/").status_code, 200)

    def test_delete_user_with_activity(self):
        self.comment(self.bohdan)
        self.comment(self.anna, parent_id=1)
        self.bohdan.put("/api/v1/posts/1/like")
        self.bohdan.put("/api/v1/posts/1/bookmark")
        self.bohdan.put("/api/v1/users/1/follow")
        self.anna.put("/api/v1/users/2/follow")
        self.assertEqual(self.admin.post("/admin/users/2/delete").status_code, 302)
        for target in (Comment, post_likes, post_bookmarks, follows, Notification):
            self.assertEqual(self.count(target), 0)
        self.assertEqual((self.count(User), self.count(Post)), (2, 1))

    def test_csrf_protects_api_and_forms(self):
        self.app.config["WTF_CSRF_ENABLED"] = True
        response = self.bohdan.put("/api/v1/posts/1/like")
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json)
        self.assertEqual(self.admin.post("/admin/users/2/delete").status_code, 400)

        page = self.bohdan.get("/post/1").data.decode()
        token = re.search(r'name="csrf-token" content="([^"]+)"', page).group(1)
        response = self.bohdan.put("/api/v1/posts/1/like", headers={"X-CSRFToken": token})
        self.assertEqual(response.status_code, 200)

    def test_api_errors_are_json(self):
        self.assertEqual(self.guest.get("/api/v1/posts/99").json, {"error": "Не знайдено"})
        self.assertEqual(self.guest.post("/api/v1/posts/1").status_code, 405)

    def test_make_admin_command(self):
        result = self.app.test_cli_runner().invoke(args=["make-admin", "Bohdan@ex.com"])
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(self.bohdan.get("/admin/").status_code, 200)

    def test_tag_page(self):
        self.anna.post("/post/create", data=self.post_data(new_tags="веб"))
        self.assertIn("Новий", self.guest.get("/post/tag/веб").data.decode())
        self.assertEqual(self.count(Tag), 1)


if __name__ == "__main__":
    unittest.main()
