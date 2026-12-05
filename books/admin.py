"""Admin registrations for the books app."""

from django.contrib import admin

from .models import Book, BorrowRequest


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "author",
        "isbn",
        "category",
        "exchange_type",
        "status",
        "copies",
        "owner",
        "created_at",
    )
    list_filter = ("status", "exchange_type", "category", "created_at")
    search_fields = ("title", "author", "isbn", "owner__username")
    raw_id_fields = ("owner",)
    date_hierarchy = "created_at"


@admin.register(BorrowRequest)
class BorrowRequestAdmin(admin.ModelAdmin):
    list_display = ("book", "requester", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("book__title", "requester__username", "message")
    raw_id_fields = ("book", "requester")
    date_hierarchy = "created_at"
