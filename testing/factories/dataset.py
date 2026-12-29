"""One reproducible dataset: the same size and seed always give the same records."""

import hashlib
from collections import Counter
from dataclasses import dataclass

from factory.random import randgen, reseed_random

from .category_factory import build_brands, build_categories
from .product_factory import DEFECTS, ProductFactory, build_defective

# Enough to spread each defect over a large file without making big runs crawl.
MAX_PER_DEFECT = 100


@dataclass(frozen=True)
class Dataset:
    size: int
    seed: int
    categories: list
    brands: list
    products: list  # valid, in insertion order; these go into the test database
    raw: list  # the same products mixed with defective ones, like a file to import
    injected: dict  # number of each defective record -> its defect

    def summary(self):
        return {
            "size": self.size,
            "seed": self.seed,
            "records": len(self.raw),
            "valid": len(self.products),
            "invalid": len(self.injected),
            "variants": sum(len(p.variants) for p in self.products),
            "injected": dict(Counter(self.injected.values())),
            "fingerprint": self.fingerprint(),
        }

    def fingerprint(self):
        digest = hashlib.sha256()
        for record in [*self.categories, *self.brands, *self.raw]:
            digest.update(repr(record).encode())
        return digest.hexdigest()[:16]


def build_dataset(size, seed):
    """`size` valid products plus every kind of defect: 1% each, from 1 to MAX_PER_DEFECT."""
    reseed_random(seed)
    ProductFactory.reset_sequence(0, force=True)
    products = [ProductFactory(number=number) for number in range(size)]

    # A sort key places each defective record somewhere after the one it copies.
    placed = [(number, product) for number, product in enumerate(products)]
    injected = {}
    for kind in DEFECTS:
        for _ in range(min(MAX_PER_DEFECT, max(1, size // 100))):
            number = size + len(injected)
            source = randgen.randrange(size)
            injected[number] = kind
            record = build_defective(kind, number, products[source])
            placed.append((randgen.uniform(source + 0.1, size), record))
    placed.sort(key=lambda pair: pair[0])
    return Dataset(
        size=size,
        seed=seed,
        categories=build_categories(),
        brands=build_brands(),
        products=products,
        raw=[record for _, record in placed],
        injected=injected,
    )
