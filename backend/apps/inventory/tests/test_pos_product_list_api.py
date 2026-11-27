"""API tests for the enriched POS product list endpoint."""

from datetime import timedelta
from decimal import Decimal
from urllib.parse import quote

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.inventory.models import Product, ProductPackage
from apps.inventory.services.stock import StockService


def _pos_rows(response):
    data = response.data["data"]
    if isinstance(data, dict) and "items" in data:
        return data["items"]
    return data


def _make_product(
    *,
    name,
    sku,
    category,
    unit,
    barcode="",
    price="10.00",
    selling_type="retail",
    tax_type="exclusive",
    images=None,
):
    from apps.inventory.models import Product

    return Product.objects.create(
        name=name,
        slug=sku.lower(),
        sku=sku,
        barcode=barcode,
        category=category,
        unit=unit,
        price=price,
        selling_type=selling_type,
        tax_type=tax_type,
        images=images or [],
        product_type=Product.TYPE_SINGLE,
    )


def _set_branch_stock(branch, product, qty):
    stock = StockService.get_or_create_branch_stock(branch=branch, product=product)
    if qty > 0:
        StockService.increment(
            stock_level_id=stock.id,
            quantity=Decimal(str(qty)),
            movement_type="adjustment",
        )
    return stock


@pytest.fixture
def pos_products(tenant_schema):
    from apps.inventory.models import Category, Unit

    category = Category.objects.create(name="Electronics", slug="electronics")
    other_category = Category.objects.create(name="Grocery", slug="grocery")
    unit = Unit.objects.create(name="Piece", short_name="pc")
    return {
        "category": category,
        "other_category": other_category,
        "unit": unit,
    }


@pytest.mark.django_db
def test_pos_products_require_branch(tenant_domain, tenant_admin, pos_products):
    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get("/api/v1/pos/products/", HTTP_HOST="test-tenant.localhost")
    assert response.status_code == 400
    assert response.data["success"] is False


@pytest.mark.django_db
def test_pos_products_enriched_fields(
    tenant_domain, tenant_admin, branch_manager_user, pos_products
):
    _, branch = branch_manager_user
    product = _make_product(
        name="Wireless Headphones",
        sku="WH-100",
        barcode="1111111111",
        category=pos_products["category"],
        unit=pos_products["unit"],
        price="42.33",
        selling_type="retail",
        tax_type="inclusive",
        images=["assets/img/pos/products-panel/product-01.png"],
    )
    _set_branch_stock(branch, product, 18)

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        f"/api/v1/pos/products/?branch={branch.id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    items = _pos_rows(response)
    row = next(item for item in items if item["id"] == str(product.id))
    assert row["name"] == "Wireless Headphones"
    assert row["sku"] == "WH-100"
    assert row["price"] == "42.33"
    assert row["available_stock"] == "18"
    assert row["category_id"] == str(pos_products["category"].id)
    assert row["category_name"] == "Electronics"
    assert row["image"] == "assets/img/pos/products-panel/product-01.png"
    assert row["tax_type"] == "inclusive"
    assert row["barcode"] == "1111111111"
    assert row["unit_name"] == "Piece"
    assert row["selling_type"] == "retail"


@pytest.mark.django_db
def test_pos_products_search_by_name_sku_barcode(
    tenant_domain, tenant_admin, branch_manager_user, pos_products
):
    _, branch = branch_manager_user
    p1 = _make_product(
        name="Wireless Headphones",
        sku="WH-100",
        barcode="111",
        category=pos_products["category"],
        unit=pos_products["unit"],
    )
    p2 = _make_product(
        name="USB-C Hub",
        sku="HUB-7",
        barcode="222",
        category=pos_products["category"],
        unit=pos_products["unit"],
    )
    for product in (p1, p2):
        _set_branch_stock(branch, product, 5)

    client = APIClient()
    client.force_authenticate(user=tenant_admin)

    by_name = client.get(
        f"/api/v1/pos/products/?branch={branch.id}&search=headphone",
        HTTP_HOST="test-tenant.localhost",
    )
    assert {item["id"] for item in _pos_rows(by_name)} == {str(p1.id)}

    by_sku = client.get(
        f"/api/v1/pos/products/?branch={branch.id}&search=HUB-7",
        HTTP_HOST="test-tenant.localhost",
    )
    assert {item["id"] for item in _pos_rows(by_sku)} == {str(p2.id)}

    by_barcode = client.get(
        f"/api/v1/pos/products/?branch={branch.id}&search=222",
        HTTP_HOST="test-tenant.localhost",
    )
    assert {item["id"] for item in _pos_rows(by_barcode)} == {str(p2.id)}


@pytest.mark.django_db
def test_pos_products_barcode_exact_lookup(
    tenant_domain, tenant_admin, branch_manager_user, pos_products
):
    _, branch = branch_manager_user
    p1 = _make_product(
        name="Scan Match",
        sku="SCAN-1",
        barcode="1234567890",
        category=pos_products["category"],
        unit=pos_products["unit"],
    )
    _make_product(
        name="Other",
        sku="OTHER-1",
        barcode="999",
        category=pos_products["category"],
        unit=pos_products["unit"],
    )
    _set_branch_stock(branch, p1, 3)

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        f"/api/v1/pos/products/?branch={branch.id}&barcode=1234567890",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert {item["id"] for item in _pos_rows(response)} == {str(p1.id)}


@pytest.mark.django_db
def test_pos_products_filter_by_category(
    tenant_domain, tenant_admin, branch_manager_user, pos_products
):
    _, branch = branch_manager_user
    p1 = _make_product(
        name="Headphones",
        sku="H-1",
        category=pos_products["category"],
        unit=pos_products["unit"],
    )
    p2 = _make_product(
        name="Oats",
        sku="O-1",
        category=pos_products["other_category"],
        unit=pos_products["unit"],
    )
    for product in (p1, p2):
        _set_branch_stock(branch, product, 5)

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        f"/api/v1/pos/products/?branch={branch.id}&category={pos_products['category'].id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert {item["id"] for item in _pos_rows(response)} == {str(p1.id)}


@pytest.mark.django_db
def test_pos_products_ids_bulk_lookup_order_preserving(
    tenant_domain, tenant_admin, branch_manager_user, pos_products
):
    _, branch = branch_manager_user
    p1 = _make_product(
        name="A",
        sku="A-1",
        category=pos_products["category"],
        unit=pos_products["unit"],
    )
    p2 = _make_product(
        name="B",
        sku="B-1",
        category=pos_products["category"],
        unit=pos_products["unit"],
    )
    p3 = _make_product(
        name="C",
        sku="C-1",
        category=pos_products["category"],
        unit=pos_products["unit"],
    )
    for product in (p1, p2, p3):
        _set_branch_stock(branch, product, 4)

    ids_param = f"{p3.id},{p1.id},{p2.id},{p1.id}"
    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        f"/api/v1/pos/products/?branch={branch.id}&ids={ids_param}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    ids = [item["id"] for item in _pos_rows(response)]
    assert ids == [str(p3.id), str(p1.id), str(p2.id)]


@pytest.mark.django_db
def test_pos_products_filter_selling_type(
    tenant_domain, tenant_admin, branch_manager_user, pos_products
):
    _, branch = branch_manager_user
    retail = _make_product(
        name="Retail Item",
        sku="R-1",
        category=pos_products["category"],
        unit=pos_products["unit"],
        selling_type="retail",
    )
    wholesale = _make_product(
        name="Wholesale Item",
        sku="W-1",
        category=pos_products["category"],
        unit=pos_products["unit"],
        selling_type="wholesale",
    )
    for product in (retail, wholesale):
        _set_branch_stock(branch, product, 5)

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        f"/api/v1/pos/products/?branch={branch.id}&selling_type=wholesale",
        HTTP_HOST="test-tenant.localhost",
    )
    assert {item["id"] for item in _pos_rows(response)} == {str(wholesale.id)}


@pytest.mark.django_db
def test_pos_products_in_stock_filter(
    tenant_domain, tenant_admin, branch_manager_user, pos_products
):
    _, branch = branch_manager_user
    in_stock = _make_product(
        name="In Stock",
        sku="IS-1",
        category=pos_products["category"],
        unit=pos_products["unit"],
    )
    out_of_stock = _make_product(
        name="Out Of Stock",
        sku="OS-1",
        category=pos_products["category"],
        unit=pos_products["unit"],
    )
    _set_branch_stock(branch, in_stock, 7)
    _set_branch_stock(branch, out_of_stock, 0)

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        f"/api/v1/pos/products/?branch={branch.id}&in_stock=true",
        HTTP_HOST="test-tenant.localhost",
    )
    ids = {item["id"] for item in _pos_rows(response)}
    assert str(in_stock.id) in ids
    assert str(out_of_stock.id) not in ids


@pytest.mark.django_db
def test_pos_products_branch_manager_foreign_branch_denied(
    tenant_domain, tenant_schema, branch_manager_user, second_branch
):
    user, _branch = branch_manager_user
    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(
        f"/api/v1/pos/products/?branch={second_branch.id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 403
    assert response.data["success"] is False


@pytest.mark.django_db
def test_pos_products_branch_manager_sees_own_branch_stock(
    tenant_domain, tenant_schema, branch_manager_user, second_branch, pos_products
):
    user, branch_a = branch_manager_user
    own_product = _make_product(
        name="Own",
        sku="OWN-1",
        category=pos_products["category"],
        unit=pos_products["unit"],
    )
    other_product = _make_product(
        name="Other",
        sku="OTH-1",
        category=pos_products["category"],
        unit=pos_products["unit"],
    )
    _set_branch_stock(branch_a, own_product, 9)
    _set_branch_stock(second_branch, other_product, 9)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(
        f"/api/v1/pos/products/?branch={branch_a.id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    rows = {item["id"]: item for item in _pos_rows(response)}
    assert rows[str(own_product.id)]["available_stock"] == "9"
    # Product catalog is tenant-global; branch isolation applies to stock
    # quantities, so the other branch's stock (9) never leaks — it reads as 0.
    assert rows[str(other_product.id)]["available_stock"] == "0"


@pytest.mark.django_db
def test_pos_products_excludes_expired(
    tenant_domain, tenant_admin, branch_manager_user, pos_products
):
    _, branch = branch_manager_user
    yesterday = timezone.localdate() - timedelta(days=1)
    expired = _make_product(
        name="Lux Soap",
        sku="LUX-EXP",
        category=pos_products["category"],
        unit=pos_products["unit"],
    )
    expired.expires_at = yesterday
    expired.save(update_fields=["expires_at", "updated_at"])
    fresh = _make_product(
        name="Fresh Soap",
        sku="FRSH-1",
        category=pos_products["category"],
        unit=pos_products["unit"],
    )
    for product in (expired, fresh):
        _set_branch_stock(branch, product, 10)

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        f"/api/v1/pos/products/?branch={branch.id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    ids = {item["id"] for item in _pos_rows(response)}
    assert str(expired.id) not in ids
    assert str(fresh.id) in ids


@pytest.mark.django_db
def test_pos_products_use_base_branch_stock_not_package_rows(
    tenant_domain, tenant_admin, branch_manager_user, pos_products
):
    _, branch = branch_manager_user
    product = _make_product(
        name="Meril Soap",
        sku="MERIL-1",
        category=pos_products["category"],
        unit=pos_products["unit"],
    )
    base_stock = StockService.get_or_create_branch_stock(branch=branch, product=product)
    StockService.increment(
        stock_level_id=base_stock.id,
        quantity=Decimal("25"),
        movement_type="adjustment",
    )
    package = ProductPackage.objects.create(
        product=product,
        name="Meril 6-pack",
        sku="MERIL-PKG",
        unit_quantity=6,
    )
    StockService.get_or_create_branch_package_stock(
        branch=branch,
        product_package=package,
    )

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        f"/api/v1/pos/products/?branch={branch.id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    row = next(item for item in _pos_rows(response) if item["id"] == str(product.id))
    assert row["available_stock"] == "25"


@pytest.mark.django_db
def test_pos_products_anonymous_denied(tenant_domain, branch_manager_user):
    _, branch = branch_manager_user
    client = APIClient()
    response = client.get(
        f"/api/v1/pos/products/?branch={branch.id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code in (401, 403)


@pytest.mark.django_db
def test_pos_category_counts(
    tenant_domain,
    branch_manager_user,
    pos_products,
):
    _, branch = branch_manager_user
    category = pos_products["category"]
    other_category = pos_products["other_category"]
    unit = pos_products["unit"]

    _make_product(name="Phone", sku="PH-001", category=category, unit=unit)
    _make_product(name="Laptop", sku="LP-001", category=category, unit=unit)
    _make_product(name="Rice", sku="RC-001", category=other_category, unit=unit)

    client = APIClient()
    client.force_authenticate(user=branch_manager_user[0])
    response = client.get(
        f"/api/v1/pos/products/category-counts/?branch={branch.id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    data = response.data["data"]
    assert data["total"] == 3
    assert data["by_category"][str(category.id)] == 2
    assert data["by_category"][str(other_category.id)] == 1


@pytest.mark.django_db
def test_pos_products_updated_since_filters(
    tenant_domain, tenant_admin, branch_manager_user, pos_products
):
    _, branch = branch_manager_user
    old = _make_product(
        name="Old Widget",
        sku="OLD-1",
        category=pos_products["category"],
        unit=pos_products["unit"],
    )
    Product.objects.filter(pk=old.pk).update(
        updated_at=timezone.now() - timedelta(days=2)
    )
    _make_product(
        name="New Widget",
        sku="NEW-1",
        category=pos_products["category"],
        unit=pos_products["unit"],
    )

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    since = quote((timezone.now() - timedelta(hours=1)).isoformat())
    response = client.get(
        f"/api/v1/pos/products/?branch={branch.id}&updated_since={since}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    names = {row["name"] for row in _pos_rows(response)}
    assert "New Widget" in names
    assert "Old Widget" not in names

