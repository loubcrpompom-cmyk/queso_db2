from decimal import Decimal

from bson.decimal128 import Decimal128
from flask import Blueprint, abort, redirect, render_template, request, url_for


import repository
from notifications import generate_notification, check_out_of_stock
from product import (SORT_OPTIONS, build_product_filters, build_product_sort,
                     validate_movement, validate_product)

bp = Blueprint("products", __name__)

FILTER_FIELDS = ("name", "category", "min_price", "max_price")
NOTIFICATION_TYPES = {
    "PRODUCT_CREATED": "Registro",
    "PRODUCT_UPDATED": "Actualización",
    "PRODUCT_DELETED": "Eliminación",
    "OUT_OF_STOCK": "Sin stock",
}


@bp.route("/notifications")
def notification_history():
    event_type = request.args.get("type", "")
    if event_type and event_type not in NOTIFICATION_TYPES:
        abort(400, description="Tipo de notificación inválido.")

    return render_template(
        "notifications.html",
        notifications=repository.list_notifications(event_type),
        notification_types=NOTIFICATION_TYPES,
        selected_type=event_type,
        unread_count=repository.count_unread_notifications(),
    )


@bp.post("/notifications/<id>/read")
def read_notification(id):
    if not repository.mark_notification_read(id):
        abort(404, description="No se encontró la notificación.")

    event_type = request.form.get("type", "")
    if event_type in NOTIFICATION_TYPES:
        return redirect(url_for("products.notification_history", type=event_type), code=303)
    return redirect(url_for("products.notification_history"), code=303)


def product_not_found():
    return render_template("product_not_found.html"), 404


@bp.route("/")
def home():
    return redirect(url_for("products.inventory"))


@bp.route("/products")
def inventory():
    filters = {
        field: request.args.get(field, "").strip()
        for field in FILTER_FIELDS
    }
    sort = request.args.get("sort", "").strip()

    query, errors = build_product_filters(filters)
    sort_order, sort_errors = build_product_sort(sort)
    errors += sort_errors

    return render_template(
        "index.html",
        products=(repository.list_products(query, sort_order)
                  if not errors else []),
        categories=repository.list_categories(),
        summary=repository.inventory_summary(),
        filters=filters,
        filters_active=any(filters.values()),
        sort=sort,
        sort_options=SORT_OPTIONS,
        errors=errors,
    ), 400 if errors else 200


@bp.get("/products/restock")
def restock():
    return render_template("restock.html", products=repository.products_to_restock())


@bp.route("/products/new", methods=["GET", "POST"])
def new_product():
    if request.method == "POST":
        product, errors = validate_product(request.form)

        if errors:
            return render_template(
                "new.html", errors=errors, form=request.form
            ), 400

        product_id = repository.insert_product(product)

        product_data = product.toDBCollection()

        generate_notification(
            "PRODUCT_CREATED",
            product_id,
            product_data
        )

        check_out_of_stock(product_id, product_data)
        return redirect(url_for("products.inventory"))

    return render_template("new.html", errors=[], form={})


@bp.route("/products/<id>")
def product_detail(id):
    product = repository.find_product(id)

    if product is None:
        return product_not_found()

    return render_template("details.html", product=product)


@bp.route("/products/<id>/movements/new", methods=["GET", "POST"])
def new_movement(id):
    product = repository.find_product(id)
    if product is None:
        return product_not_found()

    errors = []
    status = 200
    if request.method == "POST":
        movement, errors = validate_movement(request.form, product["stock"])
        status = 400
        if not errors:
            updated = repository.register_movement(id, movement)
            if updated is not None:
                generate_notification("PRODUCT_UPDATED", id, updated)
                check_out_of_stock(id, updated, previous_stock=movement["before"])
                return redirect(url_for("products.product_detail", id=id), code=303)

            product = repository.find_product(id)
            if product is None:
                return product_not_found()
            errors = ["El stock cambió. Revisa el saldo antes de volver a guardar."]
            status = 409

    return render_template(
        "movement.html", product=product, form=request.form, errors=errors
    ), status


@bp.route("/products/<id>/edit", methods=["GET", "POST"])
def edit_product(id):
    existing_product = repository.find_product(id)

    if existing_product is None:
        return product_not_found()

    if request.method == "POST":
        form = request.form.to_dict()
        form["stock"] = existing_product["stock"]
        product, errors = validate_product(form)

        if errors:
            return render_template(
                "edit.html",
                errors=errors,
                form=form,
                product_id=id,
            ), 400

        updated = repository.update_product(id, product)
        if updated is None:
            return product_not_found()

        generate_notification("PRODUCT_UPDATED", id, updated)
        return redirect(url_for("products.product_detail", id=id))

    return render_template(
        "edit.html", errors=[], form=existing_product, product_id=id
    )


@bp.route("/products/<id>/delete", methods=["GET", "POST"])
def delete_product(id):
    if request.method == "POST":
        product = repository.delete_product(id)
        if product is None:
            return product_not_found()

        generate_notification(
            "PRODUCT_DELETED",
            id,
            product
        )

        return redirect(url_for("products.inventory"))

    product = repository.find_product(id)
    if product is None:
        return product_not_found()

    return render_template("delete.html", product=product)


@bp.get("/products/<id>/movements")
def movement_history(id):
    kind = request.args.get("type", "")
    if kind not in ("", "entrada", "salida"):
        abort(400, description="Tipo de movimiento inválido.")

    product = repository.movement_history(id, kind)
    if product is None:
        return product_not_found()
    return render_template("movements.html", product=product, selected_type=kind)


@bp.route("/products/report", methods=["GET", "POST"])
def inventory_report():
    report = repository.inventory_report_by_category()
    if request.method == "POST":
        report_id = repository.save_inventory_report(report)
        return redirect(url_for("products.report_detail", id=report_id), code=303)
    return render_inventory_report("report.html", report)


@bp.route("/reports")
def report_history():
    return render_template("reports.html", reports=repository.list_inventory_reports())


@bp.route("/reports/<id>")
def report_detail(id):
    snapshot = repository.find_inventory_report(id)
    if snapshot is None:
        abort(404, description="No se encontró el reporte solicitado.")
    return render_inventory_report(
        "report_detail.html", snapshot["categories"], snapshot["generated_at"]
    )


def render_inventory_report(template, report, generated_at=None):
    for category in report:
        value = category["total_value"]
        category["total_value"] = (
            value.to_decimal() if isinstance(value, Decimal128) else Decimal(str(value))
        )
    return render_template(
        template,
        report=report,
        generated_at=generated_at,
        total_categories=len(report),
        total_products=sum(category["total_products"] for category in report),
        total_stock=sum(category["total_stock"] for category in report),
        total_value=sum((category["total_value"] for category in report), Decimal("0")),
    )
