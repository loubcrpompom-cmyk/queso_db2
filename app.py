"""Punto de entrada de la aplicación Flask (application factory)."""
from flask import Flask, render_template
from pymongo.errors import ConnectionFailure

from routes import bp as products_bp


def create_app():
    app = Flask(__name__)
    app.register_blueprint(products_bp)

    @app.errorhandler(ConnectionFailure)
    def database_unavailable(error):
        app.logger.error("Error de MongoDB: %s", error)
        return render_template("db_error.html"), 503

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True, port=4000)
