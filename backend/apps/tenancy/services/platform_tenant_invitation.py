from __future__ import annotations

from uuid import UUID

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, schema_context

from apps.tenancy.feature_registry import default_feature_keys
from apps.tenancy.models import Invitation
from apps.tenancy.services.auth import AuthService
from apps.tenancy.services.email import EmailService
from apps.tenancy.services.features import set_tenant_features
from apps.tenancy.services.invitation import InvitationService
from apps.tenancy.services.registration import (
    TenantRegistrationService,
)

User = get_user_model()

TENANT_INVITE_TTL_MINUTES = 72 * 60  # 3 days


class PlatformTenantInvitationService:
    """Platform-admin facing service for inviting new tenant companies."""

    @classmethod
    def issue(
        cls,
        *,
        inviter,
        company_name: str,
        owner_email: str,
        subdomain: str,
        plan: str = "essential",
        max_users: int = 10,
        max_branches: int = 1,
        max_roles: int = 5,
        feature_keys: list[str] | None = None,
    ) -> Invitation:
        owner_email = owner_email.strip().lower()
        subdomain = TenantRegistrationService.validate_subdomain(subdomain)

        if not TenantRegistrationService.subdomain_available(subdomain):
            raise ValueError(
                "This subdomain is already in use or has a pending invitation."
            )

        with schema_context(get_public_schema_name()):
            pending = Invitation.objects.filter(
                token_type=Invitation.TOKEN_TYPE_TENANT_INVITE,
                email=owner_email,
                used_at__isnull=True,
                expires_at__gt=timezone.now(),
            ).exists()
            if pending:
                raise ValueError(
                    "A pending tenant invitation already exists for this email."
                )

        with schema_context(get_public_schema_name()):
            with transaction.atomic():
                raw_token, invitation = Invitation.issue_token(
                    token_type=Invitation.TOKEN_TYPE_TENANT_INVITE,
                    email=owner_email,
                    subdomain=subdomain,
                    company_name=company_name,
                    invited_by_email=getattr(inviter, "email", "") or "",
                    ttl_minutes=TENANT_INVITE_TTL_MINUTES,
                    metadata={
                        "plan": plan or "essential",
                        "max_users": max_users,
                        "max_branches": max_branches,
                        "max_roles": max_roles,
                        "feature_keys": feature_keys or list(default_feature_keys()),
                    },
                )

            invite_url = InvitationService.build_token_url(invitation, raw_token)
            EmailService.enqueue_tenant_invite(
                to_email=owner_email,
                company_name=company_name,
                subdomain=subdomain,
                invitation_url=invite_url,
                expires_at=invitation.expires_at,
            )
        return invitation

    @staticmethod
    def validate(raw_token: str) -> Invitation | None:
        with schema_context(get_public_schema_name()):
            invitation = InvitationService.validate_token(raw_token)
        if invitation is None:
            return None
        if invitation.token_type != Invitation.TOKEN_TYPE_TENANT_INVITE:
            return None
        return invitation

    @classmethod
    def serialize(cls, invitation: Invitation) -> dict:
        metadata = invitation.metadata or {}
        return {
            "id": str(invitation.id),
            "token_type": invitation.token_type,
            "email": invitation.email,
            "company_name": invitation.company_name,
            "subdomain": invitation.subdomain,
            "plan": metadata.get("plan", "essential"),
            "max_users": metadata.get("max_users", 10),
            "max_branches": metadata.get("max_branches", 1),
            "max_roles": metadata.get("max_roles", 5),
            "feature_keys": metadata.get("feature_keys", []),
            "status": cls._derive_status(invitation),
            "created_at": (
                invitation.created_at.isoformat() if invitation.created_at else None
            ),
            "expires_at": (
                invitation.expires_at.isoformat() if invitation.expires_at else None
            ),
            "invited_by": invitation.invited_by_email,
        }

    @staticmethod
    def _derive_status(invitation: Invitation) -> str:
        if invitation.used_at is not None:
            metadata = invitation.metadata or {}
            if metadata.get("revoked"):
                return "revoked"
            return "accepted"
        if invitation.is_expired:
            return "expired"
        return "pending"

    @classmethod
    def accept(cls, *, raw_token: str, password: str) -> dict:
        if len(password) < 8:
            raise ValueError("Password must be at least 8 characters.")

        with transaction.atomic():
            with schema_context(get_public_schema_name()):
                invitation = Invitation.from_raw_token(raw_token, for_update=True)
                if (
                    invitation is None
                    or invitation.token_type != Invitation.TOKEN_TYPE_TENANT_INVITE
                ):
                    raise ValueError("Invalid or expired token.")
                if invitation.used_at is not None:
                    raise ValueError("Invitation already used.")
                if invitation.is_expired:
                    raise ValueError("Invalid or expired token.")

            metadata = invitation.metadata or {}
            plan = metadata.get("plan", "essential")
            max_users = metadata.get("max_users", 10)
            max_branches = metadata.get("max_branches", 1)
            max_roles = metadata.get("max_roles", 5)
            feature_keys = metadata.get("feature_keys")

            tenant, domain = TenantRegistrationService.create_tenant_with_domains(
                company_name=invitation.company_name,
                subdomain=invitation.subdomain,
                owner_email=invitation.email,
                max_users=max_users,
                max_branches=max_branches,
                max_roles=max_roles,
                plan=plan,
            )

            if feature_keys:
                set_tenant_features(tenant, feature_keys)

            TenantRegistrationService.bootstrap_tenant_schema(tenant)

            setup_time = timezone.now()
            with schema_context(tenant.schema_name):
                user = User.objects.filter(email__iexact=invitation.email).first()
                if user is None:
                    user = User(
                        email=invitation.email,
                        full_name=invitation.invitee_full_name or "",
                    )
                user.set_password(password)
                user.email_verified = True
                user.password_set_at = setup_time
                user.is_active = True
                user.save()

                from apps.access.models import Role, UserRole

                admin_role = Role.objects.filter(slug="admin").first()
                if admin_role:
                    UserRole.objects.get_or_create(
                        user_id=user.id,
                        role=admin_role,
                        defaults={
                            "user_email": invitation.email,
                            "assigned_by_email": invitation.invited_by_email or "",
                        },
                    )

            with schema_context(get_public_schema_name()):
                invitation.used_at = setup_time
                invitation.save(update_fields=["used_at"])

        tokens = AuthService.tokens_for_tenant_user(
            user=user, tenant=tenant, domain=domain
        )
        with schema_context(tenant.schema_name):
            serialized_user = AuthService.serialize_user(user)
        return {
            **tokens,
            "user": serialized_user,
            "tenant_domain": domain,
        }

    @classmethod
    def resend(cls, *, invitation_id: str | UUID) -> Invitation:
        with schema_context(get_public_schema_name()):
            old_invitation = Invitation.objects.filter(
                pk=invitation_id,
                token_type=Invitation.TOKEN_TYPE_TENANT_INVITE,
                used_at__isnull=True,
            ).first()
            if old_invitation is None:
                raise ValueError("Invitation not found or already used.")

            old_metadata = old_invitation.metadata or {}
            company_name = old_invitation.company_name
            owner_email = old_invitation.email
            subdomain = old_invitation.subdomain
            invited_by = old_invitation.invited_by_email

            old_invitation.used_at = timezone.now()
            old_invitation.metadata = {**old_metadata, "revoked": True}
            old_invitation.save(update_fields=["used_at", "metadata"])

        return cls.issue(
            inviter=type("_Sys", (), {"email": invited_by})(),
            company_name=company_name,
            owner_email=owner_email,
            subdomain=subdomain,
            plan=old_metadata.get("plan", "essential"),
            max_users=old_metadata.get("max_users", 10),
            max_branches=old_metadata.get("max_branches", 1),
            max_roles=old_metadata.get("max_roles", 5),
            feature_keys=old_metadata.get("feature_keys"),
        )

    @staticmethod
    def revoke(*, invitation_id: str | UUID) -> None:
        with schema_context(get_public_schema_name()):
            invitation = Invitation.objects.filter(
                pk=invitation_id,
                token_type=Invitation.TOKEN_TYPE_TENANT_INVITE,
                used_at__isnull=True,
            ).first()
            if invitation is None:
                raise ValueError("Invitation not found or already used.")
            invitation.used_at = timezone.now()
            invitation.metadata = {**(invitation.metadata or {}), "revoked": True}
            invitation.save(update_fields=["used_at", "metadata"])

    @staticmethod
    def list_pending():
        with schema_context(get_public_schema_name()):
            return Invitation.objects.filter(
                token_type=Invitation.TOKEN_TYPE_TENANT_INVITE,
            ).order_by("-created_at")
