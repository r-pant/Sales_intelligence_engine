"""Command line: ``sample`` writes synthetic prices, ``score`` labels them."""

import argparse
import json
import sys
from dataclasses import asdict
from datetime import date

from .data import read_history, synthetic_history, write_history
from .scoring import Result, score


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="deal-scorer", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    sample = commands.add_parser("sample", help="write synthetic price history as CSV")
    sample.add_argument("--seed", type=int, default=7)

    scoring = commands.add_parser("score", help="label the current price of each product")
    scoring.add_argument("csv", help="CSV with product, date, price and optional was_price")
    scoring.add_argument(
        "--as-of",
        type=date.fromisoformat,
        metavar="YYYY-MM-DD",
        help="judge prices on this day (default: each product's latest date)",
    )
    scoring.add_argument("--json", action="store_true", help="print JSON, not a table")
    args = parser.parse_args(argv)

    if args.command == "sample":
        write_history(sys.stdout, synthetic_history(args.seed))
        return 0

    try:
        with open(args.csv, newline="", encoding="utf-8-sig") as file:
            history = read_history(file)
    except (OSError, ValueError) as error:
        print(f"deal-scorer: {args.csv}: {error}", file=sys.stderr)
        return 2

    results = {name: score(points, args.as_of) for name, points in history.items()}
    print(_as_json(results) if args.json else _as_table(results))
    return 0


def _as_json(results: dict[str, Result]) -> str:
    rows = [{"product": name, **asdict(result)} for name, result in results.items()]
    return json.dumps(rows, indent=2, default=str)


def _as_table(results: dict[str, Result]) -> str:
    rows = [("PRODUCT", "LABEL", "PRICE", "USUAL", "WHY")]
    for name, r in results.items():
        rows.append((name, r.label.value, _money(r.price), _money(r.usual_price), r.reason))
    widths = [max(len(row[i]) for row in rows) for i in range(4)]
    return "\n".join(
        f"{a:<{widths[0]}}  {b:<{widths[1]}}  {c:>{widths[2]}}  {d:>{widths[3]}}  {e}"
        for a, b, c, d, e in rows
    )


def _money(value: float | None) -> str:
    return "-" if value is None else f"{value:.2f}"
