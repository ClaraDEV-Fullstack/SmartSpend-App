import 'package:flutter_test/flutter_test.dart';
import 'package:frontend_new/models/recurring_transaction.dart';

void main() {
  group('RecurringTransaction', () {
    test('reads category id from nested category when category_id is absent', () {
      final item = RecurringTransaction.fromJson({
        'id': 7,
        'type': 'expense',
        'amount': '12.50',
        'description': 'Rent',
        'category': {
          'id': 3,
          'name': 'Housing',
          'type': 'expense',
          'color': '#FF0000',
          'icon': 'home',
        },
        'currency': 'USD',
        'frequency': 'monthly',
        'next_run_date': '2026-12-01',
        'end_date': null,
        'execution_count': 0,
        'total_executions': null,
      });

      expect(item.categoryId, 3);
      expect(item.amount, 12.5);
    });
  });
}
