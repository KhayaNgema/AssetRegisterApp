import hmac

from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_

from app.database.connection import get_db
from app.models import (
    Asset,
    AssetType,
    AssetAttribute,
    ApprovalHistory,
    User
)

router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboards"]
)

templates = Jinja2Templates(directory="app/templates")


def get_dashboard_user(request: Request, db: Session, required_role: str):
    user_id = request.session.get("user_id")

    if not user_id:
        return None

    user = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(
            User.user_id == user_id,
            User.is_active == True
        )
        .first()
    )

    if user is None or user.role.role_name != required_role:
        return None

    return user


@router.get("/capturer")
def capturer_dashboard(
    request: Request,
    db: Session = Depends(get_db)
):
    user = get_dashboard_user(request, db, "Capturer")

    if user is None:
        request.session.clear()
        return RedirectResponse(
            url="/auth/login",
            status_code=303
        )

    base_query = db.query(Asset).filter(
        Asset.created_by_user_id == user.user_id
    )

    total_assets = base_query.count()

    pending_assets = base_query.filter(
        Asset.approval_status == "pending_approval"
    ).count()

    approved_assets = base_query.filter(
        Asset.approval_status == "approved"
    ).count()

    rejected_assets = base_query.filter(
        Asset.approval_status == "rejected"
    ).count()

    recent_assets = (
        base_query
        .options(
            joinedload(Asset.asset_type),
            joinedload(Asset.branch)
        )
        .order_by(Asset.created_at.desc())
        .limit(5)
        .all()
    )

    return templates.TemplateResponse(
        request=request,
        name="capturer_dashboard.html",
        context={
            "user": user,
            "total_assets": total_assets,
            "pending_assets": pending_assets,
            "approved_assets": approved_assets,
            "rejected_assets": rejected_assets,
            "recent_assets": recent_assets,
            "csrf_token": request.session.get("csrf_token")
        }
    )


@router.get("/approver")
def approver_dashboard(
    request: Request,
    db: Session = Depends(get_db)
):
    user = get_dashboard_user(request, db, "Approver")

    if user is None:
        request.session.clear()
        return RedirectResponse(
            url="/auth/login",
            status_code=303
        )

    pending_assets = (
        db.query(Asset)
        .options(
            joinedload(Asset.asset_type),
            joinedload(Asset.branch),
            joinedload(Asset.captured_by)
        )
        .filter(Asset.approval_status == "pending_approval")
        .order_by(Asset.created_at.asc())
        .all()
    )

    pending_count = len(pending_assets)

    approved_count = db.query(Asset).filter(
        Asset.approval_status == "approved"
    ).count()

    rejected_count = db.query(Asset).filter(
        Asset.approval_status == "rejected"
    ).count()

    return templates.TemplateResponse(
        request=request,
        name="approver_dashboard.html",
        context={
            "user": user,
            "pending_assets": pending_assets,
            "pending_count": pending_count,
            "approved_count": approved_count,
            "rejected_count": rejected_count,
            "csrf_token": request.session.get("csrf_token")
        }
    )


@router.get("/pending-approvals")
def pending_approvals(
    request: Request,
    q: str = "",
    db: Session = Depends(get_db)
):
    user = get_dashboard_user(request, db, "Approver")

    if user is None:
        request.session.clear()
        return RedirectResponse(
            url="/auth/login",
            status_code=303
        )

    query = (
        db.query(Asset)
        .options(
            joinedload(Asset.asset_type),
            joinedload(Asset.branch),
            joinedload(Asset.captured_by)
        )
        .filter(Asset.approval_status == "pending_approval")
    )

    if q.strip():
        search_term = f"%{q.strip()}%"

        query = query.filter(
            or_(
                Asset.asset_tag.ilike(search_term),
                Asset.make.ilike(search_term),
                Asset.model.ilike(search_term),
                Asset.asset_type.has(
                    AssetType.type_name.ilike(search_term)
                ),
                Asset.captured_by.has(
                    or_(
                        User.firstname.ilike(search_term),
                        User.lastname.ilike(search_term),
                        User.email.ilike(search_term)
                    )
                )
            )
        )

    pending_assets = (
        query
        .order_by(Asset.created_at.asc())
        .all()
    )

    return templates.TemplateResponse(
        request=request,
        name="pending_approvals.html",
        context={
            "user": user,
            "pending_assets": pending_assets,
            "pending_count": len(pending_assets),
            "search_query": q,
            "csrf_token": request.session.get("csrf_token")
        }
    )


@router.get("/pending-approvals/{asset_id}/review")
def review_pending_asset(
    asset_id: int,
    request: Request,
    error: str = "",
    db: Session = Depends(get_db)
):
    user = get_dashboard_user(request, db, "Approver")

    if user is None:
        request.session.clear()
        return RedirectResponse(
            url="/auth/login",
            status_code=303
        )

    asset = (
        db.query(Asset)
        .options(
            joinedload(Asset.asset_type),
            joinedload(Asset.branch),
            joinedload(Asset.vendor),
            joinedload(Asset.assigned_user),
            joinedload(Asset.captured_by),
            joinedload(Asset.attributes).joinedload(
                 AssetAttribute.attribute_definition
            ),
            joinedload(Asset.approval_history).joinedload(
                ApprovalHistory.performed_by
            )
        )
        .filter(
            Asset.asset_id == asset_id,
            Asset.approval_status == "pending_approval"
        )
        .first()
    )

    if asset is None:
        raise HTTPException(
            status_code=404,
            detail="Pending asset submission was not found."
        )

    attribute_rows = []

    for item in asset.attributes:
        definition = item.attribute_definition

        if definition is None:
            continue

        data_type = (definition.data_type or "text").lower()

        if data_type in ["number", "integer", "decimal", "float"]:
            value = item.value_number
        elif data_type in ["boolean", "bool"]:
            value = item.value_boolean
        elif data_type == "date":
            value = item.value_date
        else:
            value = item.value_text

        attribute_rows.append({
            "name": definition.attribute_name,
            "value": value
        })

    attribute_rows.sort(key=lambda item: item["name"].lower())

    approval_history = sorted(
        asset.approval_history,
        key=lambda item: item.created_at
    )

    return templates.TemplateResponse(
        request=request,
        name="review_asset.html",
        context={
            "user": user,
            "asset": asset,
            "error": error,
            "attribute_rows": attribute_rows,
            "approval_history": approval_history,
            "csrf_token": request.session.get("csrf_token")
        }
    )


def validate_approval_csrf(request: Request, submitted_token: str):
    session_token = request.session.get("csrf_token")

    if (
        not session_token
        or not submitted_token
        or not hmac.compare_digest(session_token, submitted_token)
    ):
        raise HTTPException(
            status_code=403,
            detail="Invalid or expired security token."
        )


def get_asset_for_decision(
    asset_id: int,
    user: User,
    db: Session
):
    asset = (
        db.query(Asset)
        .filter(
            Asset.asset_id == asset_id
        )
        .with_for_update()
        .first()
    )

    if asset is None:
        raise HTTPException(
            status_code=404,
            detail="Asset submission not found."
        )

    if asset.created_by_user_id == user.user_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot approve or reject your own submission."
        )

    if asset.approval_status != "pending_approval":
        raise HTTPException(
            status_code=409,
            detail="This asset is no longer awaiting approval."
        )

    return asset


@router.post("/pending-approvals/{asset_id}/approve")
async def approve_asset(
    asset_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    user = get_dashboard_user(request, db, "Approver")

    if user is None:
        request.session.clear()
        return RedirectResponse(
            url="/auth/login",
            status_code=303
        )

    form = await request.form()
    submitted_token = str(form.get("csrf_token", ""))

    validate_approval_csrf(request, submitted_token)

    try:
        asset = get_asset_for_decision(
            asset_id,
            user,
            db
        )

        asset.approval_status = "approved"

        history = ApprovalHistory(
            asset_id=asset.asset_id,
            performed_by_user_id=user.user_id,
            action="approved",
            comments="Asset submission approved."
        )

        db.add(history)
        db.commit()

    except Exception:
        db.rollback()
        raise

    return RedirectResponse(
        url="/dashboard/pending-approvals",
        status_code=303
    )


@router.post("/pending-approvals/{asset_id}/reject")
async def reject_asset(
    asset_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    user = get_dashboard_user(request, db, "Approver")

    if user is None:
        request.session.clear()
        return RedirectResponse(
            url="/auth/login",
            status_code=303
        )

    form = await request.form()

    submitted_token = str(form.get("csrf_token", ""))
    rejection_reason = str(form.get("rejection_reason", "")).strip()

    validate_approval_csrf(request, submitted_token)

    if not rejection_reason:
        return RedirectResponse(
            url=f"/dashboard/pending-approvals/{asset_id}/review?error=reason_required",
            status_code=303
        )

    if len(rejection_reason) > 2000:
        return RedirectResponse(
            url=f"/dashboard/pending-approvals/{asset_id}/review?error=reason_too_long",
            status_code=303
        )

    try:
        asset = get_asset_for_decision(
            asset_id,
            user,
            db
        )

        asset.approval_status = "rejected"

        history = ApprovalHistory(
            asset_id=asset.asset_id,
            performed_by_user_id=user.user_id,
            action="rejected",
            comments=rejection_reason
        )

        db.add(history)
        db.commit()

    except Exception:
        db.rollback()
        raise

    return RedirectResponse(
        url="/dashboard/pending-approvals",
        status_code=303
    )
