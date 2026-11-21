from django.contrib import admin

from apps.configuration.models import (
    POSCheckoutReceiptBranchConfig,
    POSCheckoutReceiptConfig,
    POSReceiptPrinterDevice,
)

admin.site.register(POSCheckoutReceiptConfig)
admin.site.register(POSCheckoutReceiptBranchConfig)
admin.site.register(POSReceiptPrinterDevice)
