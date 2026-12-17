from django.contrib import admin

from .models import Customer


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "company", "phone", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("name", "email", "company")
