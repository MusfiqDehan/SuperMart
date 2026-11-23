from celery import shared_task
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context

from apps.ecommerce.models import EcommerceOrder
from apps.ecommerce.services.checkout import expire_pending_order


@shared_task
def expire_pending_storefront_orders():
    Tenant = get_tenant_model()
    now = timezone.now()
    with schema_context(get_public_schema_name()):
        tenants = list(Tenant.objects.exclude(schema_name=get_public_schema_name()))
    expired = 0
    for tenant in tenants:
        with schema_context(tenant.schema_name):
            pending = EcommerceOrder.objects.filter(
                status=EcommerceOrder.STATUS_PENDING_PAYMENT,
                expires_at__isnull=False,
                expires_at__lte=now,
            )
            for order in pending:
                expire_pending_order(order)
                expired += 1
    return expired
