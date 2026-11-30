// lib/core/services/category_service.dart

import 'dart:convert';
import 'package:http/http.dart' as http;
import '../config/api_config.dart';
import '../../models/category.dart';
import 'api_client.dart';  // ✅ Import ApiClient

class CategoryService {
  final ApiClient _apiClient = ApiClient();  // ✅ Use ApiClient

  // ❌ REMOVED: _authService dependency
  // ❌ REMOVED: _getHeaders() method - ApiClient handles this

  Future<List<Category>> getCategories({String? type}) async {
    final firstUri = Uri.parse('${ApiConfig.baseUrl}${ApiConfig.categories}').replace(
      queryParameters: {
        if (type != null) 'type': type,
        'page_size': '50',
      },
    );

    final categories = <Category>[];
    String? nextUrl = firstUri.toString();
    var pageCount = 0;

    while (nextUrl != null && pageCount < 20) {
      final response = await _apiClient.get(nextUrl);
      if (response.statusCode != 200) {
        return _handleErrorResponse(response, 'Failed to load categories');
      }

      final dynamic data = jsonDecode(response.body);
      if (data is Map<String, dynamic> && data.containsKey('results')) {
        categories.addAll(
          (data['results'] as List).map((json) => Category.fromJson(json)),
        );
        nextUrl = data['next'] as String?;
      } else if (data is List) {
        categories.addAll(data.map((json) => Category.fromJson(json)));
        nextUrl = null;
      } else if (data is Map<String, dynamic>) {
        categories.add(Category.fromJson(data));
        nextUrl = null;
      } else {
        throw Exception('Unexpected response format');
      }
      pageCount += 1;
    }

    return categories;
  }

  Future<Category> createCategory(Category category) async {
    final url = '${ApiConfig.baseUrl}${ApiConfig.categories}';

    final response = await _apiClient.post(  // ✅ Uses ApiClient
      url,
      body: category.toJson(),
    );


    if (response.statusCode == 201) {
      final Map<String, dynamic> data = jsonDecode(response.body);
      return Category.fromJson(data);
    } else {
      return _handleErrorResponse(response, 'Failed to create category');
    }
  }

  Future<Category> updateCategory(Category category) async {
    final url = '${ApiConfig.baseUrl}${ApiConfig.categoryDetail(category.id)}';

    final response = await _apiClient.put(  // ✅ Uses ApiClient
      url,
      body: category.toJson(),
    );


    if (response.statusCode == 200) {
      final Map<String, dynamic> data = jsonDecode(response.body);
      return Category.fromJson(data);
    } else {
      return _handleErrorResponse(response, 'Failed to update category');
    }
  }

  Future<void> deleteCategory(int categoryId) async {
    final url = '${ApiConfig.baseUrl}${ApiConfig.categoryDetail(categoryId)}';

    final response = await _apiClient.delete(url);  // ✅ Uses ApiClient


    if (response.statusCode != 204 && response.statusCode != 200) {
      _handleErrorResponse(response, 'Failed to delete category');
    }
  }

  dynamic _handleErrorResponse(http.Response response, String defaultMessage) {
    try {
      final errorData = jsonDecode(response.body);
      if (errorData is Map<String, dynamic>) {
        if (errorData.containsKey('detail')) {
          throw Exception(errorData['detail']);
        } else if (errorData.containsKey('message')) {
          throw Exception(errorData['message']);
        } else if (errorData.containsKey('error')) {
          throw Exception(errorData['error']);
        }
      }
      throw Exception('$defaultMessage: ${response.statusCode}');
    } catch (e) {
      if (e is Exception) throw e;
      throw Exception('$defaultMessage: ${response.statusCode} - ${response.body}');
    }
  }
}