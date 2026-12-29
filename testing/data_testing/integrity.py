"""Finds defective product records, in a raw list and in the database."""

from collections import defaultdict

from testing.factories.product_factory import NAME_LENGTH


def find_defects(records, categories, brands):
    """Scan every record. Returns {record number: set of defect names}."""
    found = defaultdict(set)
    seen = set()
    for r in records:
        if not r.name.strip():
            found[r.number].add("missing_name")
        if len(r.name) > NAME_LENGTH:
            found[r.number].add("name_too_long")
        if r.category is None:
            found[r.number].add("missing_category")
        elif r.category not in categories:
            found[r.number].add("unknown_category")
        if r.brand not in brands:
            found[r.number].add("unknown_brand")
        for v in r.variants:
            if not v.sku.strip():
                found[r.number].add("missing_sku")
            elif v.sku in seen:
                found[r.number].add("duplicate_sku")
            seen.add(v.sku)
            if v.sale_price == 0:
                found[r.number].add("zero_price")
            elif v.sale_price < 0:
                found[r.number].add("negative_price")
            elif v.sale_price > v.list_price:
                found[r.number].add("price_above_list")
            if v.on_hand < 0:
                found[r.number].add("negative_stock")
            elif not 0 <= v.reserved <= v.on_hand:
                found[r.number].add("reserved_above_stock")
    return dict(found)


# Each query lists the ids of bad rows; a healthy database returns none.
AUDITS = {
    "duplicate_sku": """SELECT max(id) FROM catalog_productvariant
        GROUP BY upper(trim(sku)) HAVING count(*) > 1""",
    "missing_sku": "SELECT id FROM catalog_productvariant WHERE trim(sku) = ''",
    "missing_name": "SELECT id FROM catalog_product WHERE trim(name) = ''",
    "bad_price": """SELECT id FROM catalog_productvariant
        WHERE sale_price <= 0 OR sale_price > list_price""",
    "bad_stock": """SELECT id FROM catalog_productvariant
        WHERE on_hand < 0 OR reserved < 0 OR reserved > on_hand""",
    "product_without_category": """SELECT p.id FROM catalog_product p
        LEFT JOIN catalog_category c ON c.id = p.category_id WHERE c.id IS NULL""",
    "product_without_brand": """SELECT p.id FROM catalog_product p
        LEFT JOIN catalog_brand b ON b.id = p.brand_id WHERE b.id IS NULL""",
    "variant_without_product": """SELECT v.id FROM catalog_productvariant v
        LEFT JOIN catalog_product p ON p.id = v.product_id WHERE p.id IS NULL""",
    "category_without_parent": """SELECT c.id FROM catalog_category c
        LEFT JOIN catalog_category p ON p.id = c.parent_id
        WHERE c.parent_id IS NOT NULL AND p.id IS NULL""",
}


def audit_database(cursor):
    """Check every row of the catalog. Returns {audit name: [ids]} for failures only."""
    found = {}
    for name, sql in AUDITS.items():
        cursor.execute(sql)
        ids = [row[0] for row in cursor.fetchall()]
        if ids:
            found[name] = ids
    return found
