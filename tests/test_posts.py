import unittest
from datetime import datetime

from app import create_app, db
from app.posts.models import Post


class PostsTestCase(unittest.TestCase):

    def setUp(self):
        self.app = create_app("testing")
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def add_post(self, **kwargs):
        data = {
            "title": "Flask",
            "content": "Flask is a micro web framework",
            "posted": datetime(2026, 1, 10, 12, 0),
            "category": "tech",
        }
        data.update(kwargs)
        post = Post(**data)
        db.session.add(post)
        db.session.commit()
        return post

    def form_data(self, **kwargs):
        data = {
            "title": "New post",
            "content": "Some content for the new post",
            "is_active": "y",
            "publish_date": "2026-12-01T10:30",
            "category": "news",
        }
        data.update(kwargs)
        return data

    def test_post_model_defaults_and_repr(self):
        post = self.add_post()
        self.assertTrue(post.is_active)
        self.assertEqual(post.author, "Anonymous")
        self.assertEqual(repr(post), "<Post id=1 title='Flask' category=tech>")

    def test_create_page_shows_form(self):
        response = self.client.get("/post/create")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'name="title"', response.data)
        self.assertIn(b'name="publish_date"', response.data)
        self.assertNotIn(b'name="author"', response.data)

    def test_create_post(self):
        response = self.client.post("/post/create", data=self.form_data())
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/post"))

        post = db.session.scalar(db.select(Post).where(Post.title == "New post"))
        self.assertIsNotNone(post)
        self.assertEqual(post.category, "news")
        self.assertEqual(post.posted, datetime(2026, 12, 1, 10, 30))
        self.assertEqual(post.author, "Anonymous")

        response = self.client.get("/post")
        self.assertIn(b"Post added successfully", response.data)

    def test_create_post_author_from_session(self):
        with self.client.session_transaction() as sess:
            sess["username"] = "user1"
        self.client.post("/post/create", data=self.form_data())
        post = db.session.scalar(db.select(Post))
        self.assertEqual(post.author, "user1")

    def test_create_post_invalid(self):
        response = self.client.post("/post/create", data=self.form_data(title="", content="", category="bad"))
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Enter the correct data", response.data)
        self.assertEqual(db.session.scalar(db.select(db.func.count(Post.id))), 0)

    def test_list_shows_active_posts_newest_first(self):
        self.add_post(title="Older", posted=datetime(2026, 1, 1))
        self.add_post(title="Newer", posted=datetime(2026, 6, 1))
        self.add_post(title="Hidden", posted=datetime(2026, 7, 1), is_active=False)

        response = self.client.get("/post")
        body = response.data.decode()
        self.assertEqual(response.status_code, 200)
        self.assertIn("Add Post", body)
        self.assertNotIn("Hidden", body)
        self.assertLess(body.index("Newer"), body.index("Older"))
        self.assertIn("img/default.jpg", body)

    def test_list_truncates_content(self):
        self.add_post(content="x" * 150 + "TAIL")
        response = self.client.get("/post")
        self.assertNotIn(b"TAIL", response.data)

    def test_detail_post(self):
        post = self.add_post(author="user1")
        response = self.client.get(f"/post/{post.id}")
        body = response.data.decode()
        self.assertEqual(response.status_code, 200)
        for text in ("Flask", "Flask is a micro web framework", "user1", "Технології", "2026-01-10 12:00", "Edit", "Delete"):
            self.assertIn(text, body)

    def test_detail_post_not_found(self):
        response = self.client.get("/post/999")
        self.assertEqual(response.status_code, 404)
        self.assertIn(b"Page Not Found", response.data)

    def test_update_form_prefilled(self):
        post = self.add_post()
        response = self.client.get(f"/post/{post.id}/update")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'value="Flask"', response.data)
        self.assertIn(b'value="2026-01-10T12:00"', response.data)

    def test_update_post(self):
        post = self.add_post(author="user1")
        response = self.client.post(f"/post/{post.id}/update",
                                    data=self.form_data(title="Flask 3", publish_date="2026-02-02T08:15"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith(f"/post/{post.id}"))

        db.session.refresh(post)
        self.assertEqual(post.title, "Flask 3")
        self.assertEqual(post.category, "news")
        self.assertEqual(post.posted, datetime(2026, 2, 2, 8, 15))
        self.assertEqual(post.author, "user1")

    def test_update_can_deactivate(self):
        post = self.add_post()
        data = self.form_data()
        del data["is_active"]
        self.client.post(f"/post/{post.id}/update", data=data)
        db.session.refresh(post)
        self.assertFalse(post.is_active)

    def test_update_not_found(self):
        self.assertEqual(self.client.get("/post/999/update").status_code, 404)

    def test_delete_confirm_page(self):
        post = self.add_post()
        response = self.client.get(f"/post/{post.id}/delete")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Flask", response.data)
        self.assertIn(b'method="post"', response.data)

    def test_delete_post(self):
        post = self.add_post()
        response = self.client.post(f"/post/{post.id}/delete", follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("видалено".encode(), response.data)
        self.assertIsNone(db.session.get(Post, post.id))

    def test_delete_not_found(self):
        self.assertEqual(self.client.post("/post/999/delete").status_code, 404)


if __name__ == "__main__":
    unittest.main()
