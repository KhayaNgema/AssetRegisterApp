
import hmac
import secrets

from urllib.parse import urlsplit

from fastapi import (
    APIRouter,
    Depends,
    Form,
    Request,
    status
)

from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.services.auth_service import authenticate_user


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)

templates = Jinja2Templates(
    directory="app/templates"
)


# DASHBOARD REDIRECTION
def get_dashboard_url(role_name: str) -> str:

    if role_name == "Capturer":
        return "/dashboard/capturer"

    if role_name == "Approver":
        return "/dashboard/approver"

    return "/auth/login"


# VALIDATE RETURN URL
def get_safe_return_url(
    return_url: str | None,
    role_name: str | None = None
) -> str | None:

    if not return_url:
        return None

    try:
        parsed_url = urlsplit(return_url)

        # ALLOW ONLY LOCAL APPLICATION PATHS
        if (
            not return_url.startswith("/")
            or return_url.startswith("//")
            or parsed_url.scheme
            or parsed_url.netloc
            or "\\" in return_url
            or any(ord(char) < 32 for char in return_url)
        ):
            return None

        # PREVENT REDIRECT LOOPS
        if parsed_url.path in [
            "/auth/login",
            "/auth/logout"
        ]:
            return None

        # APPROVAL DESTINATIONS ARE FOR APPROVERS ONLY
        if parsed_url.path.startswith(
            "/dashboard/pending-approvals"
        ):
            if role_name and role_name != "Approver":
                return None

        return return_url

    except (ValueError, TypeError):
        return None


# LOGIN PAGE
def create_login_page(
    request: Request,
    error: str | None = None,
    status_code: int = status.HTTP_200_OK,
    return_url: str | None = None
):

    csrf_token = secrets.token_urlsafe(32)

    request.session["csrf_token"] = csrf_token

    safe_return_url = get_safe_return_url(return_url)

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={
            "csrf_token": csrf_token,
            "error": error,
            "return_url": safe_return_url
        },
        status_code=status_code
    )


# GET LOGIN
@router.get("/login")
def login_page(
    request: Request,
    return_url: str | None = None
):

    user_id = request.session.get("user_id")
    role_name = request.session.get("role")

    safe_return_url = get_safe_return_url(
        return_url,
        role_name
    )

    # REDIRECT ALREADY AUTHENTICATED USERS
    if user_id:

        if role_name in ["Capturer", "Approver"]:

            destination = (
                safe_return_url
                or get_dashboard_url(role_name)
            )

            return RedirectResponse(
                url=destination,
                status_code=status.HTTP_303_SEE_OTHER
            )

        request.session.clear()

    return create_login_page(
        request=request,
        return_url=safe_return_url
    )


# POST LOGIN
@router.post("/login")
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    csrf_token: str = Form(...),
    return_url: str | None = Form(None),
    db: Session = Depends(get_db)
):

    safe_return_url = get_safe_return_url(return_url)

    # VALIDATE CSRF TOKEN
    stored_token = request.session.get("csrf_token")

    if (
        not stored_token
        or not hmac.compare_digest(
            stored_token,
            csrf_token
        )
    ):

        return create_login_page(
            request=request,
            error="Your login session has expired. Please try again.",
            status_code=status.HTTP_403_FORBIDDEN,
            return_url=safe_return_url
        )

    # AUTHENTICATE USER
    user = authenticate_user(
        db=db,
        username=username.strip(),
        password=password
    )

    if user is None:

        return create_login_page(
            request=request,
            error="Invalid username or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            return_url=safe_return_url
        )

    # VALIDATE USER ROLE
    role_name = user.role.role_name

    if role_name not in ["Capturer", "Approver"]:

        return create_login_page(
            request=request,
            error="You are not authorised to access this system.",
            status_code=status.HTTP_403_FORBIDDEN,
            return_url=safe_return_url
        )

    # VALIDATE RETURN URL AGAINST AUTHENTICATED ROLE
    safe_return_url = get_safe_return_url(
        return_url,
        role_name
    )

    # CREATE AUTHENTICATED SESSION
    request.session.clear()

    request.session["user_id"] = user.user_id
    request.session["username"] = user.username
    request.session["role"] = role_name
    request.session["csrf_token"] = secrets.token_urlsafe(32)

    # REDIRECT TO REQUESTED PAGE OR ROLE DASHBOARD
    destination = (
        safe_return_url
        or get_dashboard_url(role_name)
    )

    return RedirectResponse(
        url=destination,
        status_code=status.HTTP_303_SEE_OTHER
    )


# LOGOUT
@router.post("/logout")
def logout(
    request: Request,
    csrf_token: str = Form(...)
):

    stored_token = request.session.get("csrf_token")

    # VALIDATE LOGOUT REQUEST
    if (
        not stored_token
        or not hmac.compare_digest(
            stored_token,
            csrf_token
        )
    ):

        request.session.clear()

        return RedirectResponse(
            url="/auth/login",
            status_code=status.HTTP_303_SEE_OTHER
        )

    # CLEAR ALL SESSION INFORMATION
    request.session.clear()

    return RedirectResponse(
        url="/auth/login",
        status_code=status.HTTP_303_SEE_OTHER
    )
