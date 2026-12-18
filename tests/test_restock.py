import os
import unittest
from unittest.mock import patch
from uuid import uuid4

from pymongo import MongoClient

from app import create_app
import repository


class RestockTests(unittest.TestCase):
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
        self.form = dict(name="Camisa", stock="6", price="40", description="Lino", category="Camisas")

    def test_minimum_and_boundaries(self):
        self.db.products.insert_many([
            {"name": "Anterior", "stock": 4},
            {"name": "Suficiente", "stock": 5},
            {"name": "Desactivada", "stock": 0, "min_stock": 0},
        ])
        response = self.web.post("/products/new", data=dict(self.form, min_stock="10"))
        self.assertEqual(response.status_code, 302)
        item = self.db.products.find_one({"name": "Camisa"})
        self.assertEqual(item["min_stock"], 10)
        rows = list(repository.products_to_restock())
        self.assertEqual([(r["name"], r["missing"]) for r in rows], [("Camisa", 4), ("Anterior", 1)])
        page = self.web.get("/products/restock").text
        self.assertIn(f'/products/{item["_id"]}', page)
        self.assertNotIn("Suficiente", page)
        for stock in (10, 11):
            self.db.products.update_one({"_id": item["_id"]}, {"$set": {"stock": stock}})
            self.assertNotIn("Camisa", self.web.get("/products/restock").text)

    def test_edit_and_default(self):
        self.assertIn("min_stock", self.web.get("/products/new").text)
        self.web.post("/products/new", data=dict(self.form, min_stock=""))
        item = self.db.products.find_one()
        self.assertEqual(item["min_stock"], 5)
        url = f'/products/{item["_id"]}/edit'
        self.assertIn("min_stock", self.web.get(url).text)
        self.assertIn("No hay prendas pendientes", self.web.get("/products/restock").text)
        self.assertEqual(self.web.post(url, data=dict(self.form, min_stock="9")).status_code, 302)
        self.assertIn("Camisa", self.web.get("/products/restock").text)

    def test_reject_invalid_minimum(self):
        for minimum in ("-1", "1.5", "abc", "2147483648"):
            response = self.web.post("/products/new", data=dict(self.form, min_stock=minimum))
            self.assertEqual(response.status_code, 400)
        self.assertEqual(self.db.products.count_documents({}), 0)
