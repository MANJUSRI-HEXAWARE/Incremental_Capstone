class Venue:
    """A place where events are held. Rule: capacity must be greater than zero."""

    def __init__(self, venue_id: int = 0, venue_name: str = "", city: str = "", capacity: int = 1):
        self._venue_id = venue_id
        self._venue_name = venue_name
        self._city = city
        self._capacity = 1
        self.capacity = capacity          # goes through the setter, so it is validated

    # ---- getters / setters ----
    @property
    def venue_id(self) -> int:
        return self._venue_id

    @venue_id.setter
    def venue_id(self, value: int) -> None:
        self._venue_id = value

    @property
    def venue_name(self) -> str:
        return self._venue_name

    @venue_name.setter
    def venue_name(self, value: str) -> None:
        self._venue_name = value

    @property
    def city(self) -> str:
        return self._city

    @city.setter
    def city(self, value: str) -> None:
        self._city = value

    @property
    def capacity(self) -> int:
        return self._capacity

    @capacity.setter
    def capacity(self, value: int) -> None:
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise ValueError(f"Venue capacity must be greater than zero (got {value})")
        self._capacity = value

    # ---- domain behaviour ----
    def has_available_capacity(self, requested: int, already_sold: int) -> bool:
        """True if 'requested' more tickets still fit after 'already_sold' tickets."""
        if requested < 0 or already_sold < 0:
            raise ValueError("requested and already_sold cannot be negative")
        return already_sold + requested <= self._capacity

    def __str__(self) -> str:
        return f"Venue #{self._venue_id}: {self._venue_name}, {self._city} (capacity {self._capacity})"