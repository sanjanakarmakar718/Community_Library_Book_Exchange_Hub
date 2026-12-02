import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import UploadedFile
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver



def validate_non_whitespace(value):
    if not value.strip():
        raise ValidationError('This field cannot be empty.')


def validate_isbn(value):
    isbn = re.sub(r'[\s-]', '', value).upper()

    if len(isbn) == 10:
        digits = isbn[:9]
        if not digits.isdigit() or not (isbn[9].isdigit() or isbn[9] == 'X'):
            raise ValidationError('Enter a valid ISBN-10 or ISBN-13.')
        checksum = sum((10 - index) * int(digit) for index, digit in enumerate(digits))
        checksum += 10 if isbn[9] == 'X' else int(isbn[9])
        if checksum % 11 == 0:
            return
    elif len(isbn) == 13 and isbn.isdigit() and isbn.startswith(('978', '979')):
        checksum = sum(
            int(digit) * (1 if index % 2 == 0 else 3)
            for index, digit in enumerate(isbn[:12])
        )
        if (10 - checksum % 10) % 10 == int(isbn[12]):
            return

    raise ValidationError('Enter a valid ISBN-10 or ISBN-13.')


def validate_image_file(image, label):
    if not image:
        return
    if getattr(image, '_committed', True) and not isinstance(image, UploadedFile):
        return

    max_size_mb = 2
    if image.size > max_size_mb * 1024 * 1024:
        raise ValidationError(f'{label} file size must not exceed {max_size_mb} MB.')

    valid_extensions = ('.jpg', '.jpeg', '.png', '.webp')
    if not image.name.lower().endswith(valid_extensions):
        raise ValidationError('Only JPG, JPEG, PNG, and WEBP image files are allowed.')


def validate_avatar_file(image):
    validate_image_file(image, 'Avatar')


def validate_book_cover_file(image):
    validate_image_file(image, 'Book cover')


def _resolve_image_url(image_field):
    if not image_field:
        return None
    if (
        isinstance(image_field.storage, FileSystemStorage)
        and not image_field.storage.exists(image_field.name)
    ):
        return None
    return image_field.url




class Book(models.Model):
    class AvailabilityStatus(models.TextChoices):
        AVAILABLE = 'available', 'Available'
        RESERVED = 'reserved', 'Reserved'
        BORROWED = 'borrowed', 'Borrowed'

    class ExchangeType(models.TextChoices):
        LENDING = 'lending', 'Lending'
        EXCHANGE = 'exchange', 'Exchange'

    title = models.CharField(max_length=200, validators=[validate_non_whitespace])
    author = models.CharField(max_length=150, validators=[validate_non_whitespace])
    isbn = models.CharField(max_length=20, validators=[validate_isbn])
    edition = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    copies = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
    )
    description = models.TextField(blank=True)
    cover = models.ImageField(
        upload_to='book_covers/',
        blank=True,
        null=True,
        validators=[validate_book_cover_file],
    )
    availability_status = models.CharField(
        max_length=10,
        choices=AvailabilityStatus.choices,
        default=AvailabilityStatus.AVAILABLE,
    )
    exchange_type = models.CharField(
        max_length=10,
        choices=ExchangeType.choices,
        default=ExchangeType.LENDING,
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='books',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    @property
    def cover_url(self):
        return _resolve_image_url(self.cover)


class Inquiry(models.Model):
    class RequestedAction(models.TextChoices):
        BORROW = 'borrow', 'Borrow'
        EXCHANGE = 'exchange', 'Exchange'

    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        ACCEPTED = 'accepted', 'Accepted'
        REJECTED = 'rejected', 'Rejected'

    book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name='inquiries',
    )
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='sent_inquiries',
        null=True,
        blank=True,
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='received_inquiries',
    )
    name = models.CharField(max_length=150, validators=[validate_non_whitespace])
    email = models.EmailField()
    message = models.TextField(validators=[validate_non_whitespace])
    requested_action = models.CharField(
        max_length=10,
        choices=RequestedAction.choices,
        default=RequestedAction.BORROW,
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )
    response = models.TextField(blank=True, max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} - {self.book.title}'


class UserProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    bio = models.TextField(blank=True, max_length=500)
    avatar = models.ImageField(
        upload_to='avatars/',
        blank=True,
        null=True,
        validators=[validate_avatar_file],
    )

    def __str__(self):
        return f'{self.user.username} Profile'

    @property
    def avatar_url(self):
        return _resolve_image_url(self.avatar)


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_or_save_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.create(user=instance)
    else:
        UserProfile.objects.get_or_create(user=instance)

