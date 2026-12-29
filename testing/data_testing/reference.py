"""The reference: what the shop must show, worked out from the generated records.

It never touches the database or the shop's own code, so a mistake there cannot
hide itself by also changing the expected result.
"""

import re
import unicodedata
from dataclasses import dataclass

TONES = {"\u0300", "\u0301", "\u0303", "\u0309", "\u0323"}


@dataclass(frozen=True, slots=True)
class Card:
    """What one product card on the list page shows."""

    slug: str
    sku: str
    name: str
    sale_price: int
    list_price: int
    in_stock: bool
    variant_count: int


def fold(text):
    """Lower case without accents: "Đĩa Ổ" -> "dia o"."""
    decomposed = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()


def alphabet_key(text):
    """Position in the Vietnamese alphabet (a ă â b c d đ e ê ...), ignoring tone and case."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    letters = unicodedata.normalize("NFC", "".join(c for c in decomposed if c not in TONES))
    order = " -0123456789aăâbcdđeêfghijklmnoôơpqrstuưvwxyz"
    return [order.index(c) for c in letters]


class Reference:
    def __init__(self, dataset):
        self.dataset = dataset
        self.children = {c.slug: {c.slug} for c in dataset.categories}
        for category in dataset.categories:
            if category.parent:
                self.children[category.parent].add(category.slug)
        category_names = {c.slug: c.name for c in dataset.categories}
        brand_names = {b.slug: b.name for b in dataset.brands}
        self.words = {}
        for p in dataset.products:
            texts = [p.name, brand_names[p.brand], category_names[p.category]]
            for v in p.variants:
                if v.is_active:
                    texts += [v.name, v.sku]
            self.words[p.number] = set(re.findall(r"\w+", fold(" ".join(texts))))

    def cards(
        self, *, category=None, brands=(), price_min=None, price_max=None, query="", sort="deal"
    ):
        """Expected cards, in the expected order."""
        wanted = re.findall(r"\w+", fold(query))
        if query and not wanted:
            return []
        found = []
        for p in self.dataset.products:
            if not p.is_active:
                continue
            if category and p.category not in self.children[category]:
                continue
            if brands and p.brand not in brands:
                continue
            words = self.words[p.number]
            if not all(any(word.startswith(w) for word in words) for w in wanted):
                continue
            active = [v for v in p.variants if v.is_active]
            offers = [
                v
                for v in active
                if (price_min is None or v.sale_price >= price_min)
                and (price_max is None or v.sale_price <= price_max)
            ]
            if not offers:
                continue
            # min() keeps the first of equals, which is the oldest variant.
            v = min(offers, key=lambda v: (v.on_hand <= v.reserved, v.sale_price))
            card = Card(
                p.slug, v.sku, p.name, v.sale_price, v.list_price, v.on_hand > v.reserved,
                len(active),
            )  # fmt: skip
            found.append((p, card))
        found.sort(key=lambda pair: self._order(sort, *pair))
        return [card for _, card in found]

    @staticmethod
    def _order(sort, product, card):
        return {
            "deal": lambda: -((card.list_price - card.sale_price) * 100 // card.list_price),
            "price_asc": lambda: card.sale_price,
            "price_desc": lambda: -card.sale_price,
            "newest": lambda: -product.created_at.timestamp(),
            "name": lambda: alphabet_key(card.name),
        }[sort](), (-product.number if sort == "newest" else product.number)
