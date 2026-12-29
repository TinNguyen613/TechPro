"""Generates products, valid or with one deliberate defect."""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone

import factory
from factory.random import randgen

from .category_factory import BRAND_NAMES, TREE

NAME_LENGTH = 200
FIRST_DAY = datetime(2025, 1, 1, tzinfo=timezone.utc)

NOUNS = {
    "cpu": ["CPU", "Bộ vi xử lý"],
    "mainboard": ["Bo mạch chủ", "Mainboard"],
    "ram": ["RAM", "Bộ nhớ trong"],
    "ssd": ["Ổ cứng SSD", "Đĩa thể rắn"],
    "gpu": ["Card đồ họa", "VGA"],
    "psu": ["Nguồn máy tính", "Bộ nguồn"],
    "case": ["Vỏ case", "Thùng máy"],
    "chuot": ["Chuột không dây", "Chuột gaming"],
    "ban-phim": ["Bàn phím cơ", "Bàn phím"],
    "man-hinh": ["Màn hình", "Màn hình cong"],
    "may-in": ["Máy in laser", "Máy in phun màu"],
    "muc-in": ["Mực in", "Ống mực"],
}
SERIES = [
    "Sương Mai", "Đại Dương", "Ánh Dương", "Thần Tốc", "Bão Lửa", "Ưu Việt", "Êm Ái",
    "Zenith", "Ổn Định", "Lốc Xoáy", "Cực Quang", "Ngân Hà",
]  # fmt: skip
VARIANT_NAMES = ["Tiêu chuẩn", "Màu đen", "Màu trắng", "Bản cao cấp"]


@dataclass(frozen=True, slots=True)
class VariantRecord:
    sku: str
    name: str
    list_price: int
    sale_price: int
    cost_price: int
    on_hand: int
    reserved: int
    is_active: bool


@dataclass(frozen=True, slots=True)
class ProductRecord:
    number: int
    slug: str
    name: str
    category: str | None
    brand: str
    description: str
    is_active: bool
    created_at: datetime
    variants: tuple[VariantRecord, ...]


def _chance(percent):
    return randgen.randrange(100) < percent


class VariantFactory(factory.Factory):
    class Meta:
        model = VariantRecord

    sku = factory.Sequence(lambda n: f"QA-{n:07d}")
    name = "Tiêu chuẩn"
    list_price = factory.LazyFunction(lambda: randgen.randrange(5, 6_000) * 10_000)
    sale_price = factory.LazyAttribute(
        lambda o: o.list_price * (100 - randgen.choice([0, 0, 5, 10, 10, 15, 20, 35])) // 100
    )
    cost_price = factory.LazyAttribute(lambda o: max(1, o.sale_price * 80 // 100))
    on_hand = factory.LazyFunction(lambda: 0 if _chance(8) else randgen.randrange(1, 200))
    # Sometimes everything in stock is on hold, which also means sold out.
    reserved = factory.LazyAttribute(
        lambda o: o.on_hand if _chance(4) else randgen.randrange(o.on_hand // 4 + 1)
    )
    is_active = factory.LazyFunction(lambda: not _chance(5))


class ProductFactory(factory.Factory):
    """The first products are fixed edge cases, so even a run with 5 has them."""

    class Meta:
        model = ProductRecord

    class Params:
        noun = factory.LazyAttribute(lambda o: randgen.choice(NOUNS[o.category]))
        brand_name = factory.LazyFunction(lambda: randgen.choice(BRAND_NAMES))

    number = factory.Sequence(lambda n: n)
    slug = factory.LazyAttribute(lambda o: f"qa-{o.number:07d}")
    category = factory.LazyFunction(
        lambda: randgen.choice([slug for leaves in TREE.values() for slug, _ in leaves])
    )
    brand = factory.LazyAttribute(lambda o: o.brand_name.lower())
    description = factory.Faker("sentence", locale="vi_VN")
    is_active = factory.LazyAttribute(lambda o: o.number != 3 and not _chance(5))
    # Whole hours, so many products share a time and ties are really tested.
    created_at = factory.LazyFunction(
        lambda: FIRST_DAY + timedelta(hours=randgen.randrange(24 * 90))
    )

    @factory.lazy_attribute
    def name(self):
        model = f"{randgen.choice('ABKXZ')}{randgen.randrange(100, 10_000)}"
        name = f"{self.noun} {self.brand_name} {randgen.choice(SERIES)} {model}"
        if self.number == 0 or _chance(1):
            name = (name + " phiên bản đặc biệt" * 12)[: NAME_LENGTH - 1].rstrip() + "Ế"
            name += "x" * (NAME_LENGTH - len(name))
        return name

    @factory.lazy_attribute
    def variants(self):
        count = 3 if self.number == 2 else randgen.choice([1, 1, 2, 3])
        fixed = {}
        if self.number == 1:
            fixed = {"on_hand": 0, "is_active": True}
        elif self.number < 5:
            fixed = {"is_active": True}
        return tuple(
            VariantFactory(sku=f"QA-{self.number:07d}-{i + 1}", name=VARIANT_NAMES[i], **fixed)
            for i in range(count)
        )


def _variant(product, **changes):
    return replace(product, variants=(replace(product.variants[0], **changes),))


# Defect name -> how to break a valid single-variant product.
DEFECTS = {
    "duplicate_sku": lambda p, original: _variant(p, sku=original.variants[0].sku),
    "missing_name": lambda p, _: replace(p, name=""),
    "missing_sku": lambda p, _: _variant(p, sku=""),
    "zero_price": lambda p, _: _variant(p, sale_price=0),
    "negative_price": lambda p, _: _variant(p, sale_price=-1_000),
    "price_above_list": lambda p, _: _variant(p, sale_price=p.variants[0].list_price + 1),
    "negative_stock": lambda p, _: _variant(p, on_hand=-5, reserved=-5),
    "reserved_above_stock": lambda p, _: _variant(p, reserved=p.variants[0].on_hand + 1),
    "missing_category": lambda p, _: replace(p, category=None),
    "unknown_category": lambda p, _: replace(p, category="khong-ton-tai"),
    "name_too_long": lambda p, _: replace(p, name="Đ" * (NAME_LENGTH + 1)),
}


def build_defective(kind, number, original):
    """A product valid in every way except `kind`."""
    product = ProductFactory(number=number)
    product = replace(product, variants=product.variants[:1])
    return DEFECTS[kind](product, original)
