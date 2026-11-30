import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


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


class Inquiry(models.Model):
    class RequestedAction(models.TextChoices):
        BORROW = 'borrow', 'Borrow'
        EXCHANGE = 'exchange', 'Exchange'

    book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name='inquiries',
    )
    name = models.CharField(max_length=150, validators=[validate_non_whitespace])
    email = models.EmailField()
    message = models.TextField(validators=[validate_non_whitespace])
    requested_action = models.CharField(
        max_length=10,
        choices=RequestedAction.choices,
        default=RequestedAction.BORROW,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} - {self.book.title}'
