// lib/services/recurring_transaction_service.dart

import 'dart:convert';
import '../config/api_config.dart';
import '../models/recurring_transaction.dart';
import 'api_client.dart';  // ✅ Import ApiClient

class RecurringTransactionService {
  final ApiClient _apiClient = ApiClient();  // ✅ Use ApiClient

  // ❌ REMOVED: _authService dependency
  // ❌ REMOVED: _getHeaders() method

  Future<List<RecurringTransaction>> getRecurringTransactions() async {
    final firstUri = Uri.parse(ApiConfig.fullUrl(ApiConfig.recurringTransactions))
        .replace(queryParameters: {'page_size': '50'});

    final items = <RecurringTransaction>[];
    String? nextUrl = firstUri.toString();
    var pageCount = 0;

    while (nextUrl != null && pageCount < 20) {
      final response = await _apiClient.get(nextUrl);
      if (response.statusCode != 200) {
        throw Exception('Failed to load recurring transactions');
      }

      final dynamic data = json.decode(response.body);
      if (data is List) {
        items.addAll(data.map((json) => RecurringTransaction.fromJson(json)));
        nextUrl = null;
      } else if (data is Map<String, dynamic> && data.containsKey('results')) {
        items.addAll(
          (data['results'] as List)
              .map((json) => RecurringTransaction.fromJson(json)),
        );
        nextUrl = data['next'] as String?;
      } else {
        throw Exception('Unexpected recurring transaction response');
      }
      pageCount += 1;
    }

    return items;
  }

  Future<RecurringTransaction> createRecurringTransaction(RecurringTransaction transaction) async {
    final url = ApiConfig.fullUrl(ApiConfig.recurringTransactions);

    final body = {
      'type': transaction.type,
      'amount': transaction.amount,
      'description': transaction.description,
      'category_id': transaction.categoryId,
      'currency': transaction.currency,
      'frequency': transaction.frequency.name,
      'next_run_date': transaction.nextRunDate.toIso8601String().split('T')[0],
      'end_date': transaction.endDate?.toIso8601String().split('T')[0],
      'total_executions': transaction.totalExecutions,
    };

    final response = await _apiClient.post(url, body: body);  // ✅ Uses ApiClient

    if (response.statusCode == 201) {
      return RecurringTransaction.fromJson(json.decode(response.body));
    } else {
      throw Exception('Failed to create recurring transaction: ${response.body}');
    }
  }

  Future<RecurringTransaction> updateRecurringTransaction(RecurringTransaction transaction) async {
    final url = ApiConfig.fullUrl('${ApiConfig.recurringTransactions}${transaction.id}/');

    final body = {
      'type': transaction.type,
      'amount': transaction.amount,
      'description': transaction.description,
      'category_id': transaction.categoryId,
      'currency': transaction.currency,
      'frequency': transaction.frequency.name,
      'next_run_date': transaction.nextRunDate.toIso8601String().split('T')[0],
      'end_date': transaction.endDate?.toIso8601String().split('T')[0],
      'total_executions': transaction.totalExecutions,
    };

    final response = await _apiClient.put(url, body: body);  // ✅ Uses ApiClient

    if (response.statusCode == 200) {
      return RecurringTransaction.fromJson(json.decode(response.body));
    } else {
      throw Exception('Failed to update recurring transaction: ${response.body}');
    }
  }

  Future<void> deleteRecurringTransaction(int id) async {
    final url = ApiConfig.fullUrl('${ApiConfig.recurringTransactions}$id/');

    final response = await _apiClient.delete(url);  // ✅ Uses ApiClient

    if (response.statusCode != 204) {
      throw Exception('Failed to delete recurring transaction: ${response.body}');
    }
  }
}