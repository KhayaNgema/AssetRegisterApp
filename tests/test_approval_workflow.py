
from app.models import ApprovalHistory
from app.models import Asset

def test_approver_can_approve_pending_asset(
    db_session,
    test_users,
    asset_factory,
    authenticated_client
):
    asset = asset_factory()

    client = authenticated_client(test_users["approver"])

    response = client.post(
        f"/dashboard/pending-approvals/{asset.asset_id}/approve",
        data={
            "csrf_token": "test-csrf-token"
        },
        follow_redirects=False
    )

    db_session.refresh(asset)

    assert response.status_code == 303
    assert asset.approval_status == "approved"

    history = (
        db_session.query(ApprovalHistory)
        .filter(
            ApprovalHistory.asset_id == asset.asset_id,
            ApprovalHistory.action == "approved"
        )
        .first()
    )

    assert history is not None
    assert history.performed_by_user_id == test_users["approver"].user_id


def test_approver_can_reject_asset_with_reason(
    db_session,
    test_users,
    asset_factory,
    authenticated_client
):
    asset = asset_factory()

    client = authenticated_client(test_users["approver"])

    rejection_reason = "The asset serial number could not be verified."

    response = client.post(
        f"/dashboard/pending-approvals/{asset.asset_id}/reject",
        data={
            "csrf_token": "test-csrf-token",
            "rejection_reason": rejection_reason
        },
        follow_redirects=False
    )

    db_session.refresh(asset)

    assert response.status_code == 303
    assert asset.approval_status == "rejected"

    history = (
        db_session.query(ApprovalHistory)
        .filter(
            ApprovalHistory.asset_id == asset.asset_id,
            ApprovalHistory.action == "rejected"
        )
        .first()
    )

    assert history is not None
    assert history.comments == rejection_reason
    assert history.performed_by_user_id == test_users["approver"].user_id


def test_rejection_without_reason_is_not_processed(
    db_session,
    test_users,
    asset_factory,
    authenticated_client
):
    asset = asset_factory()

    client = authenticated_client(test_users["approver"])

    response = client.post(
        f"/dashboard/pending-approvals/{asset.asset_id}/reject",
        data={
            "csrf_token": "test-csrf-token",
            "rejection_reason": ""
        },
        follow_redirects=False
    )

    db_session.refresh(asset)

    assert response.status_code == 303
    assert "reason_required" in response.headers["location"]
    assert asset.approval_status == "pending_approval"

    history = (
        db_session.query(ApprovalHistory)
        .filter(
            ApprovalHistory.asset_id == asset.asset_id,
            ApprovalHistory.action == "rejected"
        )
        .first()
    )

    assert history is None




def test_cannot_approve_own_submission(
    test_users,
    asset_factory,
    authenticated_client
):
    approver = test_users["approver"]

    asset = asset_factory(
        created_by=approver
    )

    client = authenticated_client(approver)

    response = client.post(
        f"/dashboard/pending-approvals/{asset.asset_id}/approve",
        data={
            "csrf_token": "test-csrf-token"
        },
        follow_redirects=False
    )

    assert response.status_code == 403

def test_already_approved_asset_cannot_be_approved_again(
    db_session,
    test_users,
    asset_factory,
    authenticated_client
):
    asset = asset_factory(
        approval_status="approved"
    )

    client = authenticated_client(test_users["approver"])

    response = client.post(
        f"/dashboard/pending-approvals/{asset.asset_id}/approve",
        data={
            "csrf_token": "test-csrf-token"
        },
        follow_redirects=False
    )

    assert response.status_code == 409


def test_capturer_cannot_access_approval_action(
    test_users,
    asset_factory,
    authenticated_client
):
    asset = asset_factory()

    client = authenticated_client(test_users["capturer"])

    response = client.post(
        f"/dashboard/pending-approvals/{asset.asset_id}/approve",
        data={
            "csrf_token": "test-csrf-token"
        },
        follow_redirects=False
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/auth/login"


def test_pending_asset_is_not_visible_in_live_register(
    test_users,
    asset_factory,
    authenticated_client
):
    pending_asset = asset_factory(
        asset_tag="PENDING-LAP-001",
        approval_status="pending_approval"
    )

    approved_asset = asset_factory(
        asset_tag="APPROVED-LAP-001",
        approval_status="approved"
    )

    client = authenticated_client(test_users["approver"])

    response = client.get("/assets/register")

    assert response.status_code == 200
    assert "PENDING-LAP-001" not in response.text
    assert "APPROVED-LAP-001" in response.text


def test_cannot_reject_asset_without_valid_csrf_token(
    test_users,
    asset_factory,
    authenticated_client
):
    asset = asset_factory()

    client = authenticated_client(test_users["approver"])

    response = client.post(
        f"/dashboard/pending-approvals/{asset.asset_id}/reject",
        data={
            "csrf_token": "incorrect-token",
            "rejection_reason": "Invalid asset information."
        },
        follow_redirects=False
    )

    assert response.status_code == 403
