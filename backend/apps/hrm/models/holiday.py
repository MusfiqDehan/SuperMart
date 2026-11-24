from django.db import models
from shared.models import BaseModel


class Holiday(BaseModel):
    name = models.CharField(max_length=150)
    date = models.DateField()
    description = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["date"]

    def __str__(self) -> str:
        return f"{self.name} ({self.date})"
