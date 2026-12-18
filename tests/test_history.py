from datetime import datetime, timezone
import os
import unittest
from unittest.mock import patch
from uuid import uuid4

from pymongo import MongoClient

from app import create_app
import repository


class HistoryTests(unittest.TestCase):
    def setUp(self):
        client = MongoClient("127.0.0.1", int(os.getenv("TEST_MONGO_PORT", "27017")),
                             serverSelectionTimeoutMS=3000)
        self.addCleanup(client.close)
        client.admin.command("ping")
        self.db = client["test_" + uuid4().hex]
        self.addCleanup(client.drop_database, self.db.name)
        connection = patch.object(repository, "dbConnection", return_value=self.db)
        connection.start()
        self.addCleanup(connection.stop)
        self.web = create_app().test_client()
        self.id = self.db.products.insert_one({"name": "Polo", "stock": 4}).inserted_id
        self.url = f"/products/{self.id}/movements"

    def test_empty_and_invalid(self):
        self.assertIn(self.url, self.web.get(f"/products/{self.id}").text)
        self.assertIn("aún no tiene movimientos", self.web.get(self.url).text)
        self.assertIn("coincidan con el filtro", self.web.get(self.url + "?type=entrada").text)
        self.assertEqual(self.web.get(self.url + "?type=otro").status_code, 400)
        self.assertEqual(self.web.get("/products/no-valido/movements").status_code, 404)

    def test_order_fields_and_filters(self):
        purchase = dict(type="entrada", reason="Compra", quantity=5, before=1, after=6,
                        date=datetime(2026, 12, 15, 10, 30, tzinfo=timezone.utc))
        sale = dict(type="salida", reason="Venta", quantity=2, before=6, after=4,
                    date=datetime(2026, 12, 16, 11, 15, tzinfo=timezone.utc))
        self.db.products.update_one({"_id": self.id}, {"$set": {"movements": [sale, purchase]}})
        self.db.products.insert_one({"name": "Otra", "movements": [dict(sale, reason="Privado")]})
        page = self.web.get(self.url).text
        self.assertLess(page.index("Venta"), page.index("Compra"))
        self.assertNotIn("Privado", page)
        self.assertIn("16/12/2026 11:15:00", page)
        for value in (2, 6, 4):
            self.assertIn(f"<td>{value}</td>", page)
        for kind, keep, omit in [("entrada", "Compra", "Venta"), ("salida", "Venta", "Compra")]:
            page = self.web.get(self.url + "?type=" + kind).text
            self.assertIn(keep, page)
            self.assertNotIn(omit, page)
        self.assertNotIn("movements", repository.find_product(str(self.id)))
