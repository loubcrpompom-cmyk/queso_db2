from decimal import Decimal

from bson.decimal128 import Decimal128
from flask import Blueprint, abort, redirect, render_template, request, url_for


import repository
from product import build_product_filters, validate_product
from notifications import generate_notification, check_out_of_stock

bp = Blueprint("products", __name__)

FILTER_FIELDS = ("name", "category", "min_price", "max_price")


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
    query, errors = build_product_filters(filters)

    return render_template(
        "index.html",
        products=repository.list_products(query) if not errors else [],
        categories=repository.list_categories(),
        filters=filters,
        filters_active=any(filters.values()),
        errors=errors,
    ), 400 if errors else 200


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


@bp.route("/products/<id>/edit", methods=["GET", "POST"])
def edit_product(id):
    existing_product = repository.find_product(id)

    if existing_product is None:
        return product_not_found()

    if request.method == "POST":
        product, errors = validate_product(request.form)

        if errors:
            return render_template(
                "edit.html",
                errors=errors,
                form=existing_product,
                product_id=id,
            ), 400

        previous_product = repository.update_product(id, product)
        if previous_product is None:
            return product_not_found()

        product_data = product.toDBCollection()

        generate_notification(
            "PRODUCT_UPDATED",
            id,
            product_data
        )

        check_out_of_stock(
            id,
            product_data,
            previous_stock=previous_product["stock"]
        )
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
