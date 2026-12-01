from django.contrib import admin

from .models import Book, Inquiry, UserProfile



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
    list_display = ('name', 'book', 'requester', 'recipient', 'status', 'created_at')
    list_filter = ('status', 'requested_action', 'created_at')
    search_fields = ('name', 'email', 'book__title', 'requester__username', 'recipient__username')


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'bio', 'avatar')
    search_fields = ('user__username', 'user__email')

