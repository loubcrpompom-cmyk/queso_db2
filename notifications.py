
"""Generación de notificaciones de inventario."""

from datetime import datetime, timezone
from bson.objectid import ObjectId

import repository


def generate_notification(event_type, product_id, product):
    name = product["name"]

    messages = {
        "PRODUCT_CREATED": f"Se registró la prenda {name}.",
        "PRODUCT_UPDATED": f"Se actualizó la prenda {name}.",
        "PRODUCT_DELETED": f"Se eliminó la prenda {name}.",
        "OUT_OF_STOCK": f"La prenda {name} se encuentra agotada."
    }

    notification = {
        "type": event_type,
        "message": messages[event_type],
        "created_at": datetime.now(timezone.utc),
        "read": False,
        "product": {
            "id": ObjectId(product_id),
            "name": name,
            "category": product["category"],
            "stock": product["stock"],
            "price": product["price"]
        }
    }

    return repository.insert_notification(notification)


def check_out_of_stock(product_id, product, previous_stock=None):
    if product["stock"] == 0:
        if previous_stock is None or previous_stock > 0:
            generate_notification(
                "OUT_OF_STOCK",
                product_id,
                product
            )
