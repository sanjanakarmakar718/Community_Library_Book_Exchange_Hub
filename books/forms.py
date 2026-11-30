from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import Book, Inquiry


class SignUpForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        help_text='Required. Enter a valid email address.',
    )

    class Meta:
        model = get_user_model()
        fields = ('username', 'email')



class BookForm(forms.ModelForm):
    owner = forms.ModelChoiceField(
        queryset=get_user_model().objects.order_by('username'),
        label='Owner',
        help_text='Select the listing owner. Sign-in-based ownership will be added later.',
    )

    class Meta:
        model = Book
        fields = (
            'title',
            'author',
            'isbn',
            'edition',
            'copies',
            'availability_status',
            'exchange_type',
            'description',
            'owner',
        )
        labels = {
            'isbn': 'ISBN',
            'copies': 'Number of copies',
            'availability_status': 'Availability',
            'exchange_type': 'Listing type',
            'description': 'Description',
        }
        help_texts = {
            'isbn': 'Enter a valid ISBN-10 or ISBN-13.',
            'copies': 'Enter a number from 1 to 100.',
        }
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
        }


class InquiryForm(forms.ModelForm):
    class Meta:
        model = Inquiry
        fields = ('name', 'email', 'requested_action', 'message')
        labels = {
            'name': 'Your name',
            'requested_action': 'I would like to',
            'message': 'Inquiry message',
        }
        widgets = {
            'message': forms.Textarea(attrs={'rows': 5}),
        }
