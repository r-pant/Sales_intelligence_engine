"""Read price history from CSV, and generate synthetic history to try it on."""

import csv
import math
import random
from collections.abc import Iterable
from datetime import date, timedelta
from typing import TextIO

from .scoring import Label, PricePoint

COLUMNS = ["product", "date", "price", "was_price"]
DAYS = 150


def read_history(file: TextIO) -> dict[str, list[PricePoint]]:
    """Read rows grouped by product. Raises ValueError naming the first bad line."""
    reader = csv.DictReader(file)
    missing = {"product", "date", "price"} - set(reader.fieldnames or [])
    if missing:
        raise ValueError(f"missing column(s): {', '.join(sorted(missing))}")

    history: dict[str, list[PricePoint]] = {}
    seen: set[tuple[str, date]] = set()
    for row in reader:
        try:
            product = (row["product"] or "").strip()
            if not product:
                raise ValueError("product is empty")
            day = date.fromisoformat((row["date"] or "").strip())
            if (product, day) in seen:
                raise ValueError(f"second price for {product!r} on {day}")
            was = (row.get("was_price") or "").strip()
            point = PricePoint(
                day, _amount(row["price"]), _amount(was) if was else None
            )
        except ValueError as error:
            raise ValueError(f"line {reader.line_num}: {error}") from None
        seen.add((product, day))
        history.setdefault(product, []).append(point)
    if not history:
        raise ValueError("no price rows found")
    return history


def _amount(text: str | None) -> float:
    value = float(text or "")
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"price must be a positive number, got {text!r}")
    return value


def write_history(file: TextIO, history: dict[str, list[PricePoint]]) -> None:
    writer = csv.writer(file, lineterminator="\n")
    writer.writerow(COLUMNS)
    for product, points in history.items():
        for p in points:
            was = "" if p.was_price is None else f"{p.was_price:.2f}"
            writer.writerow([product, p.day.isoformat(), f"{p.price:.2f}", was])


# Each scenario is built to deserve one label, so the scorer can be checked.
SCENARIOS = {
    "rare-markdown": Label.MEANINGFUL,
    "sale-every-month": Label.ROUTINE,
    "raised-before-sale": Label.INFLATED,
    "was-price-never-charged": Label.INFLATED,
    "steady-price": Label.NO_DEAL,
    "new-product": Label.INSUFFICIENT,
}


def synthetic_history(
    seed: int = 7, end: date = date(2026, 1, 31), scenarios: Iterable[str] = SCENARIOS
) -> dict[str, list[PricePoint]]:
    """Generate one invented product per scenario, with daily prices up to ``end``."""
    rng = random.Random(seed)
    return {name: _generate(name, rng, end) for name in scenarios}


def _generate(name: str, rng: random.Random, end: date) -> list[PricePoint]:
    base = rng.uniform(20, 400)
    off = rng.uniform(0.20, 0.40)
    sale_days = rng.randint(3, 10)
    raised_days = rng.randint(7, 14)
    total = 20 if name == "new-product" else DAYS

    points = []
    regular = base
    for i in range(total):
        left = total - 1 - i  # days until the end; 0 is the day being scored
        if i % 14 == 0:
            regular = base * rng.uniform(0.98, 1.02)
        price, was = regular, None
        on_sale = left < sale_days

        if name in ("rare-markdown", "new-product") and on_sale:
            price, was = base * (1 - off), base
        elif name == "sale-every-month" and left % 30 < 10:
            price, was = base * (1 - off), base
        elif name == "raised-before-sale":
            raised = base * (1 + off)
            if on_sale:
                price, was = base * 0.98, raised
            elif left < sale_days + raised_days:
                price = raised
        elif name == "was-price-never-charged":
            was = base / (1 - off)
        points.append(
            PricePoint(
                end - timedelta(days=left),
                round(price, 2),
                None if was is None else round(was, 2),
            )
        )
    return points
