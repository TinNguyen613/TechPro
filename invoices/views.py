"""Views for the invoices app (no business logic here)."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied, SuspiciousOperation
from django.core.paginator import Paginator
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils.http import urlencode
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from orders.models import Order
from orders.selectors import get_order
from orders.views import get_own_order
from pricing.fields import read_rows
from pricing.selectors import price_table
from techpro.access import staff_permission

from . import selectors, services
from .calculation import CalculationError, calculate
from .formatting import format_number
from .forms import LINE_FIELDS, MAX_LINES, BuyerForm, InvoiceFilterForm, InvoiceForm, LineForm
from .models import Invoice, InvoiceSignature
from .pdf import INTERNAL_NOTICE, render as render_pdf
from .xml_export import invoice_xml

PAGE_SIZES = [10, 20, 50]


@staff_permission("invoices.view_invoice")
def invoice_list(request):
    form = InvoiceFilterForm(request.GET)
    form.is_valid()  # an unusable filter is simply left out
    filters = form.cleaned_data
    invoices = selectors.list_invoices(
        query=filters.get("q", ""),
        status=filters.get("status", ""),
        first_day=filters.get("first_day"),
        last_day=filters.get("last_day"),
    )
    size = request.GET.get("size")
    size = int(size) if size in map(str, PAGE_SIZES) else PAGE_SIZES[0]
    kept = {name: request.GET.get(name, "") for name in ("q", "first_day", "last_day")}
    return render(
        request,
        "backoffice/invoice_list.html",
        {
            "page": Paginator(invoices, size).get_page(request.GET.get("page")),
            "page_size": size,
            "page_sizes": PAGE_SIZES,
            "form": form,
            "statuses": form.fields["status"].choices,
            "status": filters.get("status", ""),
            "kept": urlencode({**kept, "size": size}),
        },
    )


@require_http_methods(["GET", "POST"])
@staff_permission("invoices.add_invoice")
def create(request):
    order = None
    code = (request.POST.get("order") or request.GET.get("don-hang", "")).strip()
    if code:
        order = get_order(code)
        if order is None:
            messages.error(request, f"Không tìm thấy đơn hàng {code}.")
            return redirect("invoices:create")
        existing = selectors.invoice_of(order)
        if existing:
            messages.info(request, f"Đơn {order.code} đã có hóa đơn {existing.code}.")
            return redirect("invoices:detail", existing.code)
    if request.method == "POST":
        return _save_form(request, order=order)

    if order:
        initial, lines = selectors.buyer_from_order(order), selectors.lines_from_order(order)
    else:
        initial, lines = {"includes_vat": True}, []
        chosen = request.GET.get("bang-gia", "").split(",")
        if chosen != [""]:
            if not request.user.has_perm("pricing.view_variantcost"):
                raise PermissionDenied
            rows = [row for row in price_table() if str(row.variant_id) in chosen]
            # Planned prices do not contain VAT, unlike the prices on the shop.
            initial, lines = {"includes_vat": False}, selectors.lines_from_price_table(rows)
    return _render_form(request, InvoiceForm(initial=initial), _rows(lines), order=order)


@require_http_methods(["GET", "POST"])
@staff_permission("invoices.change_invoice")
def edit(request, code):
    invoice = _get_invoice(code)
    if not invoice.is_editable:
        messages.error(request, "Chỉ sửa được bản nháp.")
        return redirect("invoices:detail", invoice.code)
    if request.method == "POST":
        return _save_form(request, invoice=invoice, order=invoice.order)

    initial = {name: getattr(invoice, name) for name in services.BUYER_FIELDS}
    initial.update(includes_vat=invoice.includes_vat, input_discount=invoice.input_discount)
    for signature in invoice.signatures.all():
        initial[f"{signature.role}_signer"] = signature.signer_name
        initial[f"{signature.role}_image"] = signature.image_url
    return _render_form(
        request, InvoiceForm(initial=initial), _rows(selectors.lines_of(invoice)),
        order=invoice.order, invoice=invoice,
    )


@require_POST
@staff_permission("invoices.view_invoice")
def preview(request):
    """The document as it would look, without saving anything."""
    form, line_forms = _read_form(request)
    invoice = Invoice(kind=_posted_kind(request))
    error = _first_error(form, line_forms)
    if not error:
        try:
            items = services.build(invoice, form.cleaned_data, _lines(line_forms))
        except services.InvoiceError as problem:
            error = str(problem)
    if error:
        return render(request, "invoices/preview.html", {"error": error})
    signatures = {
        role: InvoiceSignature(role=role, **values) for role, values in form.signatures().items()
    }
    return render(
        request, "invoices/preview.html", _document(invoice, items, signatures)
    )


@require_POST
@staff_permission("invoices.view_invoice")
def amounts(request):
    """Totals for the form while it is being typed, from the one calculation function."""
    form, line_forms = _read_form(request)
    lines, positions = [], []
    for position, line in enumerate(line_forms):
        data = line.cleaned_data
        if data.get("quantity") and data.get("input_price") is not None:
            lines.append((data["quantity"], data["input_price"], data.get("vat_rate")))
            positions.append(position)
    try:
        results, totals = calculate(
            lines,
            discount=form.cleaned_data.get("input_discount") or 0,
            includes_vat=form.cleaned_data.get("includes_vat", False),
        )
    except CalculationError as error:
        return JsonResponse({"error": str(error)})
    rows = [None] * len(line_forms)
    for position, line in zip(positions, results):
        rows[position] = {
            "amount": format_number(line.amount),
            "vat": format_number(line.vat),
            "total": format_number(line.total),
        }
    return JsonResponse(
        {"rows": rows, **{name: format_number(value) for name, value in vars(totals).items()}}
    )


@staff_permission("invoices.view_invoice")
def detail(request, code):
    invoice = _get_invoice(code)
    can_see_cost = request.user.has_perm("pricing.view_variantcost")
    return render(
        request,
        "backoffice/invoice_detail.html",
        {
            **_saved_document(invoice),
            "history": invoice.history.all(),
            "follow_ups": invoice.follow_ups.all(),
            "can_see_cost": can_see_cost,
            "profit": selectors.profit(invoice) if can_see_cost else None,
            "differs_from_order": (
                invoice.order_id
                and invoice.kind == Invoice.Kind.ORIGINAL
                and invoice.grand_total != invoice.order.total
            ),
        },
    )


# action: (permission, service, message)
ACTIONS = {
    "submit": ("change_invoice", services.submit, "Đã gửi chờ phát hành."),
    "return": ("issue_invoice", services.return_to_draft, "Đã trả về bản nháp."),
    "issue": ("issue_invoice", services.issue, "Đã phát hành hóa đơn."),
    "cancel": ("issue_invoice", services.cancel, "Đã hủy hóa đơn."),
}


@require_POST
@staff_permission("invoices.view_invoice")
def act(request, code):
    """Move an invoice to its next state, or open a correction for it."""
    action, reason = request.POST.get("action"), request.POST.get("reason", "")
    corrections = {Invoice.Kind.ADJUSTMENT.value, Invoice.Kind.REPLACEMENT.value}
    if action not in ACTIONS and action not in corrections:
        raise SuspiciousOperation("Unknown action.")
    permission, service, message = ACTIONS.get(action, ("issue_invoice", None, ""))
    if not request.user.has_perm(f"invoices.{permission}"):
        raise PermissionDenied
    try:
        if action in corrections:
            draft = services.start_correction(
                code=code, kind=action, reason=reason, user=request.user
            )
            return redirect("invoices:edit", draft.code)
        extra = {"reason": reason} if action == "cancel" else {}
        service(code=code, user=request.user, **extra)
        messages.success(request, message)
    except services.InvoiceError as error:
        messages.error(request, str(error))
    return redirect("invoices:detail", code)


@staff_permission("invoices.view_invoice")
def pdf(request, code):
    return _pdf_response(_get_invoice(code))


@staff_permission("invoices.view_invoice")
def xml(request, code):
    invoice = _get_invoice(code)
    document = _saved_document(invoice)
    return _download(
        invoice_xml(invoice, document["items"]), "application/xml", f"{invoice.code}.xml"
    )


# Customer pages: the visitor must be allowed to open the order itself.


@never_cache
@require_http_methods(["GET", "POST"])
def customer_page(request, code):
    order = get_own_order(request, code)
    if order.status == Order.Status.CANCELLED:
        return redirect("orders:detail", order.code)
    invoice = selectors.invoice_of(order)
    form = None
    if invoice is None:
        form = BuyerForm(request.POST or None, initial=selectors.buyer_from_order(order))
        if form.is_valid():
            user = request.user if request.user.is_authenticated else None
            try:
                services.request_invoice(order=order, data=form.cleaned_data, user=user)
                messages.success(request, "Đã gửi yêu cầu xuất hóa đơn cho cửa hàng.")
            except services.InvoiceError as error:
                messages.error(request, str(error))
            return redirect("invoices:customer", order.code)
    return render(
        request,
        "invoices/customer.html",
        {
            "order": order,
            "invoice": invoice,
            "form": form,
            "published": selectors.published_invoices(order),
        },
    )


@never_cache
def customer_document(request, code, invoice_code):
    invoice = _get_customer_invoice(request, code, invoice_code)
    return render(request, "invoices/preview.html", _saved_document(invoice))


@never_cache
def customer_pdf(request, code, invoice_code):
    return _pdf_response(_get_customer_invoice(request, code, invoice_code))


def _get_customer_invoice(request, code, invoice_code):
    order = get_own_order(request, code)
    if not selectors.published_invoices(order).filter(code=invoice_code).exists():
        raise Http404("Không tìm thấy hóa đơn.")
    return _get_invoice(invoice_code)


def _get_invoice(code):
    invoice = selectors.get_invoice(code)
    if invoice is None:
        raise Http404("Không tìm thấy hóa đơn.")
    return invoice


def _document(invoice, items, signatures):
    """Everything the invoice template and the PDF need."""
    business = selectors.get_business()
    if business and not invoice.is_final:
        services.copy_seller(invoice, business)
    return {
        "invoice": invoice,
        "items": items,
        "signatures": signatures,
        "business": business,
        "notice": INTERNAL_NOTICE,
    }


def _saved_document(invoice):
    signatures = {signature.role: signature for signature in invoice.signatures.all()}
    return _document(invoice, list(invoice.items.all()), signatures)


def _pdf_response(invoice):
    document = _saved_document(invoice)
    business = document["business"]
    content = render_pdf(
        invoice, document["items"], document["signatures"], business.logo if business else b""
    )
    return _download(content, "application/pdf", f"{invoice.code}.pdf")


def _download(content, content_type, name):
    return HttpResponse(
        content,
        content_type=content_type,
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


def _posted_kind(request):
    kind = request.POST.get("kind")
    return kind if kind in Invoice.Kind.values else Invoice.Kind.ORIGINAL


def _read_form(request):
    try:
        rows = read_rows(request.POST, "line", LINE_FIELDS)
    except ValueError as error:
        raise SuspiciousOperation(str(error)) from None
    form = InvoiceForm(request.POST)
    form.is_valid()
    # A row nobody filled in is not a mistake.
    rows = [row for row in rows if row["description"].strip() or row["input_price"].strip()]
    if len(rows) > MAX_LINES:
        form.add_error(None, f"Một hóa đơn có tối đa {MAX_LINES} dòng.")
    line_forms = [LineForm(row) for row in rows[:MAX_LINES]]
    for line_form in line_forms:
        line_form.is_valid()
    return form, line_forms


def _lines(line_forms):
    return [line_form.cleaned_data for line_form in line_forms]


def _first_error(form, line_forms):
    for candidate in [form, *line_forms]:
        for errors in candidate.errors.values():
            return errors[0]
    return ""


def _rows(lines):
    return [{"values": line, "errors": []} for line in lines]


def _save_form(request, *, invoice=None, order=None):
    form, line_forms = _read_form(request)
    if not _first_error(form, line_forms):
        try:
            saved = services.save_draft(
                data=form.cleaned_data,
                lines=_lines(line_forms),
                user=request.user,
                code=invoice.code if invoice else None,
                order=order,
                signatures=form.signatures(),
            )
        except services.InvoiceError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, "Đã lưu bản nháp.")
            return redirect("invoices:detail", saved.code)
    rows = [
        {
            "values": line_form.data,
            "errors": [error for errors in line_form.errors.values() for error in errors],
        }
        for line_form in line_forms
    ]
    return _render_form(request, form, rows, order=order, invoice=invoice)


def _render_form(request, form, rows, *, order=None, invoice=None):
    return render(
        request,
        "backoffice/invoice_form.html",
        {
            "form": form,
            "rows": rows,
            "order": order,
            "invoice": invoice,
            "business": selectors.get_business(),
            "products": selectors.products_for_lines(),
        },
    )
