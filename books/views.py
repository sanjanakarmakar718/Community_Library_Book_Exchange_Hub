from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from .forms import BookForm, InquiryForm
from .models import Book


def home(request):
    return render(request, 'home.html')


def book_list(request):
    books = Book.objects.select_related('owner').all()
    return render(request, 'book_list.html', {'books': books})


def book_create(request):
    form = BookForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        book = form.save()
        messages.success(request, f'"{book.title}" was added to the library.')
        return redirect('book_list')
    return render(request, 'book_form.html', {'form': form})


def book_inquiry(request, book_id):
    book = get_object_or_404(Book, pk=book_id)
    form = InquiryForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        inquiry = form.save(commit=False)
        inquiry.book = book
        inquiry.save()
        messages.success(request, 'Your inquiry has been sent.')
        return redirect('book_inquiry', book_id=book.pk)
    return render(request, 'inquiry_form.html', {'book': book, 'form': form})
