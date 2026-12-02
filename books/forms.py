from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.core.files.uploadedfile import UploadedFile

from .models import Book, Inquiry, UserProfile, validate_avatar_file



class SignUpForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        help_text='Required. Enter a valid email address.',
    )

    class Meta:
        model = get_user_model()
        fields = ('username', 'email')



class BookForm(forms.ModelForm):
    class Meta:
        model = Book
        fields = (
            'title',
            'author',
            'isbn',
            'edition',
            'copies',
            'cover',
            'availability_status',
            'exchange_type',
            'description',
        )
        labels = {
            'isbn': 'ISBN',
            'copies': 'Number of copies',
            'cover': 'Book cover image',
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
        fields = ('requested_action', 'message')
        labels = {
            'requested_action': 'I would like to',
            'message': 'Inquiry message',
        }
        widgets = {
            'message': forms.Textarea(attrs={'rows': 5}),
        }


class InquiryResponseForm(forms.Form):
    response = forms.CharField(
        required=False,
        max_length=500,
        label='Optional response to the requester',
        widget=forms.Textarea(attrs={'rows': 2}),
    )


class UserUpdateForm(forms.ModelForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = get_user_model()
        fields = ('first_name', 'last_name', 'email')
        labels = {
            'first_name': 'First name',
            'last_name': 'Last name',
            'email': 'Email address',
        }


class ProfileUpdateForm(forms.ModelForm):
    avatar = forms.FileField(
        required=False,
        help_text='Allowed formats: JPG, JPEG, PNG, WEBP. Maximum size: 2 MB.',
        widget=forms.FileInput(),
    )

    class Meta:
        model = UserProfile
        fields = ('bio', 'avatar')
        labels = {
            'bio': 'About you / Bio',
            'avatar': 'Profile avatar',
        }
        widgets = {
            'bio': forms.Textarea(
                attrs={
                    'rows': 3,
                    'placeholder': 'Tell fellow members a bit about yourself...',
                }
            ),
        }

    def clean_avatar(self):
        avatar = self.cleaned_data.get('avatar')
        if not avatar or not isinstance(avatar, UploadedFile):
            return avatar

        max_size_mb = 2
        if avatar.size > max_size_mb * 1024 * 1024:
            raise forms.ValidationError(f'Avatar file size must not exceed {max_size_mb} MB.')

        valid_extensions = ('.jpg', '.jpeg', '.png', '.webp')
        if not avatar.name.lower().endswith(valid_extensions):
            raise forms.ValidationError('Only JPG, JPEG, PNG, and WEBP image files are allowed.')

        try:
            from PIL import Image
            img = Image.open(avatar)
            img.verify()
            avatar.seek(0)
        except Exception:
            raise forms.ValidationError('Upload a valid image. The file was corrupted or unreadable.')

        return avatar


