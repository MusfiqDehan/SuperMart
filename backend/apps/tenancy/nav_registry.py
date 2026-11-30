"""The canonical navigation tree and route-permission map.

This is the single source of truth for what the web clients may show. It used to
live only in `frontend/src/core/json/siderbar_data.tsx` and
`frontend/src/data/featureRegistry.ts`, so the server could not answer "what may
this user see?" and the client had to re-derive it. That is the origin of every
nav/RBAC drift found in the audit: a `pos:view` user was shown the POS and then
permanently denied by the route guard, the client fallback list was missing 8
package-gated HRM keys, and whole sections were hidden behind a role name rather
than a permission.

`apps/access/services/navigation.py` filters this by `user_can()` and the tenant's
package, so anything the server does not affirm is absent rather than disabled.
"""

from __future__ import annotations

from typing import TypedDict


class NavNode(TypedDict, total=False):
    """A nav section or leaf. Only leaves carry `route` + `feature_key`."""

    label: str
    icon: str
    route: str
    feature_key: str
    required_level: str
    always_visible: bool
    scope: list[str]
    children: list["NavNode"]


class RouteRule(TypedDict):
    feature_key: str
    level: str


def _walk_feature_keys(tree: "list[NavNode]") -> set[str]:
    keys: set[str] = set()
    for section in tree:
        stack = list(section.get("children") or [])
        while stack:
            node = stack.pop()
            if node.get("feature_key"):
                keys.add(node["feature_key"])
            stack.extend(node.get("children") or [])
    return keys


#: The platform (super-admin) console, served on the public schema.
PLATFORM_NAV_TREE: list[NavNode] =[
    {
        'label': 'Overview',
        'scope': [
            'platform',
        ],
        'children': [
            {
                'label': 'Dashboard',
                'icon': 'layout-dashboard',
                'route': '/vendor-dashboard',
                'feature_key': 'platform.dashboard',
                'scope': [
                    'platform',
                ],
            },
        ],
    },
    {
        'label': 'Organizations',
        'scope': [
            'platform',
        ],
        'children': [
            {
                'label': 'Companies',
                'icon': 'building-community',
                'route': '/companies',
                'feature_key': 'platform.tenants',
                'scope': [
                    'platform',
                ],
            },
            {
                'label': 'Domains',
                'icon': 'world',
                'route': '/domain',
                'feature_key': 'platform.domain',
                'scope': [
                    'platform',
                ],
            },
        ],
    },
    {
        'label': 'Billing & plans',
        'scope': [
            'platform',
        ],
        'children': [
            {
                'label': 'Subscriptions',
                'icon': 'credit-card',
                'route': '/subscription',
                'feature_key': 'platform.subscriptions',
                'scope': [
                    'platform',
                ],
            },
            {
                'label': 'Invoices',
                'icon': 'file-invoice',
                'route': '/invoices',
                'feature_key': 'platform.invoices',
                'scope': [
                    'platform',
                ],
            },
            {
                'label': 'Packages',
                'icon': 'package',
                'route': '/packages',
                'feature_key': 'platform.packages',
                'scope': [
                    'platform',
                ],
            },
            {
                'label': 'Software products',
                'icon': 'apps',
                'route': '/software-products',
                'feature_key': 'platform.products',
                'scope': [
                    'platform',
                ],
            },
        ],
    },
    {
        'label': 'Content & localization',
        'scope': [
            'platform',
        ],
        'children': [
            {
                'label': 'Pages',
                'icon': 'page-break',
                'feature_key': 'platform.pages',
                'scope': [
                    'platform',
                ],
                'children': [
                    {
                        'label': 'Pages',
                        'route': '/pages',
                        'feature_key': 'platform.pages',
                        'scope': [
                            'platform',
                        ],
                    },
                ],
            },
            {
                'label': 'Blog',
                'icon': 'wallpaper',
                'feature_key': 'platform.blogs',
                'scope': [
                    'platform',
                ],
                'children': [
                    {
                        'label': 'All Blog',
                        'route': '/all-blog',
                        'feature_key': 'platform.blogs',
                        'scope': [
                            'platform',
                        ],
                    },
                    {
                        'label': 'Blog Tags',
                        'route': '/blog-tag',
                        'feature_key': 'platform.blogs',
                        'scope': [
                            'platform',
                        ],
                    },
                    {
                        'label': 'Categories',
                        'route': '/blog-categories',
                        'feature_key': 'platform.blogs',
                        'scope': [
                            'platform',
                        ],
                    },
                    {
                        'label': 'Blog Comments',
                        'route': '/blog-comments',
                        'feature_key': 'platform.blogs',
                        'scope': [
                            'platform',
                        ],
                    },
                ],
            },
            {
                'label': 'Location',
                'icon': 'map-pin',
                'feature_key': 'platform.locations',
                'scope': [
                    'platform',
                ],
                'children': [
                    {
                        'label': 'Countries',
                        'route': '/countries',
                        'feature_key': 'platform.locations',
                        'scope': [
                            'platform',
                        ],
                    },
                    {
                        'label': 'States',
                        'route': '/states',
                        'feature_key': 'platform.locations',
                        'scope': [
                            'platform',
                        ],
                    },
                    {
                        'label': 'Cities',
                        'route': '/cities',
                        'feature_key': 'platform.locations',
                        'scope': [
                            'platform',
                        ],
                    },
                ],
            },
            {
                'label': 'Testimonials',
                'icon': 'star',
                'route': '/testimonials',
                'feature_key': 'platform.testimonials',
                'scope': [
                    'platform',
                ],
            },
            {
                'label': 'FAQ',
                'icon': 'help-circle',
                'route': '/faq',
                'feature_key': 'platform.faq',
                'scope': [
                    'platform',
                ],
            },
        ],
    },
    {
        'label': 'Platform administration',
        'scope': [
            'platform',
        ],
        'children': [
            {
                'label': 'Settings',
                'icon': 'settings',
                'route': '/platform/settings',
                'feature_key': 'platform.settings',
                'scope': [
                    'platform',
                ],
            },
        ],
    },
]



#: A tenant workspace. Inside a tenant, visibility is decided purely by
#: `feature_key` plus the tenant's package; `scope` records provenance and is not
#: itself an authorization signal.
TENANT_NAV_TREE: list[NavNode] =[
    {
        'label': 'Overview',
        'scope': [
            'owner',
            'manager',
        ],
        'children': [
            {
                'label': 'Admin Dashboard',
                'icon': 'layout-grid',
                'route': '/admin-dashboard',
                'feature_key': 'dashboard',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Sales Dashboard',
                'icon': 'chart-line',
                'route': '/sales-dashboard',
                'feature_key': 'dashboard',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Branch Overview',
                'icon': 'building-store',
                'route': '/dashboard',
                'feature_key': 'dashboard',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
        ],
    },
    {
        'label': 'Sales & promotions',
        'scope': [
            'owner',
            'manager',
        ],
        'children': [
            {
                'label': 'Sales',
                'icon': 'layout-grid',
                'scope': [
                    'owner',
                    'manager',
                ],
                'children': [
                    {
                        'label': 'Online Orders',
                        'route': '/online-orders',
                        'feature_key': 'online_orders',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'POS Orders',
                        'route': '/pos-orders',
                        'feature_key': 'pos_orders',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                ],
            },
            {
                'label': 'Invoices',
                'icon': 'file-invoice',
                'route': '/invoice',
                'feature_key': 'invoices',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Sales Return',
                'icon': 'receipt-refund',
                'route': '/sales-returns',
                'feature_key': 'sales_returns',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Quotation',
                'icon': 'files',
                'route': '/quotation-list',
                'feature_key': 'quotations',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'POS',
                'icon': 'device-laptop',
                'route': '/pos',
                'feature_key': 'pos',
                'required_level': 'edit',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Billers',
                'icon': 'user-up',
                'route': '/billers',
                'feature_key': 'billers',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Promotions',
                'icon': 'discount',
                'scope': [
                    'owner',
                    'manager',
                ],
                'children': [
                    {
                        'label': 'Coupons',
                        'icon': 'ticket',
                        'route': '/coupons',
                        'feature_key': 'coupons',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Gift Cards',
                        'icon': 'cards',
                        'route': '/gift-cards',
                        'feature_key': 'gift_cards',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Discount',
                        'icon': 'file-percent',
                        'feature_key': 'discounts',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                        'children': [
                            {
                                'label': 'Discount Plan',
                                'route': '/discount-plan',
                                'feature_key': 'discounts',
                                'scope': [
                                    'owner',
                                    'manager',
                                ],
                            },
                            {
                                'label': 'Discount',
                                'route': '/discount',
                                'feature_key': 'discounts',
                                'scope': [
                                    'owner',
                                    'manager',
                                ],
                            },
                        ],
                    },
                ],
            },
        ],
    },
    {
        'label': 'Inventory',
        'scope': [
            'owner',
            'manager',
        ],
        'children': [
            {
                'label': 'Products',
                'icon': 'box',
                'route': '/product-list',
                'feature_key': 'products',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Create Product',
                'icon': 'table-plus',
                'route': '/add-product',
                'feature_key': 'add_product',
                'required_level': 'edit',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Stock control',
                'icon': 'stack',
                'scope': [
                    'owner',
                    'manager',
                ],
                'children': [
                    {
                        'label': 'Manage Stock',
                        'icon': 'stack-3',
                        'route': '/manage-stocks',
                        'feature_key': 'manage_stocks',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Stock Adjustment',
                        'icon': 'stairs-up',
                        'route': '/stock-adjustment',
                        'feature_key': 'stock_adjustment',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Stock Transfer',
                        'icon': 'stack-pop',
                        'route': '/stock-transfer',
                        'feature_key': 'stock_transfer',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                ],
            },
            {
                'label': 'Product setup',
                'icon': 'adjustments',
                'scope': [
                    'owner',
                    'manager',
                ],
                'children': [
                    {
                        'label': 'Category',
                        'icon': 'list-details',
                        'route': '/category-list',
                        'feature_key': 'categories',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Sub Category',
                        'icon': 'carousel-vertical',
                        'route': '/sub-categories',
                        'feature_key': 'sub_categories',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Brands',
                        'icon': 'triangles',
                        'route': '/brand-list',
                        'feature_key': 'brands',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Units',
                        'icon': 'brand-unity',
                        'route': '/units',
                        'feature_key': 'units',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Variant Attributes',
                        'icon': 'checklist',
                        'route': '/variant-attributes',
                        'feature_key': 'variant_attributes',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Warranties',
                        'icon': 'certificate',
                        'route': '/warranty',
                        'feature_key': 'warranties',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                ],
            },
            {
                'label': 'Stock alerts',
                'icon': 'alert-triangle',
                'scope': [
                    'owner',
                    'manager',
                ],
                'children': [
                    {
                        'label': 'Expired Products',
                        'icon': 'progress-alert',
                        'route': '/expired-products',
                        'feature_key': 'products',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Low Stocks',
                        'icon': 'trending-up-2',
                        'route': '/low-stocks',
                        'feature_key': 'inventory',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                ],
            },
            {
                'label': 'Labels & codes',
                'icon': 'barcode',
                'scope': [
                    'owner',
                    'manager',
                ],
                'children': [
                    {
                        'label': 'Print Barcode',
                        'icon': 'barcode',
                        'route': '/barcode',
                        'feature_key': 'barcodes',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Print QR Code',
                        'icon': 'qrcode',
                        'route': '/qrcode',
                        'feature_key': 'qrcodes',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                ],
            },
            {
                'label': 'Warehouses',
                'icon': 'archive',
                'route': '/warehouse',
                'feature_key': 'warehouses',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
        ],
    },
    {
        'label': 'Ecommerce',
        'scope': [
            'owner',
            'manager',
        ],
        'children': [
            {
                'label': 'Products',
                'icon': 'shopping-bag',
                'route': '/products',
                'feature_key': 'ecommerce_products',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Orders',
                'icon': 'truck-delivery',
                'route': '/orders',
                'feature_key': 'ecommerce_orders',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Customers',
                'icon': 'users',
                'route': '/customers',
                'feature_key': 'ecommerce_customers',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Cart',
                'icon': 'shopping-cart',
                'route': '/cart',
                'feature_key': 'ecommerce_cart',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Checkout',
                'icon': 'credit-card',
                'route': '/checkout',
                'feature_key': 'ecommerce_checkout',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Wishlist',
                'icon': 'heart',
                'route': '/wishlist',
                'feature_key': 'ecommerce_wishlist',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Reviews',
                'icon': 'star',
                'route': '/reviews',
                'feature_key': 'ecommerce_reviews',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
        ],
    },
    {
        'label': 'Purchasing',
        'scope': [
            'owner',
            'manager',
        ],
        'children': [
            {
                'label': 'Purchases',
                'icon': 'shopping-bag',
                'route': '/purchase-list',
                'feature_key': 'purchases',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Purchase Order',
                'icon': 'file-unknown',
                'route': '/purchase-order-report',
                'feature_key': 'purchase_orders',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Purchase Return',
                'icon': 'file-upload',
                'route': '/purchase-returns',
                'feature_key': 'purchase_returns',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Suppliers',
                'icon': 'user-dollar',
                'route': '/suppliers',
                'feature_key': 'suppliers',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
        ],
    },
    {
        'label': 'Finance & accounting',
        'children': [
            {
                'label': 'Expenses',
                'icon': 'file-stack',
                'feature_key': 'expenses',
                'children': [
                    {
                        'label': 'Expenses',
                        'route': '/expense-list',
                        'feature_key': 'expenses',
                    },
                    {
                        'label': 'Expense Category',
                        'route': '/expense-category',
                        'feature_key': 'expenses',
                    },
                ],
            },
            {
                'label': 'Income',
                'icon': 'file-pencil',
                'feature_key': 'income',
                'children': [
                    {
                        'label': 'Income',
                        'route': '/income',
                        'feature_key': 'income',
                    },
                    {
                        'label': 'Income Category',
                        'route': '/income-category',
                        'feature_key': 'income',
                    },
                ],
            },
            {
                'label': 'Bank Accounts',
                'icon': 'building-bank',
                'route': '/account-list',
                'feature_key': 'bank_accounts',
            },
            {
                'label': 'Money Transfer',
                'icon': 'moneybag',
                'route': '/money-transfer',
                'feature_key': 'money_transfer',
            },
            {
                'label': 'Balance Sheet',
                'icon': 'report-money',
                'route': '/balance-sheet',
                'feature_key': 'balance_sheet',
            },
            {
                'label': 'Trial Balance',
                'icon': 'alert-circle',
                'route': '/trial-balance',
                'feature_key': 'trial_balance',
            },
            {
                'label': 'Cash Flow',
                'icon': 'zoom-money',
                'route': '/cash-flow',
                'feature_key': 'cash_flow',
            },
            {
                'label': 'Account Statement',
                'icon': 'file-infinity',
                'route': '/account-statement',
                'feature_key': 'account_statement',
            },
        ],
    },
    {
        'label': 'Team & payroll',
        'scope': [
            'owner',
            'manager',
        ],
        'children': [
            {
                'label': 'Employees',
                'icon': 'user',
                'route': '/employees-grid',
                'feature_key': 'employees',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Departments',
                'icon': 'compass',
                'route': '/department-grid',
                'feature_key': 'departments',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Designations',
                'icon': 'git-merge',
                'route': '/designation',
                'feature_key': 'designations',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Shifts',
                'icon': 'arrows-shuffle',
                'route': '/shift',
                'feature_key': 'shifts',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Attendance',
                'icon': 'user-cog',
                'feature_key': 'attendance',
                'scope': [
                    'owner',
                    'manager',
                ],
                'children': [
                    {
                        'label': 'Employee',
                        'route': '/attendance-employee',
                        'feature_key': 'attendance',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Admin',
                        'route': '/attendance-admin',
                        'feature_key': 'attendance',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                ],
            },
            {
                'label': 'Leaves',
                'icon': 'calendar',
                'feature_key': 'leaves',
                'scope': [
                    'owner',
                    'manager',
                ],
                'children': [
                    {
                        'label': 'Employee Leaves',
                        'route': '/leaves-employee',
                        'feature_key': 'leaves',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Admin Leaves',
                        'route': '/leaves-admin',
                        'feature_key': 'leaves',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Leave Types',
                        'route': '/leave-types',
                        'feature_key': 'leaves',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                ],
            },
            {
                'label': 'Holidays',
                'icon': 'calendar-share',
                'route': '/holidays',
                'feature_key': 'holidays',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Payroll',
                'icon': 'file-dollar',
                'feature_key': 'payroll',
                'scope': [
                    'owner',
                    'manager',
                ],
                'children': [
                    {
                        'label': 'Employee Salary',
                        'route': '/employee-salary',
                        'feature_key': 'payroll',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Payslip',
                        'route': '/payslip',
                        'feature_key': 'payroll',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                ],
            },
        ],
    },
    {
        'label': 'Reports & insights',
        'scope': [
            'owner',
            'manager',
        ],
        'children': [
            {
                'label': 'Sales Report',
                'icon': 'chart-bar',
                'feature_key': 'sales_report',
                'scope': [
                    'owner',
                    'manager',
                ],
                'children': [
                    {
                        'label': 'Sales Report',
                        'route': '/sales-report',
                        'feature_key': 'sales_report',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Best Seller',
                        'route': '/best-seller',
                        'feature_key': 'sales_report',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                ],
            },
            {
                'label': 'Purchase Report',
                'icon': 'chart-pie-2',
                'route': '/purchase-report',
                'feature_key': 'purchase_report',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Inventory Report',
                'icon': 'triangle-inverted',
                'feature_key': 'inventory_report',
                'scope': [
                    'owner',
                    'manager',
                ],
                'children': [
                    {
                        'label': 'Inventory Report',
                        'route': '/inventory-report',
                        'feature_key': 'inventory_report',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Stock History',
                        'route': '/stock-history',
                        'feature_key': 'inventory_report',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Sold Stock',
                        'route': '/sold-stock',
                        'feature_key': 'inventory_report',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                ],
            },
            {
                'label': 'Invoice Report',
                'icon': 'businessplan',
                'route': '/invoice-report',
                'feature_key': 'invoice_report',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Supplier Report',
                'icon': 'user-star',
                'feature_key': 'supplier_report',
                'scope': [
                    'owner',
                    'manager',
                ],
                'children': [
                    {
                        'label': 'Supplier Report',
                        'route': '/supplier-report',
                        'feature_key': 'supplier_report',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Supplier Due Report',
                        'route': '/supplier-due-report',
                        'feature_key': 'supplier_report',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                ],
            },
            {
                'label': 'Customer Report',
                'icon': 'report',
                'feature_key': 'customer_report',
                'scope': [
                    'owner',
                    'manager',
                ],
                'children': [
                    {
                        'label': 'Customer Report',
                        'route': '/customer-report',
                        'feature_key': 'customer_report',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Customer Due Report',
                        'route': '/customer-due-report',
                        'feature_key': 'customer_report',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                ],
            },
            {
                'label': 'Product Report',
                'icon': 'report-analytics',
                'feature_key': 'product_report',
                'scope': [
                    'owner',
                    'manager',
                ],
                'children': [
                    {
                        'label': 'Product Report',
                        'route': '/product-report',
                        'feature_key': 'product_report',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Product Expiry Report',
                        'route': '/product-expiry-report',
                        'feature_key': 'product_report',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Product Quantity Alert',
                        'route': '/product-quantity-report',
                        'feature_key': 'product_report',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                ],
            },
            {
                'label': 'Expense Report',
                'icon': 'file-vector',
                'route': '/expense-report',
                'feature_key': 'expense_report',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Income Report',
                'icon': 'chart-ppf',
                'route': '/income-report',
                'feature_key': 'income_report',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Tax Report',
                'icon': 'chart-dots-2',
                'route': '/tax-report',
                'feature_key': 'tax_report',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Profit & Loss',
                'icon': 'chart-donut',
                'route': '/profit-loss-report',
                'feature_key': 'profit_loss',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Annual Report',
                'icon': 'report-search',
                'route': '/annual-report',
                'feature_key': 'annual_report',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
        ],
    },
    {
        'label': 'Administration',
        'scope': [
            'owner',
            'manager',
        ],
        'children': [
            {
                'label': 'Branches',
                'icon': 'home-bolt',
                'route': '/branch-list',
                'feature_key': 'branches',
                'scope': [
                    'owner',
                    'manager',
                ],
            },
            {
                'label': 'Users & access',
                'icon': 'shield-lock',
                'scope': [
                    'owner',
                    'manager',
                ],
                'children': [
                    {
                        'label': 'Users',
                        'icon': 'shield-up',
                        'route': '/users',
                        'feature_key': 'users',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Roles & Permissions',
                        'icon': 'jump-rope',
                        'route': '/roles-permissions',
                        'feature_key': 'permissions',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                    {
                        'label': 'Delete Account Request',
                        'icon': 'trash-x',
                        'route': '/delete-account',
                        'feature_key': 'user_management',
                        'scope': [
                            'owner',
                            'manager',
                        ],
                    },
                ],
            },
        ],
    },
    {
        'label': 'Settings',
        'children': [
            {
                'label': 'General Settings',
                'icon': 'settings',
                'feature_key': 'general_settings',
                'children': [
                    {
                        'label': 'Profile',
                        'route': '/general-settings',
                        'feature_key': 'general_settings',
                    },
                    {
                        'label': 'Security',
                        'route': '/security-settings',
                        'feature_key': 'general_settings',
                    },
                    {
                        'label': 'Notifications',
                        'route': '/notification',
                        'feature_key': 'general_settings',
                    },
                    {
                        'label': 'Connected Apps',
                        'route': '/connected-apps',
                        'feature_key': 'general_settings',
                    },
                ],
            },
            {
                'label': 'Website Settings',
                'icon': 'world',
                'feature_key': 'website_settings',
                'children': [
                    {
                        'label': 'System Settings',
                        'route': '/system-settings',
                        'feature_key': 'website_settings',
                    },
                    {
                        'label': 'Company Settings',
                        'route': '/company-settings',
                        'feature_key': 'website_settings',
                    },
                    {
                        'label': 'Localization',
                        'route': '/localization-settings',
                        'feature_key': 'website_settings',
                    },
                    {
                        'label': 'Prefixes',
                        'route': '/prefixes',
                        'feature_key': 'website_settings',
                    },
                    {
                        'label': 'Preference',
                        'route': '/preference',
                        'feature_key': 'website_settings',
                    },
                    {
                        'label': 'Appearance',
                        'route': '/appearance',
                        'feature_key': 'website_settings',
                    },
                    {
                        'label': 'Social Authentication',
                        'route': '/social-authentication',
                        'feature_key': 'website_settings',
                    },
                    {
                        'label': 'Language',
                        'route': '/language-settings',
                        'feature_key': 'website_settings',
                    },
                ],
            },
            {
                'label': 'App Settings',
                'icon': 'device-mobile',
                'feature_key': 'app_settings',
                'children': [
                    {
                        'label': 'Invoice',
                        'feature_key': 'app_settings',
                        'children': [
                            {
                                'label': 'Invoice Settings',
                                'route': '/invoice-settings',
                                'feature_key': 'app_settings',
                            },
                            {
                                'label': 'Invoice Template',
                                'route': '/invoice-template',
                                'feature_key': 'app_settings',
                            },
                        ],
                    },
                    {
                        'label': 'Printer',
                        'route': '/printer-settings',
                        'feature_key': 'app_settings',
                    },
                    {
                        'label': 'POS',
                        'route': '/pos-settings',
                        'feature_key': 'pos',
                    },
                    {
                        'label': 'Custom Fields',
                        'route': '/custom-fields',
                        'feature_key': 'app_settings',
                    },
                ],
            },
            {
                'label': 'System Settings',
                'icon': 'device-desktop',
                'feature_key': 'system_settings',
                'children': [
                    {
                        'label': 'Email',
                        'feature_key': 'system_settings',
                        'children': [
                            {
                                'label': 'Email Settings',
                                'route': '/email-settings',
                                'feature_key': 'system_settings',
                            },
                            {
                                'label': 'Email Template',
                                'route': '/email-templates',
                                'feature_key': 'system_settings',
                            },
                        ],
                    },
                    {
                        'label': 'SMS Gateways',
                        'feature_key': 'system_settings',
                        'children': [
                            {
                                'label': 'SMS Settings',
                                'route': '/sms-gateway',
                                'feature_key': 'system_settings',
                            },
                            {
                                'label': 'SMS Template',
                                'route': '/sms-templates',
                                'feature_key': 'system_settings',
                            },
                        ],
                    },
                    {
                        'label': 'OTP',
                        'route': '/otp-settings',
                        'feature_key': 'system_settings',
                    },
                    {
                        'label': 'GDPR Cookies',
                        'route': '/gdpr-settings',
                        'feature_key': 'system_settings',
                    },
                ],
            },
            {
                'label': 'Financial Settings',
                'icon': 'settings-dollar',
                'feature_key': 'financial_settings',
                'children': [
                    {
                        'label': 'Payment Gateway',
                        'route': '/payment-gateway-settings',
                        'feature_key': 'financial_settings',
                    },
                    {
                        'label': 'Bank Accounts',
                        'route': '/bank-settings-grid',
                        'feature_key': 'financial_settings',
                    },
                    {
                        'label': 'Tax Rates',
                        'route': '/tax-rates',
                        'feature_key': 'financial_settings',
                    },
                    {
                        'label': 'Currencies',
                        'route': '/currency-settings',
                        'feature_key': 'financial_settings',
                    },
                ],
            },
            {
                'label': 'Other Settings',
                'icon': 'settings-2',
                'feature_key': 'general_settings',
                'children': [
                    {
                        'label': 'Storage',
                        'route': '/storage-settings',
                        'feature_key': 'general_settings',
                    },
                    {
                        'label': 'Ban IP Address',
                        'route': '/ban-ip-address',
                        'feature_key': 'general_settings',
                    },
                ],
            },
        ],
    },
    {
        'label': 'Account',
        'scope': [
            'platform',
            'owner',
            'manager',
        ],
        'children': [
            {
                'label': 'My profile',
                'icon': 'user-circle',
                'route': '/profile',
                'always_visible': True,
                'scope': [
                    'platform',
                    'owner',
                    'manager',
                ],
            },
        ],
    },
]



#: Every guarded path, including detail and edit routes that are not nav items.
#: The client route guard is synchronous, so it hydrates this map once rather than
#: awaiting per navigation, and fails closed while it loads.
PLATFORM_ROUTE_RULES: dict[str, RouteRule] ={
    '/vendor-dashboard': {
        'feature_key': 'platform.dashboard',
        'level': 'view',
    },
    '/companies': {
        'feature_key': 'platform.tenants',
        'level': 'view',
    },
    '/subscription': {
        'feature_key': 'platform.subscriptions',
        'level': 'view',
    },
    '/packages': {
        'feature_key': 'platform.packages',
        'level': 'view',
    },
    '/software-products': {
        'feature_key': 'platform.products',
        'level': 'view',
    },
    '/domain': {
        'feature_key': 'platform.domain',
        'level': 'view',
    },
    '/invoices': {
        'feature_key': 'platform.invoices',
        'level': 'view',
    },
    '/platform/settings': {
        'feature_key': 'platform.settings',
        'level': 'view',
    },
    '/pages': {
        'feature_key': 'platform.pages',
        'level': 'view',
    },
    '/all-blog': {
        'feature_key': 'platform.blogs',
        'level': 'view',
    },
    '/blog-tag': {
        'feature_key': 'platform.blogs',
        'level': 'view',
    },
    '/blog-categories': {
        'feature_key': 'platform.blogs',
        'level': 'view',
    },
    '/blog-comments': {
        'feature_key': 'platform.blogs',
        'level': 'view',
    },
    '/blog-details': {
        'feature_key': 'platform.blogs',
        'level': 'view',
    },
    '/countries': {
        'feature_key': 'platform.locations',
        'level': 'view',
    },
    '/states': {
        'feature_key': 'platform.locations',
        'level': 'view',
    },
    '/cities': {
        'feature_key': 'platform.locations',
        'level': 'view',
    },
    '/testimonials': {
        'feature_key': 'platform.testimonials',
        'level': 'view',
    },
    '/faq': {
        'feature_key': 'platform.faq',
        'level': 'view',
    },
}



TENANT_ROUTE_RULES: dict[str, RouteRule] ={
    '/admin-dashboard': {
        'feature_key': 'dashboard',
        'level': 'view',
    },
    '/sales-dashboard': {
        'feature_key': 'dashboard',
        'level': 'view',
    },
    '/dashboard': {
        'feature_key': 'dashboard',
        'level': 'view',
    },
    '/pos': {
        'feature_key': 'pos',
        'level': 'edit',
    },
    '/pos-2': {
        'feature_key': 'pos',
        'level': 'edit',
    },
    '/orders': {
        'feature_key': 'ecommerce_orders',
        'level': 'view',
    },
    '/products': {
        'feature_key': 'ecommerce_products',
        'level': 'view',
    },
    '/cart': {
        'feature_key': 'ecommerce_cart',
        'level': 'view',
    },
    '/checkout': {
        'feature_key': 'ecommerce_checkout',
        'level': 'view',
    },
    '/wishlist': {
        'feature_key': 'ecommerce_wishlist',
        'level': 'view',
    },
    '/reviews': {
        'feature_key': 'ecommerce_reviews',
        'level': 'view',
    },
    '/product-list': {
        'feature_key': 'products',
        'level': 'view',
    },
    '/product-details': {
        'feature_key': 'products',
        'level': 'view',
    },
    '/edit-product': {
        'feature_key': 'products',
        'level': 'edit',
    },
    '/add-product': {
        'feature_key': 'add_product',
        'level': 'edit',
    },
    '/expired-products': {
        'feature_key': 'products',
        'level': 'view',
    },
    '/low-stocks': {
        'feature_key': 'inventory',
        'level': 'view',
    },
    '/category-list': {
        'feature_key': 'categories',
        'level': 'view',
    },
    '/sub-categories': {
        'feature_key': 'sub_categories',
        'level': 'view',
    },
    '/brand-list': {
        'feature_key': 'brands',
        'level': 'view',
    },
    '/units': {
        'feature_key': 'units',
        'level': 'view',
    },
    '/variant-attributes': {
        'feature_key': 'variant_attributes',
        'level': 'view',
    },
    '/warranty': {
        'feature_key': 'warranties',
        'level': 'view',
    },
    '/barcode': {
        'feature_key': 'barcodes',
        'level': 'view',
    },
    '/qrcode': {
        'feature_key': 'qrcodes',
        'level': 'view',
    },
    '/manage-stocks': {
        'feature_key': 'manage_stocks',
        'level': 'view',
    },
    '/stock-adjustment': {
        'feature_key': 'stock_adjustment',
        'level': 'view',
    },
    '/stock-transfer': {
        'feature_key': 'stock_transfer',
        'level': 'view',
    },
    '/online-orders': {
        'feature_key': 'online_orders',
        'level': 'view',
    },
    '/pos-orders': {
        'feature_key': 'pos_orders',
        'level': 'view',
    },
    '/invoice': {
        'feature_key': 'invoices',
        'level': 'view',
    },
    '/invoice-details': {
        'feature_key': 'invoices',
        'level': 'view',
    },
    '/sales-returns': {
        'feature_key': 'sales_returns',
        'level': 'view',
    },
    '/quotation-list': {
        'feature_key': 'quotations',
        'level': 'view',
    },
    '/coupons': {
        'feature_key': 'coupons',
        'level': 'view',
    },
    '/gift-cards': {
        'feature_key': 'gift_cards',
        'level': 'view',
    },
    '/discount': {
        'feature_key': 'discounts',
        'level': 'view',
    },
    '/discount-plan': {
        'feature_key': 'discounts',
        'level': 'view',
    },
    '/purchase-list': {
        'feature_key': 'purchases',
        'level': 'view',
    },
    '/purchase-order-report': {
        'feature_key': 'purchase_orders',
        'level': 'view',
    },
    '/purchase-returns': {
        'feature_key': 'purchase_returns',
        'level': 'view',
    },
    '/expense-list': {
        'feature_key': 'expenses',
        'level': 'view',
    },
    '/expense-category': {
        'feature_key': 'expenses',
        'level': 'view',
    },
    '/income': {
        'feature_key': 'income',
        'level': 'view',
    },
    '/income-category': {
        'feature_key': 'income',
        'level': 'view',
    },
    '/account-list': {
        'feature_key': 'bank_accounts',
        'level': 'view',
    },
    '/money-transfer': {
        'feature_key': 'money_transfer',
        'level': 'view',
    },
    '/balance-sheet': {
        'feature_key': 'balance_sheet',
        'level': 'view',
    },
    '/trial-balance': {
        'feature_key': 'trial_balance',
        'level': 'view',
    },
    '/cash-flow': {
        'feature_key': 'cash_flow',
        'level': 'view',
    },
    '/account-statement': {
        'feature_key': 'account_statement',
        'level': 'view',
    },
    '/customers': {
        'feature_key': 'ecommerce_customers',
        'level': 'view',
    },
    '/billers': {
        'feature_key': 'billers',
        'level': 'view',
    },
    '/suppliers': {
        'feature_key': 'suppliers',
        'level': 'view',
    },
    '/branch-list': {
        'feature_key': 'branches',
        'level': 'view',
    },
    '/warehouse': {
        'feature_key': 'warehouses',
        'level': 'view',
    },
    '/employees-grid': {
        'feature_key': 'employees',
        'level': 'view',
    },
    '/employees-list': {
        'feature_key': 'employees',
        'level': 'view',
    },
    '/add-employee': {
        'feature_key': 'employees',
        'level': 'edit',
    },
    '/edit-employee': {
        'feature_key': 'employees',
        'level': 'edit',
    },
    '/employee-details': {
        'feature_key': 'employees',
        'level': 'view',
    },
    '/department-grid': {
        'feature_key': 'departments',
        'level': 'view',
    },
    '/department-list': {
        'feature_key': 'departments',
        'level': 'view',
    },
    '/designation': {
        'feature_key': 'designations',
        'level': 'view',
    },
    '/shift': {
        'feature_key': 'shifts',
        'level': 'view',
    },
    '/attendance-employee': {
        'feature_key': 'attendance',
        'level': 'view',
    },
    '/attendance-admin': {
        'feature_key': 'attendance',
        'level': 'view',
    },
    '/leaves-employee': {
        'feature_key': 'leaves',
        'level': 'view',
    },
    '/leaves-admin': {
        'feature_key': 'leaves',
        'level': 'view',
    },
    '/leave-types': {
        'feature_key': 'leaves',
        'level': 'view',
    },
    '/holidays': {
        'feature_key': 'holidays',
        'level': 'view',
    },
    '/employee-salary': {
        'feature_key': 'payroll',
        'level': 'view',
    },
    '/payslip': {
        'feature_key': 'payroll',
        'level': 'view',
    },
    '/sales-report': {
        'feature_key': 'sales_report',
        'level': 'view',
    },
    '/best-seller': {
        'feature_key': 'sales_report',
        'level': 'view',
    },
    '/purchase-report': {
        'feature_key': 'purchase_report',
        'level': 'view',
    },
    '/inventory-report': {
        'feature_key': 'inventory_report',
        'level': 'view',
    },
    '/stock-history': {
        'feature_key': 'inventory_report',
        'level': 'view',
    },
    '/sold-stock': {
        'feature_key': 'inventory_report',
        'level': 'view',
    },
    '/invoice-report': {
        'feature_key': 'invoice_report',
        'level': 'view',
    },
    '/supplier-report': {
        'feature_key': 'supplier_report',
        'level': 'view',
    },
    '/supplier-due-report': {
        'feature_key': 'supplier_report',
        'level': 'view',
    },
    '/customer-report': {
        'feature_key': 'customer_report',
        'level': 'view',
    },
    '/customer-due-report': {
        'feature_key': 'customer_report',
        'level': 'view',
    },
    '/product-report': {
        'feature_key': 'product_report',
        'level': 'view',
    },
    '/product-expiry-report': {
        'feature_key': 'product_report',
        'level': 'view',
    },
    '/product-quantity-report': {
        'feature_key': 'product_report',
        'level': 'view',
    },
    '/expense-report': {
        'feature_key': 'expense_report',
        'level': 'view',
    },
    '/income-report': {
        'feature_key': 'income_report',
        'level': 'view',
    },
    '/tax-report': {
        'feature_key': 'tax_report',
        'level': 'view',
    },
    '/profit-loss-report': {
        'feature_key': 'profit_loss',
        'level': 'view',
    },
    '/annual-report': {
        'feature_key': 'annual_report',
        'level': 'view',
    },
    '/users': {
        'feature_key': 'users',
        'level': 'view',
    },
    '/roles-permissions': {
        'feature_key': 'permissions',
        'level': 'view',
    },
    '/permissions': {
        'feature_key': 'permissions',
        'level': 'view',
    },
    '/delete-account': {
        'feature_key': 'user_management',
        'level': 'view',
    },
    '/general-settings': {
        'feature_key': 'general_settings',
        'level': 'view',
    },
    '/security-settings': {
        'feature_key': 'general_settings',
        'level': 'view',
    },
    '/notification': {
        'feature_key': 'general_settings',
        'level': 'view',
    },
    '/connected-apps': {
        'feature_key': 'general_settings',
        'level': 'view',
    },
    '/system-settings': {
        'feature_key': 'website_settings',
        'level': 'view',
    },
    '/company-settings': {
        'feature_key': 'website_settings',
        'level': 'view',
    },
    '/localization-settings': {
        'feature_key': 'website_settings',
        'level': 'view',
    },
    '/prefixes': {
        'feature_key': 'website_settings',
        'level': 'view',
    },
    '/preference': {
        'feature_key': 'website_settings',
        'level': 'view',
    },
    '/appearance': {
        'feature_key': 'website_settings',
        'level': 'view',
    },
    '/social-authentication': {
        'feature_key': 'website_settings',
        'level': 'view',
    },
    '/language-settings': {
        'feature_key': 'website_settings',
        'level': 'view',
    },
    '/invoice-settings': {
        'feature_key': 'app_settings',
        'level': 'view',
    },
    '/invoice-template': {
        'feature_key': 'app_settings',
        'level': 'view',
    },
    '/printer-settings': {
        'feature_key': 'app_settings',
        'level': 'view',
    },
    '/pos-settings': {
        'feature_key': 'pos',
        'level': 'view',
    },
    '/custom-fields': {
        'feature_key': 'app_settings',
        'level': 'view',
    },
    '/email-settings': {
        'feature_key': 'system_settings',
        'level': 'view',
    },
    '/email-templates': {
        'feature_key': 'system_settings',
        'level': 'view',
    },
    '/sms-gateway': {
        'feature_key': 'system_settings',
        'level': 'view',
    },
    '/sms-settings': {
        'feature_key': 'system_settings',
        'level': 'view',
    },
    '/sms-templates': {
        'feature_key': 'system_settings',
        'level': 'view',
    },
    '/otp-settings': {
        'feature_key': 'system_settings',
        'level': 'view',
    },
    '/gdpr-settings': {
        'feature_key': 'system_settings',
        'level': 'view',
    },
    '/payment-gateway-settings': {
        'feature_key': 'financial_settings',
        'level': 'view',
    },
    '/signatures': {
        'feature_key': 'general_settings',
        'level': 'view',
    },
    '/sales-tax': {
        'feature_key': 'tax_report',
        'level': 'view',
    },
    '/bank-settings-grid': {
        'feature_key': 'financial_settings',
        'level': 'view',
    },
    '/bank-settings-list': {
        'feature_key': 'financial_settings',
        'level': 'view',
    },
    '/tax-rates': {
        'feature_key': 'financial_settings',
        'level': 'view',
    },
    '/currency-settings': {
        'feature_key': 'financial_settings',
        'level': 'view',
    },
    '/storage-settings': {
        'feature_key': 'general_settings',
        'level': 'view',
    },
    '/ban-ip-address': {
        'feature_key': 'general_settings',
        'level': 'view',
    },
}




def all_platform_feature_keys() -> set[str]:
    """Feature keys referenced by the platform nav tree and route rules."""
    return _walk_feature_keys(PLATFORM_NAV_TREE) | {
        r["feature_key"] for r in PLATFORM_ROUTE_RULES.values()
    }


def all_tenant_feature_keys() -> set[str]:
    """Feature keys referenced by the tenant nav tree and route rules."""
    return _walk_feature_keys(TENANT_NAV_TREE) | {
        r["feature_key"] for r in TENANT_ROUTE_RULES.values()
    }
