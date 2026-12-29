from django.contrib import admin

from .models import Brand, Category, Product, ProductVariant


class NoDeleteMixin:
    """Money and stock data is hidden with `is_active`, never hard-deleted."""

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "parent", "slug"]
    list_select_related = ["parent"]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ["name", "slug"]
    prepopulated_fields = {"slug": ["name"]}


class ProductVariantInline(NoDeleteMixin, admin.StackedInline):
    # Stock is edited only on the variant page, which saves changed fields only.
    model = ProductVariant
    fields = [("name", "sku", "is_active"), ("list_price", "sale_price"), "specs"]
    extra = 0
    show_change_link = True


@admin.register(Product)
class ProductAdmin(NoDeleteMixin, admin.ModelAdmin):
    list_display = ["name", "category", "brand", "is_active"]
    list_filter = ["category", "brand", "is_active"]
    list_select_related = ["category", "brand"]
    search_fields = ["name__unaccent", "variants__sku"]
    prepopulated_fields = {"slug": ["name"]}
    inlines = [ProductVariantInline]


@admin.register(ProductVariant)
class ProductVariantAdmin(NoDeleteMixin, admin.ModelAdmin):
    list_display = ["sku", "product", "name", "list_price", "sale_price", "on_hand", "reserved"]
    list_editable = ["on_hand"]
    list_filter = ["product__category", "product__brand", "is_active"]
    list_select_related = ["product"]
    search_fields = ["sku", "name__unaccent", "product__name__unaccent"]
    autocomplete_fields = ["product"]
    readonly_fields = ["reserved"]

    def save_model(self, request, obj, form, change):
        # Write only edited fields so an open form cannot overwrite stock
        # that an order changed in the meantime.
        if change:
            obj.save(update_fields=form.changed_data)
        else:
            obj.save()
