"""A unique-constraint violation must surface as a 409, not a 500."""

from __future__ import annotations

from django.db import IntegrityError

from shared.responses.error_codes import ErrorCode
from shared.responses.handler import custom_exception_handler

# Verbatim shape of what psycopg raises for a unique violation.
UNIQUE_VIOLATION = (
    'duplicate key value violates unique constraint "inventory_product_sku_key"\n'
    "DETAIL:  Key (sku)=(SKU-001) already exists.\n"
)

COMPOSITE_VIOLATION = (
    'duplicate key value violates unique constraint "uniq_branch_stock"\n'
    "DETAIL:  Key (branch_id, product_id)=(7, 42) already exists.\n"
)


def test_unique_violation_returns_409_with_field_detail():
    response = custom_exception_handler(IntegrityError(UNIQUE_VIOLATION), {})

    assert response.status_code == 409
    body = response.data
    assert body["success"] is False
    assert body["error_code"] == str(ErrorCode.DUPLICATE_RESOURCE)
    assert "sku" in body["errors"]
    assert "SKU-001" in body["errors"]["sku"][0]
    # The message should name the field rather than read as a server fault.
    assert "sku" in body["message"].lower()


def test_composite_unique_violation_lists_every_column():
    response = custom_exception_handler(IntegrityError(COMPOSITE_VIOLATION), {})

    assert response.status_code == 409
    errors = response.data["errors"]
    assert set(errors) == {"branch_id", "product_id"}


def test_non_unique_integrity_error_is_not_swallowed():
    """A FK violation is a bug, not user error -- it must not become a 409."""
    exc = IntegrityError(
        'insert or update on table "x" violates foreign key constraint "y"'
    )
    response = custom_exception_handler(exc, {})

    # Falls through to the generic unhandled path (DRF returns None -> 500).
    assert response.status_code == 500
