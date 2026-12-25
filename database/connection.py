
import os
import psycopg2

from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

BASE_DIR = Path(__file__).resolve().parents[1]

load_dotenv(BASE_DIR / ".env")

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5433"))
DB_NAME = os.getenv("DB_NAME", "ev_highway_db")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD")

if not DB_PASSWORD:
    raise ValueError("DB_PASSWORD is missing in .env")


def get_connection():

    connection = psycopg2.connect(

        host=DB_HOST,

        port=DB_PORT,

        database=DB_NAME,

        user=DB_USER,

        password=DB_PASSWORD,

        connect_timeout=10
    )

    return connection


def get_engine():

    database_url = URL.create(

        drivername="postgresql+psycopg2",

        username=DB_USER,

        password=DB_PASSWORD,

        host=DB_HOST,

        port=DB_PORT,

        database=DB_NAME
    )

    engine = create_engine(

        database_url,

        pool_pre_ping=True,

        pool_size=5,

        max_overflow=10
    )

    return engine
