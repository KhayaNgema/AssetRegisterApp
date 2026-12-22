
import sys
import os
import base64
import json

from pathlib import Path

from dotenv import load_dotenv
from fastapi.testclient import TestClient
from itsdangerous import TimestampSigner
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.engine import make_url

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv(PROJECT_ROOT / ".env")

import pytest

from app.database.connection import Base, get_db
from app.main import app, SECRET_KEY

from app.models import (
    Role,
    User,
    Vendor,
    Branch,
    AssetType,
    Asset
)


# TEST DATABASE CONFIGURATION
def get_test_database_url():
    test_url = os.getenv("TEST_DATABASE_URL")
    normal_url = os.getenv("DATABASE_URL")

    if not test_url:
        raise RuntimeError(
            "TEST_DATABASE_URL is missing from your .env file."
        )

    test_database = make_url(test_url)

    if not test_database.database:
        raise RuntimeError(
            "TEST_DATABASE_URL must specify a database name."
        )

    if "test" not in test_database.database.lower():
        raise RuntimeError(
            "The test database name must contain the word 'test'."
        )

    if normal_url:
        normal_database = make_url(normal_url)

        if (
            test_database.render_as_string(hide_password=False)
            == normal_database.render_as_string(hide_password=False)
        ):
            raise RuntimeError(
                "The test database cannot be the main application database."
            )

    if test_database.get_backend_name() != "postgresql":
        raise RuntimeError(
            "The assessment requires PostgreSQL. SQLite is not allowed."
        )

    return test_url


# TEST ENGINE
@pytest.fixture(scope="session")
def test_engine():
    database_url = get_test_database_url()

    engine = create_engine(
        database_url,
        pool_pre_ping=True,
        echo=False
    )

    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1")

        yield engine

    finally:
        engine.dispose()


# TEST DATABASE SESSION
@pytest.fixture
def db_session(test_engine):
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    connection = test_engine.connect()
    transaction = connection.begin()

    db = Session(
        bind=connection,
        join_transaction_mode="create_savepoint"
    )

    try:
        yield db

    finally:
        db.close()
        transaction.rollback()
        connection.close()


# TEST USERS
@pytest.fixture
def test_users(db_session):
    capturer_role = Role(
        role_name="Capturer"
    )

    approver_role = Role(
        role_name="Approver"
    )

    db_session.add_all([
        capturer_role,
        approver_role
    ])

    db_session.flush()

    capturer = User(
        username="test_capturer",
        firstname="Test",
        lastname="Capturer",
        email="capturer@test.example",
        password_hash="test-password-hash",
        role_id=capturer_role.role_id,
        is_active=True
    )

    approver = User(
        username="test_approver",
        firstname="Test",
        lastname="Approver",
        email="approver@test.example",
        password_hash="test-password-hash",
        role_id=approver_role.role_id,
        is_active=True
    )

    db_session.add_all([
        capturer,
        approver
    ])

    db_session.flush()

    return {
        "capturer": capturer,
        "approver": approver
    }


# ASSET DEPENDENCIES
@pytest.fixture
def asset_dependencies(db_session):
    vendor = Vendor(
        vendor_name="Test IT Supplier",
        contact_person="Test Contact",
        phone_number="0310000000",
        email_address="supplier@test.example"
    )

    branch = Branch(
        branch_name="Test Branch",
        branch_code="TEST01",
        branch_address="Durban, KwaZulu-Natal"
    )

    asset_type = AssetType(
        type_name="Laptop",
        description="Test laptop assets",
        is_active=True
    )

    db_session.add_all([
        vendor,
        branch,
        asset_type
    ])

    db_session.flush()

    return {
        "vendor": vendor,
        "branch": branch,
        "asset_type": asset_type
    }


# ASSET FACTORY
@pytest.fixture
def asset_factory(
    db_session,
    test_users,
    asset_dependencies
):
    def create_asset(
        asset_tag="TEST-LAP-001",
        approval_status="pending_approval",
        created_by=None
    ):
        capturer = created_by or test_users["capturer"]

        asset = Asset(
            asset_tag=asset_tag,
            asset_type_id=asset_dependencies["asset_type"].asset_type_id,
            make="Dell",
            model="Latitude 5420",
            serial_number=f"SERIAL-{asset_tag}",
            branch_id=asset_dependencies["branch"].branch_id,
            vendor_id=asset_dependencies["vendor"].vendor_id,
            created_by_user_id=capturer.user_id,
            operational_status="in_stock",
            approval_status=approval_status,
            purchase_price=15000.00
        )

        db_session.add(asset)
        db_session.flush()

        return asset

    return create_asset

# AUTHENTICATED TEST CLIENT

@pytest.fixture
def authenticated_client(db_session):
    clients = []

    def create_client(user):

        # Preserve test setup records in the outer test transaction.
        db_session.commit()

        def override_get_db():
            yield db_session

        app.dependency_overrides[get_db] = override_get_db

        client = TestClient(app)

        session_data = {
            "user_id": user.user_id,
            "username": user.username,
            "role": user.role.role_name,
            "csrf_token": "test-csrf-token"
        }

        encoded_session = base64.b64encode(
            json.dumps(session_data).encode("utf-8")
        )

        signer = TimestampSigner(str(SECRET_KEY))

        signed_session = signer.sign(encoded_session)

        client.cookies.set(
            "asset_register_session",
            signed_session.decode("utf-8")
        )

        clients.append(client)

        return client

    try:
        yield create_client

    finally:
        for client in clients:
            client.close()

        app.dependency_overrides.pop(get_db, None)