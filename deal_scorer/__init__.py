"""Use price history to tell meaningful deals from routine or inflated markdowns."""

from .scoring import Label, PricePoint, Result, Rules, score

__all__ = ["Label", "PricePoint", "Result", "Rules", "score"]
