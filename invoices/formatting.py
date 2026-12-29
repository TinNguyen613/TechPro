"""Vietnamese text for amounts, shared by the pages, the PDF and the XML file."""

from decimal import Decimal

DIGITS = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]


def format_number(value):
    """1234567.5000 -> "1.234.567,5"."""
    if value is None:
        return ""
    text = f"{Decimal(value):,f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text.translate(str.maketrans(",.", ".,"))


def plain_number(value):
    """Shortest plain form for form fields and XML: "22.50" -> "22.5"."""
    if value is None:
        return ""
    text = f"{Decimal(value):f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def amount_in_words(amount):
    amount = int(amount)
    words = _read(abs(amount)) if amount else "không"
    if amount < 0:
        words = f"âm {words}"
    return f"{words[0].upper()}{words[1:]} đồng"


def _read(number):
    if number >= 10**9:
        head, rest = divmod(number, 10**9)
        return f"{_read(head)} tỷ {_groups(rest, padded=True)}".strip()
    return _groups(number, padded=False)


def _groups(number, padded):
    parts = []
    for size, unit in ((10**6, " triệu"), (10**3, " nghìn"), (1, "")):
        group, number = divmod(number, size)
        if group:
            parts.append(_three_digits(group, padded or bool(parts)) + unit)
    return " ".join(parts)


def _three_digits(number, padded):
    hundreds, tens, ones = number // 100, number // 10 % 10, number % 10
    words = []
    if hundreds or padded:
        words.append(f"{DIGITS[hundreds]} trăm")
    if tens > 1:
        words.append(f"{DIGITS[tens]} mươi")
    elif tens == 1:
        words.append("mười")
    elif ones and words:
        words.append("linh")
    if ones == 1 and tens > 1:
        words.append("mốt")
    elif ones == 5 and tens:
        words.append("lăm")
    elif ones:
        words.append(DIGITS[ones])
    return " ".join(words)
