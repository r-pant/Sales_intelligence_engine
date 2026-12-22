"""Label a product's current price by comparing it with its own history.

A price is assumed to hold from one observation until the next, so every
share and median here is weighted by days, not by number of rows.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum


class Label(str, Enum):
    MEANINGFUL = "meaningful"
    ROUTINE = "routine"
    INFLATED = "inflated"
    NO_DEAL = "no-deal"
    INSUFFICIENT = "insufficient-history"


@dataclass(frozen=True)
class PricePoint:
    day: date
    price: float
    was_price: float | None = None  # the "was" price the seller advertises


@dataclass(frozen=True)
class Rules:
    """Thresholds. These are starting assumptions, not values fitted to real data."""

    window_days: int = 90  # how far back "usual" looks
    min_history_days: int = 30  # known days needed before judging
    settled_days: int = 30  # a price held longer than this counts as history itself
    max_carry_days: int = 14  # how long one observation is trusted without a newer one
    same_price: float = 0.01  # prices within 1% count as the same
    notable_discount: float = 0.05  # smaller markdowns are ignored
    meaningful_discount: float = 0.10  # real saving needed for "meaningful"
    routine_share: float = 0.20  # share of days at this price or lower
    was_price_share: float = 0.25  # share of days a "was" price should have been charged


@dataclass(frozen=True)
class Result:
    label: Label
    reason: str
    as_of: date
    price: float | None = None
    usual_price: float | None = None
    real_discount: float | None = None
    claimed_discount: float | None = None
    share_at_or_below: float | None = None


def score(
    history: list[PricePoint], as_of: date | None = None, rules: Rules = Rules()
) -> Result:
    """Label the price in effect on ``as_of`` (default: the latest observation)."""
    points = sorted(history, key=lambda p: p.day)
    if as_of is not None:
        points = [p for p in points if p.day <= as_of]
    elif points:
        as_of = points[-1].day
    else:
        raise ValueError("history is empty and no as_of date was given")

    if not points:
        return Result(Label.INSUFFICIENT, "No prices on or before this date.", as_of)
    current = points[-1]
    if (as_of - current.day).days > rules.max_carry_days:
        return Result(
            Label.INSUFFICIENT,
            f"The latest price is {(as_of - current.day).days} days old.",
            as_of,
        )

    baseline = _baseline(points, as_of, rules)
    known_days = sum(days for _, days in baseline)
    if known_days < rules.min_history_days:
        return Result(
            Label.INSUFFICIENT,
            f"Days of earlier prices known: {known_days}; {rules.min_history_days} needed.",
            as_of,
            current.price,
        )

    price, was = current.price, current.was_price
    usual = _weighted_median(baseline)
    real = 1 - price / usual
    claimed = 1 - price / was if was else None
    at_or_below = _share(baseline, lambda p: p <= price * (1 + rules.same_price))

    def result(label: Label, reason: str) -> Result:
        return Result(label, reason, as_of, price, usual, real, claimed, at_or_below)

    if max(real, claimed or 0) < rules.notable_discount:
        return result(Label.NO_DEAL, "The price is close to or above its usual level.")

    if claimed is not None and claimed >= rules.notable_discount:
        was_charged = _share(baseline, lambda p: p >= was * (1 - rules.same_price))
        if was_charged < rules.was_price_share and real < claimed / 2:
            saving = f"{real:.0%} below" if real >= 0.005 else "no lower than"
            return result(
                Label.INFLATED,
                f"Advertised as {claimed:.0%} off, but {saving} the usual price; "
                f"the 'was' price applied on {was_charged:.0%} of days.",
            )

    if at_or_below >= rules.routine_share:
        return result(
            Label.ROUTINE, f"It was this cheap or cheaper on {at_or_below:.0%} of days."
        )
    if real >= rules.meaningful_discount:
        rarity = f"on only {at_or_below:.0%} of days" if at_or_below else "on no earlier day"
        return result(
            Label.MEANINGFUL,
            f"{real:.0%} below the usual price, and this cheap {rarity} in the window.",
        )
    return result(Label.NO_DEAL, f"Only {max(real, 0):.0%} below the usual price.")


def _baseline(
    points: list[PricePoint], as_of: date, rules: Rules
) -> list[tuple[float, int]]:
    """Return (price, days) for the window that the current price is judged against.

    A recent price change is left out of its own baseline. Once it has lasted
    longer than ``settled_days`` it is part of what shoppers usually pay.
    """
    current = points[-1].price
    run_start = as_of
    for point in reversed(points):
        if abs(point.price - current) > current * rules.same_price:
            break
        run_start = point.day
    settled = (as_of - run_start).days > rules.settled_days
    end = as_of if settled else run_start
    start = end - timedelta(days=rules.window_days)

    baseline = []
    for i, point in enumerate(points):
        until = points[i + 1].day if i + 1 < len(points) else end
        until = min(until, end, point.day + timedelta(days=rules.max_carry_days))
        days = (until - max(point.day, start)).days
        if days > 0:
            baseline.append((point.price, days))
    return baseline


def _weighted_median(baseline: list[tuple[float, int]]) -> float:
    half = sum(days for _, days in baseline) / 2
    seen = 0
    for price, days in sorted(baseline):
        seen += days
        if seen >= half:
            return price
    raise ValueError("baseline is empty")


def _share(baseline: list[tuple[float, int]], matches) -> float:
    return sum(d for p, d in baseline if matches(p)) / sum(d for _, d in baseline)
