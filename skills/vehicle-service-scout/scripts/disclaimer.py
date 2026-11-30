"""Single source of truth for the Vehicle Service Scout user-facing disclaimer."""

from __future__ import annotations

DISCLAIMER_SHORT = (
    "Disclaimer: Provided \"as is\" with no guarantees of any kind. All prices, estimates, "
    "shop details, ratings, recall data, and diagnostic suggestions are informational only "
    "and may be incomplete, outdated, or wrong. Not professional mechanical, legal, or "
    "financial advice. Always verify with the shop and a qualified mechanic. Use at your own "
    "risk; the authors accept no liability for any loss, damage, or injury arising from its use."
)

DISCLAIMER_POINTS: tuple[str, ...] = (
    "Cost figures are rough estimates, not quotes. Only a written quote from a shop reflects what you will actually pay.",
    "Shop listings, ratings, reviews, BBB data, certifications, warranty terms, distances, and NHTSA recall data "
    "come from third parties and automated parsing, and may be inaccurate or out of date.",
    "Rankings are the output of a configurable algorithm, not an endorsement of any business.",
    "Diagnostic suggestions are not a substitute for an in-person inspection. If a safety issue is possible, do not drive the vehicle.",
)
