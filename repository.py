"""Acceso a los productos y al historial de reportes de MongoDB."""
from datetime import datetime, timezone

from bson.objectid import ObjectId
from pymongo import ReturnDocument

from database import dbConnection
from product import DEFAULT_MIN_STOCK


def _products():
    return dbConnection()["products"]


def is_valid_id(product_id):
    return ObjectId.is_valid(product_id)


def list_products(query=None, sort=None):
    """Prendas que cumplen `query`, ordenadas según `sort` (lista de MongoDB).

    La colación `es` (strength 2) hace que el orden por nombre ignore
    mayúsculas/minúsculas y respete el alfabeto español.
    """
    cursor = _products().find(query or {}, {"movements": 0}).collation(
        {"locale": "es", "strength": 2}
    )
    if sort:
        cursor = cursor.sort(sort)
    return cursor


def list_categories():
    return sorted(
        {category for category in _products().distinct("category")
         if isinstance(category, str) and category.strip()},
        key=str.casefold,
    )


def products_to_restock():
    """Calcula el faltante en cada consulta, incluso en prendas anteriores."""
    return _products().aggregate([
        {"$project": {
            "name": 1, "category": 1, "stock": 1,
            "min_stock": {"$ifNull": ["$min_stock", DEFAULT_MIN_STOCK]},
        }},
        {"$match": {"$expr": {"$lt": ["$stock", "$min_stock"]}}},
        {"$set": {"missing": {"$subtract": ["$min_stock", "$stock"]}}},
        {"$sort": {"missing": -1, "name": 1, "_id": 1}},
    ])


def inventory_summary():
    """Resumen de TODAS las prendas registradas (se calcula en cada consulta).

    - total_products: cantidad de prendas
    - total_units:    suma del stock de todas las prendas
    - out_of_stock:   prendas con stock 0 (agotadas)
    """
    result = list(_products().aggregate([
        {"$group": {
            "_id": None,
            "total_products": {"$sum": 1},
            "total_units": {"$sum": "$stock"},
            "out_of_stock": {"$sum": {
                "$cond": [{"$lte": ["$stock", 0]}, 1, 0]
            }},
        }},
    ]))

    if not result:
        return {"total_products": 0, "total_units": 0, "out_of_stock": 0}

    summary = result[0]
    return {
        "total_products": summary["total_products"],
        "total_units": summary["total_units"],
        "out_of_stock": summary["out_of_stock"],
    }


def find_product(product_id):
    """Devuelve el documento o None (también si el id no es válido)."""
    if not is_valid_id(product_id):
        return None
    return _products().find_one({"_id": ObjectId(product_id)}, {"movements": 0})


def movement_history(product_id, kind=""):
    """Devuelve solo la ficha básica y los movimientos solicitados."""
    if not is_valid_id(product_id):
        return None

    movements = {"$ifNull": ["$movements", []]}
    if kind:
        movements = {"$filter": {
            "input": movements,
            "cond": {"$eq": ["$$this.type", kind]},
        }}

    return _products().find_one(
        {"_id": ObjectId(product_id)},
        {"name": 1, "stock": 1, "movements": {"$sortArray": {
            "input": {"$reverseArray": movements}, "sortBy": {"date": -1}
        }}},
    )


def insert_product(product):
    return _products().insert_one(product.toDBCollection()).inserted_id


def update_product(product_id, product):
    fields = product.toDBCollection()
    # Una edición abierta antes de una venta no debe restaurar el stock anterior.
    del fields["stock"]
    return _products().find_one_and_update(
        {"_id": ObjectId(product_id)},
        {"$set": fields},
        return_document=ReturnDocument.AFTER,
    )


def register_movement(product_id, movement):
    """Condiciona ambas escrituras al saldo que se validó en la ruta."""
    return _products().find_one_and_update(
        {"_id": ObjectId(product_id), "stock": movement["before"]},
        {
            "$set": {"stock": movement["after"]},
            "$push": {"movements": {**movement, "date": datetime.now(timezone.utc)}},
        },
        projection={"movements": 0},
        return_document=ReturnDocument.AFTER,
    )


def delete_product(product_id):
    if not is_valid_id(product_id):
        return None
    return _products().find_one_and_delete(
        {"_id": ObjectId(product_id)}
    )

def inventory_report_by_category():
    pipeline = [
        {
            "$group": {
                "_id": "$category",
                "total_products": {
                    "$sum": 1
                },
                "total_stock": {
                    "$sum": "$stock"
                },
                "total_value": {
                    "$sum": {
                        "$multiply": ["$price", "$stock"]
                    }
                }
            }
        },
        {
            "$sort": {
                "_id": 1
            }
        }
    ]
    return list(_products().aggregate(pipeline))


def save_inventory_report(categories):
    return dbConnection()["reports"].insert_one({
        "generated_at": datetime.now(timezone.utc),
        "categories": categories,
    }).inserted_id


def list_inventory_reports():
    return dbConnection()["reports"].find(
        {}, {"generated_at": 1}
    ).sort([("generated_at", -1), ("_id", -1)])


def find_inventory_report(report_id):
    if not ObjectId.is_valid(report_id):
        return None
    return dbConnection()["reports"].find_one({"_id": ObjectId(report_id)})

def _notifications():
    return dbConnection()["notifications"]


def insert_notification(notification):
    return _notifications().insert_one(notification).inserted_id


def list_notifications(event_type=""):
    query = {"type": event_type} if event_type else {}
    return _notifications().find(query).sort([("created_at", -1), ("_id", -1)])


def count_unread_notifications():
    return _notifications().count_documents({"read": {"$ne": True}})


def mark_notification_read(notification_id):
    if not ObjectId.is_valid(notification_id):
        return False
    result = _notifications().update_one(
        {"_id": ObjectId(notification_id)}, {"$set": {"read": True}}
    )
    return result.matched_count > 0
