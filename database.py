"""Conexión a MongoDB.

Lee la configuración de variables de entorno (o de un archivo .env):
    MONGO_URI  -> por defecto mongodb://localhost:27017/
    MONGO_DB   -> por defecto queso_db2
"""
from os import getenv

from dotenv import load_dotenv
from pymongo import MongoClient

_db = None


def dbConnection():
    """Devuelve la base de datos; el cliente se crea una sola vez."""
    global _db

    if _db is None:
        load_dotenv()
        client = MongoClient(
            getenv("MONGO_URI", "mongodb://localhost:27017/"),
            serverSelectionTimeoutMS=5000,
        )
        _db = client[getenv("MONGO_DB", "queso_db2")]

    return _db
