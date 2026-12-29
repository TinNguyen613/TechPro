from django.contrib import admin

from .models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    """Staff can hide a review but not write, reword or delete one."""

    list_display = ["product", "user", "rating", "comment", "is_visible", "created_at"]
    list_filter = ["is_visible", "rating"]
    list_select_related = ["product", "user"]
    search_fields = ["product__name__unaccent", "user__email", "comment__unaccent"]
    fields = ["product", "user", "rating", "comment", "created_at", "is_visible"]
    readonly_fields = ["product", "user", "rating", "comment", "created_at"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
