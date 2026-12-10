from __future__ import annotations

from datetime import date, datetime

from dao.database_context import DatabaseContext, raise_if_foreign_key
from dao.i_vendor_service import IVendorService
from dao.row_mappers import to_vendor
from entity.helpers import to_date
from entity.vendor import Vendor
from exception.database_operation_error import DatabaseOperationError


class VendorService(IVendorService):
    connection = None

    _SELECT = "SELECT VendorID, VendorName, ServiceType FROM Vendor"

    def __init__(self, context: DatabaseContext | None = None) -> None:
        self._db = context if context is not None else DatabaseContext()
        VendorService.connection = self._db.connection

    @staticmethod
    def _validate(vendor: Vendor) -> None:
        if not vendor.vendor_name.strip():
            raise ValueError("Vendor name is required")
        if not vendor.service_type.strip():
            raise ValueError("Vendor service type is required")

    def get_vendor_by_id(self, vendor_id: int) -> Vendor | None:
        row = self._db.fetch_one(self._SELECT + " WHERE VendorID = ?", (vendor_id,))
        return to_vendor(row) if row is not None else None

    def get_all_vendors(self) -> list[Vendor]:
        return [to_vendor(r) for r in self._db.fetch_all(self._SELECT + " ORDER BY VendorID")]

    def add_vendor(self, vendor_data: Vendor) -> Vendor:
        self._validate(vendor_data)
        vendor_data.vendor_id = self._db.insert(
            "INSERT INTO Vendor (VendorName, ServiceType) OUTPUT INSERTED.VendorID VALUES (?, ?)",
            (vendor_data.vendor_name, vendor_data.service_type))
        return vendor_data

    def update_vendor(self, vendor_data: Vendor) -> bool:
        self._validate(vendor_data)
        changed = self._db.execute(
            "UPDATE Vendor SET VendorName = ?, ServiceType = ? WHERE VendorID = ?",
            (vendor_data.vendor_name, vendor_data.service_type, vendor_data.vendor_id))
        return changed > 0

    def delete_vendor(self, vendor_id: int) -> bool:
        try:
            return self._db.execute("DELETE FROM Vendor WHERE VendorID = ?", (vendor_id,)) > 0
        except DatabaseOperationError as e:
            raise_if_foreign_key(e, f"Cannot delete vendor #{vendor_id}: bookings still refer to it")
            raise

    # ---- domain operation ----
    def is_vendor_available(self, vendor_id: int, on_date: date | datetime) -> bool:
        if self.get_vendor_by_id(vendor_id) is None:
            raise ValueError(f"Vendor #{vendor_id} not found")
        row = self._db.fetch_one(
            "SELECT COUNT(*) FROM VendorBooking WHERE VendorID = ? AND BookingDate = ?",
            (vendor_id, to_date(on_date)))
        return row[0] == 0