from django.contrib import admin

from .models import Book


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'author',
        'isbn',
        'availability_status',
        'exchange_type',
        'owner',
    )
    list_filter = ('availability_status', 'exchange_type')
    search_fields = ('title', 'author', 'isbn', 'owner__username')
