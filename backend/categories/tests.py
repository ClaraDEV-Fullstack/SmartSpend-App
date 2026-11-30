from datetime import date

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from transactions.models import Transaction

from .models import Category

User = get_user_model()


class CategoryApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email='categories@example.com',
            username='categoryuser',
            password='StrongPass123',
        )
        self.category = Category.objects.create(
            user=self.user,
            name='Food',
            type='expense',
            color='#FF6B6B',
            icon='fastfood',
        )
        self.client = APIClient()
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(self.user).access_token}'
        )

    def test_update_with_unchanged_name_is_allowed(self):
        response = self.client.put(
            reverse('categories:category-detail', args=[self.category.id]),
            {
                'name': 'Food',
                'type': 'expense',
                'color': '#00FF00',
                'icon': 'fastfood',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.category.refresh_from_db()
        self.assertEqual(self.category.color, '#00FF00')

    def test_delete_in_use_category_returns_conflict(self):
        Transaction.objects.create(
            user=self.user,
            category=self.category,
            type='expense',
            amount='10.00',
            description='Linked',
            date=date.today(),
            currency='USD',
        )
        response = self.client.delete(
            reverse('categories:category-detail', args=[self.category.id])
        )
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)

    def test_page_size_can_return_more_than_ten_categories(self):
        for index in range(11):
            Category.objects.create(
                user=self.user,
                name=f'Category {index}',
                type='expense',
                color='#ABCDEF',
                icon='category',
            )
        response = self.client.get(reverse('categories:category-list'), {'page_size': 50})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 12)
        self.assertEqual(len(response.data['results']), 12)

    def test_type_change_is_blocked_when_category_has_transactions(self):
        Transaction.objects.create(
            user=self.user,
            category=self.category,
            type='expense',
            amount='10.00',
            description='Linked',
            date=date.today(),
            currency='USD',
        )
        response = self.client.put(
            reverse('categories:category-detail', args=[self.category.id]),
            {'type': 'income'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
