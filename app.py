from flask import (
    Flask, render_template, request,
    redirect, url_for, abort
)
from bson.objectid import ObjectId

import database as dbase
from product import build_product_filters, validate_product

app = Flask(__name__)

db = dbase.dbConnection()
products = db["products"]


@app.route("/")
def home():
    return redirect(url_for("inventory"))


@app.route("/products")
def inventory():
    filters = {
        field: request.args.get(field, "").strip()
        for field in ("name", "category", "min_price", "max_price")
    }
    query, errors = build_product_filters(filters)
    categories = sorted(
        {category for category in products.distinct("category")
         if isinstance(category, str) and category.strip()},
        key=str.casefold,
    )

    return render_template(
        "index.html",
        products=products.find(query) if not errors else [],
        categories=categories,
        filters=filters,
        filters_active=any(filters.values()),
        errors=errors,
    ), 400 if errors else 200


@app.route("/products/new", methods=["GET", "POST"])
def new_product():

    if request.method == "POST":

        product, errors = validate_product(request.form)

        if errors:
            return render_template(
                "new.html",
                errors=errors,
                form=request.form
            ), 400

        products.insert_one(product.toDBCollection())

        return redirect(url_for("inventory"))

    return render_template(
        "new.html",
        errors=[],
        form={}
    )


@app.route("/products/<id>")
def product_detail(id):

    if not ObjectId.is_valid(id):
        return render_template("product_not_found.html"), 404

    product = products.find_one({
        "_id": ObjectId(id)
    })

    if product is None:
        return render_template("product_not_found.html"), 404

    return render_template(
        "details.html",
        product=product,
        can_delete="delete_product" in app.view_functions,
    )


@app.route("/products/<id>/edit", methods=["GET", "POST"])
def edit_product(id):

    if not ObjectId.is_valid(id):
        abort(404)

    existing_product = products.find_one({
        "_id": ObjectId(id)
    })

    if existing_product is None:
        abort(404)

    if request.method == "POST":

        product, errors = validate_product(request.form)

        if errors:
            return render_template(
                "edit.html",
                errors=errors,
                form=existing_product,
                product_id=id
            ), 400

        products.update_one(
            {"_id": ObjectId(id)},
            {"$set": product.toDBCollection()}
        )

        return redirect(url_for("product_detail", id=id))

    return render_template(
        "edit.html",
        errors=[],
        form=existing_product,
        product_id=id
    )

if __name__ == "__main__":
    app.run(debug=True, port=4000)
