
from flask import Flask, render_template, url_for
from pymongo.errors import ConnectionFailure

from routes import bp as products_bp
from product import DEFAULT_MIN_STOCK, normalize_image


def create_app():
    app = Flask(__name__)
    app.register_blueprint(products_bp)
    app.jinja_env.globals["default_min_stock"] = DEFAULT_MIN_STOCK

    @app.template_global()
    def default_product_image():
        return url_for(
            "static",
            filename="img/prenda-sin-imagen.png"
        )

    @app.template_global()
    def product_image(image=None):
        return normalize_image(image) or default_product_image()

    @app.errorhandler(ConnectionFailure)
    def database_unavailable(error):
        app.logger.error("Error de MongoDB: %s", error)
        return render_template("db_error.html"), 503

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True, port=4000)
