
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL is missing from your .env file.")

database_url = make_url(DATABASE_URL)

if database_url.get_backend_name() != "postgresql":
    raise ValueError("This application requires PostgreSQL.")

TEST_DATABASE_NAME = "asset_register_test_db"


def create_test_database():
    if database_url.database == TEST_DATABASE_NAME:
        raise ValueError(
            "Cannot create the test database while connected to it."
        )

    admin_engine = create_engine(
        database_url,
        isolation_level="AUTOCOMMIT",
        pool_pre_ping=True
    )

    try:
        with admin_engine.connect() as connection:
            database_exists = connection.execute(
                text(
                    "SELECT 1 FROM pg_database "
                    "WHERE datname = :database_name"
                ),
                {"database_name": TEST_DATABASE_NAME}
            ).scalar()

            if database_exists:
                print("Test database already exists.")
            else:
                connection.execute(
                    text(
                        f'CREATE DATABASE "{TEST_DATABASE_NAME}"'
                    )
                )
                print("Test database created successfully.")

    finally:
        admin_engine.dispose()

    test_database_url = database_url.set(
        database=TEST_DATABASE_NAME
    )

    test_engine = create_engine(
        test_database_url,
        pool_pre_ping=True
    )

    try:
        with test_engine.connect() as connection:
            version = connection.execute(
                text("SELECT version()")
            ).scalar()

            print("Test database connection successful!")
            print(version)

    finally:
        test_engine.dispose()


if __name__ == "__main__":
    create_test_database()
