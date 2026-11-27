"""API tests for inventory catalog endpoints."""

import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_list_products_requires_auth(tenant_domain):
    client = APIClient()
    response = client.get(
        "/api/v1/inventory/products/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code in (401, 403)


@pytest.mark.django_db
def test_admin_can_create_and_list_product(tenant_domain, tenant_schema, tenant_admin):
    from apps.inventory.models import Category, Unit

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    category = Category.objects.create(name="Beverages", slug="beverages")
    unit = Unit.objects.create(name="Bottle", short_name="btl")

    create_resp = client.post(
        "/api/v1/inventory/products/",
        {
            "name": "Cola",
            "slug": "cola",
            "sku": "COLA-001",
            "category": str(category.id),
            "unit": str(unit.id),
            "price": "2.50",
            "cost": "1.00",
            "product_type": "single",
        },
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert create_resp.status_code == 201
    assert create_resp.data["success"] is True
    assert create_resp.data["data"]["sku"] == "COLA-001"

    list_resp = client.get(
        "/api/v1/inventory/products/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert list_resp.status_code == 200
    assert list_resp.data["success"] is True
    assert len(list_resp.data["data"]["items"]) == 1


@pytest.mark.django_db
def test_create_variable_product_with_variants(
    tenant_domain, tenant_schema, tenant_admin
):
    from apps.inventory.models import Category, Product, Unit

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    category = Category.objects.create(name="Apparel", slug="apparel")
    unit = Unit.objects.create(name="Piece", short_name="pc")

    create_resp = client.post(
        "/api/v1/inventory/products/",
        {
            "name": "T-Shirt",
            "slug": "t-shirt",
            "sku": "TSHIRT-PARENT",
            "category": str(category.id),
            "unit": str(unit.id),
            "price": "0",
            "product_type": "variable",
            "variants": [
                {
                    "sku": "TSHIRT-RED",
                    "price": "19.99",
                    "attributes": {"color": "red"},
                },
                {
                    "sku": "TSHIRT-BLUE",
                    "price": "19.99",
                    "attributes": {"color": "blue"},
                },
            ],
        },
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert create_resp.status_code == 201
    product_id = create_resp.data["data"]["id"]
    product = Product.objects.get(id=product_id)
    assert product.product_type == Product.TYPE_VARIABLE
    assert product.variants.count() == 2
    variant_skus = {variant["sku"] for variant in create_resp.data["data"]["variants"]}
    assert variant_skus == {"TSHIRT-RED", "TSHIRT-BLUE"}


@pytest.mark.django_db
def test_create_product_with_extended_fields(
    tenant_domain, tenant_schema, tenant_admin
):
    from apps.inventory.models import Category, Unit, Warranty

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    category = Category.objects.create(name="Food", slug="food")
    unit = Unit.objects.create(name="Kg", short_name="kg")
    warranty = Warranty.objects.create(name="1 Year", duration_days=365)

    create_resp = client.post(
        "/api/v1/inventory/products/",
        {
            "name": "Rice",
            "slug": "rice",
            "sku": "RICE-001",
            "category": str(category.id),
            "unit": str(unit.id),
            "price": "12.00",
            "cost": "8.00",
            "warranty": str(warranty.id),
            "manufactured_at": "2026-01-01",
            "expires_at": "2027-01-01",
            "images": ["https://cdn.example.com/rice.jpg"],
            "product_type": "single",
        },
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert create_resp.status_code == 201
    data = create_resp.data["data"]
    assert data["cost"] == "8.00"
    assert str(data["warranty"]) == str(warranty.id)
    assert data["manufactured_at"] == "2026-01-01"
    assert data["expires_at"] == "2027-01-01"
    assert data["images"] == ["https://cdn.example.com/rice.jpg"]


@pytest.mark.django_db
def test_create_product_with_branch_warehouse_and_discount(
    tenant_domain, tenant_schema, tenant_admin, second_branch
):
    from apps.inventory.models import Category, Unit, Warehouse

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    category = Category.objects.create(name="Electronics", slug="electronics")
    unit = Unit.objects.create(name="Piece", short_name="pc")
    warehouse = Warehouse.objects.create(name="Main WH", code="WH-MAIN")

    create_resp = client.post(
        "/api/v1/inventory/products/",
        {
            "name": "Laptop",
            "slug": "laptop",
            "sku": "LAP-001",
            "category": str(category.id),
            "unit": str(unit.id),
            "price": "999.00",
            "branch": str(second_branch.id),
            "warehouse": str(warehouse.id),
            "manufacturer": "Acme Corp",
            "discount_type": "percentage",
            "discount_value": "10.00",
            "product_type": "single",
        },
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert create_resp.status_code == 201
    data = create_resp.data["data"]
    assert str(data["branch"]) == str(second_branch.id)
    assert str(data["warehouse"]) == str(warehouse.id)
    assert data["manufacturer"] == "Acme Corp"
    assert data["discount_type"] == "percentage"
    assert data["discount_value"] == "10.00"

    detail_resp = client.get(
        f"/api/v1/inventory/products/{data['id']}/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert detail_resp.status_code == 200
    detail = detail_resp.data["data"]
    assert detail["manufacturer"] == "Acme Corp"

    patch_resp = client.patch(
        f"/api/v1/inventory/products/{data['id']}/",
        {"manufacturer": "Updated Corp", "discount_value": "15.00"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert patch_resp.status_code == 200
    assert patch_resp.data["data"]["manufacturer"] == "Updated Corp"
    assert patch_resp.data["data"]["discount_value"] == "15.00"


@pytest.mark.django_db
def test_variable_product_without_variants_rejected(
    tenant_domain, tenant_schema, tenant_admin
):
    from apps.inventory.models import Category, Unit

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    category = Category.objects.create(name="Misc", slug="misc")
    unit = Unit.objects.create(name="Unit", short_name="u")

    create_resp = client.post(
        "/api/v1/inventory/products/",
        {
            "name": "Empty Variable",
            "slug": "empty-variable",
            "sku": "VAR-EMPTY",
            "category": str(category.id),
            "unit": str(unit.id),
            "price": "1.00",
            "product_type": "variable",
            "variants": [],
        },
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert create_resp.status_code == 400
    assert create_resp.data["success"] is False


@pytest.mark.django_db
def test_list_categories(tenant_domain, tenant_schema, tenant_admin):
    from apps.inventory.models import Category

    Category.objects.create(name="Snacks", slug="snacks")
    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        "/api/v1/inventory/categories/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert response.data["data"]["items"][0]["slug"] == "snacks"


@pytest.mark.django_db
def test_upload_product_image(tenant_domain, tenant_schema, tenant_admin):
    from django.core.files.uploadedfile import SimpleUploadedFile

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    # Uploads are re-decoded with Pillow server-side, so send real image bytes.
    from io import BytesIO as _BytesIO

    from PIL import Image as _PILImage

    _buf = _BytesIO()
    _PILImage.new("RGB", (1, 1), color=(8, 155, 124)).save(_buf, format="PNG")
    image = SimpleUploadedFile("product.png", _buf.getvalue(), content_type="image/png")
    response = client.post(
        "/api/v1/inventory/products/images/upload/",
        {"file": image},
        format="multipart",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 201
    data = response.data["data"]
    assert data["url"]
    assert data["mime_type"] == "image/png"
    assert data["original_filename"] == "product.png"


@pytest.mark.django_db
def test_expired_and_low_stock_lists_keep_empty_items(
    tenant_domain, tenant_schema, tenant_admin
):
    """Unpaginated list endpoints must not drop data when there are no rows.

    success_response(data=[]) is stripped by omit_empty, which the inventory
    screens treated as a failed load. These two screens share that envelope.
    """
    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    host = {"HTTP_HOST": "test-tenant.localhost"}

    expired = client.get("/api/v1/inventory/products/expired/", **host)
    assert expired.status_code == 200
    assert expired.data["success"] is True
    assert expired.data["data"]["items"] == []

    low_stock = client.get("/api/v1/inventory/products/low-stock/", **host)
    assert low_stock.status_code == 200
    assert low_stock.data["success"] is True
    assert low_stock.data["data"]["items"] == []
