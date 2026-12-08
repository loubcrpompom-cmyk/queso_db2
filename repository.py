"""Acceso a datos: único módulo que habla con la colección `products`."""
from bson.objectid import ObjectId

from database import dbConnection


def _products():
    return dbConnection()["products"]


def is_valid_id(product_id):
    return ObjectId.is_valid(product_id)


def list_products(query=None):
    return _products().find(query or {})


def list_categories():
    return sorted(
        {category for category in _products().distinct("category")
         if isinstance(category, str) and category.strip()},
        key=str.casefold,
    )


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
    return _products().find_one({"_id": ObjectId(product_id)})


def insert_product(product):
    return _products().insert_one(product.toDBCollection()).inserted_id


def update_product(product_id, product):
    return _products().update_one(
        {"_id": ObjectId(product_id)},
        {"$set": product.toDBCollection()},
    ).matched_count > 0


def delete_product(product_id):
    """True si se eliminó un documento."""
    if not is_valid_id(product_id):
        return False
    return _products().delete_one(
        {"_id": ObjectId(product_id)}
    ).deleted_count > 0
