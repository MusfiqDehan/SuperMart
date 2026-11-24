from django.db import models
from shared.models import BaseModel


class LeaveType(BaseModel):
    name = models.CharField(max_length=100)
    leave_quota = models.PositiveIntegerField(
        default=0, help_text="Days allowed per year"
    )

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name
