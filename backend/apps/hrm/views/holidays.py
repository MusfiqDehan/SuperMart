from rest_framework.permissions import SAFE_METHODS
from apps.access.permissions import HasFeaturePermission
from shared.views import ModelCRUDView
from apps.hrm.models import Holiday
from apps.hrm.serializers import HolidaySerializer


class HolidayListCreateView(ModelCRUDView):
    queryset = Holiday.objects.all().order_by("date")
    serializer_class = HolidaySerializer
    permission_classes = [HasFeaturePermission.require("holidays", "view")]
    pagination_class = None

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("holidays", "view")()]
        return [HasFeaturePermission.require("holidays", "edit")()]

    def get_queryset(self):
        qs = super().get_queryset()
        year = self.request.query_params.get("year")
        if year:
            qs = qs.filter(date__year=year)
        return qs

    def get_success_message(self, action: str) -> str:
        return {
            "list": "Holidays retrieved successfully.",
            "create": "Holiday created successfully.",
        }.get(action, "Operation successful.")


class HolidayDetailView(ModelCRUDView):
    queryset = Holiday.objects.all()
    serializer_class = HolidaySerializer
    permission_classes = [HasFeaturePermission.require("holidays", "view")]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("holidays", "view")()]
        return [HasFeaturePermission.require("holidays", "edit")()]

    def get_success_message(self, action: str) -> str:
        return {
            "retrieve": "Holiday retrieved successfully.",
            "update": "Holiday updated successfully.",
            "delete": "Holiday deleted successfully.",
        }.get(action, "Operation successful.")
