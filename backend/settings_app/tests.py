from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

User = get_user_model()


class SettingsApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email='settings@example.com',
            username='settingsuser',
            password='StrongPass123',
        )
        self.client = APIClient()
        login = self.client.post(
            reverse('login'),
            {'email': 'settings@example.com', 'password': 'StrongPass123'},
            format='json',
        )
        self.access = login.data['access']
        self.refresh = login.data['refresh']
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.access}')

    def test_supported_currency_choices_include_gbp_and_ngn(self):
        for currency in ['GBP', 'NGN']:
            response = self.client.put(
                reverse('update-user-settings'),
                {'currency': currency},
                format='json',
            )
            self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
            self.assertEqual(response.data['currency'], currency)

    def test_weak_password_change_is_rejected(self):
        response = self.client.post(
            reverse('change-password'),
            {'current_password': 'StrongPass123', 'new_password': '12345678'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_password_change_blacklists_existing_refresh_token(self):
        response = self.client.post(
            reverse('change-password'),
            {
                'current_password': 'StrongPass123',
                'new_password': 'AnotherStrongPass456',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)

        refresh_response = self.client.post(
            reverse('token-refresh'),
            {'refresh': self.refresh},
            format='json',
        )
        self.assertEqual(
            refresh_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
