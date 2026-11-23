import pytest
from django.core.management import call_command
from django.test import override_settings


@pytest.mark.django_db
def test_demo_seed_skips_when_disabled(capsys):
    with override_settings(SEED_DEMO_TENANT=False):
        call_command("seed_demo_tenant")
    assert "skipping demo tenant" in capsys.readouterr().out.lower()
