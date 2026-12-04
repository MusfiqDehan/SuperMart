from __future__ import annotations

import logging
import math
import re
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    NotAuthenticated,
    NotFound,
    PermissionDenied,
    Throttled,
    ValidationError,
)
from rest_framework.views import exception_handler as drf_exception_handler

from shared.responses.builders import error_response
from shared.responses.error_codes import ErrorCode, get_default_message
from shared.responses.exceptions import DomainAPIException

logger = logging.getLogger(__name__)

EXCEPTION_CODE_MAP: dict[type[APIException], ErrorCode] = {
    NotAuthenticated: ErrorCode.AUTHENTICATION_REQUIRED,
    AuthenticationFailed: ErrorCode.INVALID_CREDENTIALS,
    PermissionDenied: ErrorCode.PERMISSION_DENIED,
    NotFound: ErrorCode.NOT_FOUND,
    ValidationError: ErrorCode.VALIDATION_ERROR,
    Throttled: ErrorCode.RATE_LIMIT_EXCEEDED,
}


def _listify(value: Any) -> list[str]:
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value]
    return [str(value)]


def _normalize_errors(detail: Any) -> dict[str, list[str]] | list[str] | None:
    if isinstance(detail, dict):
        return {str(key): _listify(value) for key, value in detail.items()}
    if isinstance(detail, list):
        return {"non_field_errors": _listify(detail)}
    if detail is None:
        return None
    return {"non_field_errors": _listify(detail)}


def _resolve_error_code(exc: Exception) -> str:
    if isinstance(exc, DomainAPIException):
        return exc.error_code

    mapped = EXCEPTION_CODE_MAP.get(type(exc))
    if mapped is not None:
        return str(mapped)

    # DRF's own handler rewrites Http404 into `NotFound` (an APIException) and
    # answers 404, but the code path below re-derives the status from the
    # *original* exception, and Http404 is neither an APIException nor in the
    # map. Left unhandled, every `get_object_or_404()` miss — i.e. every
    # out-of-scope or genuinely absent record in the API — came back as a 500.
    if isinstance(exc, Http404):
        return str(ErrorCode.NOT_FOUND)

    if isinstance(exc, APIException) and exc.get_codes() == "token_not_valid":
        return str(ErrorCode.TOKEN_EXPIRED)

    return str(ErrorCode.INTERNAL_SERVER_ERROR)


def _resolve_message(exc: Exception, error_code: str) -> str:
    if isinstance(exc, DomainAPIException):
        return exc.user_message
    return get_default_message(error_code)


def _resolve_status_code(exc: Exception) -> int:
    if isinstance(exc, DomainAPIException):
        return exc.status_code
    if isinstance(exc, Http404):
        return status.HTTP_404_NOT_FOUND
    if isinstance(exc, APIException):
        return exc.status_code
    if isinstance(exc, DjangoValidationError):
        return status.HTTP_400_BAD_REQUEST
    return status.HTTP_500_INTERNAL_SERVER_ERROR


def _resolve_errors(exc: Exception) -> dict[str, list[str]] | list[str] | None:
    if isinstance(exc, DomainAPIException) and exc.errors is not None:
        normalized = _normalize_errors(exc.errors)
        return normalized

    if isinstance(exc, ValidationError):
        return _normalize_errors(exc.detail)

    if isinstance(exc, DjangoValidationError):
        if hasattr(exc, "message_dict"):
            return _normalize_errors(exc.message_dict)
        return _normalize_errors(exc.messages)

    return None


# Postgres reports a unique violation as
#   duplicate key value violates unique constraint "inventory_product_sku_key"
#   DETAIL:  Key (sku)=(SKU-001) already exists.
# Pull the column and value out so the client can point at the offending field.
_UNIQUE_DETAIL_RE = re.compile(
    r"Key \((?P<fields>[^)]+)\)=\((?P<values>[^)]*)\) already exists"
)


def _duplicate_response(exc: IntegrityError):
    """Turn a unique-constraint violation into a 409 instead of a 500.

    Creating a product with an SKU that already exists is ordinary user error, but
    with no handler for it the request died as an unhandled exception: the client
    saw a bare 500 and Postgres logged an ERROR line, neither of which told anyone
    which field collided.
    """
    text = " ".join(str(arg) for arg in exc.args) or str(exc)
    match = _UNIQUE_DETAIL_RE.search(text)

    errors: dict[str, list[str]] | None = None
    message = get_default_message(ErrorCode.DUPLICATE_RESOURCE)
    if match:
        fields = [f.strip() for f in match.group("fields").split(",") if f.strip()]
        values = [v.strip() for v in match.group("values").split(",")]
        errors = {}
        for index, field in enumerate(fields):
            value = values[index] if index < len(values) else ""
            errors[field] = [
                (
                    f"'{value}' is already in use."
                    if value
                    else "This value is already in use."
                )
            ]
        if len(fields) == 1:
            message = f"That {fields[0].replace('_', ' ')} is already in use."

    return error_response(
        message=message,
        error_code=str(ErrorCode.DUPLICATE_RESOURCE),
        errors=errors,
        http_status=status.HTTP_409_CONFLICT,
    )


def custom_exception_handler(exc: Exception, context: dict[str, Any]):
    if isinstance(exc, IntegrityError) and "already exists" in str(exc):
        return _duplicate_response(exc)

    if isinstance(exc, DjangoValidationError) and not isinstance(exc, ValidationError):
        error_code = str(ErrorCode.VALIDATION_ERROR)
        response = error_response(
            message=get_default_message(error_code),
            error_code=error_code,
            errors=_resolve_errors(exc),
            http_status=status.HTTP_400_BAD_REQUEST,
        )
        return response

    response = drf_exception_handler(exc, context)

    if response is None:
        logger.exception("Unhandled exception during API request", exc_info=exc)
        return error_response(
            message=get_default_message(ErrorCode.INTERNAL_SERVER_ERROR),
            error_code=str(ErrorCode.INTERNAL_SERVER_ERROR),
            http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    error_code = _resolve_error_code(exc)
    message = _resolve_message(exc, error_code)
    errors = _resolve_errors(exc)
    http_status = _resolve_status_code(exc)

    built = error_response(
        message=message,
        error_code=error_code,
        errors=errors,
        http_status=http_status,
    )

    if isinstance(exc, Throttled):
        wait = exc.wait
        retry_after = math.ceil(wait) if wait is not None else 1
        built["Retry-After"] = str(retry_after)

    return built
