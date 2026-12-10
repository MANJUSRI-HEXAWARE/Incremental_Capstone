"""Sprint 3 concurrency demo: the 4 scenarios of Section 4.6 with before/after timestamps.

Run from the project root:   python -m main.concurrency_demo
"""
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from decimal import Decimal

from entity.event import Event
from entity.general_admission_ticket import GeneralAdmissionTicket
from entity.vendor_booking import VendorBooking
from entity.venue import Venue
from exception.venue_capacity_exceeded_error import VenueCapacityExceededError
from main.demo_support import FlakyRefundGateway, banner, build_context, ok, print_refund_summary, rejected, step


def stamp() -> str:
    return datetime.now().strftime("%H:%M:%S.%f")[:-3]


# ======================================================================= scenario 1
def run_flash_sale(ctx, label: str, workers: int, requests: int = 50, capacity: int = 20,
                   latency: float = 0.03):
    """50 buyers hit a 20-seat event at the same moment."""
    venue = ctx.venue_service.add_venue(Venue(0, f"Flash Arena ({label})", "Chennai", capacity))
    event = ctx.event_service.add_event(
        Event(0, f"Flash Sale Concert ({label})", venue, datetime(2030, 6, 1, 20, 0)))
    attendees = ctx.attendee_service.get_all_attendees()

    def buy(n: int) -> str:
        time.sleep(latency)                       # simulated payment-gateway / fraud-check call (I/O wait)
        ticket = GeneralAdmissionTicket(0, event, attendees[n % len(attendees)], 500)
        try:
            # the service holds a lock around "check capacity + count the sale + save"
            ctx.ticket_service.purchase_ticket(ticket)
            return "SOLD"
        except VenueCapacityExceededError:
            return "SOLD_OUT"

    print(f"   Before: {stamp()}  ({requests} buy requests, {workers} worker(s))")
    started = time.perf_counter()
    if workers == 1:
        results = [buy(n) for n in range(requests)]
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(buy, range(requests)))
    elapsed = time.perf_counter() - started
    print(f"   After : {stamp()}  (elapsed {elapsed:.2f} s)")
    print(f"   Result: sold {results.count('SOLD')}, sold out {results.count('SOLD_OUT')}, "
          f"tickets_sold = {event.tickets_sold}/{event.venue.capacity}")
    return event, elapsed


def scenario_1() -> None:
    banner("SCENARIO 1 - PARALLEL TICKET-SALE CAPACITY CHECKS (50 buyers, 20 seats)")
    ctx = build_context()
    step("Run A: one buyer at a time")
    _, slow = run_flash_sale(ctx, "A", workers=1)
    step("Run B: 10 buyers processed at the same time (worker pool)")
    event, fast = run_flash_sale(ctx, "B", workers=10)
    print()
    if event.tickets_sold <= event.venue.capacity:
        ok(f"capacity was never exceeded; the concurrent run was about {slow / fast:.1f}x faster")
    else:
        rejected("capacity exceeded - synchronisation is broken")


# ======================================================================= scenario 2
def scenario_2() -> None:
    banner("SCENARIO 2 - BULK CANCELLATION REFUND PROCESSING")
    latency = 0.05
    ctx = build_context(gateway=FlakyRefundGateway(latency=latency))
    event = ctx.event_service.get_event_by_id(11)
    step(f"Refunding every ticket of the cancelled event '{event.event_name}' with 4 workers")
    print(f"   Before: {stamp()}")
    started = time.perf_counter()
    summary = ctx.refund_service.process_bulk_refund(11)
    elapsed = time.perf_counter() - started
    print(f"   After : {stamp()}  (elapsed {elapsed:.2f} s; "
          f"one-by-one would take about {summary.total_attempts * latency:.2f} s)")
    print()
    print_refund_summary(summary)


# ======================================================================= scenario 3
def sweep(ctx, on_date, latency: float = 0.05, workers: int = 10):
    """Ask EVERY vendor 'are you free on this date?' at the same time."""
    vendors = ctx.vendor_service.get_all_vendors()

    def check(vendor):
        time.sleep(latency)                       # simulated look-up in the vendor's own calendar (I/O wait)
        return vendor, ctx.vendor_service.is_vendor_available(vendor.vendor_id, on_date)

    print(f"   Before: {stamp()}")
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(check, vendors))
    elapsed = time.perf_counter() - started
    print(f"   After : {stamp()}  (elapsed {elapsed:.2f} s; "
          f"one-by-one would take about {len(vendors) * latency:.2f} s)")
    return results


def try_booking_set(ctx, event, results, needed: dict) -> None:
    unavailable = [v.vendor_name for v, free in results if not free]
    print(f"   Vendors free on that date: {len(results) - len(unavailable)} of {len(results)}")
    print(f"   Unavailable: {', '.join(unavailable) if unavailable else 'none'}")
    blocked = [v.vendor_name for v, free in results if not free and v.vendor_id in needed]
    if blocked:
        rejected(f"booking set NOT confirmed - unavailable: {', '.join(blocked)}")
        return
    for vendor_id, cost in needed.items():
        vendor = ctx.vendor_service.get_vendor_by_id(vendor_id)
        booking = ctx.vendor_booking_service.book_vendor(VendorBooking(0, event, vendor, cost))
        ok(str(booking))


def scenario_3() -> None:
    banner("SCENARIO 3 - VENDOR AVAILABILITY SWEEP")
    ctx = build_context()
    needed = {1: 10000, 2: 6000, 3: 8000, 4: 4000}       # catering, lighting, sound, security
    event = ctx.event_service.add_event(
        Event(0, "Holiday Concert", ctx.venue_service.get_venue_by_id(7), datetime(2026, 12, 5, 20, 0)))

    step(f"Sweep 1: proposed date {event.event_date:%d %b %Y} for '{event.event_name}'")
    try_booking_set(ctx, event, sweep(ctx, event.event_date.date()), needed)

    event.event_date = datetime(2026, 12, 10, 20, 0)
    ctx.event_service.update_event(event)
    step(f"Sweep 2: event moved to {event.event_date:%d %b %Y}")
    try_booking_set(ctx, event, sweep(ctx, event.event_date.date()), needed)


# ======================================================================= scenario 4
def load_dashboard(ctx, event, concurrent: bool, latency: float = 0.15):
    """Load 4 dashboard sections. Each one 'waits' like a separate query/API call."""
    all_tickets = ctx.ticket_service.get_all_tickets()
    all_bookings = ctx.vendor_booking_service.get_all_vendor_bookings()

    def load_sales():
        time.sleep(latency)
        mine = [t for t in all_tickets if t.event.event_id == event.event_id and not t.is_refunded]
        vip = sum(1 for t in mine if t.ticket_type == "VIP")
        return len(mine), len(mine) - vip, vip, sum((t.price for t in mine), Decimal("0.00"))

    def load_capacity():
        time.sleep(latency)
        sold, cap = event.tickets_sold, event.venue.capacity
        return sold, cap, sold * 100 / cap, event.get_remaining_capacity()

    def load_vendors():
        time.sleep(latency)
        mine = [b for b in all_bookings if b.event.event_id == event.event_id]
        return len(mine), sum((b.cost for b in mine), Decimal("0.00")), [b.vendor.vendor_name for b in mine]

    def load_profit():
        time.sleep(latency)
        return ctx.report_generator.get_event_profitability([event], all_tickets, all_bookings)[0]

    loaders = [load_sales, load_capacity, load_vendors, load_profit]
    print(f"   Before: {stamp()}")
    started = time.perf_counter()
    if concurrent:
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(fn) for fn in loaders]
            data = [f.result() for f in futures]
    else:
        data = [fn() for fn in loaders]
    elapsed = time.perf_counter() - started
    print(f"   After : {stamp()}  (elapsed {elapsed:.2f} s)")
    return data, elapsed


def scenario_4() -> None:
    banner("SCENARIO 4 - DASHBOARD LOAD (sales, capacity, vendor status, profitability)")
    ctx = build_context()
    event = ctx.event_service.get_event_by_id(5)
    step(f"Organizer dashboard for '{event.event_name}'")
    print("   Run A: the four sections loaded one after another")
    _, slow = load_dashboard(ctx, event, concurrent=False)
    print("   Run B: the four sections loaded at the same time (ThreadPoolExecutor + futures)")
    (sales, capacity, vendors, profit), fast = load_dashboard(ctx, event, concurrent=True)

    print()
    print(f"   Sales         : {sales[0]} tickets ({sales[1]} general, {sales[2]} VIP), "
          f"revenue INR {sales[3]:,.2f}")
    print(f"   Capacity      : {capacity[0]}/{capacity[1]} sold ({capacity[2]:.1f}%), "
          f"{capacity[3]} seats left")
    print(f"   Vendors       : {vendors[0]} booking(s), total cost INR {vendors[1]:,.2f} "
          f"({', '.join(vendors[2])})")
    verdict = "LOSS" if profit.profit < 0 else "PROFIT"
    print(f"   Profitability : revenue INR {profit.ticket_revenue:,.2f} - vendor cost "
          f"INR {profit.vendor_cost:,.2f} = INR {profit.profit:,.2f} ({verdict})")
    print()
    ok(f"the concurrent dashboard loaded about {slow / fast:.1f}x faster")


def main() -> None:
    banner("SPRINT 3 CONCURRENCY DEMO - 4 scenarios with before/after timestamps")
    scenario_1()
    scenario_2()
    scenario_3()
    scenario_4()
    banner("ALL 4 CONCURRENCY SCENARIOS COMPLETE")


if __name__ == "__main__":
    main()