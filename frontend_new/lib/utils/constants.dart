import 'package:flutter/foundation.dart';

class AppConstants {
  // App Info
  static const String appName = 'SmartSpend';
  static const String appVersion = '1.0.0';

  // --- API CONFIGURATION ---

  // This legacy helper is retained for compatibility. New code should use
  // ApiConfig, which supports --dart-define=API_BASE_URL=...
  static String get baseUrl {
    if (kIsWeb) {
      return 'http://127.0.0.1:8000/api';
    }
    if (defaultTargetPlatform == TargetPlatform.android) {
      return 'http://10.0.2.2:8000/api';
    }
    return 'http://127.0.0.1:8000/api';
  }

  // Endpoints
  static const String loginEndpoint = '/auth/login/';
  static const String registerEndpoint = '/auth/register/';
  static const String expensesEndpoint = '/expenses/';
}
