"""Publish or update native OS installer URLs for a tenant surface (used by CI/ops)."""

from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError
from django_tenants.utils import get_public_schema_name, schema_context

from apps.tenancy.models import Tenant
from apps.tenancy.services.app_releases import ALLOWED_SURFACES, normalize_app_releases


class Command(BaseCommand):
    help = "Register published native OS app installer URLs on a Tenant record."

    def add_arguments(self, parser):
        parser.add_argument("--slug", required=True, help="Tenant slug (e.g. demo-market)")
        parser.add_argument(
            "--surface",
            required=True,
            choices=list(ALLOWED_SURFACES),
            help="Target app surface: storefront or workspace",
        )
        parser.add_argument("--app-version", default="", help="Release version string (e.g. 1.0.0)")
        parser.add_argument("--windows", default="", help="HTTPS URL for Windows installer (.msi/.exe)")
        parser.add_argument("--macos", default="", help="HTTPS URL for macOS installer (.dmg)")
        parser.add_argument("--linux-deb", default="", help="HTTPS URL for Debian/Ubuntu installer (.deb)")
        parser.add_argument("--linux-appimage", default="", help="HTTPS URL for Linux AppImage")
        parser.add_argument("--android-apk", default="", help="HTTPS URL for Android APK/Play Store")
        parser.add_argument("--ios-url", default="", help="HTTPS URL for iOS App Store/TestFlight")

    def handle(self, *args, **options):
        slug = options["slug"].strip()
        surface = options["surface"]

        with schema_context(get_public_schema_name()):
            tenant = Tenant.objects.filter(slug=slug).first()
            if tenant is None:
                raise CommandError(f"Tenant with slug '{slug}' not found.")

            current = dict(tenant.app_releases) if isinstance(tenant.app_releases, dict) else {}
            surface_data = dict(current.get(surface) or {})

            updates = {
                "version": options["app_version"],
                "windows": options["windows"],
                "macos": options["macos"],
                "linux_deb": options["linux_deb"],
                "linux_appimage": options["linux_appimage"],
                "android_apk": options["android_apk"],
                "ios_url": options["ios_url"],
            }
            for key, value in updates.items():
                if value:
                    surface_data[key] = value.strip()

            current[surface] = surface_data
            try:
                normalized = normalize_app_releases(current)
            except ValueError as exc:
                raise CommandError(str(exc)) from exc

            tenant.app_releases = normalized
            tenant.save(update_fields=["app_releases", "updated_at"])

        self.stdout.write(
            self.style.SUCCESS(
                f"Updated {surface} app releases for tenant '{slug}': {normalized.get(surface)}"
            )
        )
