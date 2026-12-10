from entity.ticket import Ticket


class VipTicket(Ticket):
    """Premium ticket: adds perks (stored as an immutable tuple) and overrides issue()."""

    DEFAULT_PERKS = ("Priority entry", "Lounge access", "Meet & greet")

    def __init__(self, ticket_id: int = 0, event=None, attendee=None, price=0,
                 perks=None, purchase_date=None):
        super().__init__(ticket_id, event, attendee, price, purchase_date)
        self._perks = ()
        self.perks = perks if perks is not None else VipTicket.DEFAULT_PERKS

    @property
    def perks(self) -> tuple:
        return self._perks

    @perks.setter
    def perks(self, value) -> None:
        if isinstance(value, str):
            value = (value,)
        self._perks = tuple(str(p) for p in value)     # tuple = cannot be modified from outside

    @property
    def ticket_type(self) -> str:
        return "VIP"

    def issue(self) -> str:
        perks_text = ", ".join(self._perks) if self._perks else "none"
        return (f"VIP | Ticket #{self.ticket_id} | {self._event_name()} | "
                f"{self._attendee_name()} | {self.price_as_money} | Perks: {perks_text}")