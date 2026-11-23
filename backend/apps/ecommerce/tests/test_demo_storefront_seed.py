from decimal import Decimal

import pytest
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from apps.ecommerce.models import CustomerAccount, ProductReview, StorefrontSettings
from apps.inventory.models import Product, StockLevel, StockMovement
from apps.inventory.services.stock import StockService


@pytest.mark.parametrize("debug,enabled", [(False, True), (True, False)])
def test_demo_storefront_requires_local_opt_in(debug, enabled):
    with override_settings(DEBUG=debug, SEED_DEMO_TENANT=enabled):
        with pytest.raises(CommandError, match="Requires DEBUG"):
            call_command("seed_demo_storefront")


@pytest.mark.django_db
def test_demo_storefront_seed_has_images_variety_and_preserves_edits(tenant, tenant_schema):
    with override_settings(DEBUG=True, SEED_DEMO_TENANT=True, DEMO_TENANT_SUBDOMAIN=tenant.schema_name):
        call_command("seed_demo_storefront")
        assert Product.objects.count() == 20
        assert ProductReview.objects.count() == 3
        assert all(review.body.startswith("[Demo review]") for review in ProductReview.objects.all())
        assert not ProductReview.objects.filter(is_verified_purchase=True).exists()
        assert all(account.password_hash.startswith("!") for account in CustomerAccount.objects.all())
        assert len(StorefrontSettings.objects.get().featured_category_ids) == 6
        assert len(StorefrontSettings.objects.get().featured_product_ids) == 8
        for product in Product.objects.all():
            assert product.images
            path = product.images[0].removeprefix(default_storage.url(""))
            assert default_storage.exists(path)
        assert StockLevel.objects.filter(quantity=0).count() == 2
        assert StockLevel.objects.filter(quantity__gt=0, quantity__lt=5).count() == 2
        product = Product.objects.get(sku="DEMO-APPLE")
        product.price = Decimal("7.77")
        product.save(update_fields=["price"])
        level = StockLevel.objects.get(product=product)
        StockService.decrement(stock_level_id=level.id, quantity=Decimal("2"), movement_type=StockMovement.MOVEMENT_ADJUSTMENT)
        movement_count = StockMovement.objects.count()
        call_command("seed_demo_storefront")
        assert Product.objects.count() == 20
        assert ProductReview.objects.count() == 3
        assert StockMovement.objects.count() == movement_count
        product.refresh_from_db()
        level.refresh_from_db()
        assert product.price == Decimal("7.77")
        assert level.quantity == Decimal("58")
