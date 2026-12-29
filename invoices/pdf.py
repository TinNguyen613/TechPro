"""A4 PDF of an invoice, drawn with ReportLab."""

from functools import lru_cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from django.conf import settings
from django.contrib.staticfiles import finders
from django.utils import timezone
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .formatting import format_number

NAVY = colors.HexColor("#03226b")
BLUE = colors.HexColor("#1d4ed8")
PALE = colors.HexColor("#eff6ff")
RED = colors.HexColor("#c81e1e")
GREY = colors.HexColor("#475569")
LINE = colors.HexColor("#94a3b8")
WIDTH = A4[0] - 30 * mm

# (regular, bold) fonts with Vietnamese letters, on Windows, Linux and macOS.
FONT_FILES = [
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ),
    (
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ),
]


@lru_cache(maxsize=1)
def _register_fonts():
    for regular, bold in [*settings.INVOICE_FONTS, *FONT_FILES]:
        if Path(regular).is_file() and Path(bold).is_file():
            pdfmetrics.registerFont(TTFont("Invoice", regular))
            pdfmetrics.registerFont(TTFont("Invoice-Bold", bold))
            pdfmetrics.registerFontFamily("Invoice", normal="Invoice", bold="Invoice-Bold",
                                          italic="Invoice", boldItalic="Invoice-Bold")
            return
    raise RuntimeError("Không tìm thấy phông chữ tiếng Việt. Hãy đặt INVOICE_FONTS.")


def _style(size=9, leading=None, **options):
    return ParagraphStyle(
        "invoice", fontName="Invoice", fontSize=size, leading=leading or size * 1.35, **options
    )


def _text(value, style=None, bold=False):
    text = escape(str(value))
    return Paragraph(f"<b>{text}</b>" if bold else text, style or _style())


def _field(label, value):
    return Paragraph(f'<font color="#475569">{escape(label)}:</font> <b>{escape(value)}</b>', _style())


def render(invoice, items, signatures, logo=b""):
    """Return the PDF as bytes. `signatures` maps a role to its signature."""
    _register_fonts()
    story = [
        _header(invoice, logo),
        Spacer(1, 4 * mm),
        _parties(invoice),
        Spacer(1, 4 * mm),
        _items(items),
        KeepTogether([_totals(invoice), Spacer(1, 6 * mm), _signatures(invoice, signatures)]),
    ]
    output = BytesIO()
    document = SimpleDocTemplate(
        output, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm,
        bottomMargin=22 * mm, title=f"Hóa đơn GTGT {invoice.code}", author=invoice.seller_name,
    )
    decorate = _decorator(invoice)
    document.build(story, onFirstPage=decorate, onLaterPages=decorate)
    return output.getvalue()


def _picture(content, width, height):
    """An image that fits in the box and keeps its proportions."""
    source = BytesIO(bytes(content))
    actual_width, actual_height = ImageReader(source).getSize()
    scale = min(width / actual_width, height / actual_height)
    source.seek(0)
    return Image(source, actual_width * scale, actual_height * scale, mask="auto")


@lru_cache(maxsize=1)
def _default_logo():
    output = BytesIO()
    with PILImage.open(finders.find("catalog/brand/logo.webp")) as image:
        image.convert("RGBA").save(output, "PNG")
    return output.getvalue()


def _header(invoice, logo):
    centre = {"alignment": TA_CENTER}
    day = timezone.localtime(invoice.issued_at or invoice.created_at or timezone.now())
    title = [
        Paragraph("<b>HÓA ĐƠN GIÁ TRỊ GIA TĂNG</b>", _style(15, textColor=NAVY, **centre)),
        Paragraph("(VAT INVOICE)", _style(9, textColor=BLUE, **centre)),
        Paragraph(f"Ngày {day:%d} tháng {day:%m} năm {day:%Y}", _style(9, **centre)),
    ]
    if invoice.original_id:
        label = f"{invoice.get_kind_display()} cho {invoice.original.code}"
        title.append(_text(label, _style(9, textColor=RED, **centre)))
    details = [
        _field("Ký hiệu", invoice.symbol or "Chưa cấp"),
        _field("Số", invoice.number or "Chưa cấp"),
        _field("Mã", invoice.code or "Xem trước"),
    ]
    table = Table(
        [[_picture(logo or _default_logo(), 44 * mm, 20 * mm), title, details]],
        colWidths=[48 * mm, WIDTH - 92 * mm, 44 * mm],
    )
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (0, 0), 0),
        ("RIGHTPADDING", (-1, 0), (-1, 0), 0),
        ("LINEBELOW", (0, 0), (-1, 0), 1.2, NAVY),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
    ]))
    return table


def _parties(invoice):
    seller = [
        ("Đơn vị bán hàng", invoice.seller_name),
        ("Mã số thuế", invoice.seller_tax_code),
        ("Địa chỉ", invoice.seller_address),
        ("Điện thoại", invoice.seller_phone),
        ("Email", invoice.seller_email),
    ]
    if invoice.seller_bank_account:
        seller.append(("Tài khoản", invoice.seller_bank_account))
    buyer = [
        ("Người mua hàng", invoice.buyer_name),
        ("Tên đơn vị", invoice.company_name),
        ("Mã số thuế", invoice.buyer_tax_code),
        ("Địa chỉ", invoice.buyer_address),
        ("Điện thoại", invoice.buyer_phone),
        ("Email", invoice.buyer_email),
        ("Hình thức thanh toán", invoice.get_payment_method_display()),
    ]
    table = Table(
        [[[_field(*row) for row in seller]], [[_field(*row) for row in buyer]]],
        colWidths=[WIDTH],
    )
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PALE),
        ("LINEBELOW", (0, 0), (-1, 0), 0.5, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return table


def _items(items):
    head = _style(8.5, textColor=colors.white, alignment=TA_CENTER)
    centre, right = _style(8.5, alignment=TA_CENTER), _style(8.5, alignment=TA_RIGHT)
    rows = [[
        _text(label, head, bold=True)
        for label in ("STT", "Tên hàng hóa, dịch vụ", "ĐVT", "Số lượng", "Đơn giá", "Thành tiền",
                      "Thuế suất", "Tiền thuế")
    ]]
    for position, item in enumerate(items, 1):
        rate = "" if item.vat_rate is None else f"{format_number(item.vat_rate)}%"
        rows.append([
            _text(position, centre),
            _text(item.description, _style(8.5)),
            _text(item.unit, centre),
            _text(format_number(item.quantity), centre),
            _text(format_number(item.unit_price), right),
            _text(format_number(item.amount), right),
            _text(rate, centre),
            _text(format_number(item.vat), right),
        ])
    widths = [9 * mm, None, 13 * mm, 14 * mm, 27 * mm, 26 * mm, 14 * mm, 23 * mm]
    widths[1] = WIDTH - sum(width for width in widths if width)
    table = Table(rows, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("GRID", (0, 0), (-1, -1), 0.5, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def _totals(invoice):
    right = _style(9, alignment=TA_RIGHT)
    large = _style(11, alignment=TA_RIGHT, textColor=NAVY)
    rows = [
        [_text(label, right), _text(f"{format_number(value)} đ", right, bold=True)]
        for label, value in (
            ("Cộng tiền hàng", invoice.goods_total),
            ("Chiết khấu", invoice.discount),
            ("Giá tính thuế", invoice.taxable_total),
            ("Tiền thuế GTGT", invoice.vat_total),
        )
    ]
    rows.append([
        _text("Tổng cộng tiền thanh toán", large, bold=True),
        _text(f"{format_number(invoice.grand_total)} đ", large, bold=True),
    ])
    rows.append([_field("Số tiền viết bằng chữ", invoice.total_in_words), ""])
    table = Table(rows, colWidths=[WIDTH - 50 * mm, 50 * mm])
    table.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.5, LINE),
        ("LINEABOVE", (0, 4), (-1, 5), 0.5, LINE),
        ("BACKGROUND", (0, 4), (-1, 4), PALE),
        ("SPAN", (0, 5), (-1, 5)),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def _signatures(invoice, signatures):
    centre = _style(9, alignment=TA_CENTER)
    small = _style(7.5, alignment=TA_CENTER, textColor=GREY)

    def cell(role, title):
        signature = signatures.get(role)
        content = [_text(title, centre, bold=True), _text("(Ký xác nhận nội bộ)", small)]
        if signature and signature.image:
            content.append(_picture(signature.image, 50 * mm, 20 * mm))
        else:
            content.append(Spacer(1, 20 * mm))
        content.append(_text(signature.signer_name if signature else "", centre, bold=True))
        return content

    table = Table(
        [[cell("buyer", "Người mua hàng"), cell("seller", "Người bán hàng")]],
        colWidths=[WIDTH / 2, WIDTH / 2],
    )
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ]))
    return table


def _decorator(invoice):
    def decorate(canvas, document):
        width, height = A4
        canvas.saveState()
        canvas.setStrokeColor(NAVY)
        canvas.setLineWidth(1.2)
        canvas.rect(8 * mm, 8 * mm, width - 16 * mm, height - 16 * mm)
        if not invoice.is_final:
            canvas.setFont("Invoice-Bold", 64)
            canvas.setFillColor(NAVY, alpha=0.07)
            canvas.translate(width / 2, height / 2)
            canvas.rotate(45)
            canvas.drawCentredString(0, 0, invoice.get_status_display().upper())
            canvas.rotate(-45)
            canvas.translate(-width / 2, -height / 2)
        canvas.setFillColor(GREY, alpha=1)
        canvas.setFont("Invoice", 7.5)
        if not invoice.is_legal:
            canvas.drawCentredString(width / 2, 15 * mm, INTERNAL_NOTICE)
        canvas.drawCentredString(width / 2, 11 * mm, f"{invoice.code}   Trang {document.page}")
        canvas.restoreState()

    return decorate


INTERNAL_NOTICE = (
    "Bản xem trước/chứng từ nội bộ, chưa phát hành qua hệ thống hóa đơn điện tử hợp pháp. "
    "Chữ ký trên bản này không phải chữ ký số."
)
