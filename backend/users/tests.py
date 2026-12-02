from datetime import date
import re
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from categories.models import Category
from transactions.models import Transaction

User = get_user_model()


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class UserAuthTests(APITestCase):
    def setUp(self):
        self.register_url = reverse('register')
        self.login_url = reverse('login')
        self.profile_url = reverse('user-profile')
        self.delete_url = reverse('delete-account')
        self.user_data = {
            'email': 'test@example.com',
            'username': 'testuser',
            'first_name': 'Test',
            'last_name': 'User',
            'password': 'StrongPass123',
            'password_confirm': 'StrongPass123',
        }

    def _register_and_login(self):
        self.client.post(self.register_url, self.user_data, format='json')
        User.objects.filter(email=self.user_data['email']).update(email_verified=True)
        response = self.client.post(
            self.login_url,
            {
                'email': self.user_data['email'],
                'password': self.user_data['password'],
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.data['access']

    def test_register_user(self):
        response = self.client.post(self.register_url, self.user_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data['verification_required'])
        user = User.objects.get(email=self.user_data['email'])
        self.assertFalse(user.email_verified)
        self.assertEqual(len(mail.outbox), 1)

    def test_login_user(self):
        self.client.post(self.register_url, self.user_data, format='json')
        blocked = self.client.post(
            self.login_url,
            {
                'email': self.user_data['email'],
                'password': self.user_data['password'],
            },
            format='json',
        )
        self.assertEqual(blocked.status_code, status.HTTP_400_BAD_REQUEST)

        User.objects.filter(email=self.user_data['email']).update(email_verified=True)
        response = self.client.post(
            self.login_url,
            {
                'email': self.user_data['email'],
                'password': self.user_data['password'],
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

    def test_profile_requires_auth(self):
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_update_profile_patch(self):
        token = self._register_and_login()
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        response = self.client.patch(
            self.profile_url,
            {'first_name': 'Updated'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['first_name'], 'Updated')

    def test_delete_account_with_password(self):
        token = self._register_and_login()
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        response = self.client.post(
            self.delete_url,
            {'password': self.user_data['password']},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(User.objects.filter(email=self.user_data['email']).exists())

    def test_delete_account_invalid_password(self):
        token = self._register_and_login()
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        response = self.client.post(
            self.delete_url,
            {'password': 'WrongPassword123'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_delete_google_style_account_with_confirmation(self):
        user = User.objects.create_user(
            email='google@example.com',
            username='googleuser',
            password=None,
        )
        user.set_unusable_password()
        user.save()

        login_response = self.client.post(
            self.login_url,
            {'email': 'google@example.com', 'password': 'anything'},
            format='json',
        )
        self.assertEqual(login_response.status_code, status.HTTP_400_BAD_REQUEST)

        from rest_framework_simplejwt.tokens import RefreshToken
        token = str(RefreshToken.for_user(user).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

        response = self.client.post(
            self.delete_url,
            {'confirmation': 'DELETE'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(User.objects.filter(email='google@example.com').exists())

    def test_registration_rejects_weak_numeric_password(self):
        response = self.client.post(
            self.register_url,
            {
                **self.user_data,
                'email': 'weak@example.com',
                'username': 'weakuser',
                'password': '12345678',
                'password_confirm': '12345678',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('password', response.data)

    def test_profile_reports_usable_password_flag(self):
        token = self._register_and_login()
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['has_usable_password'])

    def test_delete_account_with_transactions_succeeds(self):
        token = self._register_and_login()
        user = User.objects.get(email=self.user_data['email'])
        category = Category.objects.create(
            user=user,
            name='Delete Me',
            type='expense',
            color='#FF0000',
            icon='home',
        )
        Transaction.objects.create(
            user=user,
            category=category,
            type='expense',
            amount='1.00',
            description='Linked transaction',
            date=date.today(),
            currency='USD',
        )

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        response = self.client.post(
            self.delete_url,
            {'password': self.user_data['password']},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(User.objects.filter(email=self.user_data['email']).exists())
        self.assertFalse(Transaction.objects.filter(description='Linked transaction').exists())

    @override_settings(GOOGLE_CLIENT_ID=None)
    def test_google_login_fails_closed_without_client_id(self):
        response = self.client.post(
            reverse('google_login'),
            {'email': 'victim@example.com', 'display_name': 'Victim'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertFalse(User.objects.filter(email='victim@example.com').exists())

    @override_settings(GOOGLE_CLIENT_ID='test-google-client-id')
    @patch('users.views.verify_google_id_token')
    def test_google_claims_unverified_password_account(self, verify_token):
        verify_token.return_value = {
            'email': 'claim@example.com',
            'email_verified': True,
            'name': 'Claim User',
        }
        user = User.objects.create_user(
            email='claim@example.com',
            username='claimuser',
            password='StrongPass123',
            email_verified=False,
        )

        response = self.client.post(
            reverse('google_login'),
            {'id_token': 'valid-google-token'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)

        user.refresh_from_db()
        self.assertTrue(user.email_verified)
        self.assertFalse(user.has_usable_password())


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class LogoutTests(APITestCase):
    def setUp(self):
        self.user_data = {
            'email': 'logout@example.com',
            'username': 'logoutuser',
            'first_name': 'Logout',
            'last_name': 'User',
            'password': 'StrongPass123',
            'password_confirm': 'StrongPass123',
        }
        self.client.post(reverse('register'), self.user_data, format='json')
        User.objects.filter(email=self.user_data['email']).update(email_verified=True)
        login_response = self.client.post(
            reverse('login'),
            {
                'email': self.user_data['email'],
                'password': self.user_data['password'],
            },
            format='json',
        )
        self.access = login_response.data['access']
        self.refresh = login_response.data['refresh']

    def test_logout_blacklists_refresh_token(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.access}')
        response = self.client.post(
            reverse('logout'),
            {'refresh': self.refresh},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        refresh_response = self.client.post(
            reverse('token-refresh'),
            {'refresh': self.refresh},
            format='json',
        )
        self.assertEqual(refresh_response.status_code, status.HTTP_401_UNAUTHORIZED)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class PasswordResetTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email='reset@example.com',
            username='resetuser',
            password='StrongPass123',
        )

    def test_request_and_confirm_reset(self):
        response = self.client.post(
            reverse('password-reset-request'),
            {'email': 'reset@example.com'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)

        match = re.search(r'\b(\d{6})\b', mail.outbox[0].body)
        self.assertIsNotNone(match)
        code = match.group(1)

        confirm = self.client.post(
            reverse('password-reset-confirm'),
            {
                'email': 'reset@example.com',
                'code': code,
                'new_password': 'NewStrongPass456',
            },
            format='json',
        )
        self.assertEqual(confirm.status_code, status.HTTP_200_OK, confirm.data)

        old_login = self.client.post(
            reverse('login'),
            {'email': 'reset@example.com', 'password': 'StrongPass123'},
            format='json',
        )
        self.assertEqual(old_login.status_code, status.HTTP_400_BAD_REQUEST)

        new_login = self.client.post(
            reverse('login'),
            {'email': 'reset@example.com', 'password': 'NewStrongPass456'},
            format='json',
        )
        self.assertEqual(new_login.status_code, status.HTTP_200_OK)

    def test_invalid_code_is_rejected(self):
        self.client.post(
            reverse('password-reset-request'),
            {'email': 'reset@example.com'},
            format='json',
        )
        response = self.client.post(
            reverse('password-reset-confirm'),
            {
                'email': 'reset@example.com',
                'code': '000000',
                'new_password': 'NewStrongPass456',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_unknown_email_does_not_reveal_account_existence(self):
        response = self.client.post(
            reverse('password-reset-request'),
            {'email': 'nobody@example.com'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 0)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class EmailVerificationTests(APITestCase):
    def setUp(self):
        self.user_data = {
            'email': 'verify@example.com',
            'username': 'verifyuser',
            'first_name': 'Verify',
            'last_name': 'User',
            'password': 'StrongPass123',
            'password_confirm': 'StrongPass123',
        }
        self.register_response = self.client.post(
            reverse('register'),
            self.user_data,
            format='json',
        )

    def test_registration_requires_verification(self):
        self.assertEqual(self.register_response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(self.register_response.data['verification_required'])
        user = User.objects.get(email=self.user_data['email'])
        self.assertFalse(user.email_verified)
        self.assertEqual(len(mail.outbox), 1)

        login = self.client.post(
            reverse('login'),
            {
                'email': self.user_data['email'],
                'password': self.user_data['password'],
            },
            format='json',
        )
        self.assertEqual(login.status_code, status.HTTP_400_BAD_REQUEST)

    def test_confirm_code_allows_login(self):
        match = re.search(r'\b(\d{6})\b', mail.outbox[0].body)
        self.assertIsNotNone(match)

        confirm = self.client.post(
            reverse('email-verification-confirm'),
            {
                'email': self.user_data['email'],
                'code': match.group(1),
            },
            format='json',
        )
        self.assertEqual(confirm.status_code, status.HTTP_200_OK, confirm.data)

        user = User.objects.get(email=self.user_data['email'])
        self.assertTrue(user.email_verified)

        login = self.client.post(
            reverse('login'),
            {
                'email': self.user_data['email'],
                'password': self.user_data['password'],
            },
            format='json',
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)

    def test_verification_request_does_not_reveal_accounts(self):
        response = self.client.post(
            reverse('email-verification-request'),
            {'email': 'nobody@example.com'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)
