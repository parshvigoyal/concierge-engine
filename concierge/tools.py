"""Deterministic tools the concierge can call: availability and pricing,
early check-in, late check-out, and booking holds.

Tools never guess: every answer is computed from the calendar and rate card,
and every result carries the facts used, so the verifier can check the reply.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import date, timedelta

from .property_data import CALENDAR_OFFSETS, GUEST_BOOKING_OFFSET, PROPERTY


@dataclass
class ToolResult:
    tool: str
    ok: bool
    data: dict = field(default_factory=dict)
    facts: list = field(default_factory=list)     # strings the reply may state


class Calendar:
    def __init__(self, today: date | None = None):
        self.today = today or date.today()
        self.booked = [(self.today + timedelta(days=a), self.today + timedelta(days=b)) for a, b in CALENDAR_OFFSETS]
        g = GUEST_BOOKING_OFFSET
        self.guest_stay = (self.today + timedelta(days=g[0]), self.today + timedelta(days=g[1]))
        self.booked.append(self.guest_stay)
        self.holds: dict[str, dict] = {}

    def night_booked(self, d: date) -> bool:
        return any(s <= d < e for s, e in self.booked) or any(
            h["start"] <= d < h["end"] for h in self.holds.values())

    def arrival_on(self, d: date) -> bool:
        return any(s == d for s, _ in self.booked if (s, _) != self.guest_stay)


def nightly_rate(d: date) -> int:
    (pm, pd), (em, ed) = PROPERTY["peak_season"]
    in_peak = (d.month == pm and d.day >= pd) or (d.month == em and d.day <= ed)
    if in_peak:
        return PROPERTY["rates"]["peak"]
    return PROPERTY["rates"]["weekend"] if d.weekday() in (4, 5) else PROPERTY["rates"]["weekday"]


def quote(start: date, end: date) -> tuple[int, list[tuple[date, int]]]:
    nights = [(start + timedelta(days=i), nightly_rate(start + timedelta(days=i))) for i in range((end - start).days)]
    return sum(r for _, r in nights), nights


def check_availability(cal: Calendar, start: date, end: date, guests: int | None) -> ToolResult:
    if start < cal.today:
        return ToolResult("check_availability", False, {"reason": "past"}, [])
    if guests and guests > PROPERTY["max_guests"]:
        return ToolResult("check_availability", False, {"reason": "too_many", "max": PROPERTY["max_guests"]},
                          [str(PROPERTY["max_guests"])])
    clashes = [start + timedelta(days=i) for i in range((end - start).days) if cal.night_booked(start + timedelta(days=i))]
    total, nights = quote(start, end)
    facts = [f"{total:,}", str(len(nights))] + [f"{r:,}" for _, r in nights]
    if clashes:
        # suggest the next free window of the same length
        n = (end - start).days
        probe = start
        for _ in range(90):
            probe += timedelta(days=1)
            if all(not cal.night_booked(probe + timedelta(days=i)) for i in range(n)):
                break
        alt_total, _ = quote(probe, probe + timedelta(days=n))
        facts += [f"{alt_total:,}"]
        return ToolResult("check_availability", False,
                          {"reason": "booked", "clashes": clashes, "alt_start": probe,
                           "alt_end": probe + timedelta(days=n), "alt_total": alt_total, "nights": n}, facts)
    return ToolResult("check_availability", True,
                      {"start": start, "end": end, "nights": len(nights), "total": total,
                       "per_night": sorted({r for _, r in nights}), "guests": guests}, facts)


def early_checkin(cal: Calendar) -> ToolResult:
    arrival = cal.guest_stay[0]
    night_before = arrival - timedelta(days=1)
    ok = not cal.night_booked(night_before)
    facts = [PROPERTY["early_checkin_from"], f"{PROPERTY['early_checkin_fee']:,}", PROPERTY["checkin"]]
    return ToolResult("early_checkin", ok, {"date": arrival, "from": PROPERTY["early_checkin_from"],
                                             "fee": PROPERTY["early_checkin_fee"]}, facts)


def late_checkout(cal: Calendar) -> ToolResult:
    departure = cal.guest_stay[1]
    ok = not cal.arrival_on(departure)
    facts = [PROPERTY["late_checkout_until"], f"{PROPERTY['late_checkout_fee']:,}", PROPERTY["checkout"]]
    return ToolResult("late_checkout", ok, {"date": departure, "until": PROPERTY["late_checkout_until"],
                                             "fee": PROPERTY["late_checkout_fee"]}, facts)


def idempotency_key(guest_id: str, start: date, end: date, guests: int | None) -> str:
    return hashlib.sha1(f"{guest_id}|{start}|{end}|{guests}".encode()).hexdigest()[:8].upper()


def create_hold(cal: Calendar, guest_id: str, start: date, end: date, guests: int | None) -> ToolResult:
    """Place a 24-hour hold. The same request twice returns the same hold
    (idempotent), so a double-tapped 'yes' never creates two bookings."""
    key = idempotency_key(guest_id, start, end, guests)
    if key in cal.holds:
        h = cal.holds[key]
        return ToolResult("create_hold", True, {**h, "duplicate": True}, [h["hold_id"], f"{h['total']:,}"])
    avail = check_availability(cal, start, end, guests)
    if not avail.ok:
        return ToolResult("create_hold", False, avail.data, avail.facts)
    total = avail.data["total"]
    advance = round(total * 0.3)
    h = {"hold_id": f"HLD-{key}", "start": start, "end": end, "guests": guests, "total": total,
         "advance": advance, "duplicate": False}
    cal.holds[key] = h
    return ToolResult("create_hold", True, h, [h["hold_id"], f"{total:,}", f"{advance:,}"])
