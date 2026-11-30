from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .forms import BookForm, InquiryForm
from .models import Book, Inquiry


class ListingAndInquiryTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(
            username='book-owner',
            password='test-password',
        )

    def book_data(self, **overrides):
        data = {
            'title': 'A Shared Story',
            'author': 'A. Reader',
            'isbn': '9780306406157',
            'edition': '1',
            'copies': '2',
            'availability_status': Book.AvailabilityStatus.AVAILABLE,
            'exchange_type': Book.ExchangeType.LENDING,
            'description': 'A well-loved book.',
            'owner': str(self.owner.pk),
        }
        data.update(overrides)
        return data

    def create_book(self):
        return Book.objects.create(
            title='A Shared Story',
            author='A. Reader',
            isbn='9780306406157',
            edition=1,
            copies=2,
            owner=self.owner,
        )

    def test_book_form_renders_with_base_template_and_saves_valid_listing(self):
        response = self.client.get(reverse('book_create'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'book_form.html')
        self.assertTemplateUsed(response, 'base.html')

        response = self.client.post(
            reverse('book_create'),
            self.book_data(),
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Book.objects.count(), 1)
        self.assertEqual(Book.objects.get().owner, self.owner)
        self.assertContains(response, 'was added to the library')

    def test_invalid_book_submissions_show_errors_without_saving(self):
        invalid_submissions = (
            ({'title': '   '}, 'title'),
            ({'author': ''}, 'author'),
            ({'isbn': '1234567890'}, 'isbn'),
            ({'edition': '0'}, 'edition'),
            ({'copies': '0'}, 'copies'),
            ({'copies': '101'}, 'copies'),
        )
        for overrides, invalid_field in invalid_submissions:
            with self.subTest(field=invalid_field, value=overrides):
                response = self.client.post(
                    reverse('book_create'),
                    self.book_data(**overrides),
                )
                self.assertEqual(response.status_code, 200)
                self.assertIn(invalid_field, response.context['form'].errors)
                self.assertEqual(Book.objects.count(), 0)

    def test_book_list_links_to_book_specific_inquiry(self):
        book = self.create_book()
        response = self.client.get(reverse('book_list'))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'base.html')
        self.assertContains(response, book.title)
        self.assertContains(response, reverse('book_inquiry', args=[book.pk]))

    def test_inquiry_form_saves_valid_inquiry_for_book(self):
        book = self.create_book()
        response = self.client.get(reverse('book_inquiry', args=[book.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'inquiry_form.html')
        self.assertTemplateUsed(response, 'base.html')

        response = self.client.post(
            reverse('book_inquiry', args=[book.pk]),
            {
                'name': 'Casey Reader',
                'email': 'casey@example.com',
                'requested_action': Inquiry.RequestedAction.BORROW,
                'message': 'May I borrow this book?',
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        inquiry = Inquiry.objects.get()
        self.assertEqual(inquiry.book, book)
        self.assertEqual(inquiry.email, 'casey@example.com')
        self.assertContains(response, 'Your inquiry has been sent')

    def test_invalid_inquiry_email_and_required_fields_do_not_save(self):
        book = self.create_book()
        response = self.client.post(
            reverse('book_inquiry', args=[book.pk]),
            {
                'name': '',
                'email': 'not-an-email',
                'requested_action': Inquiry.RequestedAction.EXCHANGE,
                'message': '',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('name', response.context['form'].errors)
        self.assertIn('email', response.context['form'].errors)
        self.assertIn('message', response.context['form'].errors)
        self.assertEqual(Inquiry.objects.count(), 0)

    def test_forms_reject_invalid_values_directly(self):
        self.assertFalse(BookForm(self.book_data(isbn='invalid')).is_valid())
        self.assertFalse(BookForm(self.book_data(edition='0')).is_valid())
        self.assertFalse(InquiryForm({
            'name': 'Reader',
            'email': 'invalid',
            'requested_action': Inquiry.RequestedAction.BORROW,
            'message': 'Hello',
        }).is_valid())
