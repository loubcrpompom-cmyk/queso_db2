"""Rutas HTTP del inventario (Blueprint `products`)."""
from flask import Blueprint, redirect, render_template, request, url_for

import repository
from product import (SORT_OPTIONS, build_product_filters, build_product_sort,
                     validate_product)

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
    sort = request.args.get("sort", "").strip()

    query, errors = build_product_filters(filters)
    sort_order, sort_errors = build_product_sort(sort)
    errors += sort_errors

    return render_template(
        "index.html",
        products=(repository.list_products(query, sort_order)
                  if not errors else []),
        categories=repository.list_categories(),
        filters=filters,
        filters_active=any(filters.values()),
        sort=sort,
        sort_options=SORT_OPTIONS,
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

        repository.insert_product(product)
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

        repository.update_product(id, product)
        return redirect(url_for("products.product_detail", id=id))

    return render_template(
        "edit.html", errors=[], form=existing_product, product_id=id
    )


@bp.route("/products/<id>/delete", methods=["GET", "POST"])
def delete_product(id):
    if request.method == "POST":
        if not repository.delete_product(id):
            return product_not_found()
        return redirect(url_for("products.inventory"))

    product = repository.find_product(id)

    if product is None:
        return product_not_found()

    return render_template("delete.html", product=product)
