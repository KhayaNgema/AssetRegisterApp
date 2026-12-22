
from decimal import Decimal

from sqlalchemy.orm import Session

from app.database.connection import SessionLocal
from app.models import (
    Role,
    User,
    Vendor,
    Branch,
    AssetType,
    AttributeDefinition
)
from app.services.auth_service import hash_password


def get_or_create_role(db: Session, role_name: str):
    role = (
        db.query(Role)
        .filter(Role.role_name == role_name)
        .first()
    )

    if role is None:
        role = Role(role_name=role_name)
        db.add(role)
        db.flush()

    return role


def get_or_create_user(
    db: Session,
    username: str,
    firstname: str,
    lastname: str,
    email: str,
    password: str,
    role_id: int
):
    user = (
        db.query(User)
        .filter(User.username == username)
        .first()
    )

    if user is None:
        user = User(
            username=username,
            firstname=firstname,
            lastname=lastname,
            email=email,
            password_hash=hash_password(password),
            role_id=role_id,
            is_active=True
        )
        db.add(user)

    return user


def get_or_create_vendor(
    db: Session,
    vendor_name: str,
    contact_person: str,
    phone_number: str,
    email_address: str
):
    vendor = (
        db.query(Vendor)
        .filter(Vendor.vendor_name == vendor_name)
        .first()
    )

    if vendor is None:
        vendor = Vendor(
            vendor_name=vendor_name,
            contact_person=contact_person,
            phone_number=phone_number,
            email_address=email_address
        )
        db.add(vendor)

    return vendor


def get_or_create_branch(
    db: Session,
    branch_name: str,
    branch_code: str,
    branch_address: str
):
    branch = (
        db.query(Branch)
        .filter(Branch.branch_code == branch_code)
        .first()
    )

    if branch is None:
        branch = Branch(
            branch_name=branch_name,
            branch_code=branch_code,
            branch_address=branch_address
        )
        db.add(branch)

    return branch


def get_or_create_asset_type(
    db: Session,
    type_name: str,
    description: str
):
    asset_type = (
        db.query(AssetType)
        .filter(AssetType.type_name == type_name)
        .first()
    )

    if asset_type is None:
        asset_type = AssetType(
            type_name=type_name,
            description=description,
            is_active=True
        )
        db.add(asset_type)
        db.flush()

    return asset_type


def get_or_create_attribute(
    db: Session,
    asset_type_id: int,
    attribute_name: str,
    attribute_key: str,
    data_type: str,
    is_required: bool = False,
    options: list | None = None,
    validation_rules: dict | None = None,
    sort_order: int = 0
):
    attribute = (
        db.query(AttributeDefinition)
        .filter(
            AttributeDefinition.asset_type_id == asset_type_id,
            AttributeDefinition.attribute_key == attribute_key
        )
        .first()
    )

    if attribute is None:
        attribute = AttributeDefinition(
            asset_type_id=asset_type_id,
            attribute_name=attribute_name,
            attribute_key=attribute_key,
            data_type=data_type,
            is_required=is_required,
            options=options,
            validation_rules=validation_rules,
            sort_order=sort_order,
            is_active=True
        )
        db.add(attribute)


def seed_database():

    db = SessionLocal()

    try:

        # Roles
        capturer_role = get_or_create_role(db, "Capturer")
        approver_role = get_or_create_role(db, "Approver")

        db.flush()

        # User accounts
        get_or_create_user(
            db,
            username="capturer",
            firstname="Xoliswa",
            lastname="Msweli",
            email="capturer@royaltyers.com",
            password="@Pass01",
            role_id=capturer_role.role_id
        )

        get_or_create_user(
            db,
            username="approver",
            firstname="Khayalethu",
            lastname= "Ngema",
            email="approver@royaltyers.com",
            password="@Pass01",
            role_id=approver_role.role_id
        )

        # Vendors
        get_or_create_vendor(
            db,
            "Tech Solutions",
            "Loraine Singh",
            "+27815678890",
            "sales@techsolutions.com"
        )

        get_or_create_vendor(
            db,
            "Office Equipment Suppliers",
            "Mary Jonathan",
            "0315550102",
            "sales@officeequipment.com"
        )

        # Branch
        get_or_create_branch(
            db,
            "Head Office",
            "HO001",
            "Phoenix, Durban, KwaZulu-Natal, 4001"
        )

        db.flush()

        # Asset types
        laptop = get_or_create_asset_type(
            db,
            "Laptop",
            "Portable computing equipment"
        )

        ups = get_or_create_asset_type(
            db,
            "UPS",
            "Uninterruptible power supply equipment"
        )

        monitor = get_or_create_asset_type(
            db,
            "Monitor",
            "Computer display equipment"
        )

        db.flush()

        # Laptop attributes
        laptop_attributes = [
            ("CPU Model", "cpu_model", "text", True),
            ("RAM (GB)", "ram_gb", "number", True),
            ("Disk Type", "disk_type", "select", True),
            ("Disk Capacity (GB)", "disk_capacity_gb", "number", True),
            ("Operating System", "operating_system", "text", True),
            ("Operating System Version", "os_version", "text", False),
            ("Serial Number", "serial_number", "text", True),
            ("Hostname", "hostname", "text", True)
        ]

        for index, item in enumerate(laptop_attributes):
            name, key, data_type, required = item

            get_or_create_attribute(
                db,
                laptop.asset_type_id,
                name,
                key,
                data_type,
                required,
                options=["SSD", "HDD"] if key == "disk_type" else None,
                validation_rules={
                    "min": 1
                } if key in ["ram_gb", "disk_capacity_gb"] else None,
                sort_order=index + 1
            )

        # UPS attributes
        ups_attributes = [
            ("Capacity (VA)", "capacity_va", "number", True),
            ("Capacity (kW)", "capacity_kw", "number", False),
            ("Input Voltage", "input_voltage", "number", True),
            ("Output Voltage", "output_voltage", "number", True),
            ("Battery Count", "battery_count", "number", True),
            ("Battery Replacement Date", "replacement_date", "date", False)
        ]

        for index, item in enumerate(ups_attributes):
            name, key, data_type, required = item

            get_or_create_attribute(
                db,
                ups.asset_type_id,
                name,
                key,
                data_type,
                required,
                validation_rules={
                    "min": 0
                } if data_type == "number" else None,
                sort_order=index + 1
            )

        # Monitor attributes
        monitor_attributes = [
            ("Screen Size (inches)", "screen_size", "number", True),
            ("Resolution", "resolution", "text", True),
            ("Panel Type", "panel_type", "select", False),
            ("Ports", "ports", "text", False)
        ]

        for index, item in enumerate(monitor_attributes):
            name, key, data_type, required = item

            get_or_create_attribute(
                db,
                monitor.asset_type_id,
                name,
                key,
                data_type,
                required,
                options=["IPS", "VA", "TN", "OLED"] if key == "panel_type" else None,
                sort_order=index + 1
            )

        db.commit()

        print("Database seeding completed successfully!")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
