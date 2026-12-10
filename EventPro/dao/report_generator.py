from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class EventProfit:
    """One row of the profitability report."""
    event: object
    ticket_revenue: Decimal
    vendor_cost: Decimal

    @property
    def profit(self) -> Decimal:
        return self.ticket_revenue - self.vendor_cost       # may be negative (a loss)


class ReportGenerator:
    """Builds reports from collections that are already loaded.

    Rule used by every report: refunded tickets are not sales, so they are ignored.
    Every method returns an empty list when the input is empty.
    """

    @staticmethod
    def _active(tickets) -> list:
        return [t for t in (tickets or []) if t.event is not None and not t.is_refunded]

    def get_top_grossing_events(self, tickets, top_n: int) -> list:
        """Group tickets by event, sum the price, return the top_n as [(event, revenue)]."""
        if top_n is None or top_n <= 0:
            return []
        revenue: dict = defaultdict(lambda: Decimal("0.00"))
        events: dict = {}
        for t in self._active(tickets):
            events[t.event.event_id] = t.event
            revenue[t.event.event_id] += t.price
        ranked = sorted(((events[k], total) for k, total in revenue.items()),
                        key=lambda pair: (-pair[1], pair[0].event_id))
        return ranked[:top_n]

    def get_venues_near_capacity(self, events, threshold_percent: float) -> list:
        """Events whose sold/capacity ratio is MORE than the threshold: [(event, percent_full)]."""
        if not 0 <= threshold_percent <= 100:
            raise ValueError("threshold_percent must be between 0 and 100")
        rows = [(e, e.tickets_sold * 100 / e.venue.capacity)
                for e in (events or [])
                if e.tickets_sold * 100 > threshold_percent * e.venue.capacity]
        return sorted(rows, key=lambda pair: (-pair[1], pair[0].event_id))

    def get_vendor_utilization(self, bookings) -> list:
        """Group bookings by vendor and count them: [(vendor, count)], highest first."""
        counts: Counter = Counter()
        vendors: dict = {}
        for b in (bookings or []):
            if b.vendor is None:
                continue
            vendors[b.vendor.vendor_id] = b.vendor
            counts[b.vendor.vendor_id] += 1
        return sorted(((vendors[k], c) for k, c in counts.items()),
                      key=lambda pair: (-pair[1], pair[0].vendor_name.lower()))

    def get_monthly_ticket_sales(self, tickets) -> list:
        """Group tickets by purchase month: [('2026-03', count)], oldest month first."""
        counts = Counter(f"{t.purchase_date:%Y-%m}" for t in self._active(tickets))
        return sorted(counts.items())

    def get_event_profitability(self, events, tickets, bookings) -> list:
        """For each event: ticket revenue minus total vendor cost. Returns [EventProfit], best first."""
        revenue: dict = defaultdict(lambda: Decimal("0.00"))
        for t in self._active(tickets):
            revenue[t.event.event_id] += t.price
        cost: dict = defaultdict(lambda: Decimal("0.00"))
        for b in (bookings or []):
            if b.event is not None:
                cost[b.event.event_id] += b.cost
        rows = [EventProfit(e, revenue[e.event_id], cost[e.event_id]) for e in (events or [])]
        return sorted(rows, key=lambda r: (-r.profit, r.event.event_id))

    def get_repeat_attendees(self, tickets, min_events: int) -> list:
        """Attendees who attended MORE than min_events DISTINCT events: [(attendee, count)]."""
        if min_events < 0:
            raise ValueError("min_events cannot be negative")
        events_by_person: dict = defaultdict(set)
        people: dict = {}
        for t in self._active(tickets):
            if t.attendee is None:
                continue
            people[t.attendee.attendee_id] = t.attendee
            events_by_person[t.attendee.attendee_id].add(t.event.event_id)
        rows = [(people[k], len(v)) for k, v in events_by_person.items() if len(v) > min_events]
        return sorted(rows, key=lambda pair: (-pair[1], pair[0].attendee_id))