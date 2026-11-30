from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from categories.models import Category
from transactions.models import RecurringTransaction, Transaction

User = get_user_model()


def auth_client(user):
    client = APIClient()
    client.credentials(
        HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(user).access_token}'
    )
    return client


class RecurringTransactionCommandTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email='recurring@example.com',
            username='recurring',
            password='StrongPass123',
        )
        self.category = Category.objects.create(
            user=self.user,
            name='Rent',
            type='expense',
            color='#FF0000',
            icon='home',
        )
        self.recurring = RecurringTransaction.objects.create(
            user=self.user,
            category=self.category,
            type='expense',
            amount='1200.00',
            description='Monthly rent',
            currency='USD',
            frequency='monthly',
            next_run_date=date.today(),
        )

    def test_process_recurring_transactions_command(self):
        from django.core.management import call_command

        self.assertEqual(Transaction.objects.count(), 0)
        call_command('process_recurring_transactions')
        self.assertEqual(Transaction.objects.count(), 1)

        self.recurring.refresh_from_db()
        self.assertEqual(self.recurring.execution_count, 1)
        self.assertGreater(self.recurring.next_run_date, date.today())

    def test_recurring_transactions_api_list_is_paginated_with_category_id(self):
        client = auth_client(self.user)
        url = reverse('recurring-transaction-list')
        response = client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        item = response.data['results'][0]
        self.assertEqual(item['category_id'], self.category.id)
        self.assertEqual(item['category']['name'], 'Rent')

    def test_recurring_cross_user_category_is_rejected(self):
        other = User.objects.create_user(
            email='other-recurring@example.com',
            username='otherrecurring',
            password='StrongPass123',
        )
        other_category = Category.objects.create(
            user=other,
            name='Other',
            type='expense',
            color='#00FF00',
            icon='home',
        )
        client = auth_client(self.user)
        response = client.post(
            reverse('recurring-transaction-list'),
            {
                'type': 'expense',
                'amount': '10.00',
                'description': 'Bad category',
                'category_id': other_category.id,
                'currency': 'USD',
                'frequency': 'monthly',
                'next_run_date': '2026-12-01',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_leap_day_yearly_recurrence_does_not_crash_or_duplicate(self):
        from django.core.management import call_command

        leap = RecurringTransaction.objects.create(
            user=self.user,
            category=self.category,
            type='expense',
            amount='10.00',
            description='Leap yearly',
            currency='USD',
            frequency='yearly',
            next_run_date=date(2024, 2, 29),
        )
        call_command('process_recurring_transactions')
        count_after_first = Transaction.objects.filter(description='Leap yearly').count()
        self.assertGreaterEqual(count_after_first, 1)
        leap.refresh_from_db()
        self.assertGreater(leap.next_run_date, timezone.localdate())

        call_command('process_recurring_transactions')
        self.assertEqual(
            Transaction.objects.filter(description='Leap yearly').count(),
            count_after_first,
        )

    def test_past_due_rule_catches_up_and_advances_past_today(self):
        from django.core.management import call_command

        today = timezone.localdate()
        past = today - timedelta(days=75)
        RecurringTransaction.objects.create(
            user=self.user,
            category=self.category,
            type='expense',
            amount='20.00',
            description='Catch up',
            currency='USD',
            frequency='monthly',
            next_run_date=past,
        )
        call_command('process_recurring_transactions')
        self.assertGreater(
            Transaction.objects.filter(description='Catch up').count(),
            1,
        )
        item = RecurringTransaction.objects.get(description='Catch up')
        self.assertGreater(item.next_run_date, today)

    def test_deleted_category_rule_is_skipped_without_crashing(self):
        from django.core.management import call_command

        category = Category.objects.create(
            user=self.user,
            name='Temporary',
            type='expense',
            color='#123456',
            icon='home',
        )
        RecurringTransaction.objects.create(
            user=self.user,
            category=category,
            type='expense',
            amount='5.00',
            description='No category',
            currency='USD',
            frequency='monthly',
            next_run_date=timezone.localdate(),
        )
        category.delete()
        call_command('process_recurring_transactions')
        self.assertFalse(Transaction.objects.filter(description='No category').exists())


class TransactionCurrencyAndReportTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email='currency@example.com',
            username='currencyuser',
            password='StrongPass123',
        )
        self.category = Category.objects.create(
            user=self.user,
            name='Food',
            type='expense',
            color='#FF6B6B',
            icon='fastfood',
        )
        self.client = auth_client(self.user)

    def test_gbp_zar_and_ngn_are_accepted(self):
        for currency in ['GBP', 'ZAR', 'NGN']:
            response = self.client.post(
                reverse('transaction-list'),
                {
                    'type': 'expense',
                    'amount': '10.00',
                    'description': f'{currency} purchase',
                    'date': '2026-11-01',
                    'category_id': self.category.id,
                    'currency': currency,
                },
                format='json',
            )
            self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
            self.assertEqual(response.data['currency'], currency)

    def test_missing_currency_uses_user_setting_not_cfa(self):
        self.client.put(
            reverse('update-user-settings'),
            {'currency': 'GBP'},
            format='json',
        )
        response = self.client.post(
            reverse('transaction-list'),
            {
                'type': 'expense',
                'amount': '5.00',
                'description': 'No currency',
                'date': '2026-11-01',
                'category_id': self.category.id,
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['currency'], 'GBP')

    def test_report_is_scoped_to_currency_and_breakdown_excludes_income(self):
        Transaction.objects.create(
            user=self.user,
            category=self.category,
            type='income',
            amount='100.00',
            description='USD income',
            date='2026-11-02',
            currency='USD',
        )
        Transaction.objects.create(
            user=self.user,
            category=self.category,
            type='expense',
            amount='25.00',
            description='USD expense',
            date='2026-11-02',
            currency='USD',
        )
        Transaction.objects.create(
            user=self.user,
            category=self.category,
            type='income',
            amount='999.00',
            description='EUR income',
            date='2026-11-02',
            currency='EUR',
        )

        response = self.client.get(reverse('report-summary'), {'currency': 'USD'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['currency'], 'USD')
        self.assertEqual(response.data['summary']['total_income'], 100.0)
        self.assertEqual(response.data['summary']['total_expense'], 25.0)
        self.assertEqual(len(response.data['category_breakdown']), 1)
        self.assertEqual(response.data['category_breakdown'][0]['type'], 'expense')
