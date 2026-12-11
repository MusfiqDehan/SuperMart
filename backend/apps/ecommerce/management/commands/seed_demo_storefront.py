"""Repeatable UI & workspace fixtures for the configured local demo tenant only."""
from __future__ import annotations

import json
from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, schema_context

from apps.branch.models import Branch
from apps.ecommerce.models import (
    CustomerAccount,
    CustomerAddress,
    EcommerceOrder,
    EcommerceOrderLine,
    OrderStatusEvent,
    ProductReview,
    ShippingMethod,
    StorefrontNavigation,
    StorefrontPage,
    StorefrontSettings,
    Wishlist,
    WishlistItem,
)
from apps.hrm.models import Department, Designation, Employee, Shift
from apps.inventory.models import (
    Brand,
    Category,
    Coupon,
    Customer,
    PaymentMethod,
    Product,
    Promotion,
    PurchaseOrder,
    PurchaseOrderLine,
    Sale,
    SaleLine,
    SalePayment,
    StockLevel,
    StockMovement,
    Supplier,
    Unit,
    VariantAttribute,
    Warehouse,
)
from apps.inventory.services.stock import StockService
from apps.notifications.models import Notification
from apps.tenancy.models import Tenant
from apps.tenancy.services.landing import TenantLandingService

DATA_DIR = Path(__file__).resolve().parents[2] / "demo_data"
User = get_user_model()


class Command(BaseCommand):
    help = "Seed photographed products, inventory, POS sales, online orders, customers, promotions, HRM, and storefront fixtures for the local demo tenant."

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
        for item in manifest["products"]:
            if not (DATA_DIR / "images" / item["image"]).is_file():
                raise CommandError(f"Missing bundled image: {item['image']}")

        with schema_context(schema), transaction.atomic():
            branches = seed_branches()
            warehouses = seed_warehouses(branches)
            brands, units = seed_brands_units_and_attributes()
            products = seed_catalog(manifest, schema, branches, warehouses, brands, units)
            suppliers = seed_suppliers_and_procurement(warehouses, products)
            seed_payment_and_shipping_methods(branches["MAIN"])
            seed_promotions_and_coupons()
            customers, accounts = seed_customers_and_addresses(branches["MAIN"], products)
            pos_count = seed_pos_sales(branches, products, customers)
            online_count = seed_extra_ecommerce_orders(branches["MAIN"], products, accounts)
            seed_reviews(products, accounts)
            seed_storefront_pages_and_nav()
            seed_hrm(branches)
            seed_notifications()
            if not (tenant.metadata or {}).get("demo_storefront_ui_seed"):
                seed_layout(tenant, products)

        self.stdout.write(
            self.style.SUCCESS(
                f"{schema}: {len(products)} photographed products, {len(branches)} branches, "
                f"{len(warehouses)} warehouses, {len(suppliers)} suppliers, {pos_count} POS sales, "
                f"{online_count} extra online orders, customers, addresses, coupons, HRM & CMS pages ready."
            )
        )


def seed_branches() -> dict[str, Branch]:
    specs = [
        (
            "MAIN",
            {
                "name": "Main Flagship Branch",
                "is_headquarters": True,
                "is_flagship": True,
                "show_on_homepage": True,
                "display_order": 1,
                "status": "active",
                "address": "House 42, Road 11, Banani",
                "city": "Dhaka",
                "location": "Banani, Dhaka",
                "phone_number": "+8801711001100",
                "email": "banani@demo-market.local",
                "operating_hours": "08:00 AM - 10:00 PM",
                "opening_time": time(8, 0),
                "closing_time": time(22, 0),
                "weekdays_hours": "08:00 - 22:00",
                "weekend_hours": "09:00 - 23:00",
                "opening_date": date(2023, 3, 15),
                "capacity": 250,
                "staff_count": 18,
                "monthly_revenue": Decimal("48250.00"),
                "revenue_trend": 14.2,
                "rating": 4.9,
                "description": "Flagship supermarket with fresh organic produce, bakery, and same-day dispatch.",
            },
        ),
        (
            "GULSHAN",
            {
                "name": "Gulshan Express Market",
                "is_headquarters": False,
                "is_flagship": False,
                "show_on_homepage": True,
                "display_order": 2,
                "status": "active",
                "address": "Plot 18, Avenue 2, Gulshan-2",
                "city": "Dhaka",
                "location": "Gulshan-2, Dhaka",
                "phone_number": "+8801711002200",
                "email": "gulshan@demo-market.local",
                "operating_hours": "08:30 AM - 10:30 PM",
                "opening_time": time(8, 30),
                "closing_time": time(22, 30),
                "weekdays_hours": "08:30 - 22:30",
                "weekend_hours": "09:00 - 23:00",
                "opening_date": date(2024, 1, 10),
                "capacity": 160,
                "staff_count": 12,
                "monthly_revenue": Decimal("34100.00"),
                "revenue_trend": 11.8,
                "rating": 4.8,
                "description": "Neighborhood express grocery & specialty pantry store.",
            },
        ),
        (
            "UTTARA",
            {
                "name": "Uttara Fresh Hub",
                "is_headquarters": False,
                "is_flagship": False,
                "show_on_homepage": True,
                "display_order": 3,
                "status": "active",
                "address": "House 9, Road 7, Sector 7, Uttara",
                "city": "Dhaka",
                "location": "Uttara Sector 7, Dhaka",
                "phone_number": "+8801711003300",
                "email": "uttara@demo-market.local",
                "operating_hours": "08:00 AM - 10:00 PM",
                "opening_time": time(8, 0),
                "closing_time": time(22, 0),
                "weekdays_hours": "08:00 - 22:00",
                "weekend_hours": "09:00 - 22:00",
                "opening_date": date(2024, 9, 1),
                "capacity": 190,
                "staff_count": 10,
                "monthly_revenue": Decimal("26800.00"),
                "revenue_trend": 9.4,
                "rating": 4.7,
                "description": "North-city fresh produce, dairy, and quick-pickup hub.",
            },
        ),
    ]
    branches: dict[str, Branch] = {}
    for code, defaults in specs:
        branch, created = Branch.objects.get_or_create(code=code, defaults=defaults)
        if not created and not branch.address:
            for field, value in defaults.items():
                setattr(branch, field, value)
            branch.save()
        branches[code] = branch
    return branches


def seed_warehouses(branches: dict[str, Branch]) -> dict[str, Warehouse]:
    specs = [
        (
            "WH-CENTRAL",
            {
                "name": "Central Cold-Chain Depot",
                "contact_person": "Mahmudul Hasan",
                "phone": "+8801712000100",
                "address": "Industrial Plot 14, Tejgaon",
                "city": "Dhaka",
                "is_central": True,
                "is_published": True,
            },
            ["MAIN", "GULSHAN", "UTTARA"],
        ),
        (
            "WH-NORTH",
            {
                "name": "North Distribution Hub",
                "contact_person": "Sadia Islam",
                "phone": "+8801712000200",
                "address": "Logistics Park 4, Uttara Sector 12",
                "city": "Dhaka",
                "is_central": False,
                "is_published": True,
            },
            ["GULSHAN", "UTTARA"],
        ),
    ]
    warehouses: dict[str, Warehouse] = {}
    for code, defaults, branch_codes in specs:
        wh, _ = Warehouse.objects.get_or_create(code=code, defaults=defaults)
        wh.branches.set([branches[c] for c in branch_codes])
        warehouses[code] = wh
    return warehouses


def seed_brands_units_and_attributes() -> tuple[dict[str, Brand], dict[str, Unit]]:
    brand_names = [
        "FreshFarm Organics",
        "Golden Harvest",
        "PureSpring",
        "Artisan Pantry",
        "HomeCraft Living",
        "BrewMaster",
    ]
    brands: dict[str, Brand] = {}
    for name in brand_names:
        brand, _ = Brand.objects.get_or_create(name=name, defaults={"is_published": True})
        brands[name] = brand

    unit_specs = [
        ("pcs", "Piece"),
        ("kg", "Kilogram"),
        ("L", "Liter"),
        ("pk", "Pack"),
        ("box", "Box"),
    ]
    units: dict[str, Unit] = {}
    for short_name, name in unit_specs:
        unit, _ = Unit.objects.get_or_create(
            short_name=short_name, defaults={"name": name, "is_published": True}
        )
        units[short_name] = unit

    attr_specs = [
        ("Pack Size", ["250g", "500g", "1kg", "5kg", "Family Pack"]),
        ("Origin", ["Local Farm", "Organic Certified", "Imported"]),
        ("Flavor / Roast", ["Original", "Medium Roast", "Dark Roast", "Wildflower"]),
        ("Material", ["Bamboo", "Carbon Steel", "Ceramic", "Recycled Kraft"]),
    ]
    for name, values in attr_specs:
        VariantAttribute.objects.get_or_create(
            name=name, defaults={"values": values, "is_published": True}
        )

    return brands, units


SKU_META = {
    "RICE-5": ("Golden Harvest", "kg", "8901234567001"),
    "OIL-1": ("Artisan Pantry", "L", "8901234567002"),
    "WTR-12": ("PureSpring", "pk", "8901234567003"),
    "DEMO-APPLE": ("FreshFarm Organics", "kg", "8901234567004"),
    "DEMO-KIWI": ("FreshFarm Organics", "pk", "8901234567005"),
    "DEMO-BERRY": ("FreshFarm Organics", "box", "8901234567006"),
    "DEMO-EGGS": ("FreshFarm Organics", "box", "8901234567007"),
    "DEMO-MILK": ("FreshFarm Organics", "L", "8901234567008"),
    "DEMO-ICE": ("Artisan Pantry", "pcs", "8901234567009"),
    "DEMO-HONEY": ("Golden Harvest", "pcs", "8901234567010"),
    "DEMO-JUICE": ("PureSpring", "L", "8901234567011"),
    "DEMO-COFFEE": ("BrewMaster", "pcs", "8901234567012"),
    "DEMO-BOARD": ("HomeCraft Living", "pcs", "8901234567013"),
    "DEMO-SPATULA": ("HomeCraft Living", "pcs", "8901234567014"),
    "DEMO-LUNCH": ("HomeCraft Living", "pcs", "8901234567015"),
    "DEMO-WOK": ("HomeCraft Living", "pcs", "8901234567016"),
    "DEMO-POT": ("HomeCraft Living", "pcs", "8901234567017"),
    "DEMO-LAMP": ("HomeCraft Living", "pcs", "8901234567018"),
    "DEMO-FRAME": ("HomeCraft Living", "pcs", "8901234567019"),
    "DEMO-TISSUE": ("HomeCraft Living", "box", "8901234567020"),
}


def seed_catalog(manifest, schema, branches, warehouses, brands, units):
    main_branch = branches["MAIN"]
    gulshan_branch = branches["GULSHAN"]
    central_wh = warehouses["WH-CENTRAL"]

    categories = {}
    for item in manifest["categories"]:
        categories[item["slug"]], _ = Category.objects.get_or_create(
            slug=f"demo-{item['slug']}",
            defaults={"name": item["name"], "is_published": True},
        )

    products = {}
    for item in manifest["products"]:
        sku = item["sku"]
        brand_name, unit_short, barcode = SKU_META.get(sku, ("Artisan Pantry", "pcs", ""))
        brand = brands.get(brand_name)
        unit = units.get(unit_short, units["pcs"])

        image_name = f"demo-storefront/{schema}/{item['image']}"
        if not default_storage.exists(image_name):
            image_name = default_storage.save(
                image_name,
                ContentFile((DATA_DIR / "images" / item["image"]).read_bytes()),
            )
        image_url = default_storage.url(image_name)

        product, created = Product.objects.get_or_create(
            sku=sku,
            defaults={
                "name": item["name"],
                "slug": sku.lower(),
                "barcode": barcode,
                "category": categories[item["category"]],
                "brand": brand,
                "unit": unit,
                "branch": main_branch,
                "warehouse": central_wh,
                "manufacturer": brand_name,
                "price": Decimal(item["price"]),
                "cost": (Decimal(item["price"]) * Decimal("0.58")).quantize(Decimal("0.01")),
                "description": item["description"],
                "is_published": True,
                "storefront_featured": item["featured"],
                "images": [image_url],
                "min_qty_alert": 5,
            },
        )

        # Enrich existing demo rows cleanly without clobbering manual edits.
        dirty = []
        if not product.images:
            product.images = [image_url]
            dirty.append("images")
        if product.brand_id is None and brand is not None:
            product.brand = brand
            dirty.append("brand")
        if not product.barcode and barcode:
            product.barcode = barcode
            dirty.append("barcode")
        if product.warehouse_id is None:
            product.warehouse = central_wh
            dirty.append("warehouse")
        if product.min_qty_alert == 0:
            product.min_qty_alert = 5
            dirty.append("min_qty_alert")
        if sku in {"RICE-5", "OIL-1", "WTR-12"} and product.category and product.category.slug == "grocery":
            product.category = categories[item["category"]]
            dirty.append("category")
        if dirty:
            product.save(update_fields=[*dirty, "updated_at"])

        # Main branch stock level (preserves low-stock & sold-out states for visual demos)
        level = StockService.get_or_create_branch_stock(branch=main_branch, product=product)
        if level.qty_alert != Decimal(product.min_qty_alert):
            level.qty_alert = Decimal(product.min_qty_alert)
            level.save(update_fields=["qty_alert", "updated_at"])
        if created and item["stock"]:
            StockService.increment(
                stock_level_id=level.id,
                quantity=Decimal(item["stock"]),
                movement_type=StockMovement.MOVEMENT_ADJUSTMENT,
                notes="Demo storefront UI fixture",
            )

        # Secondary branch stock (Gulshan) for multi-branch visibility
        g_level = StockService.get_or_create_branch_stock(branch=gulshan_branch, product=product)
        if g_level.qty_alert != Decimal("5"):
            g_level.qty_alert = Decimal("5")
            g_level.save(update_fields=["qty_alert", "updated_at"])
        if created and item["stock"] >= 10:
            StockService.increment(
                stock_level_id=g_level.id,
                quantity=Decimal(max(6, item["stock"] // 2)),
                movement_type=StockMovement.MOVEMENT_ADJUSTMENT,
                notes="Demo secondary branch stock",
            )

        # Central warehouse stock for warehouse & transfer views
        wh_level, wh_created = StockLevel.objects.get_or_create(
            location_type=StockLevel.LOCATION_WAREHOUSE,
            warehouse=central_wh,
            product=product,
            variant=None,
            product_package=None,
            defaults={
                "quantity": Decimal(max(25, item["stock"] * 3)) if item["stock"] > 0 else Decimal("0"),
                "qty_alert": Decimal("15"),
                "is_published": True,
            },
        )
        if not wh_created and wh_level.qty_alert == Decimal("0"):
            wh_level.qty_alert = Decimal("15")
            wh_level.save(update_fields=["qty_alert", "updated_at"])

        products[sku] = product
    return products


def seed_suppliers_and_procurement(warehouses: dict[str, Warehouse], products: dict[str, Product]):
    supplier_specs = [
        ("SUP-001", "FreshValley Farms Ltd.", "orders@freshvalley.example.com", "+8801715000101", "Plot 12, Savar Agro Zone", "Dhaka", "Bangladesh"),
        ("SUP-002", "Bengal Grains & Oils Co.", "supply@bengalgrains.example.com", "+8801715000102", "45 Motijheel C/A", "Dhaka", "Bangladesh"),
        ("SUP-003", "PureSpring Beverages", "wholesale@purespring.example.com", "+8801715000103", "Plot 88, Gazipur Industrial Area", "Gazipur", "Bangladesh"),
        ("SUP-004", "Nordic Homeware Imports", "trade@nordichome.example.com", "+8801715000104", "Chittagong Port Trade Center", "Chattogram", "Bangladesh"),
    ]
    suppliers: dict[str, Supplier] = {}
    for code, name, email, phone, address, city, country in supplier_specs:
        sup, _ = Supplier.objects.get_or_create(
            code=code,
            defaults={
                "name": name,
                "email": email,
                "phone": phone,
                "address": address,
                "city": city,
                "country": country,
                "is_published": True,
            },
        )
        suppliers[code] = sup

    po_specs = [
        (
            "PO-DEMO-1001",
            "SUP-002",
            "WH-CENTRAL",
            "received",
            "Monthly pantry staples replenishment.",
            [("RICE-5", 80), ("OIL-1", 60), ("DEMO-HONEY", 40)],
        ),
        (
            "PO-DEMO-1002",
            "SUP-001",
            "WH-CENTRAL",
            "sent",
            "Urgent restock for low-stock produce and farm dairy.",
            [("DEMO-APPLE", 100), ("DEMO-KIWI", 50), ("DEMO-EGGS", 60), ("DEMO-MILK", 80)],
        ),
        (
            "PO-DEMO-1003",
            "SUP-004",
            "WH-NORTH",
            "draft",
            "Q4 kitchen & living display refresh.",
            [("DEMO-BOARD", 25), ("DEMO-WOK", 20), ("DEMO-POT", 30), ("DEMO-LAMP", 15)],
        ),
    ]
    for ref, sup_code, wh_code, status, notes, lines in po_specs:
        if PurchaseOrder.objects.filter(ref_number=ref).exists():
            continue
        total = Decimal("0.00")
        prepared = []
        for sku, qty in lines:
            prod = products.get(sku)
            if prod is None:
                continue
            unit_cost = prod.cost or (prod.price * Decimal("0.55")).quantize(Decimal("0.01"))
            line_amt = (unit_cost * Decimal(qty)).quantize(Decimal("0.01"))
            total += line_amt
            prepared.append((prod, Decimal(qty), unit_cost))
        po = PurchaseOrder.objects.create(
            ref_number=ref,
            supplier=suppliers[sup_code],
            warehouse=warehouses[wh_code],
            status=status,
            total=total,
            notes=notes,
            is_published=True,
        )
        for prod, qty, unit_cost in prepared:
            PurchaseOrderLine.objects.create(
                purchase_order=po,
                product=prod,
                quantity_ordered=qty,
                unit_cost=unit_cost,
                is_published=True,
            )

    return suppliers


def seed_payment_and_shipping_methods(main_branch: Branch):
    payment_specs = [
        ("cash", "Cash", "banknote", "#10B981", "", 1),
        ("card", "Credit / Debit Card", "credit-card", "#6366F1", "stripe", 2),
        ("mobile", "Mobile Wallet (bKash / Nagad)", "smartphone", "#EC4899", "sslcommerz", 3),
        ("bank", "Bank Transfer", "building-2", "#0EA5E9", "", 4),
    ]
    for code, label, icon, color, gateway, order in payment_specs:
        PaymentMethod.objects.get_or_create(
            code=code,
            branch=None,
            defaults={
                "label": label,
                "icon": icon,
                "color": color,
                "gateway_slug": gateway,
                "is_active": True,
                "is_published": True,
                "sort_order": order,
            },
        )

    shipping_specs = [
        (
            "standard",
            {
                "name": "Standard Home Delivery",
                "method_type": "standard",
                "description": "Reliable doorstep delivery across metro zones. Free on orders over $40.",
                "price": Decimal("2.50"),
                "free_above": Decimal("40.00"),
                "estimated_days": "1-2 business days",
                "branch": main_branch,
                "is_active": True,
                "is_published": True,
                "sort_order": 1,
            },
        ),
        (
            "express",
            {
                "name": "Same-Day Cold-Chain Express",
                "method_type": "express",
                "description": "Temperature-controlled 3-hour express delivery for fresh produce & dairy.",
                "price": Decimal("6.50"),
                "free_above": Decimal("85.00"),
                "estimated_days": "Same day (2-4 hrs)",
                "branch": main_branch,
                "is_active": True,
                "is_published": True,
                "sort_order": 2,
            },
        ),
        (
            "pickup",
            {
                "name": "Click & Collect (In-Store Pickup)",
                "method_type": "pickup",
                "description": "Order online and collect packed bags at our Banani Flagship pickup counter.",
                "price": Decimal("0.00"),
                "free_above": Decimal("0.00"),
                "estimated_days": "Ready in 2 hours",
                "branch": main_branch,
                "is_active": True,
                "is_published": True,
                "sort_order": 3,
            },
        ),
    ]
    for code, defaults in shipping_specs:
        ShippingMethod.objects.get_or_create(code=code, defaults=defaults)


def seed_promotions_and_coupons():
    now = timezone.now()
    specs = [
        ("Welcome 10% Off", "percentage", Decimal("10.00"), "WELCOME10", 500, 42, {"min_subtotal": 15}),
        ("Weekend Pantry Save $5", "fixed_amount", Decimal("5.00"), "PANTRY5", 200, 18, {"min_subtotal": 25}),
        ("Fresh Produce 15% Off", "percentage", Decimal("15.00"), "FRESH15", 100, 11, {"category": "demo-produce"}),
    ]
    for name, ptype, val, code, limit, used, rules in specs:
        promo, _ = Promotion.objects.get_or_create(
            name=name,
            defaults={
                "promotion_type": ptype,
                "discount_value": val,
                "rules": rules,
                "valid_from": now - timedelta(days=14),
                "valid_to": now + timedelta(days=90),
                "is_active": True,
                "is_published": True,
            },
        )
        Coupon.objects.get_or_create(
            code=code,
            defaults={
                "promotion": promo,
                "usage_limit": limit,
                "used_count": used,
                "is_active": True,
                "is_published": True,
            },
        )


def seed_customers_and_addresses(main_branch: Branch, products: dict[str, Product]):
    customer_specs = [
        ("nadia.rahman@example.com", "Nadia Rahman", "+8801713001001", True, "House 14, Road 4, Dhanmondi", "Dhaka", "1205"),
        ("tanvir.ahmed@example.com", "Tanvir Ahmed", "+8801713001002", True, "Apt 5B, Road 27, Gulshan-1", "Dhaka", "1212"),
        ("farhana.kabir@example.com", "Farhana Kabir", "+8801713001003", True, "House 21, Sector 4, Uttara", "Dhaka", "1230"),
        ("rafiq.islam@example.com", "Rafiq Islam", "+8801713001004", False, "18 Lake Circus, Kalabagan", "Dhaka", "1205"),
        ("samira.chowdhury@example.com", "Samira Chowdhury", "+8801713001005", False, "Plot 7, Baridhara DOHS", "Dhaka", "1206"),
        ("imran.hossain@example.com", "Imran Hossain", "+8801713001006", False, "House 88, Road 9, Mirpur DOHS", "Dhaka", "1216"),
    ]
    customers: dict[str, Customer] = {}
    accounts: dict[str, CustomerAccount] = {}

    for email, name, phone, has_account, addr_line, city, postal in customer_specs:
        cust, _ = Customer.objects.get_or_create(
            email=email,
            defaults={"name": name, "phone": phone, "branch": main_branch, "is_published": True},
        )
        customers[email] = cust
        if has_account:
            acc, _ = CustomerAccount.objects.get_or_create(
                email=email,
                defaults={
                    "customer": cust,
                    "password_hash": make_password("DemoPass123!"),
                    "is_verified": True,
                },
            )
            accounts[email] = acc
            CustomerAddress.objects.get_or_create(
                account=acc,
                label="Home",
                defaults={
                    "full_name": name,
                    "phone": phone,
                    "line1": addr_line,
                    "city": city,
                    "region": "Dhaka Division",
                    "postal_code": postal,
                    "country": "Bangladesh",
                    "is_default": True,
                    "is_published": True,
                },
            )

    # Seed saved addresses & richer wishlist for the primary demo shopper & owner accounts
    shopper_email = (getattr(settings, "DEMO_CUSTOMER_EMAIL", "") or "shopper@localhost").lower()
    shopper_acc = CustomerAccount.objects.filter(email__iexact=shopper_email).first()
    if shopper_acc is not None:
        accounts[shopper_email] = shopper_acc
        customers[shopper_email] = shopper_acc.customer
        CustomerAddress.objects.get_or_create(
            account=shopper_acc,
            label="Home",
            defaults={
                "full_name": shopper_acc.customer.name,
                "phone": shopper_acc.customer.phone or "+8801711009988",
                "line1": "House 42, Road 11, Banani",
                "line2": "Apt 4A",
                "city": "Dhaka",
                "region": "Dhaka Division",
                "postal_code": "1213",
                "country": "Bangladesh",
                "is_default": True,
                "is_published": True,
            },
        )
        CustomerAddress.objects.get_or_create(
            account=shopper_acc,
            label="Office",
            defaults={
                "full_name": shopper_acc.customer.name,
                "phone": shopper_acc.customer.phone or "+8801711009988",
                "line1": "Tower 3, Level 9, Gulshan-2",
                "city": "Dhaka",
                "region": "Dhaka Division",
                "postal_code": "1212",
                "country": "Bangladesh",
                "is_default": False,
                "is_published": True,
            },
        )
        wishlist, _ = Wishlist.objects.get_or_create(
            account=shopper_acc, defaults={"is_published": True}
        )
        for sku in ("DEMO-APPLE", "DEMO-HONEY", "DEMO-POT", "RICE-5"):
            prod = products.get(sku)
            if prod is not None:
                WishlistItem.objects.get_or_create(
                    wishlist=wishlist, product=prod, defaults={"is_published": True}
                )

    owner_email = (getattr(settings, "DEMO_TENANT_EMAIL", "") or "demo@localhost").lower()
    owner_acc = CustomerAccount.objects.filter(email__iexact=owner_email).first()
    if owner_acc is not None:
        accounts[owner_email] = owner_acc
        customers[owner_email] = owner_acc.customer
        CustomerAddress.objects.get_or_create(
            account=owner_acc,
            label="Flagship Office",
            defaults={
                "full_name": owner_acc.customer.name,
                "phone": owner_acc.customer.phone or "+8801945475300",
                "line1": "House 42, Road 11, Banani",
                "city": "Dhaka",
                "region": "Dhaka Division",
                "postal_code": "1213",
                "country": "Bangladesh",
                "is_default": True,
                "is_published": True,
            },
        )

    return customers, accounts


def seed_pos_sales(
    branches: dict[str, Branch],
    products: dict[str, Product],
    customers: dict[str, Customer],
) -> int:
    """Seed 20 historical POS sales across the last 28 days for dashboard KPIs & charts."""
    now = timezone.now()
    cashier = User.objects.filter(is_active=True).order_by("created_at").first()
    customer_list = list(customers.values())

    # (ref, days_ago, branch_code, payment_method, [(sku, qty), ...])
    sale_specs = [
        ("POS-DEMO-001", 27, "MAIN", "cash", [("RICE-5", 2), ("OIL-1", 1), ("DEMO-MILK", 2)]),
        ("POS-DEMO-002", 25, "GULSHAN", "card", [("DEMO-APPLE", 3), ("DEMO-EGGS", 2), ("DEMO-HONEY", 1)]),
        ("POS-DEMO-003", 23, "MAIN", "mobile", [("DEMO-WOK", 1), ("DEMO-SPATULA", 2), ("OIL-1", 1)]),
        ("POS-DEMO-004", 21, "MAIN", "card", [("DEMO-LAMP", 1), ("DEMO-POT", 2), ("DEMO-TISSUE", 3)]),
        ("POS-DEMO-005", 19, "GULSHAN", "cash", [("WTR-12", 3), ("DEMO-JUICE", 4), ("DEMO-ICE", 2)]),
        ("POS-DEMO-006", 17, "MAIN", "card", [("RICE-5", 3), ("DEMO-HONEY", 2), ("DEMO-EGGS", 3)]),
        ("POS-DEMO-007", 15, "UTTARA", "mobile", [("DEMO-BOARD", 1), ("DEMO-LUNCH", 2), ("DEMO-APPLE", 4)]),
        ("POS-DEMO-008", 13, "MAIN", "card", [("DEMO-COFFEE", 2), ("DEMO-MILK", 4), ("DEMO-ICE", 2)]),
        ("POS-DEMO-009", 11, "GULSHAN", "cash", [("RICE-5", 2), ("OIL-1", 2), ("DEMO-TISSUE", 4)]),
        ("POS-DEMO-010", 10, "MAIN", "card", [("DEMO-WOK", 1), ("DEMO-BOARD", 1), ("DEMO-SPATULA", 1)]),
        ("POS-DEMO-011", 8, "MAIN", "mobile", [("DEMO-APPLE", 5), ("DEMO-JUICE", 3), ("DEMO-EGGS", 2)]),
        ("POS-DEMO-012", 7, "UTTARA", "cash", [("WTR-12", 4), ("RICE-5", 1), ("DEMO-MILK", 3)]),
        ("POS-DEMO-013", 6, "GULSHAN", "card", [("DEMO-LAMP", 1), ("DEMO-POT", 1), ("DEMO-HONEY", 2)]),
        ("POS-DEMO-014", 5, "MAIN", "card", [("DEMO-LUNCH", 3), ("DEMO-JUICE", 3), ("DEMO-APPLE", 3)]),
        ("POS-DEMO-015", 4, "MAIN", "mobile", [("RICE-5", 2), ("OIL-1", 2), ("DEMO-COFFEE", 1)]),
        ("POS-DEMO-016", 3, "GULSHAN", "cash", [("DEMO-EGGS", 4), ("DEMO-MILK", 4), ("DEMO-ICE", 3)]),
        ("POS-DEMO-017", 2, "MAIN", "card", [("DEMO-WOK", 2), ("DEMO-BOARD", 1), ("DEMO-HONEY", 1)]),
        ("POS-DEMO-018", 1, "MAIN", "mobile", [("DEMO-LAMP", 1), ("RICE-5", 2), ("DEMO-APPLE", 4)]),
        ("POS-DEMO-019", 1, "UTTARA", "card", [("DEMO-POT", 2), ("DEMO-SPATULA", 2), ("WTR-12", 2)]),
        ("POS-DEMO-020", 0, "MAIN", "card", [("RICE-5", 2), ("OIL-1", 1), ("DEMO-HONEY", 2), ("DEMO-JUICE", 3)]),
    ]

    created_count = 0
    for idx, (ref, days_ago, branch_code, pay_method, line_specs) in enumerate(sale_specs):
        if Sale.objects.filter(ref_number=ref).exists():
            continue
        lines = []
        subtotal = Decimal("0.00")
        for sku, qty in line_specs:
            prod = products.get(sku)
            if prod is None:
                continue
            q = Decimal(qty)
            unit_price = Decimal(prod.price)
            line_total = (unit_price * q).quantize(Decimal("0.01"))
            subtotal += line_total
            lines.append((prod, q, unit_price, line_total))
        if not lines:
            continue

        tax = (subtotal * Decimal("0.05")).quantize(Decimal("0.01"))
        discount = Decimal("5.00") if subtotal >= Decimal("60.00") else Decimal("0.00")
        total = subtotal + tax - discount
        sale_dt = now - timedelta(days=days_ago, hours=(idx % 6) + 1)
        customer = customer_list[idx % len(customer_list)] if customer_list else None

        sale = Sale.objects.create(
            branch=branches[branch_code],
            customer=customer,
            cashier=cashier,
            status=Sale.STATUS_COMPLETED,
            subtotal=subtotal,
            tax=tax,
            discount=discount,
            total=total,
            ref_number=ref,
            idempotency_key=f"seed-pos-{ref.lower()}",
            notes="Seeded POS transaction for analytics visualization.",
            is_published=True,
        )
        Sale.objects.filter(pk=sale.pk).update(created_at=sale_dt, updated_at=sale_dt)

        for prod, q, unit_price, line_total in lines:
            line = SaleLine.objects.create(
                sale=sale,
                product=prod,
                quantity=q,
                unit_price=unit_price,
                discount=Decimal("0.00"),
                tax=(line_total * Decimal("0.05")).quantize(Decimal("0.01")),
                line_total=line_total,
                is_published=True,
            )
            SaleLine.objects.filter(pk=line.pk).update(created_at=sale_dt, updated_at=sale_dt)

        payment = SalePayment.objects.create(
            sale=sale,
            method=pay_method,
            amount=total,
            reference=f"TXN-{ref}",
            is_published=True,
        )
        SalePayment.objects.filter(pk=payment.pk).update(created_at=sale_dt, updated_at=sale_dt)
        created_count += 1

    return created_count


def seed_extra_ecommerce_orders(
    main_branch: Branch,
    products: dict[str, Product],
    accounts: dict[str, CustomerAccount],
) -> int:
    now = timezone.now()
    extra_specs = [
        ("EC-DEMO0009", 18, "fulfilled", "sslcommerz", "nadia.rahman@example.com", [("DEMO-APPLE", 2), ("DEMO-HONEY", 1), ("DEMO-EGGS", 2)]),
        ("EC-DEMO0010", 11, "fulfilled", "cod", "tanvir.ahmed@example.com", [("DEMO-WOK", 1), ("DEMO-SPATULA", 1), ("OIL-1", 1)]),
        ("EC-DEMO0011", 6, "fulfilling", "sslcommerz", "farhana.kabir@example.com", [("DEMO-LAMP", 1), ("DEMO-POT", 2)]),
        ("EC-DEMO0012", 4, "confirmed", "cod", "nadia.rahman@example.com", [("DEMO-BOARD", 1), ("DEMO-LUNCH", 1), ("DEMO-JUICE", 2)]),
        ("EC-DEMO0013", 1, "confirmed", "sslcommerz", "tanvir.ahmed@example.com", [("RICE-5", 2), ("DEMO-MILK", 3), ("DEMO-ICE", 1)]),
        ("EC-DEMO0014", 0, "pending_payment", "sslcommerz", "farhana.kabir@example.com", [("DEMO-HONEY", 2), ("DEMO-COFFEE", 1), ("DEMO-TISSUE", 2)]),
    ]
    created_count = 0
    for order_number, days_ago, status, payment, email, line_specs in extra_specs:
        if EcommerceOrder.objects.filter(order_number=order_number).exists():
            continue
        account = accounts.get(email)
        if account is None:
            continue
        lines = []
        subtotal = Decimal("0.00")
        for sku, qty in line_specs:
            prod = products.get(sku)
            if prod is None:
                continue
            q = Decimal(qty)
            unit_price = Decimal(prod.price)
            line_total = (unit_price * q).quantize(Decimal("0.01"))
            subtotal += line_total
            lines.append((prod, sku, q, unit_price, line_total))
        if not lines:
            continue

        delivery_fee = Decimal("0.00") if subtotal >= Decimal("40.00") else Decimal("2.50")
        tax_total = (subtotal * Decimal("0.05")).quantize(Decimal("0.01"))
        grand_total = subtotal + tax_total + delivery_fee
        created_dt = now - timedelta(days=days_ago, hours=3)
        awaiting = status == EcommerceOrder.STATUS_PENDING_PAYMENT

        order = EcommerceOrder.objects.create(
            order_number=order_number,
            idempotency_key=f"seed-demo-{order_number.lower()}",
            account=account,
            customer=account.customer,
            branch=main_branch,
            currency="USD",
            subtotal=subtotal,
            tax_total=tax_total,
            delivery_fee=delivery_fee,
            grand_total=grand_total,
            email=account.email,
            phone=account.customer.phone or "",
            status=status,
            payment_method=payment,
            confirmed_at=None if awaiting else created_dt,
            fulfilled_at=created_dt if status == EcommerceOrder.STATUS_FULFILLED else None,
            expires_at=(now + timedelta(days=30)) if awaiting else None,
            shipping_snapshot={
                "full_name": account.customer.name,
                "phone": account.customer.phone or "",
                "address_line": "Dhaka Metro Delivery Zone",
                "city": "Dhaka",
                "postal_code": "1212",
                "country": "Bangladesh",
            },
            notes="Seeded storefront order.",
            is_published=True,
        )
        EcommerceOrder.objects.filter(pk=order.pk).update(created_at=created_dt, updated_at=created_dt)

        for prod, sku, q, unit_price, line_total in lines:
            line = EcommerceOrderLine.objects.create(
                order=order,
                product=prod,
                sku=sku,
                name=prod.name,
                quantity=q,
                unit_price=unit_price,
                line_total=line_total,
                tax_amount=(line_total * Decimal("0.05")).quantize(Decimal("0.01")),
                is_published=True,
            )
            EcommerceOrderLine.objects.filter(pk=line.pk).update(created_at=created_dt)

        chain = {
            "pending_payment": ["pending_payment"],
            "confirmed": ["confirmed"],
            "fulfilling": ["confirmed", "fulfilling"],
            "fulfilled": ["confirmed", "fulfilling", "fulfilled"],
        }.get(status, [status])
        for offset, ev_status in enumerate(chain):
            ev = OrderStatusEvent.objects.create(order=order, to_status=ev_status, is_published=True)
            OrderStatusEvent.objects.filter(pk=ev.pk).update(created_at=created_dt + timedelta(hours=offset))
        created_count += 1

    return created_count


def seed_reviews(products, accounts):
    examples = [
        ("DEMO-APPLE", 5, "Crisp and genuinely fresh", "Arrived chilled and spotless — our weekly fruit basket staple now.", "nadia.rahman@example.com", True),
        ("DEMO-BOARD", 4, "Solid everyday kitchen prep board", "Great weight and easy to rinse after chopping vegetables. Fits cleanly beside the stove.", "tanvir.ahmed@example.com", True),
        ("DEMO-POT", 5, "Clean ceramic finish", "Looks wonderful on our living room windowsill and arrived carefully wrapped.", "farhana.kabir@example.com", True),
        ("DEMO-HONEY", 5, "Rich floral flavor", "Thick golden texture and lovely in morning tea or over yogurt.", "nadia.rahman@example.com", True),
        ("DEMO-WOK", 5, "Heats fast and evenly", "Seasoned easily on the first use — stir-fry nights just got way faster.", "tanvir.ahmed@example.com", True),
        ("RICE-5", 5, "Fragrant long grains every time", "Consistent quality bag after bag. Great value for a 5kg family pack.", "shopper@localhost", True),
    ]
    for sku, rating, title, body, email, verified in examples:
        product = products.get(sku)
        account = accounts.get(email)
        if product is None or account is None:
            continue
        ProductReview.objects.get_or_create(
            product=product,
            account=account,
            defaults={
                "rating": rating,
                "title": title,
                "body": body,
                "status": ProductReview.STATUS_APPROVED,
                "is_verified_purchase": verified,
            },
        )


def seed_storefront_pages_and_nav():
    pages = [
        (
            "about-us",
            "About Demo Market",
            "Demo Market brings farm-fresh produce, pantry staples, and thoughtful home essentials together across three neighborhood branches and our online storefront. Every order is hand-picked by our in-store team and dispatched with cold-chain care.",
            1,
        ),
        (
            "shipping-returns",
            "Shipping & Returns",
            "Standard metro delivery arrives within 1-2 business days ($2.50, or free over $40). Same-day cold-chain express delivers in 2-4 hours. Not happy with a fresh item? Reach out within 24 hours for an instant replacement or full refund.",
            2,
        ),
        (
            "freshness-guarantee",
            "Our Freshness Guarantee",
            "We inspect every crate of produce, dairy, and bakery goods each morning at 6:00 AM. Anything that falls short of our peak-freshness standard never reaches the shelves or your delivery bag.",
            3,
        ),
        (
            "contact-us",
            "Contact & Store Locations",
            "Visit our Flagship Branch at House 42, Road 11, Banani, Dhaka, or call us daily between 8:00 AM and 10:00 PM at +8801711001100. For order support email banani@demo-market.local.",
            4,
        ),
    ]
    for slug, title, content, order in pages:
        StorefrontPage.objects.get_or_create(
            slug=slug,
            defaults={
                "title": title,
                "content": content,
                "meta_title": f"{title} | Demo Market",
                "meta_description": content[:155],
                "sort_order": order,
                "is_active": True,
                "is_published": True,
            },
        )

    StorefrontNavigation.objects.get_or_create(
        location=StorefrontNavigation.LOCATION_HEADER,
        defaults={
            "is_published": True,
            "items": [
                {"label": "Home", "href": "/"},
                {"label": "Shop All", "href": "/products"},
                {"label": "Fresh Produce", "href": "/products?category=demo-produce"},
                {"label": "Pantry", "href": "/products?category=demo-pantry"},
                {"label": "About Us", "href": "/pages/about-us"},
            ],
        },
    )
    StorefrontNavigation.objects.get_or_create(
        location=StorefrontNavigation.LOCATION_FOOTER,
        defaults={
            "is_published": True,
            "items": [
                {"label": "About Demo Market", "href": "/pages/about-us"},
                {"label": "Shipping & Returns", "href": "/pages/shipping-returns"},
                {"label": "Freshness Guarantee", "href": "/pages/freshness-guarantee"},
                {"label": "Contact Us", "href": "/pages/contact-us"},
            ],
        },
    )


def seed_hrm(branches: dict[str, Branch]):
    dept_names = [
        ("Store Operations", "Front-of-house sales, POS cashiers, and floor management."),
        ("Inventory & Logistics", "Warehouse receiving, stock transfers, and cold-chain dispatch."),
        ("Customer Experience", "Online order fulfillment, support, and shopper care."),
        ("Finance & Admin", "Accounting, payroll, vendor reconciliation, and compliance."),
    ]
    depts: dict[str, Department] = {}
    for name, desc in dept_names:
        dept, _ = Department.objects.get_or_create(
            name=name, defaults={"description": desc, "is_published": True}
        )
        depts[name] = dept

    desig_names = [
        "Store Manager",
        "Senior Cashier",
        "Inventory Specialist",
        "Delivery Coordinator",
        "Customer Support Lead",
    ]
    desigs: dict[str, Designation] = {}
    for name in desig_names:
        d, _ = Designation.objects.get_or_create(name=name, defaults={"is_published": True})
        desigs[name] = d

    shift_specs = [
        ("Morning Shift", time(8, 0), time(16, 0), time(12, 30), time(13, 0)),
        ("Afternoon Shift", time(14, 0), time(22, 0), time(18, 0), time(18, 30)),
        ("General Office", time(9, 0), time(18, 0), time(13, 0), time(14, 0)),
    ]
    shifts: dict[str, Shift] = {}
    for name, st, et, bs, be in shift_specs:
        sh, _ = Shift.objects.get_or_create(
            name=name,
            defaults={
                "start_time": st,
                "end_time": et,
                "break_start": bs,
                "break_end": be,
                "is_published": True,
            },
        )
        shifts[name] = sh

    emp_specs = [
        ("EMP-1001", "Ariful Islam", "ariful@demo-market.local", "+8801714001001", "Store Operations", "MAIN", "Store Manager", "General Office", date(2023, 3, 15)),
        ("EMP-1002", "Nusrat Jahan", "nusrat@demo-market.local", "+8801714001002", "Store Operations", "MAIN", "Senior Cashier", "Morning Shift", date(2023, 6, 1)),
        ("EMP-1003", "Mahmudul Hasan", "mahmudul@demo-market.local", "+8801714001003", "Inventory & Logistics", "MAIN", "Inventory Specialist", "General Office", date(2023, 8, 12)),
        ("EMP-1004", "Rezaul Karim", "rezaul@demo-market.local", "+8801714001004", "Store Operations", "GULSHAN", "Store Manager", "Afternoon Shift", date(2024, 1, 15)),
        ("EMP-1005", "Tasnima Akter", "tasnima@demo-market.local", "+8801714001005", "Customer Experience", "MAIN", "Customer Support Lead", "General Office", date(2024, 4, 2)),
        ("EMP-1006", "Shakib Al Mamun", "shakib@demo-market.local", "+8801714001006", "Inventory & Logistics", "UTTARA", "Delivery Coordinator", "Morning Shift", date(2024, 9, 5)),
    ]
    for code, full_name, email, phone, dept, br, desig, sh, joined in emp_specs:
        Employee.objects.get_or_create(
            employee_code=code,
            defaults={
                "full_name": full_name,
                "email": email,
                "phone": phone,
                "department": depts[dept],
                "branch": branches[br],
                "designation": desigs[desig],
                "shift": shifts[sh],
                "joining_date": joined,
                "city": "Dhaka",
                "country": "Bangladesh",
                "status": "active",
                "is_published": True,
            },
        )


def seed_notifications():
    owner = User.objects.filter(is_active=True).order_by("created_at").first()
    owner_id = owner.id if owner else None
    specs = [
        ("order.created", "New online order #EC-DEMO0014 received", "Farhana Kabir placed a storefront order with 3 items.", "info", "/dashboard/orders"),
        ("inventory.low_stock", "Low stock alert: Fresh Kiwi & Instant Coffee", "2 SKUs at Main Flagship Branch are below the reorder threshold of 5 units.", "warning", "/dashboard/inventory"),
        ("procurement.received", "Purchase Order PO-DEMO-1001 received", "Bengal Grains & Oils Co. shipment has been checked into Central Cold-Chain Depot.", "success", "/dashboard/procurement"),
        ("review.approved", "New 5-star verified review on Crisp Red Apples", "Nadia Rahman rated Crisp Red Apples 5/5.", "success", "/dashboard/customers"),
        ("promotion.active", "Weekend Pantry Save $5 campaign is live", "Coupon code PANTRY5 has been redeemed 18 times so far.", "info", "/dashboard/coupons"),
    ]
    for event_type, title, body, severity, action_url in specs:
        Notification.objects.get_or_create(
            event_type=event_type,
            title=title,
            defaults={
                "recipient_user_id": owner_id,
                "body": body,
                "severity": severity,
                "action_url": action_url,
                "is_read": False,
                "is_published": True,
            },
        )


def seed_layout(tenant, products):
    branch = Branch.objects.get(code="MAIN")
    storefront, _ = StorefrontSettings.objects.get_or_create(defaults={"default_branch": branch})
    storefront.announcement = "Free standard delivery on orders over $40 — Use code WELCOME10 for 10% off!"
    storefront.featured_product_ids = [
        str(products[sku].pk)
        for sku in (
            "DEMO-APPLE",
            "RICE-5",
            "DEMO-EGGS",
            "DEMO-HONEY",
            "DEMO-BOARD",
            "DEMO-POT",
            "DEMO-JUICE",
            "DEMO-BERRY",
        )
        if sku in products
    ]
    storefront.featured_category_ids = [
        str(pk) for pk in Category.objects.filter(slug__startswith="demo-").values_list("pk", flat=True)
    ]
    storefront.section_visibility = {
        key: True
        for key in ("announcement", "hero", "categories", "featured", "new", "stories", "assurances", "reviews", "newsletter")
    }
    storefront.save(
        update_fields=[
            "announcement",
            "featured_product_ids",
            "featured_category_ids",
            "section_visibility",
            "updated_at",
        ]
    )
    content = TenantLandingService.get_landing_page_metadata(tenant)
    content.update(
        {
            "headline": "Fresh groceries & everyday home essentials, delivered fast.",
            "description": "Explore seasonal produce, farm-fresh dairy, artisan pantry staples, and curated kitchenware across our three Dhaka branches.",
            "primary_cta": {"label": "Shop the collection", "url": "/products"},
            "feature_highlights": [
                {"title": "A fresher daily routine", "description": "Build your weekly basket with fruit, dairy, and pantry essentials, all in one place."},
                {"title": "Little things for home", "description": "Discover useful kitchen tools and simple details that make your space feel like yours."},
                {"title": "A store you can explore", "description": "This demo includes available, low-stock, and sold-out products so you can try the complete browsing experience."},
            ],
        }
    )
    TenantLandingService.set_landing_page_metadata(tenant, content)
    with schema_context(get_public_schema_name()):
        Tenant.objects.filter(pk=tenant.pk).update(
            metadata={**(tenant.metadata or {}), "demo_storefront_ui_seed": 1}
        )
