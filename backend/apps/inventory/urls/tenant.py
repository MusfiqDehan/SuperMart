"""Inventory tenant URLconf — aggregates category-specific route modules."""

from apps.inventory.urls.catalog import urlpatterns as catalog_urlpatterns
from apps.inventory.urls.dashboard import urlpatterns as dashboard_urlpatterns
from apps.inventory.urls.labels import urlpatterns as labels_urlpatterns
from apps.inventory.urls.locations import urlpatterns as locations_urlpatterns
from apps.inventory.urls.procurement import urlpatterns as procurement_urlpatterns
from apps.inventory.urls.promotions import urlpatterns as promotions_urlpatterns
from apps.inventory.urls.reports import urlpatterns as reports_urlpatterns
from apps.inventory.urls.stock import urlpatterns as stock_urlpatterns

app_name = "inventory"

urlpatterns = [
    *catalog_urlpatterns,
    *labels_urlpatterns,
    *locations_urlpatterns,
    *stock_urlpatterns,
    *procurement_urlpatterns,
    *promotions_urlpatterns,
    *dashboard_urlpatterns,
    *reports_urlpatterns,
]
