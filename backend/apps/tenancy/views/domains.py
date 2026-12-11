"""Tenant custom domain management endpoints."""

from __future__ import annotations

from rest_framework import serializers, status
from rest_framework.views import APIView

from apps.access.permissions import HasFeaturePermission
from apps.tenancy.services.audit import TenantAuditService
from apps.tenancy.services.custom_domains import CustomDomainService
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode
from shared.tenancy.helpers import is_tenant_admin_user


class DomainCreateSerializer(serializers.Serializer):
    domain = serializers.CharField(max_length=253)


class TenantDomainListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [HasFeaturePermission.require("storefront", "view")()]
        return [HasFeaturePermission.require("storefront", "edit")()]

    def _require_admin(self, request):
        if not is_tenant_admin_user(request.user):
            return error_response(
                message="Only tenant administrators can manage domains.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        return None

    def get(self, request):
        denied = self._require_admin(request)
        if denied:
            return denied
        items = CustomDomainService.list_for_tenant(request.tenant)
        return success_response(
            data={
                "items": items,
                "custom_domain_enabled": bool(request.tenant.custom_domain_enabled),
            },
            message="Domains retrieved.",
        )

    def post(self, request):
        denied = self._require_admin(request)
        if denied:
            return denied
        serializer = DomainCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            dom = CustomDomainService.add_custom_domain(
                request.tenant, serializer.validated_data["domain"]
            )
        except PermissionError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        TenantAuditService.log(
            request=request,
            action="tenant.domain.added",
            tenant=request.tenant,
            target_type="domain",
            target_id=dom.id,
            metadata={"domain": dom.domain},
        )
        return success_response(
            data=CustomDomainService.serialize(dom),
            message="Custom domain added. Configure the DNS records to verify ownership.",
            http_status=status.HTTP_201_CREATED,
        )


class TenantDomainDeleteView(APIView):
    permission_classes = [HasFeaturePermission.require("storefront", "edit")]

    def delete(self, request, domain_id):
        if not is_tenant_admin_user(request.user):
            return error_response(
                message="Only tenant administrators can manage domains.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        try:
            CustomDomainService.remove_domain(request.tenant, domain_id)
        except LookupError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        TenantAuditService.log(
            request=request,
            action="tenant.domain.removed",
            tenant=request.tenant,
            target_type="domain",
            target_id=domain_id,
        )
        return success_response(data={}, message="Domain removed.")


class TenantDomainVerifyView(APIView):
    permission_classes = [HasFeaturePermission.require("storefront", "edit")]

    def post(self, request, domain_id):
        if not is_tenant_admin_user(request.user):
            return error_response(
                message="Only tenant administrators can verify domains.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        try:
            dom, verified, detail = CustomDomainService.verify_domain(
                request.tenant, domain_id
            )
        except LookupError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        if verified:
            TenantAuditService.log(
                request=request,
                action="tenant.domain.verified",
                tenant=request.tenant,
                target_type="domain",
                target_id=dom.id,
                metadata={"domain": dom.domain},
            )
        return success_response(
            data={
                "domain": CustomDomainService.serialize(dom),
                "verified": verified,
                "detail": detail,
            },
            message=detail,
        )


class TenantDomainSetPrimaryView(APIView):
    permission_classes = [HasFeaturePermission.require("storefront", "edit")]

    def post(self, request, domain_id):
        if not is_tenant_admin_user(request.user):
            return error_response(
                message="Only tenant administrators can manage domains.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        try:
            dom = CustomDomainService.set_primary(request.tenant, domain_id)
        except LookupError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=CustomDomainService.serialize(dom),
            message="Primary domain updated.",
        )
