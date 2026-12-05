"""Admin configuration for resident profiles."""

from django.contrib import admin

from .models import Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "department", "building", "updated_at")
    search_fields = ("user__username", "user__email", "department", "building")
    raw_id_fields = ("user",)
