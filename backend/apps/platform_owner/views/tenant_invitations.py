from typing import ClassVar

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.authentication import BaseAuthentication
from rest_framework.views import APIView

from apps.platform_owner.openapi import PLATFORM_OWNER_TAG, envelope_responses
from apps.tenancy.permissions import IsPlatformFeaturePermission
from apps.tenancy.serializers.tenant_invitation import (
    TenantInvitationAcceptSerializer,
    TenantInvitationCreateSerializer,
    TenantInvitationListSerializer,
    TenantInvitationTokenSerializer,
)
from apps.tenancy.services import PlatformTenantInvitationService
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode


@extend_schema(
    methods=["POST"],
    tags=[PLATFORM_OWNER_TAG],
    summary="Invite a new tenant company",
    description=(
        "Creates a tenant invitation that emails the company owner with a setup link. "
        "The invitation includes company name, subdomain, plan, user/branch/role limits, "
        "and feature key selection. Requires platform.tenants edit permission."
    ),
    request=TenantInvitationCreateSerializer,
    responses=envelope_responses(
        (status.HTTP_201_CREATED, "Tenant invitation issued."),
        (status.HTTP_400_BAD_REQUEST, "Validation error."),
    ),
)
@extend_schema(
    methods=["GET"],
    tags=[PLATFORM_OWNER_TAG],
    summary="List tenant invitations",
    description=(
        "Returns all tenant invitations (pending, accepted, revoked, expired). "
        "Requires platform.tenants view permission."
    ),
    responses=envelope_responses(
        (status.HTTP_200_OK, "Tenant invitation list envelope."),
    ),
)
class PlatformTenantInvitationListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsPlatformFeaturePermission.require("platform.tenants", "edit")()]
        return [IsPlatformFeaturePermission.require("platform.tenants", "view")()]

    def get(self, request):
        invitations = PlatformTenantInvitationService.list_pending()
        serializer = TenantInvitationListSerializer(invitations, many=True)
        return success_response(
            data={"items": serializer.data},
            message="Tenant invitations retrieved.",
        )

    def post(self, request):
        serializer = TenantInvitationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            invitation = PlatformTenantInvitationService.issue(
                inviter=request.user,
                **serializer.validated_data,
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=PlatformTenantInvitationService.serialize(invitation),
            message="Tenant invitation issued.",
            http_status=status.HTTP_201_CREATED,
        )


@extend_schema(
    tags=[PLATFORM_OWNER_TAG],
    summary="Resend tenant invitation",
    description=(
        "Revokes the current invitation and re-issues a new one with the same parameters. "
        "A new email is sent to the company owner. Requires platform.tenants edit permission."
    ),
    responses=envelope_responses(
        (status.HTTP_200_OK, "Invitation re-sent."),
        (status.HTTP_400_BAD_REQUEST, "Invitation not found or already used."),
    ),
)
class PlatformTenantInvitationResendView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.tenants", "edit")
    ]

    def post(self, request, invitation_id):
        try:
            new_invitation = PlatformTenantInvitationService.resend(
                invitation_id=invitation_id
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=PlatformTenantInvitationService.serialize(new_invitation),
            message="Invitation re-sent.",
        )


@extend_schema(
    tags=[PLATFORM_OWNER_TAG],
    summary="Revoke tenant invitation",
    description=(
        "Marks a pending tenant invitation as revoked so it can no longer be accepted. "
        "Requires platform.tenants edit permission."
    ),
    responses=envelope_responses(
        (status.HTTP_200_OK, "Invitation revoked."),
        (status.HTTP_400_BAD_REQUEST, "Invitation not found or already used."),
    ),
)
class PlatformTenantInvitationRevokeView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.tenants", "edit")
    ]

    def delete(self, request, invitation_id):
        try:
            PlatformTenantInvitationService.revoke(invitation_id=invitation_id)
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data={}, message="Invitation revoked.")


@extend_schema(
    tags=[PLATFORM_OWNER_TAG],
    summary="Validate tenant invitation token",
    description=(
        "Validates a tenant invitation token and returns the invitation details "
        "including company name, subdomain, plan, and limits. This is a public "
        "endpoint; no authentication required."
    ),
    request=TenantInvitationTokenSerializer,
    responses=envelope_responses(
        (status.HTTP_200_OK, "Valid invitation details."),
        (status.HTTP_400_BAD_REQUEST, "Invalid or expired token."),
    ),
    auth=[],
)
class PlatformTenantInvitationValidateView(APIView):
    permission_classes: ClassVar[list] = []
    authentication_classes: ClassVar[list[type[BaseAuthentication]]] = []

    def post(self, request):
        serializer = TenantInvitationTokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invitation = PlatformTenantInvitationService.validate(
            serializer.validated_data["token"]
        )
        if invitation is None:
            return error_response(
                message="Invalid or expired invitation token.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=PlatformTenantInvitationService.serialize(invitation),
            message="Invitation is valid.",
        )


@extend_schema(
    tags=[PLATFORM_OWNER_TAG],
    summary="Accept tenant invitation",
    description=(
        "Accepts a tenant invitation token, provisions the tenant workspace "
        "(schema, domain, admin user, default roles/branch), and returns JWT tokens "
        "for the new tenant admin. This is a public endpoint; no authentication required."
    ),
    request=TenantInvitationAcceptSerializer,
    responses=envelope_responses(
        (status.HTTP_201_CREATED, "Tenant provisioned and admin authenticated."),
        (status.HTTP_400_BAD_REQUEST, "Invalid or expired token."),
    ),
    auth=[],
)
class PlatformTenantInvitationAcceptView(APIView):
    permission_classes: ClassVar[list] = []
    authentication_classes: ClassVar[list[type[BaseAuthentication]]] = []

    def post(self, request):
        serializer = TenantInvitationAcceptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result = PlatformTenantInvitationService.accept(
                raw_token=serializer.validated_data["token"],
                password=serializer.validated_data["password"],
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=result,
            message="Tenant workspace provisioned. Welcome!",
            http_status=status.HTTP_201_CREATED,
        )
