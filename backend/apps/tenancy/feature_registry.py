"""Canonical PoS tenant feature keys for RBAC and sync_features."""

from __future__ import annotations

from typing import TypedDict


class RegistryItem(TypedDict, total=False):
    key: str
    name: str
    route: str | None
    group: str
    children: list["RegistryItem"]


TENANT_REGISTRY: list[RegistryItem] = [
    {
        "group": "Core",
        "children": [
            {"key": "dashboard", "name": "Dashboard", "route": "/dashboard"},
            {"key": "pos", "name": "Point of Sale", "route": "/pos"},
            {"key": "orders", "name": "Orders", "route": "/orders"},
        ],
    },
    {
        "group": "Inventory",
        "children": [
            {"key": "inventory", "name": "Inventory", "route": None},
            {"key": "products", "name": "Products", "route": "/product-list"},
            {"key": "add_product", "name": "Create Product", "route": "/add-product"},
            {
                "key": "expired_products",
                "name": "Expired Products",
                "route": "/expired-products",
            },
            {"key": "low_stocks", "name": "Low Stocks", "route": "/low-stocks"},
            {"key": "categories", "name": "Category", "route": "/category-list"},
            {
                "key": "sub_categories",
                "name": "Sub Category",
                "route": "/sub-categories",
            },
            {"key": "brands", "name": "Brands", "route": "/brand-list"},
            {"key": "units", "name": "Units", "route": "/units"},
            {
                "key": "variant_attributes",
                "name": "Variant Attributes",
                "route": "/variant-attributes",
            },
            {"key": "warranties", "name": "Warranties", "route": "/warranty"},
            {"key": "barcodes", "name": "Print Barcode", "route": "/barcode"},
            {"key": "qrcodes", "name": "Print QR Code", "route": "/qrcode"},
        ],
    },
    {
        "group": "Ecommerce",
        "children": [
            {"key": "storefront", "name": "Storefront", "route": None},
            {
                "key": "ecommerce_products",
                "name": "Ecommerce Products",
                "route": "/products",
            },
            {
                "key": "ecommerce_orders",
                "name": "Ecommerce Orders",
                "route": "/orders",
            },
            {
                "key": "ecommerce_customers",
                "name": "Ecommerce Customers",
                "route": "/customers",
            },
            {"key": "ecommerce_cart", "name": "Carts", "route": "/cart"},
            {
                "key": "ecommerce_checkout",
                "name": "Checkout Settings",
                "route": "/checkout",
            },
            {
                "key": "ecommerce_wishlist",
                "name": "Wishlists",
                "route": "/wishlist",
            },
            {
                "key": "ecommerce_reviews",
                "name": "Reviews",
                "route": "/reviews",
            },
        ],
    },
    {
        "group": "Stock",
        "children": [
            {"key": "manage_stocks", "name": "Manage Stock", "route": "/manage-stocks"},
            {
                "key": "stock_adjustment",
                "name": "Stock Adjustment",
                "route": "/stock-adjustment",
            },
            {
                "key": "stock_transfer",
                "name": "Stock Transfer",
                "route": "/stock-transfer",
            },
        ],
    },
    {
        "group": "Sales",
        "children": [
            {
                "key": "online_orders",
                "name": "Online Orders",
                "route": "/online-orders",
            },
            {"key": "pos_orders", "name": "POS Orders", "route": "/pos-orders"},
            {"key": "invoices", "name": "Invoices", "route": "/invoice"},
            {"key": "sales_returns", "name": "Sales Return", "route": "/sales-returns"},
            {"key": "quotations", "name": "Quotation", "route": "/quotation-list"},
        ],
    },
    {
        "group": "Promo",
        "children": [
            {"key": "coupons", "name": "Coupons", "route": "/coupons"},
            {"key": "gift_cards", "name": "Gift Cards", "route": "/gift-cards"},
            {"key": "discounts", "name": "Discount", "route": "/discount"},
        ],
    },
    {
        "group": "Purchases",
        "children": [
            {"key": "purchases", "name": "Purchases", "route": "/purchase-list"},
            {
                "key": "purchase_orders",
                "name": "Purchase Order",
                "route": "/purchase-order-report",
            },
            {
                "key": "purchase_returns",
                "name": "Purchase Return",
                "route": "/purchase-returns",
            },
        ],
    },
    {
        "group": "Finance",
        "children": [
            {"key": "expenses", "name": "Expenses", "route": "/expense-list"},
            {"key": "income", "name": "Income", "route": "/income"},
            {"key": "bank_accounts", "name": "Bank Accounts", "route": "/account-list"},
            {
                "key": "money_transfer",
                "name": "Money Transfer",
                "route": "/money-transfer",
            },
            {
                "key": "balance_sheet",
                "name": "Balance Sheet",
                "route": "/balance-sheet",
            },
            {
                "key": "trial_balance",
                "name": "Trial Balance",
                "route": "/trial-balance",
            },
            {"key": "cash_flow", "name": "Cash Flow", "route": "/cash-flow"},
            {
                "key": "account_statement",
                "name": "Account Statement",
                "route": "/account-statement",
            },
        ],
    },
    {
        "group": "People",
        "children": [
            {"key": "customers", "name": "Customers", "route": "/customers"},
            {"key": "billers", "name": "Billers", "route": "/billers"},
            {"key": "suppliers", "name": "Suppliers", "route": "/suppliers"},
            {"key": "stores", "name": "Stores", "route": "/store-list"},
            {"key": "branches", "name": "Branches", "route": "/branch-list"},
            {"key": "warehouses", "name": "Warehouses", "route": "/warehouse"},
        ],
    },
    {
        "group": "HRM",
        "children": [
            {"key": "employees", "name": "Employees", "route": "/employees-grid"},
            {"key": "departments", "name": "Departments", "route": "/department-grid"},
            {"key": "designations", "name": "Designations", "route": "/designation"},
            {"key": "shifts", "name": "Shifts", "route": "/shift"},
            {
                "key": "attendance",
                "name": "Attendance",
                "route": "/attendance-employee",
            },
            {"key": "leaves", "name": "Leaves", "route": "/leaves-employee"},
            {"key": "holidays", "name": "Holidays", "route": "/holidays"},
            {"key": "payroll", "name": "Payroll", "route": "/payroll-list"},
        ],
    },
    {
        "group": "Reports",
        "children": [
            {"key": "sales_report", "name": "Sales Report", "route": "/sales-report"},
            {
                "key": "purchase_report",
                "name": "Purchase Report",
                "route": "/purchase-report",
            },
            {
                "key": "inventory_report",
                "name": "Inventory Report",
                "route": "/inventory-report",
            },
            {
                "key": "invoice_report",
                "name": "Invoice Report",
                "route": "/invoice-report",
            },
            {
                "key": "supplier_report",
                "name": "Supplier Report",
                "route": "/supplier-report",
            },
            {
                "key": "customer_report",
                "name": "Customer Report",
                "route": "/customer-report",
            },
            {
                "key": "product_report",
                "name": "Product Report",
                "route": "/product-report",
            },
            {
                "key": "expense_report",
                "name": "Expense Report",
                "route": "/expense-report",
            },
            {
                "key": "income_report",
                "name": "Income Report",
                "route": "/income-report",
            },
            {"key": "tax_report", "name": "Tax Report", "route": "/tax-report"},
            {
                "key": "profit_loss",
                "name": "Profit & Loss",
                "route": "/profit-loss-report",
            },
            {
                "key": "annual_report",
                "name": "Annual Report",
                "route": "/annual-report",
            },
        ],
    },
    {
        "group": "User Management",
        "children": [
            {"key": "users", "name": "Users", "route": "/users"},
            {
                "key": "user_management",
                "name": "Delete Account Request",
                "route": "/delete-account",
            },
        ],
    },
    {
        "group": "Billing",
        "children": [
            {"key": "billing", "name": "Billing", "route": "/billing"},
        ],
    },
    {
        "group": "Settings",
        "children": [
            {
                "key": "general_settings",
                "name": "General Settings",
                "route": "/general-settings",
            },
            {
                "key": "custom_store_name",
                "name": "Custom Store Name",
                "route": "/dashboard/settings",
            },
            {
                "key": "custom_logo",
                "name": "Custom Store Logo",
                "route": "/dashboard/settings",
            },
            {
                "key": "custom_theme_color",
                "name": "Custom Brand & Theme Color",
                "route": "/dashboard/settings",
            },
            {
                "key": "pwa_installable",
                "name": "Installable Cross-Platform PWA",
                "route": "/dashboard/storefront/branding",
            },
            {
                "key": "website_settings",
                "name": "Website Settings",
                "route": "/system-settings",
            },
            {
                "key": "app_settings",
                "name": "App Settings",
                "route": "/invoice-settings",
            },
            {
                "key": "system_settings",
                "name": "System Settings",
                "route": "/email-settings",
            },
            {
                "key": "financial_settings",
                "name": "Financial Settings",
                "route": "/payment-gateway-settings",
            },
        ],
    },
    {
        "group": "Administration",
        "children": [
            {"key": "permissions", "name": "Permissions", "route": "/permissions"},
        ],
    },
    {
        "group": "Integrations",
        "children": [
            {
                "key": "integrations",
                "name": "Integrations Hub",
                "route": "/dashboard/integrations",
            },
            {
                "key": "integration_google_oauth",
                "name": "Google OAuth Login",
                "route": "/dashboard/integrations",
            },
            {
                "key": "integration_meta_oauth",
                "name": "Facebook / Meta Login",
                "route": "/dashboard/integrations",
            },
            {
                "key": "integration_gmail_smtp",
                "name": "Gmail SMTP Server",
                "route": "/dashboard/integrations",
            },
            {
                "key": "integration_bkash_personal",
                "name": "bKash Personal Payment",
                "route": "/dashboard/integrations",
            },
            {
                "key": "integration_bkash_merchant",
                "name": "bKash Merchant Payment",
                "route": "/dashboard/integrations",
            },
            {
                "key": "integration_sslcommerz",
                "name": "SSLCommerz Payment Gateway",
                "route": "/dashboard/integrations",
            },
            {
                "key": "integration_stripe",
                "name": "Stripe Payment Gateway",
                "route": "/dashboard/integrations",
            },
            {
                "key": "integration_steadfast",
                "name": "SteadFast Courier",
                "route": "/dashboard/integrations",
            },
            {
                "key": "integration_pathao",
                "name": "Pathao Courier",
                "route": "/dashboard/integrations",
            },
            {
                "key": "integration_meta_suite",
                "name": "Meta Business Suite (All Channels)",
                "route": "/dashboard/meta",
            },
            {
                "key": "integration_facebook_page",
                "name": "Facebook Page",
                "route": "/dashboard/meta/facebook",
            },
            {
                "key": "integration_instagram",
                "name": "Instagram Business",
                "route": "/dashboard/meta/instagram",
            },
            {
                "key": "integration_threads",
                "name": "Threads",
                "route": "/dashboard/meta/threads",
            },
            {
                "key": "integration_whatsapp",
                "name": "WhatsApp Business",
                "route": "/dashboard/meta/whatsapp",
            },
        ],
    },
]

SHARED_FEATURES: list[dict[str, str]] = []

# Feature keys the API actually enforces through HasFeaturePermission /
# HasAnyFeaturePermission. These run through user_can(), so they are gated by BOTH
# the tenant's package (billing entitlement) and the user's role level. Every one of
# them must therefore exist in the top-tier package, or the endpoint 403s for every
# user including the tenant owner.
#
# Kept honest by apps/billing/tests/test_package_feature_invariants.py, which
# introspects both URLconfs and asserts this set matches what views really require.
PACKAGE_GATED_KEYS: frozenset[str] = frozenset(
    {
        "dashboard",
        "pos",
        "pos_orders",
        "products",
        "inventory",
        "warehouses",
        "barcodes",
        "qrcodes",
        "customers",
        "branches",
        "stock_adjustment",
        "stock_transfer",
        "custom_store_name",
        "custom_logo",
        "custom_theme_color",
        "website_settings",
        "storefront",
        "ecommerce_products",
        "ecommerce_orders",
        "ecommerce_customers",
        "ecommerce_cart",
        "ecommerce_checkout",
        "ecommerce_wishlist",
        "ecommerce_reviews",
        # HRM (previously enforced by bare IsAuthenticated only)
        "employees",
        "departments",
        "designations",
        "shifts",
        "attendance",
        "leaves",
        "holidays",
        "payroll",
        # Third-party integrations & plugins (strictly platform-governed)
        "integrations",
        "integration_google_oauth",
        "integration_meta_oauth",
        "integration_gmail_smtp",
        "integration_bkash_personal",
        "integration_bkash_merchant",
        "integration_sslcommerz",
        "integration_stripe",
        "integration_steadfast",
        "integration_pathao",
        "integration_meta_suite",
        "integration_facebook_page",
        "integration_instagram",
        "integration_threads",
        "integration_whatsapp",
    }
)

# Keys enforced by role level only (IsRoleAdmin, CanManageTenantBranding). These
# bypass the package gate and short-circuit for tenant admins, so they do not need
# to appear in any package -- but they must stay grantable in the role catalog.
ROLE_ONLY_KEYS: frozenset[str] = frozenset({"permissions", "general_settings"})

# The complete set of keys a role can be granted that changes API behaviour. The
# role-permission catalog is filtered to these so the UI stops advertising
# fine-grained keys (categories, brands, add_product, ...) that nothing checks.
PERMISSION_KEYS: frozenset[str] = PACKAGE_GATED_KEYS | ROLE_ONLY_KEYS


# Core features that cannot be globally disabled without breaking tenant access.
CORE_LOCKED_FEATURE_KEYS: frozenset[str] = frozenset({"dashboard"})


def default_feature_keys() -> list[str]:
    """Return all tenant feature keys from the canonical registry."""
    keys: list[str] = []
    for group in TENANT_REGISTRY:
        for item in group.get("children", []):
            keys.append(item["key"])
    return keys


TENANT_REGISTRY_BY_KEY: dict[str, dict[str, str | None]] = {
    item["key"]: {
        "key": item["key"],
        "name": item["name"],
        "route": item.get("route"),
        "group": group.get("group", "General"),
    }
    for group in TENANT_REGISTRY
    for item in group.get("children", [])
}


PLATFORM_REGISTRY: list[RegistryItem] = [
    {
        "group": "Platform Overview",
        "children": [
            {
                "key": "platform.dashboard",
                "name": "Dashboard",
                "route": "/vendor-dashboard",
            },
            {"key": "platform.tenants", "name": "Companies", "route": "/companies"},
            {
                "key": "platform.subscriptions",
                "name": "Subscriptions",
                "route": "/subscription",
            },
            {"key": "platform.packages", "name": "Packages", "route": "/packages"},
            {
                "key": "platform.products",
                "name": "Software Products",
                "route": "/software-products",
            },
            {"key": "platform.domain", "name": "Domain", "route": "/domain"},
            {"key": "platform.invoices", "name": "Invoices", "route": "/invoices"},
        ],
    },
    {
        "group": "Platform Admin",
        "children": [
            {
                "key": "platform.platform_users",
                "name": "Platform Team",
                "route": "/platform/team",
            },
            {
                "key": "platform.features",
                "name": "Features",
                "route": "/platform/features",
            },
            {
                "key": "platform.audit_logs",
                "name": "Audit Logs",
                "route": "/platform/audit-logs",
            },
            {
                "key": "platform.settings",
                "name": "Settings",
                "route": "/platform/settings",
            },
            {
                "key": "platform.integrations",
                "name": "Integrations & Plugins",
                "route": "/platform/integrations",
            },
            {
                "key": "platform.billing",
                "name": "Billing",
                "route": "/platform/billing",
            },
        ],
    },
    {
        "group": "Content (CMS)",
        "children": [
            {"key": "platform.pages", "name": "Pages", "route": "/pages"},
            {"key": "platform.blogs", "name": "Blog", "route": "/all-blogs"},
            {"key": "platform.locations", "name": "Location", "route": "/countries"},
            {
                "key": "platform.testimonials",
                "name": "Testimonials",
                "route": "/testimonials",
            },
            {"key": "platform.faq", "name": "FAQ", "route": "/faq"},
        ],
    },
]


def default_platform_feature_keys() -> list[str]:
    """Return all platform feature keys from the canonical registry."""
    keys: list[str] = []
    for group in PLATFORM_REGISTRY:
        for item in group.get("children", []):
            keys.append(item["key"])
    return keys
