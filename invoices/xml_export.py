"""Unsigned invoice data in the shape of Decision 1233/QD-CT (2026).

A starting point for a provider integration, not something to submit: it has no
XAdES signature and no TDiep envelope, which need the seller's certificate and
the sender code the tax authority assigns. The tag names must be checked
against the official annexes before real use.
"""

from xml.etree import ElementTree as ET

from django.utils import timezone

from .formatting import plain_number

NOTE = (
    " Du lieu tham khao, CHUA ky so va CHUA gui co quan thue. "
    "Can doi chieu Phu luc Quyet dinh 1233/QD-CT truoc khi tich hop. "
)


def invoice_xml(invoice, items):
    root = ET.Element("HDon")
    root.append(ET.Comment(NOTE))
    data = ET.SubElement(root, "DLHDon")
    issued = invoice.issued_at or timezone.now()
    _fill(ET.SubElement(data, "TTChung"), {
        "THDon": "Hóa đơn giá trị gia tăng",
        "KHMSHDon": "1",
        "KHHDon": invoice.symbol,
        "SHDon": invoice.number,
        "NLap": timezone.localtime(issued).strftime("%Y-%m-%d"),
        "DVTTe": "VND",
        "TGia": "1",
        "HTTToan": invoice.get_payment_method_display(),
    })
    content = ET.SubElement(data, "NDHDon")
    _fill(ET.SubElement(content, "NBan"), {
        "Ten": invoice.seller_name,
        "MST": invoice.seller_tax_code,
        "DChi": invoice.seller_address,
        "SDThoai": invoice.seller_phone,
        "DCTDTu": invoice.seller_email,
    })
    _fill(ET.SubElement(content, "NMua"), {
        "Ten": invoice.company_name,
        "MST": invoice.buyer_tax_code,
        "DChi": invoice.buyer_address,
        "SDThoai": invoice.buyer_phone,
        "DCTDTu": invoice.buyer_email,
        "HVTNMHang": invoice.buyer_name,
    })
    lines = ET.SubElement(content, "DSHHDVu")
    for position, item in enumerate(items, 1):
        _fill(ET.SubElement(lines, "HHDVu"), {
            "STT": str(position),
            "THHDVu": item.description,
            "DVTinh": item.unit,
            "SLuong": str(item.quantity),
            "DGia": plain_number(item.unit_price),
            "STCKhau": plain_number(item.discount),
            "ThTien": plain_number(item.taxable),
            "TSuat": f"{plain_number(item.vat_rate)}%" if item.vat_rate is not None else "",
        })
    _fill(ET.SubElement(content, "TToan"), {
        "TgTCThue": plain_number(invoice.taxable_total),
        "TgTThue": plain_number(invoice.vat_total),
        "TTCKTMai": plain_number(invoice.discount),
        "TgTTTBSo": plain_number(invoice.grand_total),
        "TgTTTBChu": invoice.total_in_words,
    })
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def _fill(parent, values):
    for tag, text in values.items():
        ET.SubElement(parent, tag).text = text
