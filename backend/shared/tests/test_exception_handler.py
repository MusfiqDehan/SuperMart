"""Tests for the custom DRF exception handler.

The handler re-derives the response status from the *original* exception after
delegating to DRF's own handler. DRF rewrites ``Http404`` into ``NotFound`` and
answers 404, but ``Http404`` is neither an ``APIException`` nor in
``EXCEPTION_CODE_MAP``, so it fell through to the 500 default. Every
``get_object_or_404()`` miss in the API — that is, every genuinely absent or
out-of-scope record — answered 500 instead of 404.
"""

import pytest
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.test import APIRequestFactory

from shared.responses.error_codes import ErrorCode
from shared.responses.exceptions import DomainAPIException
from shared.responses.handler import custom_exception_handler


def _context():
    return {"view": None, "request": APIRequestFactory().get("/")}


@pytest.mark.parametrize(
    "exc,expected_status,expected_code",
    [
        (Http404(), status.HTTP_404_NOT_FOUND, str(ErrorCode.NOT_FOUND)),
        (NotFound("gone"), status.HTTP_404_NOT_FOUND, str(ErrorCode.NOT_FOUND)),
        (
            PermissionDenied("no"),
            status.HTTP_403_FORBIDDEN,
            str(ErrorCode.PERMISSION_DENIED),
        ),
    ],
)
def test_status_is_not_downgraded_to_500(exc, expected_status, expected_code):
    response = custom_exception_handler(exc, _context())

    assert response is not None, "handler must answer rather than fall through"
    assert response.status_code == expected_status
    assert response.data["error_code"] == expected_code


def test_domain_exception_status_is_respected():
    exc = DomainAPIException(
        error_code=ErrorCode.PERMISSION_DENIED,
        user_message="You do not have access to this branch.",
        status_code=403,
    )
    response = custom_exception_handler(exc, _context())

    assert response.status_code == 403
    assert response.data["message"] == "You do not have access to this branch."


def test_unknown_exception_is_still_a_500():
    response = custom_exception_handler(RuntimeError("boom"), _context())

    assert response.status_code == 500
    assert response.data["error_code"] == str(ErrorCode.INTERNAL_SERVER_ERROR)
