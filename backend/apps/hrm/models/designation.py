from django.db import models
from shared.models import BaseModel


class Designation(BaseModel):
    name = models.CharField(max_length=150)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name
