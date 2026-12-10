from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date, datetime

from entity.vendor import Vendor


class IVendorService(ABC):
    """Contract for vendors."""

    @abstractmethod
    def get_vendor_by_id(self, vendor_id: int) -> Vendor | None:
        """Return the vendor, or None if it does not exist."""

    @abstractmethod
    def get_all_vendors(self) -> list[Vendor]:
        """Return every vendor."""

    @abstractmethod
    def add_vendor(self, vendor_data: Vendor) -> Vendor:
        """Save a new vendor and return it with its generated id."""

    @abstractmethod
    def update_vendor(self, vendor_data: Vendor) -> bool:
        """Save changes. True if the vendor existed, False otherwise."""

    @abstractmethod
    def delete_vendor(self, vendor_id: int) -> bool:
        """Delete a vendor. True if it existed, False otherwise."""

    # ---- domain operation ----
    @abstractmethod
    def is_vendor_available(self, vendor_id: int, on_date: date | datetime) -> bool:
        """True if the vendor has no booking on that date."""