"""Focused tests covering backend bug fixes and frontend expansion APIs."""

import pytest
from django.test import override_settings
from django_tenants.utils import get_public_schema_name, schema_context
from rest_framework.test import APIClient

from apps.tenancy.models import ContactInquiry, Domain, Feature
from apps.tenancy.services.custom_domains import TraefikCustomDomainSyncService
from apps.ecommerce.models import StorefrontSettings


@pytest.mark.django_db
def test_public_resolve_and_contact_inquiry():
    client = APIClient()
    with schema_context(get_public_schema_name()):
        res = client.get("/api/v1/tenancy/public/resolve/?host=nonexistent.localhost")
        assert res.status_code == 200
        body = res.json()
        assert body["success"] is True
        assert body["data"]["resolved"] is False

        post_res = client.post(
            "/api/v1/tenancy/public/contact/",
            {
                "name": "Amina Rahman",
                "email": "amina@example.com",
                "company": "Fresh Mart",
                "message": "Interested in Enterprise multi-branch.",
            },
            format="json",
        )
        assert post_res.status_code == 201
        assert ContactInquiry.objects.filter(email="amina@example.com").exists()


@pytest.mark.django_db
def test_feature_model_has_global_governance_fields():
    with schema_context(get_public_schema_name()):
        feat = Feature.objects.create(
            key="test_custom_flag",
            name="Test Custom Flag",
            is_enabled=False,
            dependencies=["products"],
            default_config={"max_items": 50},
        )
        feat.refresh_from_db()
        assert feat.is_enabled is False
        assert feat.dependencies == ["products"]
        assert feat.default_config == {"max_items": 50}


@pytest.mark.django_db
def test_traefik_custom_domain_yaml_generation(tmp_path):
    target_yaml = tmp_path / "custom-domains.yml"
    with override_settings(TRAEFIK_CUSTOM_DOMAINS_FILE=str(target_yaml)):
        TraefikCustomDomainSyncService.sync()
    assert target_yaml.exists()
    content = target_yaml.read_text(encoding="utf-8")
    assert "http:" in content


def test_storefront_theme_choices_include_all_four_layouts():
    keys = {choice[0] for choice in StorefrontSettings.THEME_CHOICES}
    assert {"supermarket", "minimal", "boutique", "marketplace"}.issubset(keys)


def test_domain_model_has_custom_verification_fields():
    field_names = {f.name for f in Domain._meta.get_fields()}
    assert {"is_custom", "verification_token", "is_verified", "verified_at"}.issubset(
        field_names
    )
