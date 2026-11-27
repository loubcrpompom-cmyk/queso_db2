from decimal import Decimal, InvalidOperation
from bson.decimal128 import Decimal128
from bson.errors import InvalidDocument
from urllib.parse import urlparse

class Product:

    def __init__(self, name, description, price,
                 stock, category, image):

        self.name = name
        self.description = description
        self.price = price
        self.stock = stock
        self.category = category
        self.image = image

    def toDBCollection(self):
        return {
            "name": self.name,
            "description": self.description,
            "price": Decimal128(self.price),
            "stock": self.stock,
            "category": self.category,
            "image": self.image
        }


def validate_product(form):
    errors = []

    name = form.get("name", "").strip()
    description = form.get("description", "").strip()
    category = form.get("category", "").strip()
    image = form.get("image", "").strip()

    if not name:
        errors.append("El nombre es obligatorio.")

    if not description:
        errors.append("La descripción es obligatoria.")

    if not category:
        errors.append("La categoría es obligatoria.")

    if not image:
        errors.append("La imagen es obligatoria.")
    else:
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

        if stock < 0 or stock > 2147483647:
            raise ValueError()

    except ValueError:
        errors.append("El stock debe ser un entero no negativo.")

    if errors:
        return None, errors

    product = Product(
        name, description, price,
        stock, category, image
    )

    return product, []