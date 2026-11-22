"""Configuration tenant URLconf — aggregates domain-specific route modules."""

from django.urls import include, path

from apps.configuration.urls.pos import urlpatterns as pos_urlpatterns

app_name = "configuration"

urlpatterns = [
    path("pos/", include(pos_urlpatterns)),
]
