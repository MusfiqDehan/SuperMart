from apps.billing.services.base import AbstractPaymentGateway
from apps.billing.services.sslcommerz import SSLCommerzService


def get_gateway(
    slug: str,
    credentials: dict,
    is_sandbox: bool,
    *,
    success_url: str = "",
    fail_url: str = "",
    cancel_url: str = "",
    ipn_url: str = "",
    callback_url: str = "",
    cache_scope: str = "platform",
    metadata: dict | None = None,
) -> AbstractPaymentGateway:
    if slug == "sslcommerz":
        return SSLCommerzService(
            store_id=credentials.get("store_id", ""),
            store_password=credentials.get("store_password", ""),
            is_sandbox=is_sandbox,
            success_url=success_url,
            fail_url=fail_url,
            cancel_url=cancel_url,
            ipn_url=ipn_url,
        )
    if slug == "bkash_merchant":
        from apps.integrations.services.bkash_merchant import BkashMerchantService

        return BkashMerchantService(
            app_key=credentials.get("app_key", ""),
            app_secret=credentials.get("app_secret", ""),
            username=credentials.get("username", ""),
            password=credentials.get("password", ""),
            is_sandbox=is_sandbox,
            callback_url=callback_url or success_url,
            cache_scope=cache_scope,
        )
    if slug == "stripe":
        from apps.integrations.services.stripe_service import StripeService

        return StripeService(
            publishable_key=credentials.get("publishable_key", ""),
            secret_key=credentials.get("secret_key", ""),
            webhook_secret=credentials.get("webhook_secret", ""),
            is_sandbox=is_sandbox,
            success_url=success_url,
            cancel_url=cancel_url,
            metadata=metadata,
        )
    raise ValueError(f"Unknown payment gateway: '{slug}'")
