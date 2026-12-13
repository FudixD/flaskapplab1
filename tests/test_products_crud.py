import io
import json
import os
import shutil
import tempfile
import unittest

from app import create_app
from app.products import repo

app = create_app("testing")

PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
)


class ProductCrudTestCase(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.old_config = {k: app.config[k] for k in ("PRODUCTS_DB", "PRODUCTS_UPLOAD_FOLDER")}
        app.config.update(
            TESTING=True,
            WTF_CSRF_ENABLED=False,
            PRODUCTS_DB=os.path.join(self.tmp, "data", "products.json"),
            PRODUCTS_UPLOAD_FOLDER=os.path.join(self.tmp, "uploads"),
        )
        repo.init_storage(app.config["PRODUCTS_DB"])
        self.client = app.test_client()

    def tearDown(self):
        app.config.update(self.old_config)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def product_data(self, **overrides):
        data = {
            "name": "Monitor",
            "content": "27 дюймів, IPS",
            "price": "8999.50",
            "category": "accessories",
            "quantity": "4",
        }
        data.update(overrides)
        return data

    def db_products(self):
        with open(app.config["PRODUCTS_DB"], encoding="utf-8") as f:
            return json.load(f)["products"]

    def uploads(self):
        folder = app.config["PRODUCTS_UPLOAD_FOLDER"]
        return os.listdir(folder) if os.path.isdir(folder) else []

    def test_storage_is_seeded(self):
        products = self.db_products()
        self.assertEqual(len(products), 3)
        self.assertEqual(products["1"]["id"], 1)
        self.assertIn("created_at", products["1"])

    def test_list_products(self):
        response = self.client.get("/product")
        self.assertEqual(response.status_code, 200)
        for name in (b"Laptop", b"Phone", b"PC"):
            self.assertIn(name, response.data)
        self.assertIn("Немає зображення".encode(), response.data)

    def test_detail_product(self):
        response = self.client.get("/product/1")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Laptop", response.data)
        self.assertIn(b"72000.00", response.data)

    def test_detail_product_not_found(self):
        self.assertEqual(self.client.get("/product/999").status_code, 404)

    def test_create_product_with_image(self):
        data = self.product_data(image=(io.BytesIO(PNG_BYTES), "photo.png"))
        response = self.client.post("/product/add", data=data, content_type="multipart/form-data")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/product/4"))

        product = self.db_products()["4"]
        self.assertEqual(product["id"], 4)
        self.assertEqual(product["name"], "Monitor")
        self.assertEqual(product["price"], 8999.5)
        self.assertEqual(product["quantity"], 4)
        self.assertTrue(product["created_at"])
        self.assertRegex(product["image"], r"^uploads/[0-9a-f]{32}\.png$")
        self.assertEqual(self.uploads(), [os.path.basename(product["image"])])

        response = self.client.get("/product/4")
        self.assertIn("успішно додано".encode(), response.data)
        self.assertIn(b"/product/static/uploads/", response.data)

    def test_create_product_invalid(self):
        data = self.product_data(name="TV", price="-5", quantity="-1", content="")
        response = self.client.post("/product/add", data=data)
        self.assertEqual(response.status_code, 200)
        body = response.data.decode()
        self.assertIn("не додано", body)
        self.assertIn("від 3 до 100 символів", body)
        self.assertIn("Ціна має бути додатною", body)
        self.assertIn("від&#39;ємною", body)
        self.assertIn("Додайте опис", body)
        self.assertEqual(len(self.db_products()), 3)

    def test_price_more_than_two_decimals(self):
        response = self.client.post("/product/add", data=self.product_data(price="10.999"))
        self.assertIn("двох знаків".encode(), response.data)

    def test_wrong_image_type_rejected(self):
        data = self.product_data(image=(io.BytesIO(b"GIF89a"), "anim.gif"))
        response = self.client.post("/product/add", data=data, content_type="multipart/form-data")
        self.assertEqual(response.status_code, 200)
        self.assertIn("PNG, JPG або JPEG".encode(), response.data)
        self.assertEqual(self.uploads(), [])

    def test_edit_form_prefilled(self):
        response = self.client.get("/product/2/edit")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'value="Phone"', response.data)
        self.assertIn(b'value="38000.00"', response.data)

    def test_update_keeps_id_created_at_and_image(self):
        self.client.post("/product/add", data=self.product_data(image=(io.BytesIO(PNG_BYTES), "a.png")),
                         content_type="multipart/form-data")
        before = self.db_products()["4"]

        response = self.client.post("/product/4/edit", data=self.product_data(name="Monitor X", price="7500"),
                                     content_type="multipart/form-data")
        self.assertEqual(response.status_code, 302)
        after = self.db_products()["4"]
        self.assertEqual(after["name"], "Monitor X")
        self.assertEqual(after["price"], 7500.0)
        self.assertEqual(after["id"], before["id"])
        self.assertEqual(after["created_at"], before["created_at"])
        self.assertEqual(after["image"], before["image"])

    def test_update_replaces_image(self):
        self.client.post("/product/add", data=self.product_data(image=(io.BytesIO(PNG_BYTES), "a.png")),
                         content_type="multipart/form-data")
        old_image = self.db_products()["4"]["image"]
        self.client.post("/product/4/edit", data=self.product_data(image=(io.BytesIO(PNG_BYTES), "b.jpg")),
                         content_type="multipart/form-data")
        new_image = self.db_products()["4"]["image"]
        self.assertNotEqual(new_image, old_image)
        self.assertTrue(new_image.endswith(".jpg"))
        self.assertEqual(self.uploads(), [os.path.basename(new_image)])

    def test_update_not_found(self):
        self.assertEqual(self.client.post("/product/999/edit", data=self.product_data()).status_code, 404)

    def test_delete_product(self):
        self.client.post("/product/add", data=self.product_data(image=(io.BytesIO(PNG_BYTES), "a.png")),
                         content_type="multipart/form-data")
        response = self.client.post("/product/4/delete", follow_redirects=True)
        self.assertIn("видалено".encode(), response.data)
        self.assertNotIn("4", self.db_products())
        self.assertEqual(self.uploads(), [])
        self.assertEqual(self.client.get("/product/4").status_code, 404)

    def test_delete_requires_post(self):
        self.assertEqual(self.client.get("/product/1/delete").status_code, 405)

    def test_ids_are_not_reused(self):
        self.client.post("/product/3/delete")
        self.client.post("/product/add", data=self.product_data())
        self.assertIn("4", self.db_products())

    def test_data_persists_between_app_restarts(self):
        self.client.post("/product/add", data=self.product_data(name="Keyboard"))
        repo.init_storage(app.config["PRODUCTS_DB"])
        with app.app_context():
            names = [p["name"] for p in repo.get_all()]
        self.assertIn("Keyboard", names)
        self.assertEqual(len(names), 4)


if __name__ == "__main__":
    unittest.main()
