from django.contrib import admin

from .models import Book, Inquiry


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


@admin.register(Inquiry)
class InquiryAdmin(admin.ModelAdmin):
    list_display = ('name', 'book', 'email', 'requested_action', 'created_at')
    list_filter = ('requested_action', 'created_at')
    search_fields = ('name', 'email', 'book__title')
