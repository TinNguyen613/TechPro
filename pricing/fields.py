"""Form fields that read numbers the Vietnamese way: 1.234.567,5."""

import re
from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError

GROUPED = re.compile(r"-?\d{1,3}(\.\d{3})+(,\d+)?")
PLAIN = re.compile(r"-?\d+([.,]\d+)?")


class NumberField(forms.Field):
    def __init__(self, *, lowest, highest, places=0, grouped=True, message=None, **options):
        super().__init__(**options)
        self.lowest, self.highest, self.places = Decimal(lowest), Decimal(highest), places
        self.grouped = grouped
        self.message = message or "Số không hợp lệ."

    def to_python(self, value):
        text = re.sub(r"[\s\u00a0đ%]", "", str(value or ""))
        if not text:
            return None
        if self.grouped and GROUPED.fullmatch(text):
            text = text.replace(".", "")
        elif not PLAIN.fullmatch(text) or len(text) > 25:
            raise ValidationError(self.message)
        number = Decimal(text.replace(",", "."))
        too_precise = -number.normalize().as_tuple().exponent > self.places
        if too_precise or not self.lowest <= number <= self.highest:
            raise ValidationError(self.message)
        return number


def percent_input(highest=100, **options):
    return NumberField(
        lowest=0, highest=highest, places=2, grouped=False,
        message=f"Tỷ lệ phải từ 0 đến {highest}%.", **options,
    )


def read_rows(data, prefix, names):
    """Turn repeated inputs (`line_price`, `line_price`...) into one dict per row."""
    columns = [data.getlist(f"{prefix}_{name}") for name in names]
    if len({len(column) for column in columns}) > 1:
        raise ValueError("Rows have missing fields.")
    return [dict(zip(names, values)) for values in zip(*columns)]
