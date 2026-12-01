from os import getenv

from dotenv import load_dotenv
from pymongo import MongoClient


def dbConnection():
    load_dotenv()
    client = MongoClient(getenv("MONGO_URI", "mongodb://localhost:27017/"))
    return client[getenv("MONGO_DB", "queso_db2")]
