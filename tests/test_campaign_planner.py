import os
from copy import deepcopy
from datetime import date, timedelta

import pytest

from sqlalchemy.engine import make_url


# ==========================================
# TEST DATABASE SAFETY
# ==========================================

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")

if not TEST_DATABASE_URL:

    raise RuntimeError(
        "TEST_DATABASE_URL is not configured."
    )

test_url = make_url(TEST_DATABASE_URL)

if (
    test_url.database != "edmo360_test"
    or test_url.username != "edmo_test_user"
    or test_url.host not in {
        "localhost",
        "127.0.0.1"
    }
    or test_url.get_backend_name() != "mysql"
):

    raise RuntimeError(
        "Tests must use the dedicated local test database."
    )


# Set test configuration before importing backend

os.environ["DATABASE_URL"] = TEST_DATABASE_URL

os.environ["JWT_SECRET"] = (
    "edmo360-automated-testing-secret-not-for-production"
)


from backend.database import (
    Base,
    engine,
    SessionLocal
)

# Verify the actual SQLAlchemy engine

if (
    engine.url.database != "edmo360_test"
    or engine.url.username != "edmo_test_user"
    or engine.url.host != test_url.host
    or engine.url.get_backend_name() != "mysql"
):

    raise RuntimeError(
        "Backend is not connected to the test database. "
        "Testing stopped to protect existing data."
    )


from fastapi.testclient import TestClient

from pwdlib import PasswordHash

from backend.models import (
    User,
    Asset
)

from backend.main import app


# ==========================================
# TEST CONFIGURATION
# ==========================================

MARKETING_EMAIL = "marketing.test@example.edu"

ADMISSIONS_EMAIL = "admissions.test@example.edu"

TEST_PASSWORD = "TestPassword123"


password_hasher = PasswordHash.recommended()


def campaign_payload():

    return {
        "event_type": "Webinar",
        "program": "Online MBA",
        "event_title": "Explore Your MBA Future",
        "event_date": (
            date.today() + timedelta(days=30)
        ).isoformat(),
        "event_time": "6 PM ET",
        "audience": "Working professionals",
        "registration_goal": 200,
        "paid_budget": 4000
    }


# ==========================================
# FIXTURES
# ==========================================

@pytest.fixture
def client():

    # Verify the actual connected database

    with engine.connect() as connection:

        database_name = connection.exec_driver_sql(
            "SELECT DATABASE()"
        ).scalar()

        if database_name != "edmo360_test":

            raise RuntimeError(
                "Unsafe database connection."
            )

    # Reset only the dedicated test database

    Base.metadata.drop_all(bind=engine)

    Base.metadata.create_all(bind=engine)

    try:

        with SessionLocal() as db:

            marketing = User(
                email=MARKETING_EMAIL,
                password_hash=password_hasher.hash(
                    TEST_PASSWORD
                ),
                role="marketing"
            )

            admissions = User(
                email=ADMISSIONS_EMAIL,
                password_hash=password_hasher.hash(
                    TEST_PASSWORD
                ),
                role="admissions"
            )

            db.add_all([
                marketing,
                admissions
            ])

            db.commit()

        with TestClient(app) as test_client:

            yield test_client

    finally:

        # Clean up the test database after each test

        Base.metadata.drop_all(bind=engine)


# ==========================================
# AUTHENTICATION HELPERS
# ==========================================

def login(client, email):

    response = client.post(
        "/auth/login",
        json={
            "email": email,
            "password": TEST_PASSWORD
        }
    )

    assert response.status_code == 200, response.text

    token = response.json()["access_token"]

    return {
        "Authorization": f"Bearer {token}"
    }


@pytest.fixture
def marketing_headers(client):

    return login(
        client,
        MARKETING_EMAIL
    )


@pytest.fixture
def admissions_headers(client):

    return login(
        client,
        ADMISSIONS_EMAIL
    )


# ==========================================
# CAMPAIGN HELPERS
# ==========================================

@pytest.fixture
def campaign_id(client, marketing_headers):

    response = client.post(
        "/campaigns",
        json=campaign_payload(),
        headers=marketing_headers
    )

    assert response.status_code == 201, response.text

    campaign = response.json()

    assert campaign["status"] == "DRAFT"

    return campaign["id"]


@pytest.fixture
def draft_assets(
    client,
    marketing_headers,
    campaign_id
):

    # Generate recommendations

    response = client.post(
        f"/campaigns/{campaign_id}/recommendations",
        headers=marketing_headers
    )

    assert response.status_code == 200, response.text

    assert response.json()["status"] == "RECOMMENDED"

    # Approve the plan

    response = client.post(
        f"/campaigns/{campaign_id}/approve-plan",
        headers=marketing_headers
    )

    assert response.status_code == 200, response.text

    assert response.json()["status"] == "PLAN_APPROVED"

    # Generate assets

    response = client.post(
        f"/campaigns/{campaign_id}/assets/generate",
        headers=marketing_headers
    )

    assert response.status_code == 200, response.text

    assets = response.json()["assets"]

    assert len(assets) == 7

    assert all(
        asset["status"] == "DRAFT"
        for asset in assets
    )

    return assets


def find_asset(
    assets,
    asset_type,
    channel=None
):

    return next(
        asset
        for asset in assets
        if asset["asset_type"] == asset_type
        and asset["channel"] == channel
    )


def get_asset(
    client,
    headers,
    campaign_id,
    asset_id
):

    response = client.get(
        f"/campaigns/{campaign_id}/assets",
        headers=headers
    )

    assert response.status_code == 200

    return next(
        asset
        for asset in response.json()
        if asset["id"] == asset_id
    )


def get_campaign_status(
    client,
    headers,
    campaign_id
):

    response = client.get(
        f"/campaigns/{campaign_id}",
        headers=headers
    )

    assert response.status_code == 200

    return response.json()["status"]


def approve_all_assets(
    client,
    headers,
    assets
):

    for asset in assets:

        response = client.post(
            f"/assets/{asset['id']}/approve",
            headers=headers
        )

        assert response.status_code == 200, response.text

        assert (
            response.json()["asset_status"]
            == "APPROVED"
        )


def assert_edit_rejected(
    client,
    headers,
    campaign_id,
    asset,
    content
):

    response = client.patch(
        f"/assets/{asset['id']}",
        json={
            "content": content
        },
        headers=headers
    )

    assert response.status_code == 422, response.text

    # Confirm invalid content was not persisted

    saved = get_asset(
        client,
        headers,
        campaign_id,
        asset["id"]
    )

    assert saved["content"] == asset["content"]

    return response


# ==========================================
# TEST 1 — MARKETING ACCESS
# ==========================================

def test_marketing_can_access_planner(
    client,
    marketing_headers
):

    response = client.get(
        "/campaigns",
        headers=marketing_headers
    )

    assert response.status_code == 200

    response = client.post(
        "/campaigns",
        json=campaign_payload(),
        headers=marketing_headers
    )

    assert response.status_code == 201

    assert response.json()["status"] == "DRAFT"


# ==========================================
# TEST 2 — ADMISSIONS ACCESS DENIED
# ==========================================

def test_admissions_receives_403(
    client,
    admissions_headers,
    campaign_id,
    draft_assets
):

    asset_id = draft_assets[0]["id"]

    protected_paths = [
        "/campaigns",
        f"/campaigns/{campaign_id}",
        f"/campaigns/{campaign_id}/recommendations",
        f"/campaigns/{campaign_id}/assets",
        f"/campaigns/{campaign_id}/audit",
        f"/assets/{asset_id}/policy-checks"
    ]

    for path in protected_paths:

        response = client.get(
            path,
            headers=admissions_headers
        )

        assert response.status_code == 403, (
            f"{path}: {response.text}"
        )

    response = client.post(
        "/campaigns",
        json=campaign_payload(),
        headers=admissions_headers
    )

    assert response.status_code == 403

    response = client.post(
        f"/assets/{asset_id}/approve",
        headers=admissions_headers
    )

    assert response.status_code == 403

    response = client.post(
        f"/campaigns/{campaign_id}/launch",
        json={
            "confirm": True
        },
        headers=admissions_headers
    )

    assert response.status_code == 403


# ==========================================
# TEST 3 — UNAUTHENTICATED USER REJECTED
# ==========================================

def test_unauthenticated_user_rejected(client):

    response = client.get(
        "/campaigns"
    )

    assert response.status_code in {
        401,
        403
    }


# ==========================================
# TEST 4 — GOOGLE HEADLINE LIMIT
# ==========================================

def test_google_headline_limit(
    client,
    marketing_headers,
    campaign_id,
    draft_assets
):

    asset = find_asset(
        draft_assets,
        "AD",
        "Google Search"
    )

    content = deepcopy(
        asset["content"]
    )

    content["headline"] = "A" * 31

    response = assert_edit_rejected(
        client,
        marketing_headers,
        campaign_id,
        asset,
        content
    )

    assert "30" in response.text


# ==========================================
# TEST 5 — GOOGLE DESCRIPTION LIMIT
# ==========================================

def test_google_description_limit(
    client,
    marketing_headers,
    campaign_id,
    draft_assets
):

    asset = find_asset(
        draft_assets,
        "AD",
        "Google Search"
    )

    content = deepcopy(
        asset["content"]
    )

    # Support the existing generator's body field

    if "body" in content:

        content["body"] = "A" * 91

    if "description" in content:

        content["description"] = "A" * 91

    response = assert_edit_rejected(
        client,
        marketing_headers,
        campaign_id,
        asset,
        content
    )

    assert "90" in response.text


# ==========================================
# TEST 6 — GUARANTEED ADMISSION
# ==========================================

def test_guaranteed_admission_rejected(
    client,
    marketing_headers,
    campaign_id,
    draft_assets
):

    asset = find_asset(
        draft_assets,
        "AD",
        "Meta Ads"
    )

    content = deepcopy(
        asset["content"]
    )

    content["headline"] = "Guaranteed admission"

    response = assert_edit_rejected(
        client,
        marketing_headers,
        campaign_id,
        asset,
        content
    )

    assert (
        "prohibited promise"
        in response.text.lower()
    )


# ==========================================
# TEST 7 — GUARANTEED EMPLOYMENT
# ==========================================

def test_guaranteed_employment_rejected(
    client,
    marketing_headers,
    campaign_id,
    draft_assets
):

    asset = find_asset(
        draft_assets,
        "AD",
        "Meta Ads"
    )

    content = deepcopy(
        asset["content"]
    )

    content["headline"] = "Guaranteed employment"

    response = assert_edit_rejected(
        client,
        marketing_headers,
        campaign_id,
        asset,
        content
    )

    assert (
        "prohibited promise"
        in response.text.lower()
    )


# ==========================================
# TEST 8 — MISSING EMAIL CONSENT
# ==========================================

def test_missing_email_consent_blocks_approval(
    client,
    marketing_headers,
    campaign_id,
    draft_assets
):

    form = find_asset(
        draft_assets,
        "REGISTRATION_FORM"
    )

    content = deepcopy(
        form["content"]
    )

    # Remove consent checkbox

    content["fields"] = [
        field
        for field in content["fields"]
        if field.get("type") != "checkbox"
    ]

    # Verify the editing API rejects invalid content

    assert_edit_rejected(
        client,
        marketing_headers,
        campaign_id,
        form,
        content
    )

    # Simulate invalid content reaching the test database
    # This checks that approval independently revalidates it.

    with SessionLocal() as db:

        asset = db.get(
            Asset,
            form["id"]
        )

        asset.content = content

        db.commit()

    response = client.post(
        f"/assets/{form['id']}/approve",
        headers=marketing_headers
    )

    assert response.status_code == 422, response.text

    saved = get_asset(
        client,
        marketing_headers,
        campaign_id,
        form["id"]
    )

    assert saved["status"] == "DRAFT"

    assert saved["approved_by"] is None


# ==========================================
# TEST 9 — GENERATION BEFORE PLAN APPROVAL
# ==========================================

def test_generation_before_plan_approval_blocked(
    client,
    marketing_headers,
    campaign_id
):

    response = client.post(
        f"/campaigns/{campaign_id}/assets/generate",
        headers=marketing_headers
    )

    assert response.status_code == 409, response.text

    response = client.get(
        f"/campaigns/{campaign_id}/assets",
        headers=marketing_headers
    )

    assert response.status_code == 200

    assert response.json() == []

    assert get_campaign_status(
        client,
        marketing_headers,
        campaign_id
    ) == "DRAFT"


# ==========================================
# TEST 10 — EDIT RESET APPROVAL
# ==========================================

def test_editing_approved_asset_resets_approval(
    client,
    marketing_headers,
    campaign_id,
    draft_assets
):

    # Approve every asset first

    approve_all_assets(
        client,
        marketing_headers,
        draft_assets
    )

    assert get_campaign_status(
        client,
        marketing_headers,
        campaign_id
    ) == "READY_TO_LAUNCH"

    asset = find_asset(
        draft_assets,
        "AD",
        "Meta Ads"
    )

    content = deepcopy(
        asset["content"]
    )

    content["headline"] = "Discover Online MBA"

    response = client.patch(
        f"/assets/{asset['id']}",
        json={
            "content": content
        },
        headers=marketing_headers
    )

    assert response.status_code == 200, response.text

    updated_asset = response.json()

    assert updated_asset["status"] == "DRAFT"

    assert updated_asset["approved_by"] is None

    assert updated_asset["approved_at"] is None

    # Campaign must no longer be ready to launch

    assert get_campaign_status(
        client,
        marketing_headers,
        campaign_id
    ) == "ASSETS_PENDING"


# ==========================================
# TEST 11 — LAUNCH WITH PENDING ASSETS
# ==========================================

def test_launch_with_pending_assets_blocked(
    client,
    marketing_headers,
    campaign_id,
    draft_assets
):

    response = client.post(
        f"/campaigns/{campaign_id}/launch",
        json={
            "confirm": True
        },
        headers=marketing_headers
    )

    assert response.status_code == 409, response.text

    assert get_campaign_status(
        client,
        marketing_headers,
        campaign_id
    ) == "ASSETS_PENDING"


# ==========================================
# TEST 12 — SUCCESSFUL CONFIRMED LAUNCH
# ==========================================

def test_confirmed_launch_succeeds(
    client,
    marketing_headers,
    campaign_id,
    draft_assets
):

    approve_all_assets(
        client,
        marketing_headers,
        draft_assets
    )

    assert get_campaign_status(
        client,
        marketing_headers,
        campaign_id
    ) == "READY_TO_LAUNCH"

    # First attempt without confirmation

    response = client.post(
        f"/campaigns/{campaign_id}/launch",
        json={
            "confirm": False
        },
        headers=marketing_headers
    )

    assert response.status_code == 400, response.text

    assert get_campaign_status(
        client,
        marketing_headers,
        campaign_id
    ) == "READY_TO_LAUNCH"

    # Confirmed launch

    response = client.post(
        f"/campaigns/{campaign_id}/launch",
        json={
            "confirm": True
        },
        headers=marketing_headers
    )

    assert response.status_code == 200, response.text

    result = response.json()

    assert result["status"] == "LAUNCHED"

    assert result["simulated"] is True

    expected_channels = {
        asset["channel"]
        for asset in draft_assets
        if asset["asset_type"] == "AD"
    }

    assert set(result["channels"]) == expected_channels

    assert get_campaign_status(
        client,
        marketing_headers,
        campaign_id
    ) == "LAUNCHED"

    # Verify launch audit event

    audit_response = client.get(
        f"/campaigns/{campaign_id}/audit",
        headers=marketing_headers
    )

    assert audit_response.status_code == 200

    launch_events = [
        log
        for log in audit_response.json()
        if log["action"] == "CAMPAIGN_LAUNCHED"
    ]

    assert len(launch_events) == 1

    # Prevent duplicate launch

    duplicate_response = client.post(
        f"/campaigns/{campaign_id}/launch",
        json={
            "confirm": True
        },
        headers=marketing_headers
    )

    assert duplicate_response.status_code == 409