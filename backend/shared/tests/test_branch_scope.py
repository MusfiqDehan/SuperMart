"""Tests for generalized branch scope helpers."""

import pytest
from django.db import connection
from django_tenants.utils import schema_context

from apps.access.models import Role, UserRole
from apps.branch.models import Branch
from apps.inventory.models import Warehouse
from shared.responses.error_codes import ErrorCode
from shared.responses.exceptions import DomainAPIException
from shared.tenancy.helpers import (
    assert_user_branch_access,
    assert_user_warehouse_access,
    get_branch_manager_scope_ids,
    get_user_branch_scope_ids,
    get_user_location_scope_ids,
    get_user_warehouse_scope_ids,
)


@pytest.mark.django_db
def test_admin_has_unrestricted_scope(tenant, tenant_schema):
    from django.contrib.auth import get_user_model

    User = get_user_model()
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        admin_role = Role.objects.create(name="Admin", slug="admin", is_system=True)
        user = User.objects.create_user(email="admin@scope.test", password="TestPass1!")
        UserRole.objects.create(user_id=user.id, user_email=user.email, role=admin_role)
        assert get_user_branch_scope_ids(user) is None


@pytest.mark.django_db
def test_cashier_with_branch_is_scoped(tenant, tenant_schema):
    from django.contrib.auth import get_user_model

    User = get_user_model()
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        branch = Branch.objects.create(name="Cashier Branch", code="CB")
        role = Role.objects.create(name="Cashier", slug="cashier", is_system=True)
        user = User.objects.create_user(
            email="cashier@scope.test", password="TestPass1!"
        )
        UserRole.objects.create(
            user_id=user.id,
            user_email=user.email,
            role=role,
            branch=branch,
        )
        assert get_user_branch_scope_ids(user) == [branch.id]


@pytest.mark.django_db
def test_user_with_role_but_no_branch_is_denied_not_unrestricted(
    tenant, tenant_schema
):
    """Every non-admin is branch scoped.

    This used to assert the opposite (`is None`, i.e. tenant-wide). That made
    every `cashier`, `manager`, `viewer` and custom role with no branch
    assignment a tenant-wide reader, because the empty result was collapsed to
    `None`. The tenant admin is now the only unrestricted role.
    """
    from django.contrib.auth import get_user_model

    User = get_user_model()
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        role = Role.objects.create(name="Manager", slug="manager", is_system=True)
        user = User.objects.create_user(email="mgr@scope.test", password="TestPass1!")
        UserRole.objects.create(user_id=user.id, user_email=user.email, role=role)

        assert get_user_branch_scope_ids(user) == []
        with pytest.raises(DomainAPIException) as exc_info:
            assert_user_branch_access(
                user, Branch.objects.create(name="X", code="XSC").id
            )
        assert exc_info.value.status_code == 403


@pytest.mark.django_db
def test_user_with_no_roles_at_all_is_denied(tenant, tenant_schema):
    """An unassigned account is denied, not treated as unrestricted."""
    from django.contrib.auth import get_user_model

    User = get_user_model()
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        user = User.objects.create_user(email="none@scope.test", password="TestPass1!")
        assert get_user_branch_scope_ids(user) == []


@pytest.mark.django_db
def test_warehouse_manager_is_scoped_to_warehouses_they_serve(
    tenant, tenant_schema
):
    """A warehouse manager carries no branch; scope comes from Warehouse.branches."""
    from django.contrib.auth import get_user_model

    User = get_user_model()
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        served = Branch.objects.create(name="Served", code="SRV")
        other = Branch.objects.create(name="Other", code="OTH")
        warehouse = Warehouse.objects.create(name="WH", code="WHSC")
        warehouse.branches.set([served])
        role = Role.objects.create(
            name="Warehouse Manager", slug="warehouse_manager", is_system=True
        )
        user = User.objects.create_user(email="wh@scope.test", password="TestPass1!")
        UserRole.objects.create(
            user_id=user.id,
            user_email=user.email,
            role=role,
            warehouse=warehouse,
        )

        assert get_user_warehouse_scope_ids(user) == [warehouse.id]
        assert get_user_branch_scope_ids(user) == [served.id]
        assert get_user_location_scope_ids(user) == ([served.id], [warehouse.id])

        assert_user_warehouse_access(user, warehouse.id)
        with pytest.raises(DomainAPIException) as exc_info:
            assert_user_warehouse_access(
                user, Warehouse.objects.create(name="WH2", code="WH2").id
            )
        assert exc_info.value.status_code == 403

        assert_user_branch_access(user, served.id)
        with pytest.raises(DomainAPIException) as exc_info:
            assert_user_branch_access(user, other.id)
        assert exc_info.value.status_code == 403


@pytest.mark.django_db
def test_warehouse_manager_with_unserved_warehouse_has_no_branch_scope(
    tenant, tenant_schema
):
    """A warehouse serving no branch must not become a tenant-wide reader."""
    from django.contrib.auth import get_user_model

    User = get_user_model()
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        warehouse = Warehouse.objects.create(name="WH Bare", code="WHBR")
        role = Role.objects.create(
            name="Warehouse Manager", slug="warehouse_manager", is_system=True
        )
        user = User.objects.create_user(email="whb@scope.test", password="TestPass1!")
        UserRole.objects.create(
            user_id=user.id,
            user_email=user.email,
            role=role,
            warehouse=warehouse,
        )
        assert get_user_warehouse_scope_ids(user) == [warehouse.id]
        assert get_user_branch_scope_ids(user) == []


@pytest.mark.django_db
def test_branch_manager_alias_matches_user_scope(tenant, tenant_schema):
    from django.contrib.auth import get_user_model

    User = get_user_model()
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        branch = Branch.objects.create(name="BM Branch", code="BM")
        role = Role.objects.create(
            name="Branch Manager", slug="branch_manager", is_system=True
        )
        user = User.objects.create_user(email="bm@scope.test", password="TestPass1!")
        UserRole.objects.create(
            user_id=user.id,
            user_email=user.email,
            role=role,
            branch=branch,
        )
        assert get_branch_manager_scope_ids(user) == [branch.id]
        assert get_user_branch_scope_ids(user) == [branch.id]


@pytest.mark.django_db
def test_assert_user_branch_access_denies_foreign_branch(tenant, tenant_schema):
    from django.contrib.auth import get_user_model

    User = get_user_model()
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        branch_a = Branch.objects.create(name="A", code="A")
        branch_b = Branch.objects.create(name="B", code="B")
        role = Role.objects.create(name="Cashier", slug="cashier", is_system=True)
        user = User.objects.create_user(email="c@scope.test", password="TestPass1!")
        UserRole.objects.create(
            user_id=user.id,
            user_email=user.email,
            role=role,
            branch=branch_a,
        )
        with pytest.raises(DomainAPIException) as exc_info:
            assert_user_branch_access(user, branch_b.id)
        assert exc_info.value.error_code == str(ErrorCode.PERMISSION_DENIED)
        assert exc_info.value.status_code == 403


@pytest.mark.django_db
def test_assert_user_branch_access_allows_own_branch(tenant, tenant_schema):
    from django.contrib.auth import get_user_model

    User = get_user_model()
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        branch = Branch.objects.create(name="Own", code="OWN")
        role = Role.objects.create(name="Cashier", slug="cashier", is_system=True)
        user = User.objects.create_user(email="own@scope.test", password="TestPass1!")
        UserRole.objects.create(
            user_id=user.id,
            user_email=user.email,
            role=role,
            branch=branch,
        )
        assert_user_branch_access(user, branch.id)
