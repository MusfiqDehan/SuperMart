"""Stock transfer workflow service."""

from __future__ import annotations

from decimal import Decimal

from django.db import transaction

from apps.inventory.models import (
    StockMovement,
    StockRequest,
    StockTransfer,
    StockTransferLine,
)
from apps.inventory.services.stock import StockService
from shared.responses.error_codes import ErrorCode
from shared.responses.exceptions import DomainAPIException


class TransferService:
    @classmethod
    @transaction.atomic
    def fulfil_request(
        cls,
        request_obj: StockRequest,
        user=None,
        line_quantities: dict | None = None,
    ) -> StockTransfer:
        """Convert a stock request into an in-transit transfer.

        This is the "warehouse manager sends stock to a branch" step: it creates
        the ``StockTransfer``, decrements the source, and stamps the request as
        fulfilled. The destination branch then posts the receipt through the
        ordinary ``receive`` action, which credits its stock.

        Fulfilment is refused once a request already has a transfer, so a
        repeated call cannot move the same stock twice.
        """
        request_obj = StockRequest.objects.select_for_update().get(pk=request_obj.pk)

        if request_obj.fulfilled_transfer_id is not None:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="This request has already been fulfilled.",
                status_code=409,
            )
        if request_obj.status not in (
            StockRequest.STATUS_PENDING,
            StockRequest.STATUS_APPROVED,
        ):
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message=(
                    "This request cannot be fulfilled in its current status."
                ),
            )
        if not request_obj.source_warehouse_id and not request_obj.source_branch_id:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message=(
                    "The request does not name a source warehouse or branch to "
                    "supply from."
                ),
            )

        from apps.inventory.utils import generate_ref_number

        quantities = line_quantities or {}
        transfer = StockTransfer.objects.create(
            transfer_type=(
                StockTransfer.TYPE_WAREHOUSE_BRANCH
                if request_obj.source_warehouse_id
                else StockTransfer.TYPE_BRANCH_BRANCH
            ),
            source_branch=request_obj.source_branch,
            source_warehouse=request_obj.source_warehouse,
            target_branch=request_obj.requesting_branch,
            status=StockTransfer.STATUS_IN_TRANSIT,
            ref_number=generate_ref_number("TRF"),
            requested_by=user,
            notes=f"Fulfils stock request {request_obj.ref_number}",
        )

        for line in request_obj.lines.select_related("product", "variant"):
            qty = Decimal(str(quantities.get(str(line.id), 0))) if quantities else None
            if qty is None:
                qty = line.quantity_approved or line.quantity_requested
            if qty <= 0:
                continue
            transfer_line = StockTransferLine.objects.create(
                transfer=transfer,
                product=line.product,
                variant=line.variant,
                quantity_requested=line.quantity_requested,
                quantity_approved=qty,
            )
            cls._decrement_source(transfer, transfer_line, qty, user)
            line.quantity_approved = qty
            line.save(update_fields=["quantity_approved", "updated_at"])

        request_obj.status = StockRequest.STATUS_FULFILLED
        request_obj.fulfilled_by = user
        request_obj.approved_by = request_obj.approved_by or user
        request_obj.fulfilled_transfer = transfer
        request_obj.save(
            update_fields=[
                "status",
                "fulfilled_by",
                "approved_by",
                "fulfilled_transfer",
                "updated_at",
            ]
        )
        return transfer

    @classmethod
    @transaction.atomic
    def approve_request(
        cls, request_obj: StockRequest, user=None, line_quantities: dict | None = None
    ) -> StockRequest:
        """Approve a request raised by a branch, optionally per line."""
        request_obj = StockRequest.objects.select_for_update().get(pk=request_obj.pk)
        if request_obj.status != StockRequest.STATUS_PENDING:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Only a pending request can be approved.",
            )
        quantities = line_quantities or {}
        for line in request_obj.lines.all():
            if quantities:
                line.quantity_approved = Decimal(str(quantities.get(str(line.id), 0)))
                line.save(update_fields=["quantity_approved", "updated_at"])
        request_obj.status = StockRequest.STATUS_APPROVED
        request_obj.approved_by = user
        request_obj.save(update_fields=["status", "approved_by", "updated_at"])
        return request_obj

    @classmethod
    @transaction.atomic
    def reject_request(cls, request_obj: StockRequest, user=None) -> StockRequest:
        request_obj = StockRequest.objects.select_for_update().get(pk=request_obj.pk)
        if request_obj.status not in (
            StockRequest.STATUS_PENDING,
            StockRequest.STATUS_APPROVED,
        ):
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Only a pending or approved request can be rejected.",
            )
        request_obj.status = StockRequest.STATUS_REJECTED
        request_obj.approved_by = user
        request_obj.save(update_fields=["status", "approved_by", "updated_at"])
        return request_obj

    @classmethod
    @transaction.atomic
    def approve(cls, transfer: StockTransfer, user=None) -> StockTransfer:
        transfer = StockTransfer.objects.select_for_update().get(pk=transfer.pk)
        if transfer.status not in (
            StockTransfer.STATUS_DRAFT,
            StockTransfer.STATUS_PENDING,
        ):
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Transfer cannot be approved in its current status.",
            )
        for line in transfer.lines.select_related("product", "variant"):
            qty = line.quantity_approved or line.quantity_requested
            line.quantity_approved = qty
            line.save(update_fields=["quantity_approved", "updated_at"])
            cls._decrement_source(transfer, line, qty, user)
        transfer.status = StockTransfer.STATUS_IN_TRANSIT
        transfer.save(update_fields=["status", "updated_at"])
        return transfer

    @classmethod
    @transaction.atomic
    def partial_approve(
        cls, transfer: StockTransfer, line_quantities: dict, user=None
    ) -> StockTransfer:
        transfer = StockTransfer.objects.select_for_update().get(pk=transfer.pk)
        if transfer.status not in (
            StockTransfer.STATUS_DRAFT,
            StockTransfer.STATUS_PENDING,
        ):
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Transfer cannot be partially approved.",
            )
        for line in transfer.lines.select_related("product", "variant"):
            qty = Decimal(str(line_quantities.get(str(line.id), 0)))
            if qty <= 0:
                continue
            line.quantity_approved = qty
            line.save(update_fields=["quantity_approved", "updated_at"])
            cls._decrement_source(transfer, line, qty, user)
        transfer.status = StockTransfer.STATUS_IN_TRANSIT
        transfer.save(update_fields=["status", "updated_at"])
        return transfer

    @classmethod
    @transaction.atomic
    def reject(cls, transfer: StockTransfer, user=None) -> StockTransfer:
        transfer = StockTransfer.objects.select_for_update().get(pk=transfer.pk)
        if transfer.status in (
            StockTransfer.STATUS_RECEIVED,
            StockTransfer.STATUS_REJECTED,
            StockTransfer.STATUS_IN_TRANSIT,
        ):
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Transfer cannot be rejected once in transit or finalized.",
            )
        transfer.status = StockTransfer.STATUS_REJECTED
        transfer.save(update_fields=["status", "updated_at"])
        return transfer

    @classmethod
    @transaction.atomic
    def ship(cls, transfer: StockTransfer, user=None) -> StockTransfer:
        transfer = StockTransfer.objects.select_for_update().get(pk=transfer.pk)
        if transfer.status != StockTransfer.STATUS_APPROVED:
            if transfer.status == StockTransfer.STATUS_IN_TRANSIT:
                return transfer
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Transfer must be approved before shipping.",
            )
        transfer.status = StockTransfer.STATUS_IN_TRANSIT
        transfer.save(update_fields=["status", "updated_at"])
        return transfer

    @classmethod
    @transaction.atomic
    def receive(cls, transfer: StockTransfer, user=None) -> StockTransfer:
        transfer = StockTransfer.objects.select_for_update().get(pk=transfer.pk)
        if transfer.status != StockTransfer.STATUS_IN_TRANSIT:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Transfer must be in transit to receive.",
            )
        for line in transfer.lines.select_related("product", "variant"):
            qty = line.quantity_approved or line.quantity_requested
            line.quantity_received = qty
            line.save(update_fields=["quantity_received", "updated_at"])
            cls._increment_target(transfer, line, qty, user)
        transfer.status = StockTransfer.STATUS_RECEIVED
        transfer.save(update_fields=["status", "updated_at"])
        return transfer

    @classmethod
    def _decrement_source(cls, transfer, line: StockTransferLine, qty: Decimal, user):
        product = line.product
        variant = line.variant
        if transfer.source_branch_id:
            StockService.decrement_branch_product(
                branch=transfer.source_branch,
                product=product,
                variant=variant,
                quantity=qty,
                movement_type=StockMovement.MOVEMENT_TRANSFER_OUT,
                reference_type="stock_transfer",
                reference_id=transfer.id,
                performed_by=user,
            )
        elif transfer.source_warehouse_id:
            StockService.decrement_warehouse_product(
                warehouse=transfer.source_warehouse,
                product=product,
                variant=variant,
                quantity=qty,
                movement_type=StockMovement.MOVEMENT_TRANSFER_OUT,
                reference_type="stock_transfer",
                reference_id=transfer.id,
                performed_by=user,
            )

    @classmethod
    def _increment_target(cls, transfer, line: StockTransferLine, qty: Decimal, user):
        product = line.product
        variant = line.variant
        if transfer.target_branch_id:
            StockService.increment_branch_product(
                branch=transfer.target_branch,
                product=product,
                variant=variant,
                quantity=qty,
                movement_type=StockMovement.MOVEMENT_TRANSFER_IN,
                reference_type="stock_transfer",
                reference_id=transfer.id,
                performed_by=user,
            )
        elif transfer.target_warehouse_id:
            StockService.increment_warehouse_product(
                warehouse=transfer.target_warehouse,
                product=product,
                variant=variant,
                quantity=qty,
                movement_type=StockMovement.MOVEMENT_TRANSFER_IN,
                reference_type="stock_transfer",
                reference_id=transfer.id,
                performed_by=user,
            )
