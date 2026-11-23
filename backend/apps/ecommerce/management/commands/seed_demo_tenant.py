"""Idempotent local-only Advance demo tenant. Guarded by SEED_DEMO_TENANT."""

from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django_tenants.utils import get_public_schema_name, schema_context

from apps.access.models import Role, UserRole
from apps.billing.models import Package
from apps.billing.services.package_assignment import assign_package_to_tenant
from apps.tenancy.models import Tenant
from apps.tenancy.services.registration import TenantRegistrationService

User = get_user_model()


class Command(BaseCommand):
    help = "Provision the local Advance demo tenant (demo.localhost) when SEED_DEMO_TENANT=1."

    def handle(self, *args, **options):
        if not getattr(settings, "SEED_DEMO_TENANT", False):
            self.stdout.write("SEED_DEMO_TENANT is off; skipping demo tenant.")
            return

        subdomain = getattr(settings, "DEMO_TENANT_SUBDOMAIN", "demo") or "demo"
        email = (getattr(settings, "DEMO_TENANT_EMAIL", "") or "demo@localhost").lower()
        password = getattr(settings, "DEMO_TENANT_PASSWORD", "") or "DemoPass123!"
        name = getattr(settings, "DEMO_TENANT_NAME", "") or "Demo Market"

        with schema_context(get_public_schema_name()), transaction.atomic():
            tenant = Tenant.objects.filter(schema_name=subdomain.replace("-", "_")).first()
            if tenant is None:
                tenant, _domain = TenantRegistrationService.create_tenant_with_domains(
                    company_name=name,
                    subdomain=subdomain,
                    owner_email=email,
                    plan="advance",
                )
                TenantRegistrationService.bootstrap_tenant_schema(tenant)
            package = Package.objects.filter(slug="advance").first()
            if package is not None:
                assign_package_to_tenant(
                    tenant, package, status="active", preserve_overrides=True
                )

        with schema_context(tenant.schema_name):
            user = User.objects.filter(email__iexact=email).first()
            if user is None:
                user = User.objects.create_user(
                    email=email,
                    password=password,
                    full_name="Demo Owner",
                    email_verified=True,
                )
            else:
                user.set_password(password)
                user.save(update_fields=["password"])
            admin_role = Role.objects.filter(slug="admin").first()
            if admin_role is not None:
                UserRole.objects.get_or_create(
                    user_id=user.id, role=admin_role, defaults={"user_email": email}
                )
            self._seed_catalog()
            self._seed_customer_account(email=email, password=password)
            self._seed_storefront_customer()
        self.stdout.write(self.style.SUCCESS(f"Demo tenant ready at {subdomain}.localhost"))

    def _seed_catalog(self):
        from apps.branch.models import Branch
        from apps.ecommerce.models import StorefrontSettings
        from apps.inventory.models import Category, Product, StockLevel, Unit
        from apps.inventory.services.stock import StockService

        branch, _ = Branch.objects.get_or_create(
            code="MAIN",
            defaults={"name": "Main Branch", "is_headquarters": True, "status": "active"},
        )
        unit, _ = Unit.objects.get_or_create(
            short_name="pcs", defaults={"name": "Piece", "is_published": True}
        )
        grocery, _ = Category.objects.get_or_create(
            slug="grocery", defaults={"name": "Grocery", "is_published": True}
        )
        settings_row, _ = StorefrontSettings.objects.get_or_create(
            defaults={
                "enabled": True,
                "announcement": "Welcome to the SuperMart Advance demo store.",
                "default_branch": branch,
                "flat_delivery_fee": Decimal("2.50"),
                "is_published": True,
            }
        )
        if settings_row.default_branch_id is None:
            settings_row.default_branch = branch
            settings_row.save(update_fields=["default_branch", "updated_at"])

        samples = [
            ("Basmati Rice 5kg", "RICE-5", Decimal("18.50"), True),
            ("Cold Pressed Oil", "OIL-1", Decimal("9.90"), True),
            ("Mineral Water 12pk", "WTR-12", Decimal("4.25"), False),
        ]
        for name, sku, price, featured in samples:
            product, created = Product.objects.get_or_create(
                sku=sku,
                defaults={
                    "name": name,
                    "slug": sku.lower(),
                    "category": grocery,
                    "unit": unit,
                    "price": price,
                    "cost": price / 2,
                    "is_published": True,
                    "storefront_featured": featured,
                    "description": f"{name} from the demo catalog.",
                },
            )
            if not created:
                product.is_published = True
                product.storefront_featured = featured
                product.save(update_fields=["is_published", "storefront_featured", "updated_at"])
            level = StockService.get_or_create_branch_stock(branch=branch, product=product)
            if level.quantity < 20:
                from apps.inventory.models import StockMovement

                StockService.increment(
                    stock_level_id=level.id,
                    quantity=Decimal("40"),
                    movement_type=StockMovement.MOVEMENT_ADJUSTMENT,
                    notes="Demo seed",
                )

    def _seed_customer_account(self, email: str, password: str):
        from django.contrib.auth.hashers import make_password
        from apps.ecommerce.models import CustomerAccount
        from apps.inventory.models import Customer

        customer, _ = Customer.objects.get_or_create(
            email=email,
            defaults={"name": "Demo Customer", "phone": "+8801945475300"},
        )
        account = CustomerAccount.objects.filter(email__iexact=email).first()
        if account is None:
            CustomerAccount.objects.create(
                customer=customer,
                email=email,
                password_hash=make_password(password),
                is_verified=True,
            )
        else:
            account.password_hash = make_password(password)
            account.is_verified = True
            account.save(update_fields=["password_hash", "is_verified", "updated_at"])

    # ── Storefront customer + order history ──────────────────────────────────
    #
    # `StorefrontOrdersView` filters `EcommerceOrder.objects.filter(account=...)`,
    # so guest checkout orders (account=NULL) are invisible to a signed-in
    # shopper. Without seeded orders the demo account page always reads
    # "No orders yet". These orders are created directly rather than through
    # `place_order` on purpose: they are history, not live stock movements, and
    # must not decrement the demo catalog's stock levels.

    def _seed_storefront_customer(self):
        from django.contrib.auth.hashers import make_password

        from apps.ecommerce.models import CustomerAccount
        from apps.inventory.models import Customer

        email = (getattr(settings, "DEMO_CUSTOMER_EMAIL", "") or "shopper@localhost").lower()
        password = getattr(settings, "DEMO_CUSTOMER_PASSWORD", "") or "DemoPass123!"
        name = getattr(settings, "DEMO_CUSTOMER_NAME", "") or "Demo Shopper"
        phone = getattr(settings, "DEMO_CUSTOMER_PHONE", "") or ""

        customer, _ = Customer.objects.get_or_create(
            email=email,
            defaults={"name": name, "phone": phone},
        )
        account, created = CustomerAccount.objects.get_or_create(
            email=email,
            defaults={
                "customer": customer,
                "password_hash": make_password(password),
                "is_verified": True,
            },
        )
        if not created:
            account.password_hash = make_password(password)
            account.is_verified = True
            account.save(update_fields=["password_hash", "is_verified", "updated_at"])

        # The staff owner's address doubles as a storefront login. Give it a
        # history too so the credentials already advertised on the marketing
        # demo page are not an empty shell.
        owner_account = CustomerAccount.objects.filter(
            email__iexact=getattr(settings, "DEMO_TENANT_EMAIL", "demo@localhost")
        ).first()

        catalog = self._storefront_line_catalog()
        if not catalog:
            self.stdout.write("No published products; skipping demo order history.")
            return

        # (order_number, days_ago, status, payment, [(sku, qty), ...])
        shopper_orders = [
            ("EC-DEMO0001", 21, "fulfilled", "cod", [("RICE-5", 2), ("OIL-1", 1)]),
            ("EC-DEMO0002", 9, "fulfilling", "sslcommerz", [("WTR-12", 2), ("RICE-5", 1)]),
            ("EC-DEMO0003", 3, "confirmed", "cod", [("OIL-1", 2)]),
            ("EC-DEMO0004", 0, "pending_payment", "sslcommerz", [("RICE-5", 1), ("OIL-1", 1)]),
            ("EC-DEMO0005", 12, "cancelled", "cod", [("WTR-12", 1)]),
            ("EC-DEMO0008", 14, "expired", "sslcommerz", [("OIL-1", 1)]),
        ]
        seeded = self._seed_orders(account, shopper_orders, catalog)

        if owner_account is not None and owner_account.pk != account.pk:
            seeded += self._seed_orders(
                owner_account,
                [
                    ("EC-DEMO0006", 30, "fulfilled", "cod", [("RICE-5", 1), ("WTR-12", 1)]),
                    ("EC-DEMO0007", 2, "confirmed", "cod", [("OIL-1", 1)]),
                ],
                catalog,
            )

        self._seed_wishlist(account, catalog)
        self._seed_verified_review(account, catalog)

        self.stdout.write(
            f"Demo storefront customer {email} ready ({seeded} orders seeded, "
            f"{len(catalog)} published products)."
        )

    def _storefront_line_catalog(self):
        """Published products keyed by SKU, for building order lines."""
        from apps.inventory.models import Product

        return {
            product.sku: product
            for product in Product.objects.filter(is_published=True).order_by("sku")
        }

    def _seed_orders(self, account, order_specs, catalog):
        """Create order history idempotently. Returns how many were created."""
        from datetime import timedelta

        from django.utils import timezone

        from apps.ecommerce.models import (
            EcommerceOrder,
            EcommerceOrderLine,
            OrderStatusEvent,
        )
        from apps.ecommerce.services.access import get_storefront_settings
        from apps.inventory.services.checkout import _effective_tax_rate

        created_count = 0
        branch = self._demo_branch(account)
        if branch is None:
            self.stdout.write("No active branch; skipping demo order history.")
            return 0

        settings_row = get_storefront_settings()
        tax_rate = Decimal(_effective_tax_rate(branch) or 0)
        delivery_fee = Decimal(settings_row.flat_delivery_fee or 0)
        now = timezone.now()

        for order_number, days_ago, status, payment, lines_spec in order_specs:
            created = now - timedelta(days=days_ago)
            is_cod = payment == EcommerceOrder.PAYMENT_COD
            awaiting_payment = status == EcommerceOrder.STATUS_PENDING_PAYMENT
            chain = self._status_chain(status)
            # `expire_pending_storefront_orders` sweeps pending_payment rows whose
            # window has passed, so a normally-timed order (30 min) would never
            # survive to be demoed. Keep the seeded one pending for a demo month.
            expires_at = (
                now + timedelta(days=30)
                if awaiting_payment
                else (None if is_cod else created + timedelta(hours=24))
            )
            # Lifecycle fields, safe to re-assert on re-runs.
            state = {
                "status": status,
                "payment_method": payment,
                "confirmed_at": None if awaiting_payment else created,
                "fulfilled_at": created if status == EcommerceOrder.STATUS_FULFILLED else None,
                "stock_released_at": created if status == EcommerceOrder.STATUS_CANCELLED else None,
                "expires_at": expires_at,
            }
            # created_at/updated_at are auto_now_add/auto_now, so they can only be
            # backdated with an explicit UPDATE after the row exists.
            timestamps = {
                "created_at": created,
                "updated_at": created + timedelta(hours=len(chain)),
            }

            existing = EcommerceOrder.objects.filter(order_number=order_number).first()
            if existing is not None:
                # Re-assert seeded state: a beat task may have drifted the status
                # (e.g. pending_payment -> expired). Only touch rows this command
                # owns, and never rewrite their line history.
                if not existing.idempotency_key.startswith("seed-demo-"):
                    continue
                EcommerceOrder.objects.filter(pk=existing.pk).update(
                    **state, **timestamps
                )
                # Status-event history is fully synthetic, so re-stamp it to match
                # the chain rather than leaving stale offsets on disk.
                OrderStatusEvent.objects.filter(order=existing).delete()
                for offset, event_status in enumerate(chain):
                    event = OrderStatusEvent.objects.create(
                        order=existing, to_status=event_status, is_published=True
                    )
                    OrderStatusEvent.objects.filter(pk=event.pk).update(
                        created_at=created + timedelta(hours=offset)
                    )
                continue

            lines = []
            subtotal = Decimal("0")
            for sku, quantity in lines_spec:
                product = catalog.get(sku)
                if product is None:
                    continue
                qty = Decimal(quantity)
                unit = Decimal(product.price)
                line_total = (unit * qty).quantize(Decimal("0.01"))
                subtotal += line_total
                lines.append((product, sku, qty, unit, line_total))
            if not lines:
                continue

            tax_total = (subtotal * tax_rate).quantize(Decimal("0.01"))
            grand_total = subtotal + tax_total + delivery_fee

            order = EcommerceOrder.objects.create(
                order_number=order_number,
                idempotency_key=f"seed-demo-{order_number.lower()}",
                account=account,
                customer=account.customer,
                branch=branch,
                currency="USD",
                subtotal=subtotal,
                tax_total=tax_total,
                delivery_fee=delivery_fee,
                grand_total=grand_total,
                email=account.email,
                phone=account.customer.phone or "",
                shipping_snapshot={
                    "full_name": account.customer.name,
                    "phone": account.customer.phone or "",
                    "address_line": "House 42, Road 11, Banani",
                    "city": "Dhaka",
                    "postal_code": "1213",
                    "country": "Bangladesh",
                },
                notes="Seeded demo order history.",
                is_published=True,
                **state,
            )
            EcommerceOrder.objects.filter(pk=order.pk).update(**timestamps)
            for product, sku, qty, unit, line_total in lines:
                EcommerceOrderLine.objects.create(
                    order=order,
                    product=product,
                    sku=sku,
                    name=product.name,
                    quantity=qty,
                    unit_price=unit,
                    line_total=line_total,
                    tax_amount=(line_total * tax_rate).quantize(Decimal("0.01")),
                    is_published=True,
                )
            for offset, event_status in enumerate(chain):
                event = OrderStatusEvent.objects.create(
                    order=order, to_status=event_status, is_published=True
                )
                OrderStatusEvent.objects.filter(pk=event.pk).update(
                    created_at=created + timedelta(hours=offset)
                )
            # created_at is auto_now_add; backdate so the history reads naturally.
            EcommerceOrderLine.objects.filter(order=order).update(created_at=created)
            created_count += 1
        return created_count

    @staticmethod
    def _demo_branch(account):
        from apps.branch.models import Branch

        branch = getattr(account.customer, "branch", None)
        if branch is not None:
            return branch
        return (
            Branch.objects.filter(is_headquarters=True, is_active=True).first()
            or Branch.objects.filter(is_active=True).first()
        )

    @staticmethod
    def _status_chain(status):
        """Realistic progression of status events leading to `status`."""
        from apps.ecommerce.models import EcommerceOrder

        return {
            EcommerceOrder.STATUS_PENDING_PAYMENT: [EcommerceOrder.STATUS_PENDING_PAYMENT],
            EcommerceOrder.STATUS_CONFIRMED: [EcommerceOrder.STATUS_CONFIRMED],
            EcommerceOrder.STATUS_FULFILLING: [
                EcommerceOrder.STATUS_CONFIRMED,
                EcommerceOrder.STATUS_FULFILLING,
            ],
            EcommerceOrder.STATUS_FULFILLED: [
                EcommerceOrder.STATUS_CONFIRMED,
                EcommerceOrder.STATUS_FULFILLING,
                EcommerceOrder.STATUS_FULFILLED,
            ],
            EcommerceOrder.STATUS_CANCELLED: [
                EcommerceOrder.STATUS_CONFIRMED,
                EcommerceOrder.STATUS_CANCELLED,
            ],
        }.get(status, [status])

    def _seed_wishlist(self, account, catalog):
        from apps.ecommerce.models import Wishlist, WishlistItem

        wishlist, _ = Wishlist.objects.get_or_create(
            account=account, defaults={"is_published": True}
        )
        for sku in ("RICE-5", "WTR-12"):
            product = catalog.get(sku)
            if product is None:
                continue
            WishlistItem.objects.get_or_create(
                wishlist=wishlist, product=product, defaults={"is_published": True}
            )

    def _seed_verified_review(self, account, catalog):
        """A verified-purchase review, which requires a settled order to exist."""
        from apps.ecommerce.models import EcommerceOrder, ProductReview

        product = catalog.get("OIL-1") or next(iter(catalog.values()), None)
        if product is None:
            return
        settled = EcommerceOrder.objects.filter(
            account=account,
            status__in=[
                EcommerceOrder.STATUS_CONFIRMED,
                EcommerceOrder.STATUS_FULFILLING,
                EcommerceOrder.STATUS_FULFILLED,
            ],
            lines__product=product,
        ).first()
        ProductReview.objects.update_or_create(
            product=product,
            account=account,
            defaults={
                "rating": 5,
                "title": "Great value for the price",
                "body": (
                    "Packed well and delivered a day early. The demo storefront "
                    "checkout and order tracking both worked exactly as described."
                ),
                "is_verified_purchase": settled is not None,
                "status": ProductReview.STATUS_APPROVED,
            },
        )
