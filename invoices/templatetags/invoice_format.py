from django import template

from invoices.formatting import format_number, plain_number

register = template.Library()
register.filter("vnd", format_number)


@register.filter
def rate(value):
    return "" if value is None else f"{format_number(value)}%"


@register.filter
def as_input(value):
    """Value for a text input; what the user typed is kept as it is."""
    if value is None or isinstance(value, str):
        return value or ""
    return format_number(value)


register.filter("plain", plain_number)
