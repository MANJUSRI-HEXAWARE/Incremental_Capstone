from entity.ticket import Ticket


class GeneralAdmissionTicket(Ticket):
    """Standard ticket (inherits everything from Ticket, overrides issue())."""

    @property
    def ticket_type(self) -> str:
        return "GeneralAdmission"

    def issue(self) -> str:
        return (f"GENERAL ADMISSION | Ticket #{self.ticket_id} | {self._event_name()} | "
                f"{self._attendee_name()} | {self.price_as_money} | General standing entry")