import unittest
from datetime import datetime

from app import create_app, db
from app.posts.models import Post, Tag, post_tags
from app.users.models import User


class PostsTestCase(unittest.TestCase):

    def setUp(self):
        self.app = create_app("testing")
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()
        self.user1 = User(username="user1", email="user1@ex.com", password="x")
        self.user2 = User(username="user2", email="user2@ex.com", password="x")
        self.tags = [Tag(name=name) for name in ("Python", "Flask", "Web")]
        db.session.add_all([self.user1, self.user2, *self.tags])
        db.session.commit()
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session["_user_id"] = str(self.user1.id)
            session["_fresh"] = True

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.ctx.pop()

    def add_post(self, **kwargs):
        data = {
            "title": "Flask",
            "content": "Flask is a micro web framework",
            "posted": datetime(2026, 1, 10, 12, 0),
            "category": "tech",
            "user": self.user1,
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
            "tags": [self.tags[0].id, self.tags[2].id],
        }
        data.update(kwargs)
        return data

    def test_post_model_defaults_and_repr(self):
        post = self.add_post()
        self.assertTrue(post.is_active)
        self.assertEqual(post.tags, [])
        self.assertEqual(repr(post), "<Post id=1 title='Flask' category=tech>")

    def test_create_page_shows_form(self):
        response = self.client.get("/post/create")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'name="title"', response.data)
        self.assertIn(b'name="publish_date"', response.data)
        body = response.data.decode()
        self.assertNotIn('name="author_id"', body)
        self.assertIn('name="image"', body)
        self.assertIn('name="tags"', body)
        self.assertIn(">Python</option>", body)

    def test_create_post(self):
        response = self.client.post("/post/create", data=self.form_data())
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/post"))

        post = db.session.scalar(db.select(Post).where(Post.title == "New post"))
        self.assertIsNotNone(post)
        self.assertEqual(post.category, "news")
        self.assertEqual(post.posted, datetime(2026, 12, 1, 10, 30))
        self.assertEqual(post.user, self.user1)
        self.assertCountEqual([tag.name for tag in post.tags], ["Python", "Web"])

        response = self.client.get("/post")
        self.assertIn(b"Post added successfully", response.data)

    def test_create_post_without_tags(self):
        self.client.post("/post/create", data=self.form_data(tags=[]))
        post = db.session.scalar(db.select(Post))
        self.assertEqual(post.tags, [])

    def test_create_post_unknown_tag(self):
        response = self.client.post("/post/create", data=self.form_data(tags=[999]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(db.session.scalar(db.select(db.func.count(Post.id))), 0)

    def test_new_tags_are_created_once(self):
        self.client.post("/post/create", data=self.form_data(tags=[], new_tags="#python, Новий, новий"))
        post = db.session.scalar(db.select(Post))
        self.assertCountEqual([tag.name for tag in post.tags], ["Python", "Новий"])
        response = self.client.post("/post/create", data=self.form_data(new_tags="bad/tag"))
        self.assertIn(b"invalid-feedback", response.data)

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
        post = self.add_post(tags=self.tags[:2])
        response = self.client.get(f"/post/{post.id}")
        body = response.data.decode()
        self.assertEqual(response.status_code, 200)
        for text in ("Flask", "Flask is a micro web framework", "user1", "Технології", "2026-01-10 12:00", "#Python", "#Flask", "Edit", "Delete"):
            self.assertIn(text, body)

    def test_detail_post_not_found(self):
        response = self.client.get("/post/999")
        self.assertEqual(response.status_code, 404)
        self.assertIn(b"Page Not Found", response.data)

    def test_detail_post_without_author(self):
        post = self.add_post(user=None)
        response = self.client.get(f"/post/{post.id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Не вказано", response.data.decode())

    def test_update_form_prefilled(self):
        post = self.add_post(tags=[self.tags[1]])
        response = self.client.get(f"/post/{post.id}/update")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'value="Flask"', response.data)
        self.assertIn(b'value="2026-01-10T12:00"', response.data)
        body = response.data.decode()
        self.assertIn(f'<option selected value="{self.tags[1].id}">Flask</option>', body)
        self.assertEqual(body.count("<option selected"), 2)

    def test_update_post(self):
        post = self.add_post(tags=[self.tags[1]])
        response = self.client.post(f"/post/{post.id}/update",
                                    data=self.form_data(title="Flask 3", publish_date="2026-02-02T08:15"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith(f"/post/{post.id}"))

        db.session.refresh(post)
        self.assertEqual(post.title, "Flask 3")
        self.assertEqual(post.category, "news")
        self.assertEqual(post.posted, datetime(2026, 2, 2, 8, 15))
        self.assertEqual(post.user, self.user1)
        self.assertCountEqual([tag.name for tag in post.tags], ["Python", "Web"])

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

    def test_delete_post_keeps_tags(self):
        post = self.add_post(tags=self.tags[:2])
        self.client.post(f"/post/{post.id}/delete")
        self.assertEqual(db.session.scalar(db.select(db.func.count(Tag.id))), 3)
        self.assertEqual(db.session.scalar(db.select(db.func.count()).select_from(post_tags)), 0)

    def test_delete_user_deletes_posts(self):
        self.add_post()
        self.add_post(title="Other", user=self.user2)
        db.session.delete(self.user1)
        db.session.commit()
        self.assertEqual([post.title for post in db.session.scalars(db.select(Post))], ["Other"])

    def test_delete_not_found(self):
        self.assertEqual(self.client.post("/post/999/delete").status_code, 404)


if __name__ == "__main__":
    unittest.main()
