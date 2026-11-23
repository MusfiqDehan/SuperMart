"""Stable bearer links scoped to one order in one tenant."""
from urllib.parse import urlencode

from django.db import connection
from django.utils.crypto import constant_time_compare, salted_hmac


def order_tracking_token(order):
    value = f"{connection.schema_name}:{order.pk}:{order.guest_access_hash}"
    return "track_" + salted_hmac("ecommerce.order-tracking.v1", value, algorithm="sha256").hexdigest()


def has_order_tracking_token(order, token):
    return bool(token) and constant_time_compare(token, order_tracking_token(order))


def order_tracking_path(order):
    return "/store/order?" + urlencode({"id": str(order.pk), "token": order_tracking_token(order)})
