import os
import unittest
from unittest.mock import patch
from uuid import uuid4

from pymongo import MongoClient

from app import create_app
import repository


class MovementTests(unittest.TestCase):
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
        self.form = dict(name="Polo", stock="3", price="35", description="Azul", category="Polos")
        self.assertEqual(self.web.post("/products/new", data=self.form).status_code, 302)
        self.id = str(self.db.products.find_one()["_id"])
        self.url = f"/products/{self.id}/movements/new"

    def move(self, kind, quantity, reason="Venta"):
        return self.web.post(self.url, data=dict(type=kind, quantity=quantity, reason=reason))

    def test_movement_and_alert(self):
        self.assertIn(self.url, self.web.get(f"/products/{self.id}").text)
        self.assertEqual(self.web.get(self.url).status_code, 200)
        self.assertEqual(self.move("entrada", "2", "Compra").status_code, 303)
        self.assertEqual(self.move("salida", "5").status_code, 303)
        item = self.db.products.find_one()
        self.assertEqual(item["stock"], 0)
        first, last = item["movements"]
        self.assertEqual((first["before"], first["after"], first["reason"]), (3, 5, "Compra"))
        self.assertEqual((last["type"], last["quantity"], last["before"], last["after"]),
                         ("salida", 5, 5, 0))
        self.assertLessEqual(first["date"], last["date"])
        self.assertEqual(self.db.notifications.count_documents({"type": "OUT_OF_STOCK"}), 1)

    def test_invalid_movements_do_not_write(self):
        before = self.db.products.find_one()
        for kind, quantity, reason in [
            ("salida", "4", "Venta"), ("entrada", "0", "Compra"), ("otro", "1", "X"),
            ("entrada", "1.2", "X"), ("salida", "1", " "), ("entrada", "-1", "X"),
            ("entrada", "2147483647", "X"), ("entrada", "1", "x" * 251),
        ]:
            self.assertEqual(self.move(kind, quantity, reason).status_code, 400)
        self.assertEqual(before, self.db.products.find_one())
        self.assertEqual(self.db.notifications.count_documents({}), 1)

    def test_stale_balance_and_edit(self):
        self.move("salida", "1")
        stale = dict(before=3, after=1, type="salida", quantity=2, reason="Venta")
        self.assertIsNone(repository.register_movement(self.id, stale))
        self.assertEqual(self.web.post(f"/products/{self.id}/edit", data=self.form).status_code, 302)
        item = self.db.products.find_one()
        self.assertEqual(item["stock"], 2)
        self.assertEqual(len(item["movements"]), 1)
