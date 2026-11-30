"""
AI-GLAZE Catalog Manager
Member 3 - Data, Product Catalog & Supplier Lead

Interface for the AI-GLAZE master orchestrator (app.py).
Connects the main application to the CatalogManager implementation
inside the catalog_manager package.
"""

from catalog_manager.catalog_manager import CatalogManager


# Initialize catalog manager
_manager = CatalogManager()


def get_catalog():
    """Return all available catalog products."""
    return _manager.get_catalog()


def search_by_category(category):
    """Search products by category."""
    return _manager.search_by_category(category)


def filter_by_budget_tier(tier):
    """Filter products by budget tier."""
    return _manager.filter_by_budget_tier(tier)


def get_cheaper_alternative(product_id):
    """Find a cheaper alternative for a product."""
    return _manager.get_cheaper_alternative(product_id)


if __name__ == "__main__":
    print("AI-GLAZE Catalog Manager Test")

    try:
        categories = _manager.get_categories()
        print("Available categories:", categories)

        sofas = search_by_category("sofa")
        print(f"Found {len(sofas)} sofas.")

        for sofa in sofas:
            print(
                f"{sofa.get('name', 'Unknown')}: "
                f"₹{float(sofa.get('price', 0)):,.2f} "
                f"(Supplier: {sofa.get('supplier', 'N/A')})"
            )

    except Exception as error:
        print("Catalog test failed:", error)