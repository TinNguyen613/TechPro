"""Where a licensed e-invoice service plugs in.

`settings.INVOICE_PROVIDER` names the class to use. A real provider signs the
XML with the seller's certificate, sends it to the tax authority and returns
the symbol, number and code it was given. The default does none of that, so
what it issues is an internal document only.
"""

from dataclasses import dataclass

from django.conf import settings
from django.utils.module_loading import import_string


class ProviderError(Exception):
    """The provider refused the invoice; nothing is issued."""


@dataclass(frozen=True)
class IssueResult:
    symbol: str = ""  # KHHDon
    number: str = ""  # SHDon
    authority_code: str = ""


class InternalProvider:
    def issue(self, invoice, items):
        return IssueResult()


def get_provider():
    return import_string(settings.INVOICE_PROVIDER)()
