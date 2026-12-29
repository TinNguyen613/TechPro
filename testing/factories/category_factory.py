"""Categories and brands of the generated shop. Slugs match the site's illustrations."""

from dataclasses import dataclass

import factory


@dataclass(frozen=True, slots=True)
class CategoryRecord:
    slug: str
    name: str
    parent: str | None = None


@dataclass(frozen=True, slots=True)
class BrandRecord:
    slug: str
    name: str


class CategoryFactory(factory.Factory):
    class Meta:
        model = CategoryRecord

    slug = factory.Sequence(lambda n: f"danh-muc-{n}")
    name = factory.LazyAttribute(lambda o: o.slug.replace("-", " ").capitalize())
    parent = None


class BrandFactory(factory.Factory):
    class Meta:
        model = BrandRecord

    name = factory.Sequence(lambda n: f"Hãng {n}")
    slug = factory.LazyAttribute(lambda o: o.name.lower().replace(" ", "-"))


TREE = {
    ("linh-kien", "Linh kiện máy tính"): [
        ("cpu", "CPU"),
        ("mainboard", "Mainboard"),
        ("ram", "RAM"),
        ("ssd", "SSD"),
        ("gpu", "Card đồ họa"),
        ("psu", "Nguồn máy tính"),
        ("case", "Vỏ case"),
    ],
    ("phu-kien", "Phụ kiện máy tính"): [
        ("chuot", "Chuột"),
        ("ban-phim", "Bàn phím"),
        ("man-hinh", "Màn hình"),
    ],
    ("thiet-bi-in", "Thiết bị in ấn"): [("may-in", "Máy in"), ("muc-in", "Mực in")],
}
BRAND_NAMES = """Intel AMD ASUS MSI Gigabyte Kingston Corsair Samsung NZXT Logitech Keychron
Dell LG Canon Epson Brother HP Acer Lenovo Razer""".split()


def build_categories():
    """Parents first, so they can be inserted in this order."""
    roots = [CategoryFactory(slug=slug, name=name) for slug, name in TREE]
    leaves = [
        CategoryFactory(slug=slug, name=name, parent=root)
        for (root, _), children in TREE.items()
        for slug, name in children
    ]
    return roots + leaves


def build_brands():
    return [BrandFactory(name=name) for name in BRAND_NAMES]
