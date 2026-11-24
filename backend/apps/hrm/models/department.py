from django.db import models
from shared.models import BaseModel


class Department(BaseModel):
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True, default="")
    hod = models.ForeignKey(
        "hrm.Employee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="headed_departments",
        verbose_name="Head of Department",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name
