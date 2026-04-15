from typing import Dict, List


def combine_price_offers(*offer_groups: List[Dict]) -> List[Dict]:
    merged = []
    seen = set()

    for group in offer_groups:
        for offer in group:
            key = (
                offer.get("platform", "").lower(),
                offer.get("title", "").lower(),
                offer.get("format", "").lower(),
                offer.get("price_text", "").lower(),
                offer.get("link", ""),
            )
            if key in seen:
                continue
            seen.add(key)
            merged.append(offer)

    merged.sort(
        key=lambda item: (
            item.get("price_value") is None,
            item.get("price_value") if item.get("price_value") is not None else float("inf"),
        )
    )
    return merged
