from django.core.management.base import BaseCommand

from apps.tenancy.services.custom_domains import TraefikCustomDomainSyncService


class Command(BaseCommand):
    help = "Write verified SuperMart tenant custom domains into Traefik dynamic config."

    def handle(self, *args, **options):
        result = TraefikCustomDomainSyncService.sync()
        if result.get("synced"):
            self.stdout.write(
                self.style.SUCCESS(
                    f"Synced verified custom domains to {result['path']}"
                )
            )
        else:
            self.stdout.write(
                self.style.WARNING(
                    f"Traefik custom-domain sync skipped: {result.get('reason')}"
                )
            )
