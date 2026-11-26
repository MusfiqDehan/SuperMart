from django.conf import settings
from django.db import models

from shared.models import BaseModel


class Warehouse(BaseModel):
    name = models.CharField(max_length=255)
    code = models.CharField(max_length=50, unique=True)
    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_warehouses",
    )
    # Branches served by this warehouse. This is the only warehouse<->branch link
    # in the system and it did not exist: a `warehouse_manager` assignment names
    # a warehouse and nothing else, so there was no way to answer "which branches
    # may this manager supply?" — and no way to scope one. It is an M2M rather
    # than a FK because a central warehouse normally serves several branches.
    branches = models.ManyToManyField(
        "branch.Branch",
        blank=True,
        related_name="served_by_warehouses",
    )
    contact_person = models.CharField(max_length=255, blank=True, default="")
    phone = models.CharField(max_length=30, blank=True, default="")
    address = models.TextField(blank=True, default="")
    city = models.CharField(max_length=120, blank=True, default="")
    is_central = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name
