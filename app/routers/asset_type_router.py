
import hmac
import re
import secrets

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.database.connection import get_db
from app.models import AssetType, AttributeDefinition, User


router = APIRouter(
    prefix="/asset-types",
    tags=["Asset Types"]
)

templates = Jinja2Templates(directory="app/templates")


# AUTHENTICATION
def get_approver(request: Request, db: Session):

    user_id = request.session.get("user_id")

    if not user_id:
        return None

    user = db.scalar(
        select(User)
        .options(joinedload(User.role))
        .where(
            User.user_id == user_id,
            User.is_active == True
        )
    )

    if not user or user.role.role_name != "Approver":
        return None

    return user


# CSRF VALIDATION
def validate_csrf(request: Request, token: str):

    session_token = request.session.get("csrf_token")

    return (
        session_token is not None
        and token is not None
        and hmac.compare_digest(session_token, token)
    )


# ATTRIBUTE KEY GENERATION
def generate_attribute_key(attribute_name: str):

    key = attribute_name.strip().lower()
    key = re.sub(r"[^a-z0-9]+", "_", key)
    key = key.strip("_")

    return key


# ASSET TYPE MANAGEMENT PAGE
@router.get("/")
def asset_types_page(
    request: Request,
    db: Session = Depends(get_db)
):

    user = get_approver(request, db)

    if not user:
        return RedirectResponse(
            url="/auth/login",
            status_code=303
        )

    if not request.session.get("csrf_token"):
        request.session["csrf_token"] = secrets.token_urlsafe(32)

    asset_types = db.scalars(
        select(AssetType)
        .options(joinedload(AssetType.attribute_definitions))
        .order_by(AssetType.type_name)
    ).unique().all()

    return templates.TemplateResponse(
        request=request,
        name="asset_types.html",
        context={
            "user": user,
            "asset_types": asset_types,
            "csrf_token": request.session["csrf_token"]
        }
    )


# CREATE ASSET TYPE
@router.post("/create")
async def create_asset_type(
    request: Request,
    type_name: str = Form(...),
    description: str = Form(""),
    attribute_names: list[str] = Form(...),
    attribute_types: list[str] = Form(...),
    attribute_required: list[str] = Form([]),
    attribute_options: list[str] = Form([]),
    csrf_token: str = Form(...),
    db: Session = Depends(get_db)
):

    user = get_approver(request, db)

    if not user:
        return RedirectResponse(
            url="/auth/login",
            status_code=303
        )

    if not validate_csrf(request, csrf_token):
        return RedirectResponse(
            url="/asset-types/?error=csrf",
            status_code=303
        )

    type_name = type_name.strip()
    description = description.strip()

    if not type_name:
        return RedirectResponse(
            url="/asset-types/?error=name",
            status_code=303
        )

    if len(type_name) > 100 or len(description) > 255:
        return RedirectResponse(
            url="/asset-types/?error=length",
            status_code=303
        )

    existing_type = db.scalar(
        select(AssetType).where(
            AssetType.type_name.ilike(type_name)
        )
    )

    if existing_type:
        return RedirectResponse(
            url="/asset-types/?error=duplicate",
            status_code=303
        )

    if len(attribute_names) != len(attribute_types):
        return RedirectResponse(
            url="/asset-types/?error=fields",
            status_code=303
        )

    if len(attribute_options) != len(attribute_names):
        return RedirectResponse(
            url="/asset-types/?error=fields",
            status_code=303
        )

    allowed_types = {
        "text",
        "number",
        "date",
        "boolean",
        "select"
    }

    required_indexes = set(attribute_required)
    definitions = []
    used_keys = set()

    for index, (name, data_type, options_text) in enumerate(
        zip(attribute_names, attribute_types, attribute_options)
    ):

        name = name.strip()
        data_type = data_type.strip()

        if not name or len(name) > 100 or data_type not in allowed_types:
            return RedirectResponse(
                url="/asset-types/?error=fields",
                status_code=303
            )

        attribute_key = generate_attribute_key(name)

        if not attribute_key or attribute_key in used_keys:
            return RedirectResponse(
                url="/asset-types/?error=duplicate_fields",
                status_code=303
            )

        used_keys.add(attribute_key)

        options = None

        if data_type == "select":

            options = [
                option.strip()
                for option in options_text.splitlines()
                if option.strip()
            ]

            if not options:
                return RedirectResponse(
                    url="/asset-types/?error=options",
                    status_code=303
                )

        definitions.append({
            "attribute_name": name,
            "attribute_key": attribute_key,
            "data_type": data_type,
            "is_required": str(index) in required_indexes,
            "options": options,
            "sort_order": index
        })

    try:

        asset_type = AssetType(
            type_name=type_name,
            description=description or None,
            is_active=True
        )

        db.add(asset_type)
        db.flush()

        for definition in definitions:

            db.add(
                AttributeDefinition(
                    asset_type_id=asset_type.asset_type_id,
                    attribute_name=definition["attribute_name"],
                    attribute_key=definition["attribute_key"],
                    data_type=definition["data_type"],
                    is_required=definition["is_required"],
                    options=definition["options"],
                    sort_order=definition["sort_order"],
                    is_active=True
                )
            )

        db.commit()

    except IntegrityError:

        db.rollback()

        return RedirectResponse(
            url="/asset-types/?error=duplicate",
            status_code=303
        )

    except Exception:

        db.rollback()
        raise

    return RedirectResponse(
        url="/asset-types/?success=created",
        status_code=303
    )
