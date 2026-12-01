from django.contrib import messages
from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST


from .forms import (
    BookForm,
    InquiryForm,
    InquiryResponseForm,
    ProfileUpdateForm,
    SignUpForm,
    UserUpdateForm,
)
from .models import Book, Inquiry, UserProfile


def home(request):
    return render(request, 'home.html')


def book_list(request):
    book_queryset = Book.objects.select_related('owner').all()

    # Optional search by title, author, or ISBN
    query = request.GET.get('q', '').strip()
    if query:
        book_queryset = book_queryset.filter(
            Q(title__icontains=query)
            | Q(author__icontains=query)
            | Q(isbn__icontains=query)
        )

    # Paginate books: 6 books per page
    paginator = Paginator(book_queryset, 6)
    page_number = request.GET.get('page')

    try:
        page_obj = paginator.page(page_number)
    except PageNotAnInteger:
        # If page is not an integer (e.g. 'abc' or None), show first page
        page_obj = paginator.page(1)
    except EmptyPage:
        # If page is out of range (e.g. 9999), show last page
        page_obj = paginator.page(paginator.num_pages)

    return render(
        request,
        'book_list.html',
        {
            'books': page_obj,
            'page_obj': page_obj,
            'query': query,
        },
    )



@login_required
def book_create(request):
    form = BookForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        book = form.save(commit=False)
        book.owner = request.user
        book.save()
        messages.success(request, f'"{book.title}" was added to the library.')
        return redirect('book_list')
    return render(request, 'book_form.html', {'form': form})


@login_required
def book_update(request, book_id):
    book = get_object_or_404(Book, pk=book_id)
    if book.owner != request.user:
        return HttpResponseForbidden('You do not have permission to edit this listing.')
    form = BookForm(request.POST or None, request.FILES or None, instance=book)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'"{book.title}" was updated successfully.')
        return redirect('book_list')
    return render(
        request,
        'book_form.html',
        {'form': form, 'book': book, 'is_update': True},
    )


@login_required
def book_delete(request, book_id):
    book = get_object_or_404(Book, pk=book_id)
    if book.owner != request.user:
        return HttpResponseForbidden('You do not have permission to delete this listing.')
    if request.method == 'POST':
        title = book.title
        book.delete()
        messages.success(request, f'"{title}" was deleted from the library.')
        return redirect('book_list')
    return render(request, 'book_confirm_delete.html', {'book': book})



@login_required
def book_inquiry(request, book_id):
    book = get_object_or_404(Book, pk=book_id)
    if book.owner_id == request.user.id:
        return HttpResponseForbidden('You cannot inquire about your own listing.')

    form = InquiryForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        inquiry = form.save(commit=False)
        inquiry.book = book
        inquiry.requester = request.user
        inquiry.recipient = book.owner
        inquiry.name = request.user.get_full_name() or request.user.username
        inquiry.email = request.user.email
        inquiry.save()
        messages.success(request, 'Your inquiry has been sent.')
        return redirect('my_inquiries')
    return render(request, 'inquiry_form.html', {'book': book, 'form': form})


@login_required
def received_inquiries(request):
    inquiries = Inquiry.objects.filter(recipient=request.user).select_related(
        'book',
        'requester',
    )
    return render(request, 'received_inquiries.html', {'inquiries': inquiries})


@login_required
def my_inquiries(request):
    inquiries = Inquiry.objects.filter(requester=request.user).select_related(
        'book',
        'recipient',
    )
    return render(request, 'my_inquiries.html', {'inquiries': inquiries})


@login_required
@require_POST
def respond_to_inquiry(request, inquiry_id, status):
    if status not in (Inquiry.Status.ACCEPTED, Inquiry.Status.REJECTED):
        return HttpResponseForbidden('Invalid inquiry response status.')

    inquiry = get_object_or_404(
        Inquiry.objects.filter(recipient=request.user),
        pk=inquiry_id,
    )
    if inquiry.status != Inquiry.Status.PENDING:
        messages.error(request, 'This inquiry has already been answered.')
        return redirect('received_inquiries')

    form = InquiryResponseForm(request.POST)
    if form.is_valid():
        inquiry.status = status
        inquiry.response = form.cleaned_data['response']
        inquiry.save(update_fields=['status', 'response'])
        messages.success(request, 'Your response has been sent to the requester.')
    else:
        messages.error(request, 'Your response must be 500 characters or fewer.')
    return redirect('received_inquiries')


def user_signup(request):
    if request.user.is_authenticated:
        return redirect('book_list')
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            auth_login(request, user)
            messages.success(
                request,
                f'Welcome to Community Library, {user.username}! Your account has been created.',
            )
            return redirect('book_list')
    else:
        form = SignUpForm()
    return render(request, 'signup.html', {'form': form})


def user_login(request):
    if request.user.is_authenticated:
        return redirect('book_list')
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            auth_login(request, user)
            messages.success(request, f'Welcome back, {user.username}!')
            next_url = request.GET.get('next')
            if next_url:
                return redirect(next_url)
            return redirect('book_list')
        else:
            messages.error(request, 'Invalid username or password. Please try again.')
    else:
        form = AuthenticationForm(request)
    return render(request, 'login.html', {'form': form})


def user_logout(request):
    auth_logout(request)
    messages.info(request, 'You have been successfully logged out.')
    return redirect('home')


@login_required
def user_profile(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        user_form = UserUpdateForm(request.POST, instance=request.user)
        profile_form = ProfileUpdateForm(
            request.POST,
            request.FILES,
            instance=profile,
        )
        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, 'Your profile has been updated successfully.')
            return redirect('profile')
    else:
        user_form = UserUpdateForm(instance=request.user)
        profile_form = ProfileUpdateForm(instance=profile)

    user_books = Book.objects.filter(owner=request.user)
    return render(
        request,
        'profile.html',
        {
            'user_form': user_form,
            'profile_form': profile_form,
            'profile': profile,
            'user_books': user_books,
        },
    )


