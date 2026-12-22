from sqlalchemy import text
from app.database.connection import engine


def test_database_connection():
    print("Testing PostgreSQL connection...")

    with engine.connect() as connection:
        result = connection.execute(text("SELECT version()"))
        version = result.scalar()

        print("PostgreSQL connection successful!")
        print(f"Database version: {version}")


if __name__ == "__main__":
    test_database_connection()