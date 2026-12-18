from __future__ import annotations

import secrets
from dataclasses import dataclass
from typing import Any

from django.contrib.auth import get_user_model
from apps.tenancy.models import User as TenancyUser
from django.core.cache import cache
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, schema_context
from rest_framework_simplejwt.tokens import RefreshToken

from apps.tenancy.models import Domain, Tenant
from apps.tenancy.services.registration import full_domain_for_subdomain

User = get_user_model()

HANDOFF_TTL_SECONDS = 45


def _handoff_cache_key(code: str) -> str:
    return f"supermart:auth_handoff:{code}"


@dataclass
class AuthTokens:
    access: str
    refresh: str
    tenant: Tenant
    domain: str
    user: TenancyUser


class AuthService:
    MAX_FAILED_ATTEMPTS = 5
    LOCKOUT_SECONDS = 15 * 60

    @staticmethod
    def resolve_domain(
        *, domain: str = "", subdomain: str = "", request=None
    ) -> Domain | None:
        domain_name = domain or full_domain_for_subdomain(subdomain, request=request)
        return (
            Domain.objects.filter(domain=domain_name).select_related("tenant").first()
        )

    @staticmethod
    def login(
        *,
        email: str,
        password: str,
        domain: str = "",
        subdomain: str = "",
        request=None,
    ) -> AuthTokens:
        domain_row = AuthService.resolve_domain(
            domain=domain, subdomain=subdomain, request=request
        )
        if domain_row is None:
            raise ValueError("Invalid tenant domain.")

        tenant = domain_row.tenant
        if not tenant.allows_user_entry():
            raise PermissionError("Tenant workspace is suspended.")

        email = email.strip().lower()
        cache_key = f"tenant_auth:{domain_row.domain}:{email}"
        failed_attempts = int(cache.get(cache_key, 0))
        if failed_attempts >= AuthService.MAX_FAILED_ATTEMPTS:
            raise PermissionError("Too many failed attempts. Try later.")

        with schema_context(tenant.schema_name):
            user = User.objects.filter(email__iexact=email).first()
            if user is None or not user.check_password(password):
                cache.set(
                    cache_key, failed_attempts + 1, timeout=AuthService.LOCKOUT_SECONDS
                )
                raise ValueError("Invalid credentials.")
            if not user.is_active or user.is_deleted:
                raise PermissionError("User account is inactive.")

            user.last_login = timezone.now()
            user.save(update_fields=["last_login"])

            refresh = RefreshToken.for_user(user)
            refresh["tenant_schema"] = tenant.schema_name
            refresh["tenant_name"] = tenant.name
            refresh["tenant_domain"] = domain_row.domain
            access = refresh.access_token
            access["tenant_schema"] = tenant.schema_name
            access["tenant_name"] = tenant.name
            access["tenant_domain"] = domain_row.domain

        cache.delete(cache_key)
        return AuthTokens(
            access=str(access),
            refresh=str(refresh),
            tenant=tenant,
            domain=domain_row.domain,
            user=user,
        )

    @staticmethod
    def create_handoff_code(
        *, user_id: str, tenant_schema: str, domain: str
    ) -> str:
        """Mint a single-use short-lived code for apex-to-subdomain login handoff."""
        code = secrets.token_urlsafe(32)
        cache.set(
            _handoff_cache_key(code),
            {
                "user_id": str(user_id),
                "tenant_schema": tenant_schema,
                "domain": domain,
            },
            timeout=HANDOFF_TTL_SECONDS,
        )
        return code

    @staticmethod
    def exchange_handoff_code(code: str) -> AuthTokens:
        """Consume a single-use handoff code and issue a fresh token pair."""
        if not code:
            raise ValueError("Invalid or expired handoff code.")
        key = _handoff_cache_key(code.strip())
        # Consume atomically where supported (Redis GETDEL), falling back to get+delete
        payload = None
        client = getattr(cache, "client", None)
        if client is not None and hasattr(client, "get_client"):
            try:
                raw_client = client.get_client()
                make_key = getattr(cache, "make_key", lambda k: k)
                raw_val = raw_client.getdel(make_key(key))
                if raw_val is not None:
                    payload = client.decode(raw_val)
            except Exception:
                payload = None
        if payload is None:
            payload = cache.get(key)
            cache.delete(key)
        if not isinstance(payload, dict):
            raise ValueError("Invalid or expired handoff code.")
        tenant_schema = payload.get("tenant_schema") or ""
        user_id = payload.get("user_id") or ""
        domain_name = payload.get("domain") or ""
        with schema_context(get_public_schema_name()):
            tenant = Tenant.objects.filter(schema_name=tenant_schema).first()
            if tenant is None or not tenant.allows_user_entry():
                raise PermissionError("Tenant workspace is suspended.")
        with schema_context(tenant_schema):
            user = User.objects.filter(
                pk=user_id, is_active=True, is_deleted=False
            ).first()
            if user is None:
                raise ValueError("User account is inactive.")
            tokens = AuthService.tokens_for_tenant_user(
                user=user, tenant=tenant, domain=domain_name
            )
        return AuthTokens(
            access=tokens["access"],
            refresh=tokens["refresh"],
            tenant=tenant,
            domain=domain_name,
            user=user,
        )

    @staticmethod
    def refresh(refresh_token: str) -> dict[str, str]:
        """Rotate the refresh token: blacklist the old one, mint a new pair.

        Preserves ``user_id`` and tenant claims and verifies the tenant still
        allows user entry before issuing new credentials.
        """
        refresh = RefreshToken(refresh_token)  # type: ignore[arg-type]
        user_id = refresh.get("user_id")
        if not user_id:
            raise ValueError("Invalid or expired refresh token.")
        claims = {
            claim: refresh[claim]
            for claim in ("tenant_schema", "tenant_name", "tenant_domain")
            if claim in refresh
        }
        tenant_schema = claims.get("tenant_schema")
        if not tenant_schema or tenant_schema == get_public_schema_name():
            raise ValueError("Invalid or expired refresh token.")
        with schema_context(get_public_schema_name()):
            tenant = Tenant.objects.filter(schema_name=tenant_schema).first()
            if tenant is None or not tenant.allows_user_entry():
                raise PermissionError("Tenant workspace is suspended.")
        with schema_context(tenant_schema):
            user = User.objects.filter(
                pk=user_id, is_active=True, is_deleted=False
            ).first()
            if user is None:
                raise ValueError("User account is inactive.")
            password_set_at = getattr(user, "password_set_at", None)
            iat = refresh.get("iat")
            if password_set_at and iat is not None:
                from datetime import datetime, timedelta, timezone as dt_timezone

                issued_at = datetime.fromtimestamp(int(iat), tz=dt_timezone.utc)
                if issued_at < password_set_at - timedelta(seconds=1):
                    raise ValueError("Token revoked by password change.")
            new_refresh = RefreshToken.for_user(user)

        for claim, value in claims.items():
            new_refresh[claim] = value
        access = new_refresh.access_token
        for claim, value in claims.items():
            access[claim] = value
        # Rotate only after the new pair was built successfully.
        try:
            refresh.blacklist()
        except AttributeError:
            # Blacklist app not installed; rotation degrades to reuse.
            pass
        return {"access": str(access), "refresh": str(new_refresh)}

    @staticmethod
    def tokens_for_tenant_user(
        *, user: TenancyUser, tenant: Tenant, domain: str
    ) -> dict[str, str]:
        refresh = RefreshToken.for_user(user)
        refresh["tenant_schema"] = tenant.schema_name
        refresh["tenant_name"] = tenant.name
        refresh["tenant_domain"] = domain
        access = refresh.access_token
        access["tenant_schema"] = tenant.schema_name
        access["tenant_name"] = tenant.name
        access["tenant_domain"] = domain
        return {"access": str(access), "refresh": str(refresh)}

    @staticmethod
    def serialize_user(user: TenancyUser) -> dict[str, Any]:
        from apps.tenancy.models import PlatformUserRole

        platform_roles = list(
            PlatformUserRole.objects.filter(user=user).values_list(
                "role__slug", flat=True
            )
        )
        return {
            "id": str(user.id),
            "email": user.email,
            "phone": user.phone,
            "full_name": user.full_name,
            "platform_roles": platform_roles,
            "email_verified": user.email_verified,
            "tenant_id": str(user.tenant_id) if user.tenant_id else None,
        }
