"""Canonical third-party plugin & integration catalog."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from apps.access.permissions import HasFeaturePermission

CATEGORY_AUTH = "auth"
CATEGORY_EMAIL = "email"
CATEGORY_PAYMENT = "payment"
CATEGORY_COURIER = "courier"
CATEGORY_SOCIAL = "social"

PLUGIN_CATEGORIES: list[dict[str, str]] = [
    {"slug": CATEGORY_AUTH, "name": "Authentication"},
    {"slug": CATEGORY_EMAIL, "name": "Email & SMTP"},
    {"slug": CATEGORY_PAYMENT, "name": "Payment Gateways"},
    {"slug": CATEGORY_COURIER, "name": "Couriers & Logistics"},
    {"slug": CATEGORY_SOCIAL, "name": "Social & Messaging"},
]

SLUG_GOOGLE_OAUTH = "google_oauth"
SLUG_META_OAUTH = "meta_oauth"
SLUG_GMAIL_SMTP = "gmail_smtp"
SLUG_BKASH_PERSONAL = "bkash_personal"
SLUG_BKASH_MERCHANT = "bkash_merchant"
SLUG_SSLCOMMERZ = "sslcommerz"
SLUG_STRIPE = "stripe"
SLUG_STEADFAST = "steadfast_courier"
SLUG_PATHAO = "pathao_courier"
SLUG_META_SUITE = "meta_suite"
SLUG_FACEBOOK_PAGE = "facebook_page"
SLUG_INSTAGRAM = "instagram"
SLUG_THREADS = "threads"
SLUG_WHATSAPP = "whatsapp"

META_CHILD_SLUGS: tuple[str, ...] = (
    SLUG_FACEBOOK_PAGE,
    SLUG_INSTAGRAM,
    SLUG_THREADS,
    SLUG_WHATSAPP,
)


@dataclass(frozen=True)
class FieldSpec:
    key: str
    label: str
    field_type: str = "text"  # text | password | email | boolean | number | select | textarea
    secret: bool = False
    required: bool = False
    default: Any = None
    placeholder: str = ""
    help_text: str = ""
    options: tuple[dict[str, str], ...] = ()

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "key": self.key,
            "label": self.label,
            "field_type": self.field_type,
            "secret": self.secret,
            "required": self.required,
            "placeholder": self.placeholder,
            "help_text": self.help_text,
        }
        if self.default is not None:
            data["default"] = self.default
        if self.options:
            data["options"] = list(self.options)
        return data


@dataclass(frozen=True)
class PluginDefinition:
    slug: str
    name: str
    category: str
    feature_key: str
    short_description: str
    description: str
    parent_feature_key: str = ""
    supports_platform_config: bool = False
    supports_tenant_config: bool = True
    supports_sandbox: bool = False
    supports_webhook: bool = False
    supports_qr_upload: bool = False
    sort_order: int = 0
    platform_fields: tuple[FieldSpec, ...] = field(default_factory=tuple)
    tenant_fields: tuple[FieldSpec, ...] = field(default_factory=tuple)
    setup_steps: tuple[str, ...] = field(default_factory=tuple)

    @property
    def platform_secret_keys(self) -> set[str]:
        return {f.key for f in self.platform_fields if f.secret}

    @property
    def platform_public_keys(self) -> set[str]:
        return {f.key for f in self.platform_fields if not f.secret}

    @property
    def tenant_secret_keys(self) -> set[str]:
        return {f.key for f in self.tenant_fields if f.secret}

    @property
    def tenant_public_keys(self) -> set[str]:
        return {f.key for f in self.tenant_fields if not f.secret}

    def to_metadata_dict(self) -> dict[str, Any]:
        return {
            "slug": self.slug,
            "name": self.name,
            "category": self.category,
            "feature_key": self.feature_key,
            "parent_feature_key": self.parent_feature_key,
            "short_description": self.short_description,
            "description": self.description,
            "supports_platform_config": self.supports_platform_config,
            "supports_tenant_config": self.supports_tenant_config,
            "supports_sandbox": self.supports_sandbox,
            "supports_webhook": self.supports_webhook,
            "supports_qr_upload": self.supports_qr_upload,
            "sort_order": self.sort_order,
            "platform_fields": [f.to_dict() for f in self.platform_fields],
            "tenant_fields": [f.to_dict() for f in self.tenant_fields],
            "setup_steps": list(self.setup_steps),
        }


PLUGIN_DEFINITIONS: tuple[PluginDefinition, ...] = (
    PluginDefinition(
        slug=SLUG_GOOGLE_OAUTH,
        name="Google OAuth",
        category=CATEGORY_AUTH,
        feature_key="integration_google_oauth",
        short_description="One-click 'Continue with Google' login for storefront customers and staff.",
        description=(
            "Authenticate storefront shoppers and existing tenant staff using Google OAuth 2.0 "
            "with PKCE. Uses Platform-managed OAuth credentials by default (works across all "
            "subdomains & custom domains) with optional Tenant BYO credentials."
        ),
        supports_platform_config=True,
        supports_tenant_config=True,
        supports_sandbox=False,
        sort_order=1,
        platform_fields=(
            FieldSpec(
                key="client_id",
                label="Google OAuth Client ID",
                required=True,
                placeholder="1234567890-abcdef.apps.googleusercontent.com",
                help_text="From Google Cloud Console -> APIs & Services -> Credentials.",
            ),
            FieldSpec(
                key="client_secret",
                label="Google OAuth Client Secret",
                field_type="password",
                secret=True,
                required=True,
                placeholder="GOCSPX-...",
                help_text="Encrypted at rest using Fernet.",
            ),
            FieldSpec(
                key="allow_platform_login",
                label="Enable on Platform Admin Login",
                field_type="boolean",
                default=False,
                help_text="Allow existing Platform Operators to sign in via Google on /platform/login.",
            ),
        ),
        tenant_fields=(
            FieldSpec(
                key="use_platform_credentials",
                label="Use Platform-Managed Google App",
                field_type="boolean",
                default=True,
                help_text="Recommended: works immediately on your subdomain and custom domain without creating a Google Cloud project.",
            ),
            FieldSpec(
                key="client_id",
                label="Custom Google Client ID (BYO)",
                required=False,
                placeholder="Optional when using Platform-Managed app",
                help_text="Only needed if disabling Platform-Managed credentials for a custom consent screen.",
            ),
            FieldSpec(
                key="client_secret",
                label="Custom Google Client Secret (BYO)",
                field_type="password",
                secret=True,
                required=False,
                placeholder="GOCSPX-...",
                help_text="Encrypted at rest. Leave blank to keep existing secret.",
            ),
            FieldSpec(
                key="allow_storefront_login",
                label="Enable for Storefront Customers",
                field_type="boolean",
                default=True,
                help_text="Shows 'Continue with Google' on storefront /account/login and /account/register.",
            ),
            FieldSpec(
                key="allow_staff_login",
                label="Enable for Tenant Staff & Admin",
                field_type="boolean",
                default=True,
                help_text="Allows existing active staff accounts with matching Google email to sign in on /login.",
            ),
        ),
        setup_steps=(
            "Create an OAuth 2.0 Web Application Client in Google Cloud Console.",
            "Add the Callback URL shown below to Authorized Redirect URIs.",
            "Paste the Client ID and Client Secret, save, and click Test Connection.",
        ),
    ),
    PluginDefinition(
        slug=SLUG_META_OAUTH,
        name="Facebook / Meta Login",
        category=CATEGORY_AUTH,
        feature_key="integration_meta_oauth",
        short_description="One-click 'Continue with Facebook' login for storefront shoppers, staff, and platform admins.",
        description=(
            "Authenticate storefront customers, existing tenant staff, and platform operators via "
            "Meta / Facebook OAuth 2.0. Automatically inherits your shared Meta Business Suite App "
            "credentials by default, with optional Platform or Tenant BYO Meta App overrides."
        ),
        supports_platform_config=True,
        supports_tenant_config=True,
        supports_sandbox=False,
        sort_order=2,
        platform_fields=(
            FieldSpec(
                key="use_shared_meta_app",
                label="Use Shared Meta Business Suite App Credentials",
                field_type="boolean",
                default=True,
                help_text="Recommended: automatically reuse the Meta App ID & App Secret from Meta Business Suite.",
            ),
            FieldSpec(
                key="app_id",
                label="Custom Meta App ID (optional override)",
                required=False,
                placeholder="Only needed if disabling Shared Meta App",
                help_text="From Meta Developers -> App Settings -> Basic.",
            ),
            FieldSpec(
                key="app_secret",
                label="Custom Meta App Secret (optional override)",
                field_type="password",
                secret=True,
                required=False,
                placeholder="Encrypted at rest using Fernet",
            ),
            FieldSpec(
                key="allow_platform_login",
                label="Enable on Platform Admin Login",
                field_type="boolean",
                default=False,
                help_text="Allow existing Platform Operators to sign in with Facebook on /platform/login.",
            ),
        ),
        tenant_fields=(
            FieldSpec(
                key="use_platform_credentials",
                label="Use Platform-Managed Meta App",
                field_type="boolean",
                default=True,
                help_text="Recommended: works immediately across your subdomain and custom domain.",
            ),
            FieldSpec(
                key="app_id",
                label="Custom Meta App ID (BYO)",
                required=False,
                placeholder="Optional when using Platform-Managed Meta App",
            ),
            FieldSpec(
                key="app_secret",
                label="Custom Meta App Secret (BYO)",
                field_type="password",
                secret=True,
                required=False,
                placeholder="Leave blank to keep existing secret",
            ),
            FieldSpec(
                key="allow_storefront_login",
                label="Enable for Storefront Customers",
                field_type="boolean",
                default=True,
                help_text="Shows 'Continue with Facebook' on storefront /account/login and /account/register.",
            ),
            FieldSpec(
                key="allow_staff_login",
                label="Enable for Tenant Staff & Admin",
                field_type="boolean",
                default=True,
                help_text="Allows existing active staff accounts with matching Facebook email to sign in on /login.",
            ),
        ),
        setup_steps=(
            "Configure your Meta App in Meta Business Suite (or enter custom Meta App credentials here).",
            "Add the OAuth Callback URL below to Valid OAuth Redirect URIs in Facebook Login Settings.",
            "Optionally register the Data Deletion Callback URL for Meta App Review compliance.",
            "Save and click Test Connection to verify the Meta App token.",
        ),
    ),
    PluginDefinition(
        slug=SLUG_GMAIL_SMTP,
        name="Gmail SMTP Server",
        category=CATEGORY_EMAIL,
        feature_key="integration_gmail_smtp",
        short_description="Send branded transactional emails directly through your Gmail / Google Workspace account.",
        description=(
            "Route order confirmations, staff invitations, and password reset emails through "
            "smtp.gmail.com using an encrypted 16-character Google App Password."
        ),
        supports_platform_config=True,
        supports_tenant_config=True,
        supports_sandbox=False,
        sort_order=2,
        platform_fields=(
            FieldSpec(
                key="email",
                label="Gmail / Workspace Address",
                field_type="email",
                required=True,
                placeholder="noreply@yourcompany.com",
            ),
            FieldSpec(
                key="app_password",
                label="Google App Password",
                field_type="password",
                secret=True,
                required=True,
                placeholder="xxxx xxxx xxxx xxxx",
                help_text="Generate under Google Account -> Security -> 2-Step Verification -> App passwords.",
            ),
            FieldSpec(
                key="from_name",
                label="Sender Display Name",
                required=False,
                default="SuperMart",
                placeholder="SuperMart",
            ),
            FieldSpec(
                key="reply_to",
                label="Reply-To Address (optional)",
                field_type="email",
                required=False,
                placeholder="support@yourcompany.com",
            ),
        ),
        tenant_fields=(
            FieldSpec(
                key="email",
                label="Store Gmail Address",
                field_type="email",
                required=True,
                placeholder="orders@yourstore.com",
            ),
            FieldSpec(
                key="app_password",
                label="Google App Password",
                field_type="password",
                secret=True,
                required=True,
                placeholder="xxxx xxxx xxxx xxxx",
                help_text="16-character App Password (never use your main Google password).",
            ),
            FieldSpec(
                key="from_name",
                label="Store Sender Name",
                required=False,
                placeholder="My Grocery Store",
            ),
            FieldSpec(
                key="reply_to",
                label="Reply-To Email (optional)",
                field_type="email",
                required=False,
                placeholder="support@yourstore.com",
            ),
        ),
        setup_steps=(
            "Enable 2-Step Verification on your Google / Google Workspace account.",
            "Open Google Account -> Security -> App passwords and generate a Mail password.",
            "Enter your Gmail address & 16-character App Password, save, and send a test email.",
        ),
    ),
    PluginDefinition(
        slug=SLUG_BKASH_PERSONAL,
        name="bKash Personal",
        category=CATEGORY_PAYMENT,
        feature_key="integration_bkash_personal",
        short_description="Accept manual bKash Send Money payments with TrxID capture and admin verification.",
        description=(
            "Display your personal or agent bKash number, QR code, optional cash-out fee percentage, "
            "and instructions at storefront checkout. Customers submit their sender number and TrxID "
            "for one-click approval or rejection in Order Detail."
        ),
        supports_platform_config=True,
        supports_tenant_config=True,
        supports_sandbox=False,
        supports_qr_upload=True,
        sort_order=3,
        platform_fields=(
            FieldSpec(
                key="phone_number",
                label="Platform bKash Account Number",
                required=True,
                placeholder="017XXXXXXXX",
                help_text="11-digit Bangladesh mobile number used to receive SaaS subscription Send Money payments.",
            ),
            FieldSpec(
                key="account_type",
                label="Account Type",
                field_type="select",
                required=True,
                default="personal",
                options=(
                    {"value": "personal", "label": "Personal (Send Money)"},
                    {"value": "agent", "label": "Agent (Cash Out)"},
                ),
            ),
            FieldSpec(
                key="extra_charge_percent",
                label="Cash-Out / Extra Charge (%)",
                field_type="number",
                required=False,
                default="0",
                placeholder="1.85",
                help_text="Optional fee percentage (0 to 5%) added on subscription checkout.",
            ),
            FieldSpec(
                key="instructions",
                label="Subscription Payment Instructions",
                field_type="textarea",
                required=False,
                default="Open bKash app -> Send Money to the number below -> Enter your Sender Number and TrxID for verification.",
                placeholder="Instructions shown to tenants paying for their subscription...",
            ),
            FieldSpec(
                key="is_enabled_for_subscriptions",
                label="Enable for SaaS Subscription Billing",
                field_type="boolean",
                default=False,
                help_text="Allow tenants to pay SuperMart subscription invoices via Platform bKash Personal (verified by Platform Admin).",
            ),
        ),
        tenant_fields=(
            FieldSpec(
                key="phone_number",
                label="bKash Account Number",
                required=True,
                placeholder="017XXXXXXXX",
                help_text="11-digit Bangladesh mobile number (013-019).",
            ),
            FieldSpec(
                key="account_type",
                label="Account Type",
                field_type="select",
                required=True,
                default="personal",
                options=(
                    {"value": "personal", "label": "Personal (Send Money)"},
                    {"value": "agent", "label": "Agent (Cash Out)"},
                ),
            ),
            FieldSpec(
                key="extra_charge_percent",
                label="Cash-Out / Extra Charge (%)",
                field_type="number",
                required=False,
                default="0",
                placeholder="1.85",
                help_text="Optional fee percentage (0 to 5%) added at checkout (e.g. 1.85 for bKash cash-out).",
            ),
            FieldSpec(
                key="instructions",
                label="Checkout Payment Instructions",
                field_type="textarea",
                required=False,
                default="Open bKash app -> Send Money to the number below -> Enter your Sender Number and TrxID.",
                placeholder="Step-by-step instructions shown to customers at checkout...",
            ),
        ),
        setup_steps=(
            "Enter your 11-digit bKash Personal or Agent mobile number.",
            "Optionally upload your bKash QR image and configure a cash-out fee percentage.",
            "When customers pay, verify the TrxID from your bKash SMS/app and click Approve in Orders.",
        ),
    ),
    PluginDefinition(
        slug=SLUG_BKASH_MERCHANT,
        name="bKash Merchant",
        category=CATEGORY_PAYMENT,
        feature_key="integration_bkash_merchant",
        short_description="Automated bKash Tokenized Checkout API v1.2.0-beta with instant verification.",
        description=(
            "Official bKash Merchant Tokenized Checkout integration supporting sandbox and live "
            "environments, Redis-cached token grants, automatic execute/query verification, and "
            "instant order confirmation."
        ),
        supports_platform_config=True,
        supports_tenant_config=True,
        supports_sandbox=True,
        sort_order=4,
        platform_fields=(
            FieldSpec(key="app_key", label="App Key", required=True, placeholder="bKash Merchant App Key"),
            FieldSpec(
                key="app_secret",
                label="App Secret",
                field_type="password",
                secret=True,
                required=True,
                placeholder="bKash App Secret",
            ),
            FieldSpec(key="username", label="Merchant Username", required=True, placeholder="sandboxTokenizedUser02"),
            FieldSpec(
                key="password",
                label="Merchant Password",
                field_type="password",
                secret=True,
                required=True,
                placeholder="Merchant API Password",
            ),
            FieldSpec(
                key="is_enabled_for_subscriptions",
                label="Enable for SaaS Subscription Billing",
                field_type="boolean",
                default=False,
                help_text="Allow tenants to pay SuperMart subscription plans via Platform bKash Merchant.",
            ),
        ),
        tenant_fields=(
            FieldSpec(key="app_key", label="App Key", required=True, placeholder="bKash Merchant App Key"),
            FieldSpec(
                key="app_secret",
                label="App Secret",
                field_type="password",
                secret=True,
                required=True,
                placeholder="bKash App Secret",
            ),
            FieldSpec(key="username", label="Merchant Username", required=True, placeholder="Merchant Username"),
            FieldSpec(
                key="password",
                label="Merchant Password",
                field_type="password",
                secret=True,
                required=True,
                placeholder="Merchant Password",
            ),
        ),
        setup_steps=(
            "Obtain Tokenized Checkout v1.2.0-beta credentials from your bKash Merchant portal.",
            "Toggle Sandbox for test credentials or Live for production merchant credentials.",
            "Click Test Connection to verify live token grant with bKash servers.",
        ),
    ),
    PluginDefinition(
        slug=SLUG_SSLCOMMERZ,
        name="SSLCommerz",
        category=CATEGORY_PAYMENT,
        feature_key="integration_sslcommerz",
        short_description="Bangladesh's leading payment gateway for cards, MFS, and net banking.",
        description=(
            "Accept Visa, Mastercard, Amex, bKash, Nagad, Rocket, and local bank transfers via "
            "SSLCommerz hosted checkout with automated server-to-server validation & IPN handling."
        ),
        supports_platform_config=True,
        supports_tenant_config=True,
        supports_sandbox=True,
        sort_order=5,
        platform_fields=(
            FieldSpec(key="store_id", label="Store ID", required=True, placeholder="supermart_live"),
            FieldSpec(
                key="store_password",
                label="Store Password",
                field_type="password",
                secret=True,
                required=True,
                placeholder="SSLCommerz Store Password",
            ),
            FieldSpec(
                key="is_enabled_for_subscriptions",
                label="Enable for SaaS Subscription Billing",
                field_type="boolean",
                default=True,
                help_text="Allow tenants to pay SuperMart subscription invoices via Platform SSLCommerz.",
            ),
        ),
        tenant_fields=(
            FieldSpec(key="store_id", label="Merchant Store ID", required=True, placeholder="yourstore_live"),
            FieldSpec(
                key="store_password",
                label="Merchant Store Password",
                field_type="password",
                secret=True,
                required=True,
                placeholder="SSLCommerz Store Password",
            ),
        ),
        setup_steps=(
            "Retrieve your Store ID and Store Password from the SSLCommerz merchant panel.",
            "Configure IPN URL in SSLCommerz if you want asynchronous reconciliation.",
            "Save and run Test Connection to verify credentials.",
        ),
    ),
    PluginDefinition(
        slug=SLUG_STRIPE,
        name="Stripe",
        category=CATEGORY_PAYMENT,
        feature_key="integration_stripe",
        short_description="Accept global cards, Apple Pay, and Google Pay via Stripe Hosted Checkout.",
        description=(
            "Official Stripe Checkout integration supporting Test/Sandbox and Live modes, "
            "encrypted API keys, server-side session verification, and signed HMAC webhooks "
            "for both Platform SaaS subscriptions and Tenant storefront orders."
        ),
        supports_platform_config=True,
        supports_tenant_config=True,
        supports_sandbox=True,
        supports_webhook=True,
        sort_order=6,
        platform_fields=(
            FieldSpec(
                key="publishable_key",
                label="Publishable Key",
                required=True,
                placeholder="pk_test_... or pk_live_...",
                help_text="From Stripe Dashboard -> Developers -> API keys.",
            ),
            FieldSpec(
                key="secret_key",
                label="Secret Key",
                field_type="password",
                secret=True,
                required=True,
                placeholder="sk_test_... or sk_live_...",
                help_text="Encrypted at rest using Fernet. Match Test/Live key with Sandbox Mode toggle.",
            ),
            FieldSpec(
                key="webhook_secret",
                label="Webhook Signing Secret (optional)",
                field_type="password",
                secret=True,
                required=False,
                placeholder="whsec_...",
                help_text="Configure the Webhook URL below in Stripe to enable asynchronous reconciliation.",
            ),
            FieldSpec(
                key="is_enabled_for_subscriptions",
                label="Enable for SaaS Subscription Billing",
                field_type="boolean",
                default=True,
                help_text="Allow tenants to pay SuperMart subscription plans via Platform Stripe Checkout.",
            ),
        ),
        tenant_fields=(
            FieldSpec(
                key="publishable_key",
                label="Publishable Key",
                required=True,
                placeholder="pk_test_... or pk_live_...",
                help_text="From your Stripe Dashboard -> Developers -> API keys.",
            ),
            FieldSpec(
                key="secret_key",
                label="Secret Key",
                field_type="password",
                secret=True,
                required=True,
                placeholder="sk_test_... or sk_live_...",
                help_text="Strictly tenant-owned & encrypted at rest. Match Test/Live key with Sandbox Mode.",
            ),
            FieldSpec(
                key="webhook_secret",
                label="Webhook Signing Secret (optional)",
                field_type="password",
                secret=True,
                required=False,
                placeholder="whsec_...",
                help_text="Paste the Stripe webhook signing secret for checkout.session.completed events.",
            ),
        ),
        setup_steps=(
            "Open Stripe Dashboard -> Developers -> API keys and copy your Publishable Key and Secret Key.",
            "Toggle Sandbox Mode ON for pk_test_/sk_test_ keys or OFF for live production keys.",
            "Save and click Test Connection to verify credentials and live balance with Stripe.",
            "Optionally add the generated Webhook URL in Stripe Developers -> Webhooks for checkout.session.completed.",
        ),
    ),
    PluginDefinition(
        slug=SLUG_STEADFAST,
        name="SteadFast Courier",
        category=CATEGORY_COURIER,
        feature_key="integration_steadfast",
        short_description="One-click SteadFast parcel booking, COD collection, balance checks, and live tracking.",
        description=(
            "Dispatch online orders directly to SteadFast Courier from Order Detail, capture "
            "consignment IDs and tracking codes, check account balance, and receive real-time "
            "delivery status updates via webhook."
        ),
        supports_platform_config=False,
        supports_tenant_config=True,
        supports_sandbox=False,
        supports_webhook=True,
        sort_order=7,
        tenant_fields=(
            FieldSpec(
                key="api_key",
                label="API Key",
                required=True,
                placeholder="SteadFast Portal API Key",
            ),
            FieldSpec(
                key="secret_key",
                label="Secret Key",
                field_type="password",
                secret=True,
                required=True,
                placeholder="SteadFast Secret Key",
            ),
            FieldSpec(
                key="webhook_token",
                label="Webhook Verification Token",
                field_type="password",
                secret=True,
                required=False,
                placeholder="Auto-generated if left blank",
                help_text="Used to authenticate incoming SteadFast delivery status webhooks.",
            ),
            FieldSpec(
                key="default_note",
                label="Default Delivery Note",
                required=False,
                placeholder="Handle with care — call before delivery",
            ),
        ),
        setup_steps=(
            "Open portal.packzy.com -> API tab and copy your API Key and Secret Key.",
            "Save and click Test Connection to verify credentials and view your SteadFast balance.",
            "Paste the generated Webhook URL into SteadFast Portal to enable live status sync.",
        ),
    ),
    PluginDefinition(
        slug=SLUG_PATHAO,
        name="Pathao Courier",
        category=CATEGORY_COURIER,
        feature_key="integration_pathao",
        short_description="Pathao Merchant API with City/Zone/Area lookup, price calculator, and live webhooks.",
        description=(
            "Connect Pathao Courier (Sandbox or Production) with OAuth2 token caching, store "
            "selection, cascading City/Zone/Area selectors, real-time delivery fee quotes, and "
            "signed webhook delivery tracking."
        ),
        supports_platform_config=False,
        supports_tenant_config=True,
        supports_sandbox=True,
        supports_webhook=True,
        sort_order=8,
        tenant_fields=(
            FieldSpec(key="client_id", label="Client ID", required=True, placeholder="Pathao API Client ID"),
            FieldSpec(
                key="client_secret",
                label="Client Secret",
                field_type="password",
                secret=True,
                required=True,
                placeholder="Pathao API Client Secret",
            ),
            FieldSpec(key="username", label="Merchant Email / Username", required=True, placeholder="merchant@store.com"),
            FieldSpec(
                key="password",
                label="Merchant Password",
                field_type="password",
                secret=True,
                required=True,
                placeholder="Pathao Merchant Password",
            ),
            FieldSpec(
                key="store_id",
                label="Default Pickup Store ID",
                required=False,
                placeholder="Click 'Test & Fetch Stores' to select",
                help_text="Numeric Pathao Store ID used as default pickup location when dispatching parcels.",
            ),
            FieldSpec(
                key="webhook_secret",
                label="Webhook Secret",
                field_type="password",
                secret=True,
                required=False,
                placeholder="Pathao X-PATHAO-Signature secret",
                help_text="Configured in Pathao Merchant Portal -> Developer -> Webhooks.",
            ),
            FieldSpec(
                key="default_delivery_type",
                label="Default Delivery Type",
                field_type="select",
                required=False,
                default="48",
                options=(
                    {"value": "48", "label": "Normal Delivery (48h)"},
                    {"value": "12", "label": "On Demand Delivery (12h)"},
                ),
            ),
            FieldSpec(
                key="default_item_type",
                label="Default Item Type",
                field_type="select",
                required=False,
                default="2",
                options=(
                    {"value": "2", "label": "Parcel"},
                    {"value": "1", "label": "Document"},
                ),
            ),
        ),
        setup_steps=(
            "Request API credentials from Pathao Merchant Portal -> Developer API.",
            "Enter Client ID, Client Secret, Username, and Password, then click Test Connection.",
            "Select your Default Pickup Store from the fetched list and paste the Webhook URL in Pathao.",
        ),
    ),
    PluginDefinition(
        slug=SLUG_META_SUITE,
        name="Meta Business Suite",
        category=CATEGORY_SOCIAL,
        feature_key="integration_meta_suite",
        short_description="Centralized Meta App credentials and master access control for Facebook, Instagram, Threads & WhatsApp.",
        description=(
            "Configure your Meta App ID, App Secret, Webhook Verify Token, and Threads App credentials "
            "once at Platform level. Governs access to all 4 Meta social & messaging channels together "
            "while each channel remains independently toggleable per plan or tenant."
        ),
        supports_platform_config=True,
        supports_tenant_config=False,
        supports_sandbox=False,
        supports_webhook=True,
        sort_order=9,
        platform_fields=(
            FieldSpec(
                key="app_id",
                label="Meta App ID",
                required=True,
                placeholder="123456789012345",
                help_text="Shared across Facebook Page, Instagram Business, WhatsApp Cloud API, and Meta Login.",
            ),
            FieldSpec(
                key="app_secret",
                label="Meta App Secret",
                field_type="password",
                secret=True,
                required=True,
                placeholder="Meta App Secret (encrypted at rest)",
                help_text="Used for OAuth exchanges and X-Hub-Signature-256 webhook verification.",
            ),
            FieldSpec(
                key="webhook_verify_token",
                label="Webhook Verify Token",
                field_type="password",
                secret=True,
                required=False,
                placeholder="Auto-generated if left blank",
                help_text="Paste into Meta App Dashboard -> Webhooks -> Verify Token.",
            ),
            FieldSpec(
                key="graph_api_version",
                label="Meta Graph API Version",
                required=False,
                default="v21.0",
                placeholder="v21.0",
            ),
            FieldSpec(
                key="threads_app_id",
                label="Threads App ID (optional)",
                required=False,
                placeholder="From Meta App -> Use Cases -> Threads API",
                help_text="Required only for one-click Threads OAuth (Meta issues a separate Threads App ID).",
            ),
            FieldSpec(
                key="threads_app_secret",
                label="Threads App Secret (optional)",
                field_type="password",
                secret=True,
                required=False,
                placeholder="Threads App Secret",
            ),
            FieldSpec(
                key="whatsapp_config_id",
                label="WhatsApp Embedded Signup Config ID (optional)",
                required=False,
                placeholder="Optional Facebook Login for Business Configuration ID",
            ),
        ),
        setup_steps=(
            "Create a Meta Business App at developers.facebook.com and add Facebook Login, Webhooks, Instagram, Threads, and WhatsApp products.",
            "Paste the Meta OAuth Callback URL, Threads Callback URL, and Unified Webhook URL shown below into Meta App Dashboard.",
            "Enter your Meta App ID & App Secret (plus optional Threads App ID/Secret), save, and click Test Connection.",
            "Use Access & Hierarchy to enable Meta Business Suite together with all 4 channels or govern each channel individually.",
        ),
    ),
    PluginDefinition(
        slug=SLUG_FACEBOOK_PAGE,
        name="Facebook Page",
        category=CATEGORY_SOCIAL,
        feature_key="integration_facebook_page",
        parent_feature_key="integration_meta_suite",
        short_description="Live Facebook Page preview, cross-posting, product sharing, comments moderation, insights & Messenger inbox.",
        description=(
            "Connect a tenant's Facebook Page via one-click Meta OAuth or manual Page Access Token. "
            "Displays a high-fidelity Live Page Preview, publishes/schedules posts & SuperMart products, "
            "moderates comments, tracks Page insights, and streams Messenger DMs with rule-based auto-replies."
        ),
        supports_platform_config=True,
        supports_tenant_config=True,
        supports_sandbox=False,
        supports_webhook=True,
        sort_order=10,
        platform_fields=(
            FieldSpec(
                key="use_shared_meta_app",
                label="Use Shared Meta Business Suite Credentials",
                field_type="boolean",
                default=True,
                help_text="Recommended: inherit App ID, App Secret & Webhook Verify Token from Meta Business Suite.",
            ),
            FieldSpec(key="app_id", label="Override Meta App ID", required=False, placeholder="Optional override"),
            FieldSpec(
                key="app_secret",
                label="Override Meta App Secret",
                field_type="password",
                secret=True,
                required=False,
                placeholder="Optional override",
            ),
        ),
        tenant_fields=(
            FieldSpec(
                key="page_id",
                label="Facebook Page ID",
                required=True,
                placeholder="100123456789012",
                help_text="Auto-filled via 'Connect with Facebook' or enter manually for dev/sandbox.",
            ),
            FieldSpec(
                key="page_access_token",
                label="Page Access Token",
                field_type="password",
                secret=True,
                required=True,
                placeholder="EAA... (encrypted at rest)",
            ),
            FieldSpec(
                key="show_storefront_widget",
                label="Show Facebook / Messenger in Storefront Social Dock",
                field_type="boolean",
                default=False,
                help_text="Adds Messenger chat and Page link to your public storefront's floating social dock.",
            ),
            FieldSpec(
                key="storefront_cta_label",
                label="Storefront Button Label",
                required=False,
                default="Message on Messenger",
                placeholder="Message on Messenger",
            ),
        ),
        setup_steps=(
            "Open Meta Studio -> Facebook Page and click 'Connect with Facebook' (or paste a manual Page ID + Page Access Token).",
            "Select your Facebook Page to immediately see your Live Page Preview, feed, and insights.",
            "Publish posts, share SuperMart products in 1 click, moderate comments, and automate Messenger replies.",
        ),
    ),
    PluginDefinition(
        slug=SLUG_INSTAGRAM,
        name="Instagram Business",
        category=CATEGORY_SOCIAL,
        feature_key="integration_instagram",
        parent_feature_key="integration_meta_suite",
        short_description="Live 3-column Instagram grid preview, photo/carousel/reel publishing, comments & IG DMs.",
        description=(
            "Connect an Instagram Professional account linked to a Facebook Page (or via manual token). "
            "Includes a realistic 3-column profile & grid live preview, product cross-posting, scheduled posts, "
            "comment moderation, insights, and Instagram DMs in the Unified Inbox."
        ),
        supports_platform_config=True,
        supports_tenant_config=True,
        supports_sandbox=False,
        supports_webhook=True,
        sort_order=11,
        platform_fields=(
            FieldSpec(
                key="use_shared_meta_app",
                label="Use Shared Meta Business Suite Credentials",
                field_type="boolean",
                default=True,
                help_text="Recommended: inherit shared Meta App credentials from Meta Business Suite.",
            ),
            FieldSpec(key="app_id", label="Override Meta App ID", required=False, placeholder="Optional override"),
            FieldSpec(
                key="app_secret",
                label="Override Meta App Secret",
                field_type="password",
                secret=True,
                required=False,
                placeholder="Optional override",
            ),
        ),
        tenant_fields=(
            FieldSpec(
                key="ig_account_id",
                label="Instagram Business Account ID",
                required=True,
                placeholder="178414...",
            ),
            FieldSpec(
                key="linked_page_id",
                label="Linked Facebook Page ID (optional)",
                required=False,
                placeholder="Auto-filled during OAuth discovery",
            ),
            FieldSpec(
                key="access_token",
                label="Instagram / Page Access Token",
                field_type="password",
                secret=True,
                required=True,
                placeholder="EAA... (encrypted at rest)",
            ),
            FieldSpec(
                key="show_storefront_widget",
                label="Show Instagram in Storefront Social Dock",
                field_type="boolean",
                default=False,
            ),
            FieldSpec(
                key="storefront_cta_label",
                label="Storefront Button Label",
                required=False,
                default="Follow on Instagram",
                placeholder="Follow on Instagram",
            ),
        ),
        setup_steps=(
            "Ensure your Instagram account is a Professional (Business or Creator) account linked to your Facebook Page.",
            "Open Meta Studio -> Instagram and connect in 1 click via Meta OAuth or paste a manual IG Account ID + Token.",
            "Preview your live 3-column profile grid, publish photos/carousels/reels, and reply to comments & DMs.",
        ),
    ),
    PluginDefinition(
        slug=SLUG_THREADS,
        name="Threads",
        category=CATEGORY_SOCIAL,
        feature_key="integration_threads",
        parent_feature_key="integration_meta_suite",
        short_description="Live Threads profile & conversation preview, product threads, scheduling, and reply moderation.",
        description=(
            "Connect your Meta Threads profile via Threads OAuth (or manual user token) to view a live "
            "Threads feed preview, publish text/image/product threads, schedule posts, moderate replies, "
            "and track views & engagement insights."
        ),
        supports_platform_config=True,
        supports_tenant_config=True,
        supports_sandbox=False,
        sort_order=12,
        platform_fields=(
            FieldSpec(
                key="use_shared_meta_app",
                label="Use Shared Meta Business Suite Threads Credentials",
                field_type="boolean",
                default=True,
                help_text="Recommended: inherit Threads App ID & Secret from Meta Business Suite.",
            ),
            FieldSpec(key="threads_app_id", label="Override Threads App ID", required=False, placeholder="Optional override"),
            FieldSpec(
                key="threads_app_secret",
                label="Override Threads App Secret",
                field_type="password",
                secret=True,
                required=False,
                placeholder="Optional override",
            ),
        ),
        tenant_fields=(
            FieldSpec(
                key="threads_user_id",
                label="Threads User ID",
                required=True,
                placeholder="1234567890",
            ),
            FieldSpec(
                key="threads_access_token",
                label="Threads Access Token",
                field_type="password",
                secret=True,
                required=True,
                placeholder="THQ... (encrypted at rest)",
            ),
            FieldSpec(
                key="show_storefront_widget",
                label="Show Threads in Storefront Social Dock",
                field_type="boolean",
                default=False,
            ),
            FieldSpec(
                key="storefront_cta_label",
                label="Storefront Button Label",
                required=False,
                default="Follow on Threads",
                placeholder="Follow on Threads",
            ),
        ),
        setup_steps=(
            "Add the Threads API use case inside your Meta App and copy the Threads App ID & Secret into Meta Business Suite.",
            "Open Meta Studio -> Threads and connect via Threads OAuth or enter your Threads User ID & Access Token.",
            "Preview your live profile, publish or cross-post product threads, and moderate replies.",
        ),
    ),
    PluginDefinition(
        slug=SLUG_WHATSAPP,
        name="WhatsApp Business",
        category=CATEGORY_SOCIAL,
        feature_key="integration_whatsapp",
        parent_feature_key="integration_meta_suite",
        short_description="WhatsApp Cloud API live profile preview, 2-way inbox, auto-replies, order alerts & template broadcasts.",
        description=(
            "Official Meta WhatsApp Business Cloud API integration featuring live business profile preview & "
            "editing, real-time 2-way chat in the Unified Inbox, rule-based auto-replies, automated order & "
            "courier dispatch template alerts, broadcast campaigns, and a Storefront WhatsApp floating button."
        ),
        supports_platform_config=True,
        supports_tenant_config=True,
        supports_sandbox=False,
        supports_webhook=True,
        sort_order=13,
        platform_fields=(
            FieldSpec(
                key="use_shared_meta_app",
                label="Use Shared Meta Business Suite Credentials",
                field_type="boolean",
                default=True,
                help_text="Recommended: inherit App ID, App Secret & Webhook Verify Token from Meta Business Suite.",
            ),
            FieldSpec(key="app_id", label="Override Meta App ID", required=False, placeholder="Optional override"),
            FieldSpec(
                key="app_secret",
                label="Override Meta App Secret",
                field_type="password",
                secret=True,
                required=False,
                placeholder="Optional override",
            ),
        ),
        tenant_fields=(
            FieldSpec(
                key="waba_id",
                label="WhatsApp Business Account (WABA) ID",
                required=True,
                placeholder="109876543210987",
            ),
            FieldSpec(
                key="phone_number_id",
                label="Phone Number ID",
                required=True,
                placeholder="101234567890123",
                help_text="From Meta WhatsApp -> API Setup -> Phone number ID.",
            ),
            FieldSpec(
                key="access_token",
                label="Permanent System User / Cloud API Token",
                field_type="password",
                secret=True,
                required=True,
                placeholder="EAA... (encrypted at rest)",
            ),
            FieldSpec(
                key="display_phone_number",
                label="Display WhatsApp Number (for wa.me link)",
                required=False,
                placeholder="+8801712345678",
            ),
            FieldSpec(
                key="enable_order_notifications",
                label="Send Automated Order & Courier WhatsApp Alerts",
                field_type="boolean",
                default=True,
                help_text="Automatically send Meta Utility Templates when orders are confirmed or dispatched via SteadFast/Pathao.",
            ),
            FieldSpec(
                key="order_confirmed_template",
                label="Order Confirmed Template Name",
                required=False,
                default="order_confirmation",
                placeholder="order_confirmation",
            ),
            FieldSpec(
                key="order_shipped_template",
                label="Order Dispatched Template Name",
                required=False,
                default="order_shipped",
                placeholder="order_shipped",
            ),
            FieldSpec(
                key="show_storefront_widget",
                label="Show WhatsApp Chat in Storefront Social Dock",
                field_type="boolean",
                default=False,
            ),
            FieldSpec(
                key="storefront_cta_label",
                label="Storefront Button Label",
                required=False,
                default="Chat on WhatsApp",
                placeholder="Chat on WhatsApp",
            ),
            FieldSpec(
                key="storefront_prefill_message",
                label="Storefront Prefill Chat Message",
                required=False,
                default="Hi! I have a question about your store.",
                placeholder="Hi! I have a question about your store.",
            ),
        ),
        setup_steps=(
            "Add the WhatsApp product in Meta Developers and obtain your WABA ID, Phone Number ID, and System User Access Token.",
            "Subscribe to 'messages' webhook events using the unified Meta Webhook URL.",
            "Connect in Meta Studio -> WhatsApp Business, sync your approved templates, and enable automated order alerts or storefront chat.",
        ),
    ),
)

PLUGIN_REGISTRY: dict[str, PluginDefinition] = {
    plugin.slug: plugin for plugin in PLUGIN_DEFINITIONS
}

PLUGIN_FEATURE_KEY_BY_SLUG: dict[str, str] = {
    plugin.slug: plugin.feature_key for plugin in PLUGIN_DEFINITIONS
}

ALL_INTEGRATION_FEATURE_KEYS: tuple[str, ...] = (
    "integrations",
    *(plugin.feature_key for plugin in PLUGIN_DEFINITIONS),
)


def get_plugin_definition(slug: str) -> PluginDefinition | None:
    return PLUGIN_REGISTRY.get(slug)


# Explicit per-plugin HasFeaturePermission factories so every plugin feature key
# is statically discoverable by apps/billing/tests/test_package_feature_invariants.py.
def get_plugin_permission_classes(slug: str, level: str = "view") -> list:
    hub_perm = HasFeaturePermission.require("integrations", level)
    meta_suite_perm = HasFeaturePermission.require("integration_meta_suite", level)
    plugin_perm_factories = {
        SLUG_GOOGLE_OAUTH: HasFeaturePermission.require("integration_google_oauth", level),
        SLUG_META_OAUTH: HasFeaturePermission.require("integration_meta_oauth", level),
        SLUG_GMAIL_SMTP: HasFeaturePermission.require("integration_gmail_smtp", level),
        SLUG_BKASH_PERSONAL: HasFeaturePermission.require("integration_bkash_personal", level),
        SLUG_BKASH_MERCHANT: HasFeaturePermission.require("integration_bkash_merchant", level),
        SLUG_SSLCOMMERZ: HasFeaturePermission.require("integration_sslcommerz", level),
        SLUG_STRIPE: HasFeaturePermission.require("integration_stripe", level),
        SLUG_STEADFAST: HasFeaturePermission.require("integration_steadfast", level),
        SLUG_PATHAO: HasFeaturePermission.require("integration_pathao", level),
        SLUG_META_SUITE: meta_suite_perm,
        SLUG_FACEBOOK_PAGE: HasFeaturePermission.require("integration_facebook_page", level),
        SLUG_INSTAGRAM: HasFeaturePermission.require("integration_instagram", level),
        SLUG_THREADS: HasFeaturePermission.require("integration_threads", level),
        SLUG_WHATSAPP: HasFeaturePermission.require("integration_whatsapp", level),
    }
    plugin_perm = plugin_perm_factories.get(slug)
    if plugin_perm is None:
        return [hub_perm()]
    if slug in META_CHILD_SLUGS:
        return [hub_perm(), meta_suite_perm(), plugin_perm()]
    return [hub_perm(), plugin_perm()]
