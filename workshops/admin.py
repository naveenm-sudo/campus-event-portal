from django.contrib import admin
from django.utils.html import format_html

from .models import UserProfile, Workshop


@admin.register(Workshop)
class WorkshopAdmin(admin.ModelAdmin):
    list_display = ("title", "speaker_name", "session_date", "start_time", "venue", "seat_limit", "created_by")
    list_filter = ("session_date", "venue", "created_by")
    search_fields = ("title", "speaker_name", "venue", "description")
    ordering = ("session_date", "start_time")
    date_hierarchy = "session_date"
    list_per_page = 20
    readonly_fields = ("created_by", "created_at", "updated_at")
    fieldsets = (
        ("Session", {"fields": ("title", "speaker_name", "description")}),
        ("Schedule and venue", {"fields": ("session_date", "start_time", "end_time", "venue", "seat_limit")}),
        ("Record information", {"fields": ("created_by", "created_at", "updated_at")}),
    )

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "photo", "created_at")
    search_fields = ("user__username", "user__email")
    list_filter = ("created_at",)
    ordering = ("-created_at",)
    readonly_fields = ("created_at",)

    @admin.display(description="Photo")
    def photo(self, obj):
        return format_html(
            '<img src="{}" alt="" style="width:36px;height:36px;border-radius:50%;object-fit:cover;">',
            obj.image_url,
        )
