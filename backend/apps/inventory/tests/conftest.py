"""Shared fixtures for inventory tests."""

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django_tenants.utils import get_public_schema_name, schema_context

from apps.access.models import Role, RolePermission, UserRole
from apps.branch.models import Branch
from apps.tenancy.models import Tenant
from shared.cache.helpers import invalidate_tenant_features

User = get_user_model()

INVENTORY_FEATURES = [
    "products",
    "inventory",
    "warehouses",
    "pos",
    "orders",
    "pos_orders",
    "customers",
    "dashboard",
    "reports",
    "barcodes",
    "qrcodes",
    "stock_adjustment",
    "stock_transfer",
]


@pytest.fixture(autouse=True)
def disable_debug_toolbar(settings):
    """Debug toolbar breaks tenant-schema API tests in Docker local settings."""
    settings.DEBUG_TOOLBAR_CONFIG = {
        **getattr(settings, "DEBUG_TOOLBAR_CONFIG", {}),
        "SHOW_TOOLBAR_CALLBACK": lambda request: False,
    }


@pytest.fixture
def inventory_features(tenant, public_schema):
    features = {
        key: {"enabled": True, "force_enable": True} for key in INVENTORY_FEATURES
    }
    with schema_context(get_public_schema_name()):
        Tenant.objects.filter(pk=tenant.pk).update(features=features)
    invalidate_tenant_features(tenant.id)
    return tenant


@pytest.fixture
def tenant_admin(tenant_schema, inventory_features):
    connection.set_tenant(tenant_schema)
    user = User.objects.create_user(
        email="admin@inventory.test",
        password="TestPass1!",
        full_name="Inventory Admin",
    )
    role = Role.objects.create(name="Admin", slug="admin", is_system=True)
    UserRole.objects.create(user_id=user.id, user_email=user.email, role=role)
    return user


@pytest.fixture
def branch_manager_user(tenant_schema, inventory_features):
    connection.set_tenant(tenant_schema)
    branch = Branch.objects.create(name="Branch A", code="A")
    role = Role.objects.create(
        name="Branch Manager", slug="branch_manager", is_system=True
    )
    for feature_key in (
        "inventory",
        "products",
        "pos",
        "orders",
        "pos_orders",
        "customers",
        "dashboard",
        "barcodes",
        "qrcodes",
    ):
        RolePermission.objects.create(
            role=role, feature_key=feature_key, permission_level="edit"
        )
    user = User.objects.create_user(
        email="mgr@inventory.test",
        password="TestPass1!",
    )
    UserRole.objects.create(
        user_id=user.id,
        user_email=user.email,
        role=role,
        branch=branch,
    )
    return user, branch


@pytest.fixture
def cashier_user(tenant_schema, inventory_features):
    connection.set_tenant(tenant_schema)
    branch = Branch.objects.create(name="Cashier Branch", code="CASH")
    role = Role.objects.create(name="Cashier", slug="cashier", is_system=True)
    for feature_key in ("pos", "orders", "pos_orders", "dashboard", "inventory"):
        RolePermission.objects.create(
            role=role, feature_key=feature_key, permission_level="edit"
        )
    user = User.objects.create_user(
        email="cashier@inventory.test",
        password="TestPass1!",
    )
    UserRole.objects.create(
        user_id=user.id,
        user_email=user.email,
        role=role,
        branch=branch,
    )
    return user, branch


@pytest.fixture
def second_branch(tenant_schema):
    connection.set_tenant(tenant_schema)
    return Branch.objects.create(name="Branch B", code="B")


@pytest.fixture
def package_setup(tenant_schema, branch_manager_user):
    from decimal import Decimal

    from apps.inventory.models import Category, Product, ProductPackage, Unit
    from apps.inventory.services.stock import StockService

    _, branch = branch_manager_user
    category = Category.objects.create(name="Grocery", slug="grocery")
    unit = Unit.objects.create(name="Piece", short_name="pc")
    product = Product.objects.create(
        name="Soap Bar",
        slug="soap-bar",
        sku="SB-001",
        barcode="PROD-SB-001",
        category=category,
        unit=unit,
        price="2.50",
        selling_type="wholesale",
    )
    package = ProductPackage.objects.create(
        name="Soap Case",
        sku="PKG-SB-001",
        barcode="PKG-SB-001",
        product=product,
        unit_quantity=20,
    )
    stock = StockService.get_or_create_branch_package_stock(
        branch=branch, product_package=package
    )
    StockService.increment(
        stock_level_id=stock.id,
        quantity=Decimal("10"),
        movement_type="adjustment",
    )
    return {"branch": branch, "product": product, "package": package}
