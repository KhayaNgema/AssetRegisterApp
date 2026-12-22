
import os
import sys
from pathlib import Path

from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context
from dotenv import load_dotenv


# --------------------------------------------------
# 1. Locate project root
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# --------------------------------------------------
# 2. Load environment variables
# --------------------------------------------------

load_dotenv(PROJECT_ROOT / ".env")


# --------------------------------------------------
# 3. Import database configuration
# --------------------------------------------------

from app.database.connection import Base

from app.models import (
    Role,
    User,
    Vendor,
    Branch,
    AssetType,
    AttributeDefinition,
    Asset,
    AssetAttribute,
    ApprovalHistory,
    ReminderLog
)

# --------------------------------------------------
# 4. Alembic configuration
# --------------------------------------------------

config = context.config

# Configure logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Retrieve database URL from .env
database_url = os.getenv("DATABASE_URL")

if not database_url:
    raise ValueError(
        "DATABASE_URL is missing from the .env file."
    )

# Set database URL dynamically
config.set_main_option(
    "sqlalchemy.url",
    database_url.replace("%", "%%")
)

# SQLAlchemy metadata for migration autogeneration
target_metadata = Base.metadata


# --------------------------------------------------
# 5. Offline migrations
# --------------------------------------------------

def run_migrations_offline() -> None:

    url = config.get_main_option("sqlalchemy.url")

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True
    )

    with context.begin_transaction():
        context.run_migrations()


# --------------------------------------------------
# 6. Online migrations
# --------------------------------------------------

def run_migrations_online() -> None:

    connectable = engine_from_config(
        config.get_section(
            config.config_ini_section,
            {}
        ),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:

        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True
        )

        with context.begin_transaction():
            context.run_migrations()


# --------------------------------------------------
# 7. Execute migrations
# --------------------------------------------------

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
