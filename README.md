# Sales Intelligence Engine

An independent work in progress exploring how product price history could help distinguish meaningful deals from temporary markdowns.

## Current status

The first working piece is a small command-line deal scorer. It reads a product's price history and labels the current price, with the reason in plain words. It has only been run on synthetic data. It is not a completed product, and no real-world accuracy is claimed.

## Try it

You need Python 3.10 or later. There is nothing else to install.

```sh
python -m deal_scorer score examples/prices.csv
```

```text
PRODUCT                  LABEL                  PRICE   USUAL  WHY
rare-markdown            meaningful            110.13  141.57  22% below the usual price, and this cheap on no earlier day in the window.
sale-every-month         routine               256.09  378.80  It was this cheap or cheaper on 33% of days.
raised-before-sale       inflated               89.56   91.27  Advertised as 20% off, but 2% below the usual price; the 'was' price applied on 8% of days.
was-price-never-charged  inflated              134.49  134.49  Advertised as 30% off, but no lower than the usual price; the 'was' price applied on 0% of days.
steady-price             no-deal               357.22  355.00  The price is close to or above its usual level.
new-product              insufficient-history   92.63       -  Days of earlier prices known: 12; 30 needed.
```

Add `--json` for machine-readable output, or `--as-of 2026-01-15` to judge prices on an earlier day.

To score your own data, use a CSV with one row per product and date. Dates are `YYYY-MM-DD`. `was_price` is the "was" price the seller advertises, and is optional.

```csv
product,date,price,was_price
kettle,2026-01-01,40.00,
kettle,2026-01-02,30.00,40.00
```

`python -m deal_scorer sample --seed 1` prints a new set of synthetic prices.

## How it decides

The current price is compared with the 90 days before it took effect. Prices are weighted by how many days they lasted, and the usual price is the median.

| Label | Meaning |
| --- | --- |
| `meaningful` | At least 10% below the usual price, and rarely this cheap |
| `routine` | This cheap or cheaper on at least 20% of days |
| `inflated` | The "was" price was charged on under 25% of days, and the real saving is less than half the advertised one |
| `no-deal` | Too small a saving to matter, or none |
| `insufficient-history` | Fewer than 30 days of known prices, or the latest price is out of date |

Once a price has lasted more than 30 days, it counts as part of its own history, so a permanent price cut stops looking like a deal.

## Assumptions and limits

- The thresholds are starting assumptions, not values fitted to real data. They are all in `Rules` in `deal_scorer/scoring.py`.
- A price is assumed to hold until the next row, for up to 14 days. Longer gaps count as unknown.
- Each product is judged only against itself. Seasonality, competitor prices, stock and shipping are ignored.
- The synthetic products are built to match one label each, so passing on them shows the rules work as written, not that they suit real shops.

## Tests

```sh
python -m unittest discover -s tests
```
