from django.db import models

from shared.models import BaseModel


class CustomerAccount(BaseModel):
    customer = models.OneToOneField(
        "inventory.Customer",
        on_delete=models.CASCADE,
        related_name="storefront_account",
    )
    email = models.EmailField(unique=True)
    google_sub = models.CharField(
        max_length=128, null=True, blank=True, unique=True, db_index=True
    )
    meta_sub = models.CharField(
        max_length=128, null=True, blank=True, unique=True, db_index=True
    )
    password_hash = models.CharField(max_length=128)
    is_verified = models.BooleanField(default=False)
    last_login_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["email"]

    def __str__(self) -> str:
        return self.email


class CustomerSession(BaseModel):
    account = models.ForeignKey(
        CustomerAccount,
        on_delete=models.CASCADE,
        related_name="sessions",
    )
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    expires_at = models.DateTimeField()
    user_agent = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]


class CustomerAddress(BaseModel):
    account = models.ForeignKey(
        CustomerAccount,
        on_delete=models.CASCADE,
        related_name="addresses",
    )
    label = models.CharField(max_length=80, blank=True, default="Shipping")
    full_name = models.CharField(max_length=160)
    phone = models.CharField(max_length=30, blank=True, default="")
    line1 = models.CharField(max_length=255)
    line2 = models.CharField(max_length=255, blank=True, default="")
    city = models.CharField(max_length=120)
    region = models.CharField(max_length=120, blank=True, default="")
    postal_code = models.CharField(max_length=30, blank=True, default="")
    country = models.CharField(max_length=80, default="Bangladesh")
    is_default = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_default", "-created_at"]
