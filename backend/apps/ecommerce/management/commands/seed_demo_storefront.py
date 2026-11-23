"""Repeatable UI fixtures for the configured local demo tenant only."""
import json
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django_tenants.utils import get_public_schema_name, schema_context

from apps.branch.models import Branch
from apps.ecommerce.models import CustomerAccount, ProductReview, StorefrontSettings
from apps.inventory.models import Category, Customer, Product, StockMovement, Unit
from apps.inventory.services.stock import StockService
from apps.tenancy.models import Tenant
from apps.tenancy.services.landing import TenantLandingService

DATA_DIR = Path(__file__).resolve().parents[2] / "demo_data"


class Command(BaseCommand):
    help = "Add photographed products and UI fixtures to the existing local demo storefront."

    def handle(self, *args, **options):
        if not settings.DEBUG or not getattr(settings, "SEED_DEMO_TENANT", False):
            raise CommandError("Requires DEBUG=True and SEED_DEMO_TENANT=1; no data changed.")
        schema = (getattr(settings, "DEMO_TENANT_SUBDOMAIN", "demo") or "demo").replace("-", "_")
        if schema == get_public_schema_name():
            raise CommandError("Cannot seed the public schema.")
        with schema_context(get_public_schema_name()):
            tenant = Tenant.objects.filter(schema_name=schema).first()
        if tenant is None:
            raise CommandError("Demo tenant does not exist. Run seed_demo_tenant first.")
        manifest = json.loads((DATA_DIR / "catalog.json").read_text())
        # Validate every source before writing any records.
        for item in manifest["products"]:
            if not (DATA_DIR / "images" / item["image"]).is_file():
                raise CommandError(f"Missing bundled image: {item['image']}")
        with schema_context(schema), transaction.atomic():
            products = seed_catalog(manifest, schema)
            seed_reviews(products)
            if not (tenant.metadata or {}).get("demo_storefront_ui_seed"):
                seed_layout(tenant, products)
        self.stdout.write(self.style.SUCCESS(
            f"{schema}: {len(products)} demo products with images, 6 categories, 3 demo reviews ready."
        ))


def seed_catalog(manifest, schema):
    branch, _ = Branch.objects.get_or_create(
        code="MAIN", defaults={"name": "Main Branch", "status": "active", "is_headquarters": True}
    )
    unit, _ = Unit.objects.get_or_create(short_name="pcs", defaults={"name": "Piece", "is_published": True})
    categories = {}
    for item in manifest["categories"]:
        categories[item["slug"]], _ = Category.objects.get_or_create(
            slug=f"demo-{item['slug']}", defaults={"name": item["name"], "is_published": True}
        )
    products = {}
    for item in manifest["products"]:
        image_name = f"demo-storefront/{schema}/{item['image']}"
        if not default_storage.exists(image_name):
            image_name = default_storage.save(image_name, ContentFile((DATA_DIR / "images" / item["image"]).read_bytes()))
        product, created = Product.objects.get_or_create(
            sku=item["sku"], defaults={
                "name": item["name"], "slug": item["sku"].lower(), "category": categories[item["category"]],
                "unit": unit, "price": Decimal(item["price"]), "cost": Decimal(item["price"]) / 2,
                "description": item["description"], "is_published": True,
                "storefront_featured": item["featured"], "images": [default_storage.url(image_name)],
                "min_qty_alert": 5,
            },
        )
        # Enrich the original three demo products without overwriting merchant edits.
        if not product.images:
            product.images = [default_storage.url(image_name)]
            product.save(update_fields=["images", "updated_at"])
        if item["sku"] in {"RICE-5", "OIL-1", "WTR-12"} and product.category and product.category.slug == "grocery":
            product.category = categories[item["category"]]
            product.save(update_fields=["category", "updated_at"])
        level = StockService.get_or_create_branch_stock(branch=branch, product=product)
        # Only new products get starting stock. Reruns never refill consumed stock.
        if created and item["stock"]:
            StockService.increment(stock_level_id=level.id, quantity=Decimal(item["stock"]),
                                   movement_type=StockMovement.MOVEMENT_ADJUSTMENT, notes="Demo storefront UI fixture")
        products[item["sku"]] = product
    return products


def seed_reviews(products):
    examples = [
        ("DEMO-APPLE", 5, "A fresh start", "[Demo review] Crisp apples and an easy addition to our weekly shopping bag."),
        ("DEMO-BOARD", 4, "A useful everyday find", "[Demo review] A practical size for a small kitchen. This longer sample checks how review cards wrap on a phone."),
        ("DEMO-POT", 5, "A little corner of green", "[Demo review] Just the finishing touch our windowsill needed."),
    ]
    for index, (sku, rating, title, body) in enumerate(examples, 1):
        email = f"ui-review-{index}@example.invalid"
        customer, _ = Customer.objects.get_or_create(email=email, defaults={"name": f"Demo shopper {index}"})
        account, _ = CustomerAccount.objects.get_or_create(email=email, defaults={
            "customer": customer, "password_hash": make_password(None), "is_verified": False,
        })
        ProductReview.objects.get_or_create(product=products[sku], account=account, defaults={
            "rating": rating, "title": title, "body": body, "status": ProductReview.STATUS_APPROVED,
            "is_verified_purchase": False,
        })


def seed_layout(tenant, products):
    branch = Branch.objects.get(code="MAIN")
    storefront, _ = StorefrontSettings.objects.get_or_create(defaults={"default_branch": branch})
    storefront.announcement = "Welcome to our demo store — explore sample products and try the shopping experience."
    storefront.featured_product_ids = [str(products[sku].pk) for sku in (
        "DEMO-APPLE", "RICE-5", "DEMO-EGGS", "DEMO-HONEY", "DEMO-BOARD", "DEMO-POT", "DEMO-JUICE", "DEMO-BERRY"
    )]
    storefront.featured_category_ids = [str(pk) for pk in Category.objects.filter(slug__startswith="demo-").values_list("pk", flat=True)]
    storefront.section_visibility = {key: True for key in ("announcement", "hero", "categories", "featured", "new", "stories", "assurances", "reviews", "newsletter")}
    storefront.save(update_fields=["announcement", "featured_product_ids", "featured_category_ids", "section_visibility", "updated_at"])
    content = TenantLandingService.get_landing_page_metadata(tenant)
    content.update({
        "headline": "Good things for your everyday.",
        "description": "Fresh finds, pantry favorites, and thoughtful touches for your home. Explore our demo collection and discover your next everyday favorite.",
        "primary_cta": {"label": "Shop the collection", "url": "/store"},
        "feature_highlights": [
            {"title": "A fresher daily routine", "description": "Build your weekly basket with fruit, dairy, and pantry essentials, all in one place."},
            {"title": "Little things for home", "description": "Discover useful kitchen tools and simple details that make your space feel like yours."},
            {"title": "A store you can explore", "description": "This demo includes available, low-stock, and sold-out products so you can try the complete browsing experience."},
        ],
    })
    TenantLandingService.set_landing_page_metadata(tenant, content)
    with schema_context(get_public_schema_name()):
        Tenant.objects.filter(pk=tenant.pk).update(metadata={**tenant.metadata, "demo_storefront_ui_seed": 1})
