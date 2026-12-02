from io import BytesIO
import os
from unittest.mock import patch
import uuid

from PIL import Image
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.staticfiles import finders
from django.test import TestCase, override_settings
from django.urls import reverse

from .forms import BookForm, InquiryForm, InquiryResponseForm, ProfileUpdateForm
from .models import Book, Inquiry, UserProfile



class ListingAndInquiryTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(
            username='book-owner',
            email='owner@example.com',
            password='test-password',
        )
        self.requester = get_user_model().objects.create_user(
            username='book-requester',
            email='requester@example.com',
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

    def create_image(self, name):
        image_buffer = BytesIO()
        Image.new('RGB', (40, 60), (40, 90, 130)).save(image_buffer, format='PNG')
        image_buffer.seek(0)
        return SimpleUploadedFile(name, image_buffer.read(), content_type='image/png')

    def test_book_form_renders_with_base_template_and_saves_valid_listing(self):
        self.client.login(username='book-owner', password='test-password')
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

    def test_book_cover_upload_is_saved_and_displayed(self):
        self.client.force_login(self.owner)
        cover = self.create_image(f'cover_{uuid.uuid4().hex}.png')

        response = self.client.post(
            reverse('book_create'),
            {**self.book_data(), 'cover': cover},
            follow=True,
        )

        book = Book.objects.get()
        self.addCleanup(book.cover.delete, save=False)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(book.cover.storage.exists(book.cover.name))
        self.assertContains(response, f'src="{book.cover.url}"')

    def test_invalid_book_submissions_show_errors_without_saving(self):
        self.client.login(username='book-owner', password='test-password')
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
        self.client.force_login(self.requester)
        response = self.client.get(reverse('book_inquiry', args=[book.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'inquiry_form.html')
        self.assertTemplateUsed(response, 'base.html')

        response = self.client.post(
            reverse('book_inquiry', args=[book.pk]),
            {
                'requested_action': Inquiry.RequestedAction.BORROW,
                'message': 'May I borrow this book?',
                'recipient': self.requester.pk,
                'status': Inquiry.Status.REJECTED,
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        inquiry = Inquiry.objects.get()
        self.assertEqual(inquiry.book, book)
        self.assertEqual(inquiry.requester, self.requester)
        self.assertEqual(inquiry.recipient, self.owner)
        self.assertEqual(inquiry.email, self.requester.email)
        self.assertEqual(inquiry.status, Inquiry.Status.PENDING)
        self.assertEqual(inquiry.message, 'May I borrow this book?')
        self.assertContains(response, 'Pending')

    def test_unauthenticated_user_cannot_submit_inquiry(self):
        book = self.create_book()

        response = self.client.post(
            reverse('book_inquiry', args=[book.pk]),
            {'message': 'May I borrow this book?'},
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('login'), response.url)
        self.assertEqual(Inquiry.objects.count(), 0)

    def test_book_owner_cannot_inquire_about_own_listing(self):
        book = self.create_book()
        self.client.force_login(self.owner)

        url = reverse('book_inquiry', args=[book.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        response = self.client.post(
            url,
            {
                'name': 'Book Owner',
                'email': 'owner@example.com',
                'requested_action': Inquiry.RequestedAction.BORROW,
                'message': 'I want to inquire about my own book.',
            },
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Inquiry.objects.count(), 0)

    def test_book_list_hides_inquiry_link_for_owner(self):
        book = self.create_book()
        self.client.force_login(self.owner)

        response = self.client.get(reverse('book_list'))

        self.assertNotContains(response, reverse('book_inquiry', args=[book.pk]))

    def test_invalid_inquiry_email_and_required_fields_do_not_save(self):
        book = self.create_book()
        self.client.force_login(self.requester)
        response = self.client.post(
            reverse('book_inquiry', args=[book.pk]),
            {
                'requested_action': '',
                'message': '',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('requested_action', response.context['form'].errors)
        self.assertIn('message', response.context['form'].errors)
        self.assertEqual(Inquiry.objects.count(), 0)

    def test_forms_reject_invalid_values_directly(self):
        self.assertFalse(BookForm(self.book_data(isbn='invalid')).is_valid())
        self.assertFalse(BookForm(self.book_data(edition='0')).is_valid())
        self.assertFalse(InquiryForm({
            'requested_action': Inquiry.RequestedAction.BORROW,
            'message': '   ',
        }).is_valid())
        self.assertNotIn('recipient', InquiryForm().fields)
        self.assertNotIn('status', InquiryForm().fields)
        self.assertFalse(InquiryResponseForm({'response': 'x' * 501}).is_valid())

    def create_inquiry(self, book=None, requester=None, recipient=None):
        book = book or self.create_book()
        requester = requester or self.requester
        recipient = recipient or book.owner
        return Inquiry.objects.create(
            book=book,
            requester=requester,
            recipient=recipient,
            name=requester.get_full_name() or requester.username,
            email=requester.email,
            message='Please let me borrow this book.',
        )

    def test_owner_can_view_only_inquiries_for_their_books(self):
        inquiry = self.create_inquiry()
        other_owner = get_user_model().objects.create_user(username='other-owner')
        other_book = Book.objects.create(
            title='Private Book',
            author='A. Author',
            isbn='9780306406157',
            edition=1,
            owner=other_owner,
        )
        self.create_inquiry(
            book=other_book,
            requester=self.requester,
            recipient=other_owner,
        )
        self.client.force_login(self.owner)

        response = self.client.get(reverse('received_inquiries'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, inquiry.message)
        self.assertNotContains(response, 'Private Book')

    def test_owner_can_accept_inquiry_and_requester_sees_response(self):
        inquiry = self.create_inquiry()
        self.client.force_login(self.owner)

        inbox_response = self.client.get(reverse('received_inquiries'))
        response = self.client.post(
            reverse(
                'respond_to_inquiry',
                args=[inquiry.pk, Inquiry.Status.ACCEPTED],
            ),
            {'response': 'Collect it this weekend.'},
        )

        self.assertContains(inbox_response, inquiry.book.title)
        self.assertEqual(response.status_code, 302)
        inquiry.refresh_from_db()
        self.assertEqual(inquiry.status, Inquiry.Status.ACCEPTED)
        self.assertEqual(inquiry.response, 'Collect it this weekend.')

        self.client.force_login(self.requester)
        response = self.client.get(reverse('my_inquiries'))
        self.assertContains(response, 'Accepted')
        self.assertContains(response, 'Collect it this weekend.')

    def test_owner_can_reject_inquiry_and_requester_sees_response(self):
        inquiry = self.create_inquiry()
        self.client.force_login(self.owner)

        response = self.client.post(
            reverse(
                'respond_to_inquiry',
                args=[inquiry.pk, Inquiry.Status.REJECTED],
            ),
            {'response': 'The book is unavailable.'},
        )

        self.assertEqual(response.status_code, 302)
        inquiry.refresh_from_db()
        self.assertEqual(inquiry.status, Inquiry.Status.REJECTED)
        self.client.force_login(self.requester)
        response = self.client.get(reverse('my_inquiries'))
        self.assertContains(response, 'Rejected')
        self.assertContains(response, 'The book is unavailable.')

    def test_another_user_cannot_respond_or_view_received_inquiries(self):
        inquiry = self.create_inquiry()
        other_user = get_user_model().objects.create_user(username='other-user')

        for unauthorized_user in (self.requester, other_user):
            self.client.force_login(unauthorized_user)
            for status in (Inquiry.Status.ACCEPTED, Inquiry.Status.REJECTED):
                with self.subTest(user=unauthorized_user.username, status=status):
                    response = self.client.post(
                        reverse('respond_to_inquiry', args=[inquiry.pk, status]),
                        {'response': 'Unauthorized response.'},
                    )
                    self.assertEqual(response.status_code, 404)

        response = self.client.get(reverse('received_inquiries'))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, inquiry.message)
        inquiry.refresh_from_db()
        self.assertEqual(inquiry.status, Inquiry.Status.PENDING)
        self.assertEqual(inquiry.response, '')

    def test_requester_cannot_view_another_users_inquiries(self):
        inquiry = self.create_inquiry()
        other_user = get_user_model().objects.create_user(username='other-reader')
        self.client.force_login(other_user)

        response = self.client.get(reverse('my_inquiries'))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, inquiry.message)

    def test_invalid_status_cannot_be_applied(self):
        inquiry = self.create_inquiry()
        self.client.force_login(self.owner)

        response = self.client.post(
            reverse('respond_to_inquiry', args=[inquiry.pk, 'pending']),
            {'response': 'Invalid status.'},
        )

        self.assertEqual(response.status_code, 403)
        inquiry.refresh_from_db()
        self.assertEqual(inquiry.status, Inquiry.Status.PENDING)


class UserAuthenticationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='alice',
            email='alice@example.com',
            password='ComplexPassword123!',
        )

    def test_signup_page_renders_with_form(self):
        response = self.client.get(reverse('signup'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'signup.html')
        self.assertTemplateUsed(response, 'base.html')

    def test_successful_signup_creates_user_and_logs_in(self):
        response = self.client.post(
            reverse('signup'),
            {
                'username': 'bob',
                'email': 'bob@example.com',
                'password1': 'AnotherComplex123!',
                'password2': 'AnotherComplex123!',
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(get_user_model().objects.filter(username='bob').exists())
        # Check user is logged in
        self.assertContains(response, 'bob')
        self.assertContains(response, 'Welcome to Community Library')

    def test_signup_rejects_mismatched_passwords(self):
        response = self.client.post(
            reverse('signup'),
            {
                'username': 'charlie',
                'email': 'charlie@example.com',
                'password1': 'Password123!',
                'password2': 'DifferentPassword123!',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(get_user_model().objects.filter(username='charlie').exists())
        self.assertIn('password2', response.context['form'].errors)

    def test_login_page_renders(self):
        response = self.client.get(reverse('login'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'login.html')

    def test_successful_login(self):
        response = self.client.post(
            reverse('login'),
            {
                'username': 'alice',
                'password': 'ComplexPassword123!',
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Welcome back, alice!')
        self.assertContains(response, 'Log out')

    def test_invalid_login_shows_error(self):
        response = self.client.post(
            reverse('login'),
            {
                'username': 'alice',
                'password': 'WrongPassword!',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Invalid username or password')

    def test_logout_redirects_and_clears_session(self):
        self.client.login(username='alice', password='ComplexPassword123!')
        response = self.client.get(reverse('logout'), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'You have been successfully logged out.')
        self.assertContains(response, 'Log in')

    def test_navbar_displays_auth_links_correctly(self):
        # Anonymous user
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'Log in')
        self.assertContains(response, 'Sign up')
        self.assertNotContains(response, 'Log out')

        # Authenticated user
        self.client.login(username='alice', password='ComplexPassword123!')
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'Profile (<strong>alice</strong>)')
        self.assertContains(response, 'Log out')
        self.assertNotContains(response, 'Sign up')



class BookCRUDAndPermissionsTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(
            username='charlie',
            password='Password123!',
        )
        self.other_user = user_model.objects.create_user(
            username='david',
            password='Password123!',
        )
        self.book = Book.objects.create(
            title='Calculus Fundamentals',
            author='Prof. Math',
            isbn='9780306406157',
            edition=3,
            copies=1,
            owner=self.owner,
        )

    def test_unauthenticated_user_redirected_from_create(self):
        response = self.client.get(reverse('book_create'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('login'), response.url)

    def test_unauthenticated_user_redirected_from_edit_and_delete(self):
        edit_response = self.client.get(reverse('book_update', args=[self.book.pk]))
        self.assertEqual(edit_response.status_code, 302)
        self.assertIn(reverse('login'), edit_response.url)

        delete_response = self.client.get(reverse('book_delete', args=[self.book.pk]))
        self.assertEqual(delete_response.status_code, 302)
        self.assertIn(reverse('login'), delete_response.url)

    def test_authenticated_user_creates_book_with_automatic_owner(self):
        self.client.login(username='charlie', password='Password123!')
        response = self.client.post(
            reverse('book_create'),
            {
                'title': 'Linear Algebra Basics',
                'author': 'Dr. Matrix',
                'isbn': '9780306406157',
                'edition': '2',
                'copies': '3',
                'availability_status': Book.AvailabilityStatus.AVAILABLE,
                'exchange_type': Book.ExchangeType.EXCHANGE,
                'description': 'Helpful textbook.',
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        new_book = Book.objects.get(title='Linear Algebra Basics')
        self.assertEqual(new_book.owner, self.owner)

    def test_owner_can_update_book(self):
        self.client.login(username='charlie', password='Password123!')
        response = self.client.post(
            reverse('book_update', args=[self.book.pk]),
            {
                'title': 'Calculus Fundamentals (Updated)',
                'author': 'Prof. Math',
                'isbn': '9780306406157',
                'edition': '4',
                'copies': '2',
                'availability_status': Book.AvailabilityStatus.BORROWED,
                'exchange_type': Book.ExchangeType.LENDING,
                'description': 'Updated edition with solutions.',
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.book.refresh_from_db()
        self.assertEqual(self.book.title, 'Calculus Fundamentals (Updated)')
        self.assertEqual(self.book.edition, 4)
        self.assertEqual(self.book.availability_status, Book.AvailabilityStatus.BORROWED)

    def test_non_owner_cannot_update_book(self):
        self.client.login(username='david', password='Password123!')
        response = self.client.post(
            reverse('book_update', args=[self.book.pk]),
            {
                'title': 'Hacked Title',
                'author': 'Hacker',
                'isbn': '9780306406157',
                'edition': '1',
                'copies': '1',
                'availability_status': Book.AvailabilityStatus.AVAILABLE,
                'exchange_type': Book.ExchangeType.LENDING,
            },
        )
        self.assertEqual(response.status_code, 403)
        self.book.refresh_from_db()
        self.assertEqual(self.book.title, 'Calculus Fundamentals')

    def test_owner_can_view_delete_confirmation_and_delete_book(self):
        self.client.login(username='charlie', password='Password123!')
        get_response = self.client.get(reverse('book_delete', args=[self.book.pk]))
        self.assertEqual(get_response.status_code, 200)
        self.assertTemplateUsed(get_response, 'book_confirm_delete.html')

        post_response = self.client.post(reverse('book_delete', args=[self.book.pk]), follow=True)
        self.assertEqual(post_response.status_code, 200)
        self.assertFalse(Book.objects.filter(pk=self.book.pk).exists())

    def test_non_owner_cannot_delete_book(self):
        self.client.login(username='david', password='Password123!')
        response = self.client.post(reverse('book_delete', args=[self.book.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Book.objects.filter(pk=self.book.pk).exists())

    def test_book_list_displays_edit_and_delete_only_for_owner(self):
        # When logged in as owner
        self.client.login(username='charlie', password='Password123!')
        response = self.client.get(reverse('book_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse('book_update', args=[self.book.pk]))
        self.assertContains(response, reverse('book_delete', args=[self.book.pk]))

        # When logged in as non-owner
        self.client.login(username='david', password='Password123!')
        response = self.client.get(reverse('book_list'))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, reverse('book_update', args=[self.book.pk]))
        self.assertNotContains(response, reverse('book_delete', args=[self.book.pk]))


class UserProfileTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='eva',
            email='eva@example.com',
            password='ComplexPassword123!',
            first_name='Eva',
            last_name='Reader',
        )

    def tearDown(self):
        avatar = self.user.profile.avatar
        if avatar:
            avatar.delete(save=False)

    def create_image(self, name='avatar.png'):
        file_obj = BytesIO()
        image = Image.new('RGB', size=(100, 100), color=(50, 100, 150))
        image.save(file_obj, format='PNG')
        file_obj.seek(0)
        return SimpleUploadedFile(name, file_obj.read(), content_type='image/png')

    def test_unauthenticated_user_redirected_from_profile(self):
        response = self.client.get(reverse('profile'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('login'), response.url)

    def test_profile_page_renders_with_default_avatar_when_none_uploaded(self):
        self.client.login(username='eva', password='ComplexPassword123!')
        response = self.client.get(reverse('profile'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'profile.html')
        self.assertContains(response, 'eva')
        self.assertContains(response, 'Default profile image')
        self.assertContains(response, 'src="/static/images/default-avatar.svg"')
        self.assertIsNotNone(finders.find('images/default-avatar.svg'))

    def test_profile_update_bio_and_information(self):
        self.client.login(username='eva', password='ComplexPassword123!')
        response = self.client.post(
            reverse('profile'),
            {
                'first_name': 'Evangeline',
                'last_name': 'Scholar',
                'email': 'evangeline@example.com',
                'bio': 'Passionate academic reader.',
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'Evangeline')
        self.assertEqual(self.user.email, 'evangeline@example.com')
        self.assertEqual(self.user.profile.bio, 'Passionate academic reader.')
        self.assertContains(response, 'Your profile has been updated successfully.')

    def test_avatar_upload_valid_image(self):
        self.client.login(username='eva', password='ComplexPassword123!')
        avatar_file = self.create_image(f'my_avatar_{uuid.uuid4().hex}.png')
        response = self.client.post(
            reverse('profile'),
            {
                'first_name': 'Eva',
                'last_name': 'Reader',
                'email': 'eva@example.com',
                'bio': 'New bio with avatar.',
                'avatar': avatar_file,
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(bool(self.user.profile.avatar))
        self.assertIn('my_avatar', self.user.profile.avatar.name)
        self.assertTrue(self.user.profile.avatar.storage.exists(self.user.profile.avatar.name))
        self.assertContains(response, 'profile-avatar-img')
        avatar_url = self.user.profile.avatar.url
        self.assertTrue(avatar_url.startswith('/media/'))
        self.assertContains(response, f'src="{avatar_url}"')

    def test_avatar_upload_rejects_disallowed_extension(self):
        self.client.login(username='eva', password='ComplexPassword123!')
        fake_file = SimpleUploadedFile(
            'document.pdf',
            b'%PDF-1.4 Fake PDF Content',
            content_type='application/pdf',
        )
        response = self.client.post(
            reverse('profile'),
            {
                'first_name': 'Eva',
                'last_name': 'Reader',
                'email': 'eva@example.com',
                'bio': 'Bio',
                'avatar': fake_file,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('avatar', response.context['profile_form'].errors)
        self.assertIn(
            'Only JPG, JPEG, PNG, and WEBP image files are allowed.',
            response.context['profile_form'].errors['avatar'][0],
        )

    def test_avatar_upload_rejects_oversized_file(self):
        self.client.login(username='eva', password='ComplexPassword123!')
        # Create a file slightly over 2MB
        big_content = b'a' * (2 * 1024 * 1024 + 10)
        big_file = SimpleUploadedFile(
            'huge_avatar.png',
            big_content,
            content_type='image/png',
        )
        response = self.client.post(
            reverse('profile'),
            {
                'first_name': 'Eva',
                'last_name': 'Reader',
                'email': 'eva@example.com',
                'bio': 'Bio',
                'avatar': big_file,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('avatar', response.context['profile_form'].errors)
        self.assertIn(
            'Avatar file size must not exceed 2 MB.',
            response.context['profile_form'].errors['avatar'][0],
        )

    @override_settings(DEBUG=False)
    def test_uploaded_avatar_url_returns_200_when_debug_is_false(self):
        self.client.login(username='eva', password='ComplexPassword123!')
        avatar_file = self.create_image(f'prod_avatar_{uuid.uuid4().hex}.png')
        response = self.client.post(
            reverse('profile'),
            {
                'first_name': 'Eva',
                'last_name': 'Reader',
                'email': 'eva@example.com',
                'bio': 'Production media test.',
                'avatar': avatar_file,
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        avatar_url = self.user.profile.avatar_url
        self.assertIsNotNone(avatar_url)
        self.assertContains(response, f'src="{avatar_url}"')

        media_response = self.client.get(avatar_url)
        try:
            self.assertEqual(media_response.status_code, 200)
            self.assertGreater(len(b''.join(media_response.streaming_content)), 0)
        finally:
            media_response.close()

    def test_missing_local_avatar_falls_back_to_default_and_allows_bio_update(self):
        self.client.login(username='eva', password='ComplexPassword123!')
        avatar_file = self.create_image(f'temp_avatar_{uuid.uuid4().hex}.png')
        self.user.profile.avatar.save(avatar_file.name, avatar_file, save=True)
        # Simulate ephemeral file disappearing from disk
        if os.path.exists(self.user.profile.avatar.path):
            os.remove(self.user.profile.avatar.path)

        response = self.client.get(reverse('profile'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'src="/static/images/default-avatar.svg"')

        update_response = self.client.post(
            reverse('profile'),
            {
                'first_name': 'Eva',
                'last_name': 'Reader',
                'email': 'eva@example.com',
                'bio': 'Updated bio without re-uploading avatar.',
            },
            follow=True,
        )
        self.assertEqual(update_response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.profile.bio, 'Updated bio without re-uploading avatar.')

    @override_settings(
        CLOUDINARY_STORAGE={
            'CLOUD_NAME': 'demo',
            'API_KEY': '123',
            'API_SECRET': '456',
        }
    )
    def test_sqlite_is_configured_and_cloudinary_storage_works_when_enabled(self):
        self.assertEqual(settings.DATABASES['default']['ENGINE'], 'django.db.backends.sqlite3')

        from cloudinary_storage.storage import MediaCloudinaryStorage

        storage = MediaCloudinaryStorage()
        avatar_file = self.create_image(f'cloud_avatar_{uuid.uuid4().hex}.png')
        with patch('cloudinary.uploader.upload', return_value={'public_id': 'media/avatars/cloud_test'}) as mock_upload:
            saved_name = storage._save('avatars/cloud_test.png', avatar_file)
        self.assertEqual(saved_name, 'media/avatars/cloud_test')
        self.assertTrue(mock_upload.called)
        self.assertEqual(
            storage.url(saved_name),
            'https://res.cloudinary.com/demo/image/upload/v1/media/avatars/cloud_test',
        )



class PaginationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='librarian',
            password='Password123!',
        )
        # Create 8 books (since page size is 6, this creates 2 pages)
        self.books = [
            Book.objects.create(
                title=f'Academic Book {i:02d}',
                author=f'Author {i}',
                isbn='9780306406157',
                edition=1,
                copies=1,
                owner=self.user,
            )
            for i in range(1, 9)
        ]

    def test_pagination_splits_books_across_pages(self):
        response = self.client.get(reverse('book_list'))
        self.assertEqual(response.status_code, 200)
        # Page 1 contains 6 books
        self.assertEqual(len(response.context['books']), 6)
        self.assertEqual(response.context['page_obj'].number, 1)
        self.assertEqual(response.context['page_obj'].paginator.num_pages, 2)

    def test_pagination_page_two(self):
        response = self.client.get(reverse('book_list') + '?page=2')
        self.assertEqual(response.status_code, 200)
        # Page 2 contains remaining 2 books
        self.assertEqual(len(response.context['books']), 2)
        self.assertEqual(response.context['page_obj'].number, 2)
        self.assertContains(response, 'Page 2 of 2')
        self.assertContains(response, 'Previous')

    def test_pagination_handles_invalid_non_integer_page_number(self):
        # 'abc' should fallback to page 1
        response = self.client.get(reverse('book_list') + '?page=not-a-number')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['page_obj'].number, 1)
        self.assertContains(response, 'Page 1 of 2')

    def test_pagination_handles_out_of_range_page_number(self):
        # 9999 should fallback to the last page (page 2)
        response = self.client.get(reverse('book_list') + '?page=9999')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['page_obj'].number, 2)
        self.assertContains(response, 'Page 2 of 2')

    def test_pagination_preserves_search_query(self):
        response = self.client.get(reverse('book_list') + '?q=Academic&page=1')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'q=Academic')




