
import hmac

from datetime import date
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from sqlalchemy import or_, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.database.connection import get_db

from app.models import (
    Asset,
    AssetType,
    AttributeDefinition,
    AssetAttribute,
    ApprovalHistory,
    Branch,
    Vendor,
    User
)


router = APIRouter(
    prefix="/assets",
    tags=["Assets"]
)

templates = Jinja2Templates(
    directory="app/templates"
)


# AUTHENTICATION

def get_current_capturer(
    request: Request,
    db: Session
):
    user_id = request.session.get("user_id")

    if (
        not user_id
        or request.session.get("role") != "Capturer"
    ):
        return None

    user = (
        db.query(User)
        .filter(
            User.user_id == user_id,
            User.is_active.is_(True)
        )
        .first()
    )

    if user is None:
        request.session.clear()

    return user


def get_current_user(
    request: Request,
    db: Session
):
    user_id = request.session.get("user_id")

    if not user_id:
        return None

    user = (
        db.query(User)
        .options(
            joinedload(User.role)
        )
        .filter(
            User.user_id == user_id,
            User.is_active.is_(True)
        )
        .first()
    )

    if user is None:
        request.session.clear()

    return user


# CSRF VALIDATION

def validate_csrf_token(
    request: Request,
    submitted_token
):
    stored_token = request.session.get("csrf_token")

    return (
        stored_token is not None
        and submitted_token is not None
        and hmac.compare_digest(
            str(stored_token),
            str(submitted_token)
        )
    )


# COMMON VALIDATION

def parse_positive_id(value):
    try:
        parsed_value = int(value)

        if parsed_value <= 0:
            return None

        return parsed_value

    except (ValueError, TypeError):
        return None


def parse_optional_date(value, field_name):
    if not value:
        return None

    try:
        return date.fromisoformat(str(value))

    except (ValueError, TypeError):
        raise ValueError(
            f"Please enter a valid {field_name}."
        )


# PURCHASE INFORMATION VALIDATION

def validate_purchase_information(form):
    purchase_date = parse_optional_date(
        form.get("purchase_date"),
        "purchase date"
    )

    warranty_expiry = parse_optional_date(
        form.get("warranty_expiry"),
        "warranty expiry date"
    )

    if not purchase_date:
        raise ValueError(
            "Purchase date is required."
        )

    if purchase_date > date.today():
        raise ValueError(
            "Purchase date cannot be in the future."
        )

    if (
        warranty_expiry
        and warranty_expiry <= purchase_date
    ):
        raise ValueError(
            "Warranty expiry must be after the purchase date."
        )

    purchase_price_value = form.get("purchase_price")

    if not purchase_price_value:
        raise ValueError(
            "Purchase price is required."
        )

    try:
        purchase_price = Decimal(
            str(purchase_price_value)
        )

    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(
            "Please enter a valid purchase price."
        )

    if (
        not purchase_price.is_finite()
        or purchase_price < 0
    ):
        raise ValueError(
            "Purchase price cannot be negative."
        )

    if purchase_price > Decimal("9999999999.99"):
        raise ValueError(
            "Purchase price exceeds the allowed limit."
        )

    return (
        purchase_date,
        warranty_expiry,
        purchase_price
    )

def validate_common_asset_fields(
    form,
    db,
    asset_id=None
):
    asset_tag = str(
        form.get("asset_tag", "")
    ).strip()

    make = str(
        form.get("make", "")
    ).strip()

    model = str(
        form.get("model", "")
    ).strip()

    serial_number = str(
        form.get("serial_number", "")
    ).strip() or None

    if not asset_tag or not make or not model:
        raise ValueError(
            "Asset tag, make and model are required."
        )

    tag_query = db.query(Asset).filter(
        Asset.asset_tag == asset_tag
    )

    if asset_id is not None:
        tag_query = tag_query.filter(
            Asset.asset_id != asset_id
        )

    if tag_query.first():
        raise ValueError(
            "This asset tag is already in use."
        )

    if serial_number:
        serial_query = (
            db.query(Asset)
            .filter(
                Asset.make == make,
                Asset.serial_number == serial_number
            )
        )

        if asset_id is not None:
            serial_query = serial_query.filter(
                Asset.asset_id != asset_id
            )

        if serial_query.first():
            raise ValueError(
                "This serial number is already registered for this make."
            )

    return (
        asset_tag,
        make,
        model,
        serial_number
    )


def validate_dynamic_attribute(
    definition,
    raw_value,
    attribute
):
    data_type = definition.data_type.lower()

    if data_type in ("number", "integer", "decimal"):
        try:
            number = Decimal(raw_value)

        except InvalidOperation:
            raise ValueError(
                f"{definition.attribute_name} must be a valid number."
            )

        if not number.is_finite() or number <= 0:
            raise ValueError(
                f"{definition.attribute_name} must be greater than zero."
            )

        if (
            data_type == "integer"
            and number != number.to_integral_value()
        ):
            raise ValueError(
                f"{definition.attribute_name} must be a whole number."
            )

        attribute.value_number = number

    elif data_type == "boolean":
        if raw_value.lower() not in ("true", "false"):
            raise ValueError(
                f"Invalid value for {definition.attribute_name}."
            )

        attribute.value_boolean = (
            raw_value.lower() == "true"
        )

    elif data_type == "date":
        attribute.value_date = parse_optional_date(
            raw_value,
            definition.attribute_name
        )

    elif data_type == "select":
        options = definition.options or []

        if raw_value not in options:
            raise ValueError(
                f"Invalid selection for {definition.attribute_name}."
            )

        attribute.value_text = raw_value

    else:
        attribute.value_text = raw_value


# MY SUBMISSIONS

@router.get("/my-submissions")
def my_submissions(
    request: Request,
    db: Session = Depends(get_db)
):
    user = get_current_capturer(
        request,
        db
    )

    if user is None:
        return RedirectResponse(
            "/auth/login",
            status_code=303
        )

    search = request.query_params.get(
        "search",
        ""
    ).strip()

    selected_status = request.query_params.get(
        "status",
        ""
    ).strip()

    query = (
        db.query(Asset)
        .options(
            joinedload(Asset.asset_type),
            joinedload(Asset.branch),
            joinedload(Asset.vendor)
        )
        .filter(
            Asset.created_by_user_id == user.user_id
        )
    )

    if search:
        search_term = f"%{search}%"

        query = query.filter(
            or_(
                Asset.asset_tag.ilike(search_term),
                Asset.make.ilike(search_term),
                Asset.model.ilike(search_term),
                Asset.serial_number.ilike(search_term)
            )
        )

    valid_statuses = (
        "draft",
        "pending_approval",
        "rejected",
        "approved"
    )

    if selected_status in valid_statuses:
        query = query.filter(
            Asset.approval_status == selected_status
        )
    else:
        selected_status = ""

    assets = (
        query
        .order_by(
            Asset.created_at.desc(),
            Asset.asset_id.desc()
        )
        .all()
    )

    # SUBMISSION STATISTICS

    base_query = db.query(Asset).filter(
        Asset.created_by_user_id == user.user_id
    )

    total = base_query.count()

    draft_total = base_query.filter(
        Asset.approval_status == "draft"
    ).count()

    pending_total = base_query.filter(
        Asset.approval_status == "pending_approval"
    ).count()

    rejected_total = base_query.filter(
        Asset.approval_status == "rejected"
    ).count()

    approved_total = base_query.filter(
        Asset.approval_status == "approved"
    ).count()

    statistics = {
        "total": total,
        "draft": draft_total,
        "pending": pending_total,
        "rejected": rejected_total,
        "approved": approved_total
    }

    return templates.TemplateResponse(
        request=request,
        name="my_submissions.html",
        context={
            "user": user,
            "assets": assets,
            "statistics": statistics,
            "search": search,
            "selected_status": selected_status,
            "csrf_token": request.session.get("csrf_token")
        }
    )


# RENDER ASSET CAPTURE PAGE

def render_capture_page(
    request: Request,
    db: Session,
    user,
    error=None,
    form_data=None,
    selected_type=None,
    edit_mode=False,
    asset=None
):
    asset_types = (
        db.query(AssetType)
        .filter(
            AssetType.is_active.is_(True)
        )
        .order_by(
            AssetType.type_name
        )
        .all()
    )

    branches = (
        db.query(Branch)
        .order_by(
            Branch.branch_name
        )
        .all()
    )

    vendors = (
        db.query(Vendor)
        .order_by(
            Vendor.vendor_name
        )
        .all()
    )

    attributes = []

    if selected_type:
        attributes = (
            db.query(AttributeDefinition)
            .filter(
                AttributeDefinition.asset_type_id == selected_type,
                AttributeDefinition.is_active.is_(True)
            )
            .order_by(
                AttributeDefinition.sort_order
            )
            .all()
        )

        attributes = [
            attribute
            for attribute in attributes
            if attribute.attribute_key != "serial_number"
        ]

    return templates.TemplateResponse(
        request=request,
        name="capture_asset.html",
        context={
            "user": user,
            "asset_types": asset_types,
            "branches": branches,
            "vendors": vendors,
            "attributes": attributes,
            "selected_type": selected_type,
            "form_data": form_data or {},
            "error": error,
            "csrf_token": request.session.get("csrf_token"),
            "edit_mode": edit_mode,
            "asset": asset
        }
    )


# GET: CAPTURE ASSET PAGE

@router.get("/capture")
def capture_asset_page(
    request: Request,
    asset_type_id: int | None = None,
    db: Session = Depends(get_db)
):
    user = get_current_capturer(
        request,
        db
    )

    if user is None:
        return RedirectResponse(
            "/auth/login",
            status_code=303
        )

    if asset_type_id is not None:
        selected_asset_type = (
            db.query(AssetType)
            .filter(
                AssetType.asset_type_id == asset_type_id,
                AssetType.is_active.is_(True)
            )
            .first()
        )

        if selected_asset_type is None:
            asset_type_id = None

    return render_capture_page(
        request=request,
        db=db,
        user=user,
        selected_type=asset_type_id
    )


# APPROVED ASSET REGISTER

@router.get("/register")
def asset_register(
    request: Request,
    db: Session = Depends(get_db)
):
    user = get_current_user(
        request,
        db
    )

    if user is None:
        return RedirectResponse(
            "/auth/login",
            status_code=303
        )

    search = request.query_params.get(
        "search",
        ""
    ).strip()

    selected_type = request.query_params.get(
        "asset_type",
        ""
    ).strip()

    selected_branch = request.query_params.get(
        "branch",
        ""
    ).strip()

    selected_status = request.query_params.get(
        "status",
        ""
    ).strip()

    try:
        page = max(
            int(request.query_params.get("page", "1")),
            1
        )

    except (ValueError, TypeError):
        page = 1

    per_page = 10

    # LOAD FILTER OPTIONS

    asset_types = (
        db.query(AssetType)
        .filter(
            AssetType.is_active.is_(True)
        )
        .order_by(
            AssetType.type_name
        )
        .all()
    )

    branches = (
        db.query(Branch)
        .order_by(
            Branch.branch_name
        )
        .all()
    )

    operational_statuses = [
        "in_use",
        "in_stock",
        "repair",
        "disposed"
    ]

    # APPROVED ASSETS ONLY

    query = (
        db.query(Asset)
        .options(
            joinedload(Asset.asset_type),
            joinedload(Asset.branch),
            joinedload(Asset.assigned_user)
        )
        .filter(
            Asset.approval_status == "approved"
        )
    )

    # SEARCH

    if search:
        search_term = f"%{search}%"

        query = query.filter(
            or_(
                Asset.asset_tag.ilike(search_term),
                Asset.serial_number.ilike(search_term),
                Asset.make.ilike(search_term),
                Asset.model.ilike(search_term),
                Asset.assigned_user.has(
                    or_(
                        User.firstname.ilike(search_term),
                        User.lastname.ilike(search_term),
                        User.email.ilike(search_term)
                    )
                )
            )
        )

    # ASSET TYPE FILTER

    asset_type_id = parse_positive_id(
        selected_type
    )

    if asset_type_id is not None:
        query = query.filter(
            Asset.asset_type_id == asset_type_id
        )
    else:
        selected_type = ""

    # BRANCH FILTER

    branch_id = parse_positive_id(
        selected_branch
    )

    if branch_id is not None:
        query = query.filter(
            Asset.branch_id == branch_id
        )
    else:
        selected_branch = ""

    # OPERATIONAL STATUS FILTER

    if selected_status in operational_statuses:
        query = query.filter(
            Asset.operational_status == selected_status
        )
    else:
        selected_status = ""

    # PAGINATION

    total_assets = query.count()

    total_pages = (
        (total_assets + per_page - 1) // per_page
    )

    if total_pages == 0:
        page = 1

    elif page > total_pages:
        page = total_pages

    assets = (
        query
        .order_by(
            Asset.created_at.desc(),
            Asset.asset_id.desc()
        )
        .offset(
            (page - 1) * per_page
        )
        .limit(per_page)
        .all()
    )

    # REGISTER STATISTICS

    approved_total = (
        db.query(func.count(Asset.asset_id))
        .filter(
            Asset.approval_status == "approved"
        )
        .scalar()
    )

    in_use_total = (
        db.query(func.count(Asset.asset_id))
        .filter(
            Asset.approval_status == "approved",
            Asset.operational_status == "in_use"
        )
        .scalar()
    )

    in_stock_total = (
        db.query(func.count(Asset.asset_id))
        .filter(
            Asset.approval_status == "approved",
            Asset.operational_status == "in_stock"
        )
        .scalar()
    )

    repair_total = (
        db.query(func.count(Asset.asset_id))
        .filter(
            Asset.approval_status == "approved",
            Asset.operational_status == "repair"
        )
        .scalar()
    )

    return templates.TemplateResponse(
        request=request,
        name="asset_register.html",
        context={
            "user": user,
            "assets": assets,
            "asset_types": asset_types,
            "branches": branches,
            "operational_statuses": operational_statuses,
            "search": search,
            "selected_type": selected_type,
            "selected_branch": selected_branch,
            "selected_status": selected_status,
            "total_assets": total_assets,
            "approved_total": approved_total or 0,
            "in_use_total": in_use_total or 0,
            "in_stock_total": in_stock_total or 0,
            "repair_total": repair_total or 0,
            "page": page,
            "per_page": per_page,
            "total_pages": total_pages
        }
    )


# ASSET DETAILS

@router.get("/{asset_id}")
def asset_details(
    asset_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    user = get_current_user(
        request,
        db
    )

    if user is None:
        return RedirectResponse(
            "/auth/login",
            status_code=303
        )

    asset = (
        db.query(Asset)
        .options(
            joinedload(Asset.asset_type),
            joinedload(Asset.branch),
            joinedload(Asset.vendor),
            joinedload(Asset.assigned_user),
            joinedload(Asset.captured_by)
        )
        .filter(
            Asset.asset_id == asset_id,
            or_(
                Asset.approval_status == "approved",
                Asset.created_by_user_id == user.user_id
            )
        )
        .first()
    )

    if asset is None:
        raise HTTPException(
            status_code=404,
            detail="Asset not found."
        )

    # LOAD DYNAMIC ATTRIBUTE VALUES

    saved_attributes = (
        db.query(
            AssetAttribute,
            AttributeDefinition
        )
        .join(
            AttributeDefinition,
            AssetAttribute.attribute_definition_id
            == AttributeDefinition.attribute_definition_id
        )
        .filter(
            AssetAttribute.asset_id == asset_id
        )
        .order_by(
            AttributeDefinition.sort_order
        )
        .all()
    )

    attribute_rows = []

    for saved_attribute, definition in saved_attributes:
        data_type = definition.data_type.lower()

        if data_type in ("number", "integer", "decimal"):
            value = saved_attribute.value_number

        elif data_type == "boolean":
            value = saved_attribute.value_boolean

        elif data_type == "date":
            value = saved_attribute.value_date

        else:
            value = saved_attribute.value_text

        if value is None:
            display_value = "Not provided"

        elif isinstance(value, bool):
            display_value = "Yes" if value else "No"

        elif isinstance(value, date):
            display_value = value.strftime("%d %B %Y")

        else:
            display_value = str(value)

        attribute_rows.append({
            "name": definition.attribute_name,
            "value": display_value
        })

    # LOAD APPROVAL HISTORY

    history_records = (
        db.query(
            ApprovalHistory,
            User.firstname,
            User.lastname
        )
        .join(
            User,
            ApprovalHistory.performed_by_user_id == User.user_id
        )
        .filter(
            ApprovalHistory.asset_id == asset_id
        )
        .order_by(
            ApprovalHistory.created_at.desc()
        )
        .all()
    )

    history_rows = []

    for history, firstname, lastname in history_records:
        history_rows.append({
            "action": history.action,
            "comments": history.comments,
            "performed_by": f"{firstname} {lastname}",
            "created_at": history.created_at
        })

    return templates.TemplateResponse(
        request=request,
        name="asset_details.html",
        context={
            "user": user,
            "asset": asset,
            "attribute_rows": attribute_rows,
            "history_rows": history_rows,
            "csrf_token": request.session.get("csrf_token")
        }
    )


# GET: EDIT EXISTING ASSET

@router.get("/{asset_id}/edit")
def edit_asset_page(
    asset_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    user = get_current_capturer(
        request,
        db
    )

    if user is None:
        return RedirectResponse(
            "/auth/login",
            status_code=303
        )

    asset = (
        db.query(Asset)
        .filter(
            Asset.asset_id == asset_id,
            Asset.created_by_user_id == user.user_id
        )
        .first()
    )

    if asset is None:
        raise HTTPException(
            status_code=404,
            detail="Asset not found."
        )

    if asset.approval_status not in ("draft", "rejected"):
        return RedirectResponse(
            url=f"/assets/{asset_id}",
            status_code=303
        )

    form_data = {
        "asset_tag": asset.asset_tag,
        "make": asset.make,
        "model": asset.model,
        "serial_number": asset.serial_number or "",
        "branch_id": str(asset.branch_id),
        "vendor_id": str(asset.vendor_id),
        "purchase_date": (
            asset.purchase_date.isoformat()
            if asset.purchase_date else ""
        ),
        "purchase_price": str(asset.purchase_price),
        "invoice_or_po_number": asset.invoice_or_po_number or "",
        "warranty_expiry": (
            asset.warranty_expiry.isoformat()
            if asset.warranty_expiry else ""
        )
    }

    saved_attributes = (
        db.query(
            AssetAttribute,
            AttributeDefinition
        )
        .join(
            AttributeDefinition,
            AssetAttribute.attribute_definition_id
            == AttributeDefinition.attribute_definition_id
        )
        .filter(
            AssetAttribute.asset_id == asset_id
        )
        .all()
    )

    for saved_attribute, definition in saved_attributes:
        data_type = definition.data_type.lower()

        if data_type in ("number", "integer", "decimal"):
            value = saved_attribute.value_number

        elif data_type == "boolean":
            value = saved_attribute.value_boolean

        elif data_type == "date":
            value = saved_attribute.value_date

        else:
            value = saved_attribute.value_text

        if value is None:
            continue

        field_name = (
            f"attribute_{definition.attribute_definition_id}"
        )

        if isinstance(value, bool):
            form_data[field_name] = (
                "true" if value else "false"
            )

        elif isinstance(value, date):
            form_data[field_name] = value.isoformat()

        else:
            form_data[field_name] = str(value)

    return render_capture_page(
        request=request,
        db=db,
        user=user,
        form_data=form_data,
        selected_type=asset.asset_type_id,
        edit_mode=True,
        asset=asset
    )


# POST: UPDATE EXISTING ASSET

@router.post("/{asset_id}/edit")
async def update_asset(
    asset_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    user = get_current_capturer(
        request,
        db
    )

    if user is None:
        return RedirectResponse(
            "/auth/login",
            status_code=303
        )

    asset = (
        db.query(Asset)
        .filter(
            Asset.asset_id == asset_id,
            Asset.created_by_user_id == user.user_id
        )
        .with_for_update()
        .first()
    )

    if asset is None:
        raise HTTPException(
            status_code=404,
            detail="Asset not found."
        )

    if asset.approval_status not in ("draft", "rejected"):
        return RedirectResponse(
            url=f"/assets/{asset_id}",
            status_code=303
        )

    form = await request.form()
    form_data = dict(form)

    if not validate_csrf_token(
        request,
        form.get("csrf_token")
    ):
        return render_capture_page(
            request=request,
            db=db,
            user=user,
            error="Your session has expired. Please try again.",
            form_data=form_data,
            selected_type=asset.asset_type_id,
            edit_mode=True,
            asset=asset
        )

    try:
        asset_type_id = parse_positive_id(
            form.get("asset_type_id")
        )

        if asset_type_id != asset.asset_type_id:
            raise ValueError(
                "The asset type cannot be changed while editing."
            )

        branch_id = parse_positive_id(
            form.get("branch_id")
        )

        vendor_id = parse_positive_id(
            form.get("vendor_id")
        )

        branch = (
            db.query(Branch)
            .filter(
                Branch.branch_id == branch_id
            )
            .first()
        ) if branch_id else None

        vendor = (
            db.query(Vendor)
            .filter(
                Vendor.vendor_id == vendor_id
            )
            .first()
        ) if vendor_id else None

        if not branch or not vendor:
            raise ValueError(
                "Please select a valid branch and vendor."
            )

        (
            asset_tag,
            make,
            model,
            serial_number
        ) = validate_common_asset_fields(
            form,
            db,
            asset_id
        )

        (
            purchase_date,
            warranty_expiry,
            purchase_price
        ) = validate_purchase_information(form)

        asset.asset_tag = asset_tag
        asset.make = make
        asset.model = model
        asset.serial_number = serial_number
        asset.branch_id = branch_id
        asset.vendor_id = vendor_id
        asset.purchase_date = purchase_date
        asset.purchase_price = purchase_price
        asset.invoice_or_po_number = (
            str(
                form.get("invoice_or_po_number", "")
            ).strip() or None
        )
        asset.warranty_expiry = warranty_expiry

        # LOAD ACTIVE ATTRIBUTE DEFINITIONS

        definitions = (
            db.query(AttributeDefinition)
            .filter(
                AttributeDefinition.asset_type_id == asset.asset_type_id,
                AttributeDefinition.is_active.is_(True)
            )
            .order_by(
                AttributeDefinition.sort_order
            )
            .all()
        )

        existing_attributes = (
            db.query(AssetAttribute)
            .filter(
                AssetAttribute.asset_id == asset_id
            )
            .all()
        )

        attribute_map = {
            item.attribute_definition_id: item
            for item in existing_attributes
        }

        # UPDATE DYNAMIC ATTRIBUTES

        for definition in definitions:
            if definition.attribute_key == "serial_number":
                continue

            field_name = (
                f"attribute_{definition.attribute_definition_id}"
            )

            raw_value = form.get(field_name)

            raw_value = (
                str(raw_value).strip()
                if raw_value is not None
                else ""
            )

            existing_attribute = attribute_map.get(
                definition.attribute_definition_id
            )

            if definition.is_required and not raw_value:
                raise ValueError(
                    f"{definition.attribute_name} is required."
                )

            if not raw_value:
                if existing_attribute:
                    db.delete(existing_attribute)

                continue

            attribute = existing_attribute or AssetAttribute(
                asset_id=asset.asset_id,
                attribute_definition_id=definition.attribute_definition_id
            )

            attribute.value_text = None
            attribute.value_number = None
            attribute.value_boolean = None
            attribute.value_date = None

            validate_dynamic_attribute(
                definition,
                raw_value,
                attribute
            )

            if existing_attribute is None:
                db.add(attribute)

        db.commit()

        return RedirectResponse(
            url=f"/assets/{asset_id}",
            status_code=303
        )

    except (
        ValueError,
        InvalidOperation,
        TypeError
    ) as exc:
        db.rollback()

        asset = (
            db.query(Asset)
            .filter(
                Asset.asset_id == asset_id,
                Asset.created_by_user_id == user.user_id
            )
            .first()
        )

        return render_capture_page(
            request=request,
            db=db,
            user=user,
            error=str(exc),
            form_data=form_data,
            selected_type=asset.asset_type_id,
            edit_mode=True,
            asset=asset
        )

    except IntegrityError:
        db.rollback()

        asset = (
            db.query(Asset)
            .filter(
                Asset.asset_id == asset_id,
                Asset.created_by_user_id == user.user_id
            )
            .first()
        )

        return render_capture_page(
            request=request,
            db=db,
            user=user,
            error="The asset could not be saved because a duplicate record exists.",
            form_data=form_data,
            selected_type=asset.asset_type_id,
            edit_mode=True,
            asset=asset
        )

    except Exception:
        db.rollback()
        raise


# POST: SAVE NEW ASSET AS DRAFT

@router.post("/capture")
async def capture_asset(
    request: Request,
    db: Session = Depends(get_db)
):
    user = get_current_capturer(
        request,
        db
    )

    if user is None:
        return RedirectResponse(
            "/auth/login",
            status_code=303
        )

    form = await request.form()
    form_data = dict(form)

    if not validate_csrf_token(
        request,
        form.get("csrf_token")
    ):
        selected_type = parse_positive_id(
            form.get("asset_type_id")
        )

        return render_capture_page(
            request=request,
            db=db,
            user=user,
            error="Your session has expired. Please try again.",
            form_data=form_data,
            selected_type=selected_type
        )

    try:
        asset_type_id = parse_positive_id(
            form.get("asset_type_id")
        )

        branch_id = parse_positive_id(
            form.get("branch_id")
        )

        vendor_id = parse_positive_id(
            form.get("vendor_id")
        )

        asset_type = (
            db.query(AssetType)
            .filter(
                AssetType.asset_type_id == asset_type_id,
                AssetType.is_active.is_(True)
            )
            .first()
        ) if asset_type_id else None

        branch = (
            db.query(Branch)
            .filter(
                Branch.branch_id == branch_id
            )
            .first()
        ) if branch_id else None

        vendor = (
            db.query(Vendor)
            .filter(
                Vendor.vendor_id == vendor_id
            )
            .first()
        ) if vendor_id else None

        if not asset_type or not branch or not vendor:
            raise ValueError(
                "Please select a valid asset type, branch and vendor."
            )

        (
            asset_tag,
            make,
            model,
            serial_number
        ) = validate_common_asset_fields(
            form,
            db
        )

        (
            purchase_date,
            warranty_expiry,
            purchase_price
        ) = validate_purchase_information(form)

        invoice_number = str(
            form.get("invoice_or_po_number", "")
        ).strip() or None

        # CREATE ASSET RECORD

        asset = Asset(
            asset_tag=asset_tag,
            asset_type_id=asset_type_id,
            make=make,
            model=model,
            serial_number=serial_number,
            branch_id=branch_id,
            vendor_id=vendor_id,
            created_by_user_id=user.user_id,
            assigned_user_id=None,
            operational_status="in_stock",
            approval_status="draft",
            purchase_date=purchase_date,
            purchase_price=purchase_price,
            invoice_or_po_number=invoice_number,
            warranty_expiry=warranty_expiry
        )

        db.add(asset)
        db.flush()

        # LOAD ACTIVE ATTRIBUTE DEFINITIONS

        definitions = (
            db.query(AttributeDefinition)
            .filter(
                AttributeDefinition.asset_type_id == asset_type_id,
                AttributeDefinition.is_active.is_(True)
            )
            .order_by(
                AttributeDefinition.sort_order
            )
            .all()
        )

        # SAVE DYNAMIC ATTRIBUTES

        for definition in definitions:
            if definition.attribute_key == "serial_number":
                continue

            field_name = (
                f"attribute_{definition.attribute_definition_id}"
            )

            raw_value = form.get(field_name)

            raw_value = (
                str(raw_value).strip()
                if raw_value is not None
                else ""
            )

            if definition.is_required and not raw_value:
                raise ValueError(
                    f"{definition.attribute_name} is required."
                )

            if not raw_value:
                continue

            attribute = AssetAttribute(
                asset_id=asset.asset_id,
                attribute_definition_id=definition.attribute_definition_id
            )

            validate_dynamic_attribute(
                definition,
                raw_value,
                attribute
            )

            db.add(attribute)

        # SAVE EVERYTHING IN ONE TRANSACTION

        db.commit()

        return RedirectResponse(
            url="/dashboard/capturer",
            status_code=303
        )

    except (
        ValueError,
        InvalidOperation,
        TypeError
    ) as exc:
        db.rollback()

        selected_type = parse_positive_id(
            form.get("asset_type_id")
        )

        return render_capture_page(
            request=request,
            db=db,
            user=user,
            error=str(exc),
            form_data=form_data,
            selected_type=selected_type
        )

    except IntegrityError:
        db.rollback()

        selected_type = parse_positive_id(
            form.get("asset_type_id")
        )

        return render_capture_page(
            request=request,
            db=db,
            user=user,
            error="The asset could not be saved because a duplicate record exists.",
            form_data=form_data,
            selected_type=selected_type
        )

    except Exception:
        db.rollback()
        raise


# POST: SUBMIT ASSET FOR APPROVAL

@router.post("/{asset_id}/submit")
async def submit_asset_for_approval(
    asset_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    user = get_current_capturer(
        request,
        db
    )

    if user is None:
        return RedirectResponse(
            "/auth/login",
            status_code=303
        )

    form = await request.form()

    if not validate_csrf_token(
        request,
        form.get("csrf_token")
    ):
        return RedirectResponse(
            "/dashboard/capturer?error=session_expired",
            status_code=303
        )

    try:
        asset = (
            db.query(Asset)
            .filter(
                Asset.asset_id == asset_id,
                Asset.created_by_user_id == user.user_id
            )
            .with_for_update()
            .first()
        )

        if asset is None:
            return RedirectResponse(
                "/dashboard/capturer?error=asset_not_found",
                status_code=303
            )

        if asset.approval_status not in (
            "draft",
            "rejected"
        ):
            return RedirectResponse(
                "/dashboard/capturer?error=invalid_asset_status",
                status_code=303
            )

        previous_status = asset.approval_status

        asset.approval_status = "pending_approval"

        history = ApprovalHistory(
            asset_id=asset.asset_id,
            performed_by_user_id=user.user_id,
            action=(
                "resubmitted"
                if previous_status == "rejected"
                else "submitted"
            ),
            comments=(
                "Asset resubmitted for approval."
                if previous_status == "rejected"
                else "Asset submitted for approval."
            )
        )

        db.add(history)

        # SAVE STATUS AND HISTORY TOGETHER

        db.commit()

        return RedirectResponse(
            url="/dashboard/capturer",
            status_code=303
        )

    except Exception:
        db.rollback()
        raise
