```python
"""
AI-GLAZE Catalog Manager
Member 3: Data, Product Catalog & Supplier Lead

Provides:
- Indian market product catalog access
- Product category filtering
- Budget tier filtering
- SigLIP visual product search
- Cheaper visually similar alternatives
"""

from pathlib import Path
from typing import Any

from catalog_manager.catalog_manager import CatalogManager


BASE_DIR = Path(__file__).resolve().parent

_catalog = None


def get_catalog() -> CatalogManager:
    """Return a reusable CatalogManager instance."""
    global _catalog

    if _catalog is None:
        _catalog = CatalogManager()

    return _catalog


def search_by_category(category: str) -> list[dict[str, Any]]:
    """Return all products belonging to a category."""

    cm = get_catalog()
    cat = category.strip().lower()

    return [
        dict(product)
        for product in cm.metadata
        if str(product.get("category", "")).strip().lower() == cat
    ]


def filter_by_budget_tier(tier: str) -> list[dict[str, Any]]:
    """Return products matching budget, mid, or luxury tiers."""

    cm = get_catalog()
    selected_tier = tier.strip().lower()

    return [
        dict(product)
        for product in cm.metadata
        if str(product.get("tier", "")).strip().lower() == selected_tier
    ]


def get_cheaper_alternative(
    item_id_or_dict,
    cheaper_than: bool = True,
    top_k: int = 3
) -> list[dict[str, Any]]:
    """Find visually similar cheaper product alternatives."""

    cm = get_catalog()

    if isinstance(item_id_or_dict, dict):
        item_id = str(item_id_or_dict.get("id"))
    else:
        item_id = str(item_id_or_dict)

    try:
        return cm.get_alternatives(
            item_id=item_id,
            cheaper_than=cheaper_than,
            top_k=top_k
        )
    except Exception as error:
        print(f"Alternative lookup note: {error}")
        return []


if __name__ == "__main__":
    cm = get_catalog()

    print(f"Catalog loaded with {len(cm.metadata)} products.")

    categories = sorted({
        str(product.get("category", ""))
        for product in cm.metadata
    })

    print("Available categories:", categories)

    sofas = search_by_category("sofa")

    print(f"Found {len(sofas)} sofas.")

    for sofa in sofas:
        print(
            f"- {sofa.get('name')}: "
            f"₹{float(sofa.get('price', 0)):,.2f} "
            f"(Supplier: {sofa.get('supplier', 'N/A')})"
        )
``````python
"""
AI-GLAZE Catalog Manager
Member 3: Data, Product Catalog & Supplier Lead

Provides:
- Indian market product catalog access
- Product category filtering
- Budget tier filtering
- SigLIP visual product search
- Cheaper visually similar alternatives
"""

from pathlib import Path
from typing import Any

from catalog_manager.catalog_manager import CatalogManager


BASE_DIR = Path(__file__).resolve().parent

_catalog = None


def get_catalog() -> CatalogManager:
    """Return a reusable CatalogManager instance."""
    global _catalog

    if _catalog is None:
        _catalog = CatalogManager()

    return _catalog


def search_by_category(category: str) -> list[dict[str, Any]]:
    """Return all products belonging to a category."""

    cm = get_catalog()
    cat = category.strip().lower()

    return [
        dict(product)
        for product in cm.metadata
        if str(product.get("category", "")).strip().lower() == cat
    ]


def filter_by_budget_tier(tier: str) -> list[dict[str, Any]]:
    """Return products matching budget, mid, or luxury tiers."""

    cm = get_catalog()
    selected_tier = tier.strip().lower()

    return [
        dict(product)
        for product in cm.metadata
        if str(product.get("tier", "")).strip().lower() == selected_tier
    ]


def get_cheaper_alternative(
    item_id_or_dict,
    cheaper_than: bool = True,
    top_k: int = 3
) -> list[dict[str, Any]]:
    """Find visually similar cheaper product alternatives."""

    cm = get_catalog()

    if isinstance(item_id_or_dict, dict):
        item_id = str(item_id_or_dict.get("id"))
    else:
        item_id = str(item_id_or_dict)

    try:
        return cm.get_alternatives(
            item_id=item_id,
            cheaper_than=cheaper_than,
            top_k=top_k
        )
    except Exception as error:
        print(f"Alternative lookup note: {error}")
        return []


if __name__ == "__main__":
    cm = get_catalog()

    print(f"Catalog loaded with {len(cm.metadata)} products.")

    categories = sorted({
        str(product.get("category", ""))
        for product in cm.metadata
    })

    print("Available categories:", categories)

    sofas = search_by_category("sofa")

    print(f"Found {len(sofas)} sofas.")

    for sofa in sofas:
        print(
            f"- {sofa.get('name')}: "
            f"₹{float(sofa.get('price', 0)):,.2f} "
            f"(Supplier: {sofa.get('supplier', 'N/A')})"
        )
```