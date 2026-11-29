"""Platform password API tests."""

import pytest
from rest_framework.test import APIClient

from apps.tenancy.models import Invitation


@pytest.mark.django_db
def test_platform_password_change(public_schema, platform_auth_client):
    response = platform_auth_client.post(
        "/api/v1/platform-owner/password/change/",
        {
            "current_password": "TestPass1!",
            "new_password": "NewPass123!",
        },
        format="json",
        HTTP_HOST="localhost",
    )
    assert response.status_code == 200

    login = APIClient().post(
        "/api/v1/platform-owner/auth/login/",
        {"email": "platform@test.com", "password": "NewPass123!"},
        format="json",
        HTTP_HOST="localhost",
    )
    assert login.status_code == 200


@pytest.mark.django_db
def test_platform_password_reset_request_returns_generic_success(public_schema):
    client = APIClient()
    response = client.post(
        "/api/v1/platform-owner/password/reset/request/",
        {"email": "unknown@example.com"},
        format="json",
        HTTP_HOST="localhost",
    )
    assert response.status_code == 200
    assert "If the account exists" in response.data["message"]


@pytest.mark.django_db
def test_platform_password_reset_confirm_sets_new_password(
    public_schema, platform_superadmin
):
    raw_token, _invitation = Invitation.issue_token(
        token_type=Invitation.TOKEN_TYPE_PASSWORD_RESET,
        email=platform_superadmin.email,
        invitee_full_name=platform_superadmin.full_name,
        subdomain="",
        company_name="SuperMart Platform",
        ttl_minutes=30,
    )
    client = APIClient()
    response = client.post(
        "/api/v1/platform-owner/password/reset/confirm/",
        {"token": raw_token, "password": "NewPass123!"},
        format="json",
        HTTP_HOST="localhost",
    )
    assert response.status_code == 200

    login = client.post(
        "/api/v1/platform-owner/auth/login/",
        {"email": platform_superadmin.email, "password": "NewPass123!"},
        format="json",
        HTTP_HOST="localhost",
    )
    assert login.status_code == 200


@pytest.mark.django_db
def test_platform_invitation_validate_rejects_password_reset_token(public_schema):
    raw_token, _invitation = Invitation.issue_token(
        token_type=Invitation.TOKEN_TYPE_PASSWORD_RESET,
        email="platform@test.com",
        invitee_full_name="Platform User",
        subdomain="",
        company_name="SuperMart Platform",
        ttl_minutes=30,
    )
    client = APIClient()
    response = client.post(
        "/api/v1/platform-owner/invitations/validate/",
        {"token": raw_token},
        format="json",
        HTTP_HOST="localhost",
    )
    assert response.status_code == 400
