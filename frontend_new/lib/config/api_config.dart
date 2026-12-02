// lib/config/api_config.dart

import 'package:flutter/foundation.dart';

class ApiConfig {
  /// Set with --dart-define=API_BASE_URL=https://api.example.com
  static const String _configuredBaseUrl = String.fromEnvironment('API_BASE_URL');

  /// Dynamic base URL based on platform, overridable at build time.
  static String get baseUrl {
    if (_configuredBaseUrl.isNotEmpty) {
      return _configuredBaseUrl.replaceAll(RegExp(r'/$'), '');
    }
    if (kIsWeb) {
      return 'http://localhost:8000';
    }
    if (defaultTargetPlatform == TargetPlatform.android) {
      return 'http://10.0.2.2:8000';
    }
    return 'http://localhost:8000';
  }

  // API prefix
  static const String _apiPrefix = '/api';

  // ===========================
  // 🧍‍♀️ USER AUTHENTICATION
  // ===========================
  static const String register = '$_apiPrefix/users/register/';
  static const String login = '$_apiPrefix/users/login/';
  static const String profile = '$_apiPrefix/users/me/';
  static const String deleteAccount = '$_apiPrefix/users/me/delete/';
  static const String logout = '$_apiPrefix/users/logout/';
  static const String profileImage = '$_apiPrefix/users/profile/image/';
  static const String tokenRefresh = '$_apiPrefix/users/token/refresh/';
  static const String passwordChange = '$_apiPrefix/settings/auth/password/change/';
  static const String passwordResetRequest = '$_apiPrefix/users/password-reset/request/';
  static const String passwordResetConfirm = '$_apiPrefix/users/password-reset/confirm/';
  static const String emailVerificationRequest = '$_apiPrefix/users/email/verify/request/';
  static const String emailVerificationConfirm = '$_apiPrefix/users/email/verify/confirm/';

  // ===========================
  // 💰 TRANSACTION & CATEGORY
  // ===========================
  static const String categories = '$_apiPrefix/categories/v1/';
  static const String transactions = '$_apiPrefix/transactions/';
  static const String transactionSummary = '$_apiPrefix/transactions/summary/';
  static const String recurringTransactions = '$_apiPrefix/recurring-transactions/';

  static String categoryDetail(dynamic id) => '$_apiPrefix/categories/v1/$id/';
  static String transactionDetail(dynamic id) => '$_apiPrefix/transactions/$id/';

  // ===========================
  // 📊 REPORTS & SETTINGS
  // ===========================
  static const String reportsSummary = '$_apiPrefix/reports/summary/';
  static const String settingsUserUpdate = '$_apiPrefix/settings/user/update/';
  static const String settingsUser = '$_apiPrefix/settings/user/';

  // ===========================
  // 🔧 HELPER
  // ===========================
  static String fullUrl(String path) => '$baseUrl$path';

  // Add to existing ApiConfig class

// ===========================
// 🤖 AI ASSISTANT
// ===========================
  static const String aiAssist = '$_apiPrefix/ai/assist/';
  static const String aiHistory = '$_apiPrefix/ai/history/';
  static const String aiStatus = '$_apiPrefix/ai/status/';


}
