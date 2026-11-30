import calendar
from datetime import date, timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from transactions.models import RecurringTransaction, Transaction


MAX_EXECUTIONS_PER_RUN = 1000


class Command(BaseCommand):
    help = 'Process due recurring transactions and create actual transactions'

    def handle(self, *args, **options):
        today = timezone.localdate()
        due_ids = list(
            RecurringTransaction.objects
            .filter(next_run_date__lte=today)
            .order_by('next_run_date', 'id')
            .values_list('id', flat=True)
        )

        processed = 0
        skipped = 0

        for recurring_id in due_ids:
            # Each rule is atomic: either every catch-up transaction and the
            # advanced run date commit together, or none of them do.
            with transaction.atomic():
                recurring = (
                    RecurringTransaction.objects
                    .select_for_update()
                    .select_related('category')
                    .get(pk=recurring_id)
                )

                if not recurring.category_id:
                    skipped += 1
                    self.stderr.write(
                        self.style.WARNING(
                            f'Skipping recurring rule {recurring.id}: category was deleted.'
                        )
                    )
                    continue

                if recurring.category.user_id != recurring.user_id:
                    skipped += 1
                    self.stderr.write(
                        self.style.ERROR(
                            f'Skipping recurring rule {recurring.id}: category belongs to another user.'
                        )
                    )
                    continue

                executions = 0
                while recurring.next_run_date <= today and executions < MAX_EXECUTIONS_PER_RUN:
                    if recurring.end_date and recurring.next_run_date > recurring.end_date:
                        break
                    if (
                        recurring.total_executions is not None
                        and recurring.execution_count >= recurring.total_executions
                    ):
                        break

                    Transaction.objects.create(
                        user=recurring.user,
                        category=recurring.category,
                        type=recurring.type,
                        amount=recurring.amount,
                        description=recurring.description,
                        date=recurring.next_run_date,
                        currency=recurring.currency,
                        is_recurring=True,
                        recurrence=recurring.frequency,
                    )

                    recurring.execution_count += 1
                    recurring.next_run_date = self._calculate_next_date(
                        recurring.next_run_date,
                        recurring.frequency,
                        recurring.anchor_day,
                    )
                    recurring.save(
                        update_fields=['execution_count', 'next_run_date', 'anchor_day', 'updated_at']
                    )
                    processed += 1
                    executions += 1

                if executions >= MAX_EXECUTIONS_PER_RUN and recurring.next_run_date <= today:
                    self.stderr.write(
                        self.style.WARNING(
                            f'Recurring rule {recurring.id} still has a backlog after '
                            f'{MAX_EXECUTIONS_PER_RUN} executions; run the command again.'
                        )
                    )

        self.stdout.write(
            self.style.SUCCESS(
                f'Processed {processed} recurring transaction(s); skipped {skipped} rule(s).'
            )
        )

    def _calculate_next_date(self, current_date, frequency, anchor_day=None):
        if frequency == 'daily':
            return current_date + timedelta(days=1)
        if frequency == 'weekly':
            return current_date + timedelta(weeks=1)
        if frequency == 'monthly':
            month = current_date.month + 1
            year = current_date.year
            if month > 12:
                month = 1
                year += 1
            return date(year, month, self._clamped_day(year, month, anchor_day or current_date.day))
        if frequency == 'yearly':
            year = current_date.year + 1
            return date(
                year,
                current_date.month,
                self._clamped_day(year, current_date.month, anchor_day or current_date.day),
            )
        return current_date + timedelta(days=30)

    @staticmethod
    def _clamped_day(year, month, day):
        last_day = calendar.monthrange(year, month)[1]
        return min(max(day, 1), last_day)
