
import pytest

from datetime import date

from app.models import (
    Asset,
    AssetAttribute,
    AttributeDefinition
)

from app.routers.asset_router import (
    validate_dynamic_attribute,
    validate_purchase_information,
    validate_common_asset_fields
)


# TEST ATTRIBUTE CREATION

def create_attribute_definition(
    db_session,
    asset_type,
    name,
    key,
    data_type="number",
    required=True
):
    definition = AttributeDefinition(
        asset_type_id=asset_type.asset_type_id,
        attribute_name=name,
        attribute_key=key,
        data_type=data_type,
        is_required=required,
        options=[],
        validation_rules={},
        sort_order=1,
        is_active=True
    )

    db_session.add(definition)
    db_session.flush()

    return definition


# TEST RAM VALIDATION

def test_rejects_zero_ram(
    db_session,
    asset_dependencies
):
    definition = create_attribute_definition(
        db_session,
        asset_dependencies["asset_type"],
        "RAM (GB)",
        "ram_gb"
    )

    attribute = AssetAttribute()

    with pytest.raises(
        ValueError,
        match="greater than zero"
    ):
        validate_dynamic_attribute(
            definition,
            "0",
            attribute
        )


# TEST DISK CAPACITY VALIDATION

def test_rejects_negative_disk_capacity(
    db_session,
    asset_dependencies
):
    definition = create_attribute_definition(
        db_session,
        asset_dependencies["asset_type"],
        "Disk Capacity (GB)",
        "disk_capacity_gb"
    )

    attribute = AssetAttribute()

    with pytest.raises(
        ValueError,
        match="greater than zero"
    ):
        validate_dynamic_attribute(
            definition,
            "-256",
            attribute
        )


# TEST FUTURE PURCHASE DATE

def test_rejects_future_purchase_date():
    future_date = date.today().replace(
        year=date.today().year + 1
    ).isoformat()

    form = {
        "purchase_date": future_date,
        "warranty_expiry": "2028-01-15",
        "purchase_price": "15000"
    }

    with pytest.raises(
        ValueError,
        match="future"
    ):
        validate_purchase_information(form)


# TEST WARRANTY EXPIRY

def test_rejects_warranty_before_purchase_date():
    form = {
        "purchase_date": "2026-06-15",
        "warranty_expiry": "2026-05-15",
        "purchase_price": "15000"
    }

    with pytest.raises(
        ValueError,
        match="Warranty expiry must be after"
    ):
        validate_purchase_information(form)


# TEST DUPLICATE ASSET TAG

def test_rejects_duplicate_asset_tag(
    db_session,
    asset_factory
):
    asset_factory(
        asset_tag="DUPLICATE-LAP-001"
    )

    form = {
        "asset_tag": "DUPLICATE-LAP-001",
        "make": "Dell",
        "model": "Latitude 5420",
        "serial_number": "NEW-SERIAL-001"
    }

    with pytest.raises(
        ValueError,
        match="already in use"
    ):
        validate_common_asset_fields(
            form,
            db_session
        )


# TEST DUPLICATE SERIAL NUMBER

def test_rejects_duplicate_serial_number_for_same_make(
    db_session,
    asset_factory
):
    asset_factory(
        asset_tag="SERIAL-TEST-001"
    )

    form = {
        "asset_tag": "SERIAL-TEST-002",
        "make": "Dell",
        "model": "Latitude 5430",
        "serial_number": "SERIAL-SERIAL-TEST-001"
    }

    with pytest.raises(
        ValueError,
        match="serial number is already registered"
    ):
        validate_common_asset_fields(
            form,
            db_session
        )


# TEST REQUIRED DYNAMIC ATTRIBUTE

def test_rejects_missing_required_dynamic_attribute(
    db_session,
    asset_dependencies,
    test_users,
    authenticated_client
):
    definition = create_attribute_definition(
        db_session,
        asset_dependencies["asset_type"],
        "RAM (GB)",
        "ram_gb",
        required=True
    )

    client = authenticated_client(
        test_users["capturer"]
    )

    form = {
        "csrf_token": "test-csrf-token",
        "asset_type_id": str(
            asset_dependencies["asset_type"].asset_type_id
        ),
        "branch_id": str(
            asset_dependencies["branch"].branch_id
        ),
        "vendor_id": str(
            asset_dependencies["vendor"].vendor_id
        ),
        "asset_tag": "TEST-REQUIRED-001",
        "make": "Dell",
        "model": "Latitude 5420",
        "serial_number": "REQUIRED-SERIAL-001",
        "purchase_date": "2026-06-15",
        "purchase_price": "15000",
        "warranty_expiry": "2027-06-15",
        f"attribute_{definition.attribute_definition_id}": ""
    }

    response = client.post(
        "/assets/capture",
        data=form,
        follow_redirects=False
    )

    print("REDIRECT LOCATION:", response.headers.get("location"))

    assert response.status_code == 200
    assert "RAM (GB) is required." in response.text

    saved_asset = (
        db_session.query(Asset)
        .filter(
            Asset.asset_tag == "TEST-REQUIRED-001"
        )
        .first()
    )

    assert saved_asset is None


# TEST VALID ASSET CAPTURE

def test_accepts_valid_asset_information(
    db_session,
    asset_dependencies,
    test_users,
    authenticated_client
):
    ram_definition = create_attribute_definition(
        db_session,
        asset_dependencies["asset_type"],
        "RAM (GB)",
        "ram_gb"
    )

    disk_definition = create_attribute_definition(
        db_session,
        asset_dependencies["asset_type"],
        "Disk Capacity (GB)",
        "disk_capacity_gb"
    )

    client = authenticated_client(
        test_users["capturer"]
    )

    form = {
        "csrf_token": "test-csrf-token",
        "asset_type_id": str(
            asset_dependencies["asset_type"].asset_type_id
        ),
        "branch_id": str(
            asset_dependencies["branch"].branch_id
        ),
        "vendor_id": str(
            asset_dependencies["vendor"].vendor_id
        ),
        "asset_tag": "VALID-LAP-001",
        "make": "Dell",
        "model": "Latitude 5420",
        "serial_number": "VALID-SERIAL-001",
        "purchase_date": "2026-06-15",
        "purchase_price": "15000",
        "warranty_expiry": "2027-06-15",
        f"attribute_{ram_definition.attribute_definition_id}": "16",
        f"attribute_{disk_definition.attribute_definition_id}": "512"
    }

    response = client.post(
        "/assets/capture",
        data=form,
        follow_redirects=False
    )
    print("REDIRECT LOCATION:", response.headers.get("location"))
    
    assert response.status_code == 303
    assert response.headers["location"] == "/dashboard/capturer"

    saved_asset = (
        db_session.query(Asset)
        .filter(
            Asset.asset_tag == "VALID-LAP-001"
        )
        .first()
    )

    assert saved_asset is not None
    assert saved_asset.approval_status == "draft"

    saved_attributes = (
        db_session.query(AssetAttribute)
        .filter(
            AssetAttribute.asset_id == saved_asset.asset_id
        )
        .all()
    )

    assert len(saved_attributes) == 2

    values = {
        item.attribute_definition_id: item.value_number
        for item in saved_attributes
    }

    assert values[ram_definition.attribute_definition_id] == 16
    assert values[disk_definition.attribute_definition_id] == 512
