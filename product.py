from decimal import Decimal, InvalidOperation
from re import escape
from bson.decimal128 import Decimal128
from bson.errors import InvalidDocument
from urllib.parse import urlparse

DEFAULT_MIN_STOCK = 5


def normalize_image(image):
    if not isinstance(image, str):
        return ""

    return image.strip()

class Product:

    def __init__(self, name, description, price,
                 stock, category, image, min_stock=DEFAULT_MIN_STOCK):

        self.name = name
        self.description = description
        self.price = price
        self.stock = stock
        self.min_stock = min_stock
        self.category = category
        self.image = normalize_image(image)

    def toDBCollection(self):
        return {
            "name": self.name,
            "description": self.description,
            "price": Decimal128(self.price),
            "stock": self.stock,
            "min_stock": self.min_stock,
            "category": self.category,
            "image": self.image
        }


def build_product_filters(filters):
    query = {}
    errors = []

    if filters["name"]:
        query["name"] = {"$regex": escape(filters["name"]), "$options": "i"}

    if filters["category"]:
        query["category"] = filters["category"]

    bounds = {}
    for field, operator, label in (
        ("min_price", "$gte", "mínimo"),
        ("max_price", "$lte", "máximo"),
    ):
        if not filters[field]:
            continue

        try:
            price = Decimal(filters[field])
            if not price.is_finite() or price < 0:
                raise ValueError()
            bounds[operator] = Decimal128(price)
        except (ArithmeticError, ValueError):
            errors.append(f"El precio {label} debe ser un número no negativo.")

    if "$gte" in bounds and "$lte" in bounds:
        if bounds["$gte"].to_decimal() > bounds["$lte"].to_decimal():
            errors.append("El precio máximo debe ser igual o mayor al mínimo.")

    if bounds:
        query["price"] = bounds

    return query, errors


# Criterios de orden disponibles: clave -> (texto visible, orden en MongoDB).
# Siempre se desempata por nombre y _id para que el orden sea estable.
SORT_OPTIONS = {
    "name_asc": ("Nombre (A a Z)", [("name", 1), ("_id", 1)]),
    "price_asc": ("Precio (menor a mayor)", [("price", 1), ("name", 1), ("_id", 1)]),
    "price_desc": ("Precio (mayor a menor)", [("price", -1), ("name", 1), ("_id", 1)]),
}


def build_product_sort(sort):
    """Devuelve (orden de MongoDB o None, lista de errores)."""
    if not sort:
        return None, []

    if sort not in SORT_OPTIONS:
        return None, ["El criterio de orden no es válido."]

    return SORT_OPTIONS[sort][1], []


MAX_STOCK = 2147483647


def validate_movement(form, stock):
    kind = form.get("type", "")
    reason = form.get("reason", "").strip()
    raw_quantity = form.get("quantity", "").strip()
    errors = []
    if kind not in ("entrada", "salida"):
        errors.append("Selecciona una entrada o una salida.")
    if not reason or len(reason) > 250:
        errors.append("El motivo es obligatorio y admite hasta 250 caracteres.")
    if not raw_quantity.isdecimal() or len(raw_quantity) > 10 or int(raw_quantity) < 1:
        errors.append("La cantidad debe ser un entero positivo.")
    if errors:
        return None, errors

    quantity = int(raw_quantity)
    after = stock + quantity if kind == "entrada" else stock - quantity
    if after < 0:
        return None, ["La salida supera el stock disponible."]
    if after > MAX_STOCK:
        return None, [f"El stock no puede superar {MAX_STOCK} unidades."]
    return {
        "type": kind, "quantity": quantity, "reason": reason,
        "before": stock, "after": after,
    }, []


def validate_product(form):
    errors = []

    name = form.get("name", "").strip()
    description = form.get("description", "").strip()
    category = form.get("category", "").strip()
    image = normalize_image(form.get("image"))
    minimum = form.get("min_stock", "").strip() or str(DEFAULT_MIN_STOCK)
    if not minimum.isdecimal() or len(minimum) > 10 or int(minimum) > 2147483647:
        errors.append("El stock mínimo debe ser un entero entre 0 y 2147483647.")

    if not name:
        errors.append("El nombre es obligatorio.")

    if not description:
        errors.append("La descripción es obligatoria.")

    if not category:
        errors.append("La categoría es obligatoria.")

    if image:
        try:
            url = urlparse(image)
            if url.scheme not in ("http", "https") or not url.hostname:
                raise ValueError()
        except ValueError:
            errors.append("Ingrese una URL de imagen válida.")

    try:
        price = Decimal(form.get("price", ""))

        if not price.is_finite() or price <= 0:
            raise ValueError()

        Decimal128(price)

    except (InvalidOperation, ValueError, ArithmeticError):
        errors.append("El precio debe ser un número mayor a cero.")

    try:
        stock = int(form.get("stock", ""))

        if stock < 0 or stock > MAX_STOCK:
            raise ValueError()

    except ValueError:
        errors.append("El stock debe ser un entero no negativo.")

    if errors:
        return None, errors

    product = Product(
        name, description, price,
        stock, category, image, int(minimum)
    )

    return product, []
