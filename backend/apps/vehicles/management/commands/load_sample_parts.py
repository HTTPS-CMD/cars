from django.core.management.base import BaseCommand

from apps.vehicles.sample_data import load_sample_vin_and_parts


class Command(BaseCommand):
    help = "Loads sample VIN rules and a generic parts list (idempotent) and registers parts on existing vehicles. Development/demo only."

    def handle(self, *args, **opts):
        self.stdout.write(str(load_sample_vin_and_parts()))
