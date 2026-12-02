// lib/core/services/auth_service.dart

import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:google_sign_in/google_sign_in.dart';
import 'package:hive_flutter/hive_flutter.dart';
import 'package:http/http.dart' as http;

import '../../models/login_request.dart';
import '../../models/register_request.dart';
import '../../models/user.dart';
import '../config/api_config.dart';
import 'api_client.dart';

class AuthService {
  final FlutterSecureStorage _secureStorage = const FlutterSecureStorage();
  final ApiClient _apiClient = ApiClient();

  static const String _googleClientId = String.fromEnvironment(
    'GOOGLE_CLIENT_ID',
    defaultValue: '459725446333-8q6go1hd3lkh6amjq8j8tlmt9f5l7vcf.apps.googleusercontent.com',
  );

  // serverClientId is required on Android/iOS to receive an ID token that the
  // Django backend can verify. The web build uses clientId only.
  final GoogleSignIn _googleSignIn = GoogleSignIn(
    clientId: _googleClientId,
    serverClientId: kIsWeb ? null : _googleClientId,
    scopes: const ['email', 'profile'],
  );

  Future<void> _clearLocalUserData() async {
    for (final boxName in ['transactions', 'categories', 'syncQueue']) {
      try {
        final box = Hive.isBoxOpen(boxName)
            ? Hive.box(boxName)
            : await Hive.openBox(boxName);
        await box.clear();
      } catch (_) {
        // A corrupt/absent local box should never prevent logout.
      }
    }
  }

  // ===========================
  // 🧍‍♀️ AUTHENTICATION
  // ===========================

  /// Register does NOT need ApiClient (no token yet)
  Future<User> register(RegisterRequest request) async {
    final url = Uri.parse('${ApiConfig.baseUrl}${ApiConfig.register}');
    try {
      final response = await http.post(
        url,
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
        },
        body: jsonEncode(request.toJson()),
      ).timeout(const Duration(seconds: 30));

      if (response.statusCode == 201) {
        final data = jsonDecode(response.body);
        if (data is Map<String, dynamic> && data['user'] is Map<String, dynamic>) {
          return User.fromJson(data['user'] as Map<String, dynamic>);
        }
        throw Exception('Invalid registration response format.');
      } else {
        return _handleErrorResponse(response, 'Failed to register');
      }
    } on http.ClientException {
      throw Exception('No internet connection.');
    } on TimeoutException {
      throw Exception('The server took too long to respond.');
    } on FormatException {
      throw Exception('Invalid response format.');
    }
  }

  /// Login does NOT need ApiClient (no token yet)
  Future<void> login(LoginRequest request) async {
    final url = Uri.parse('${ApiConfig.baseUrl}${ApiConfig.login}');
    try {
      final response = await http.post(
        url,
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
        },
        body: jsonEncode(request.toJson()),
      ).timeout(const Duration(seconds: 30));

      if (response.statusCode == 200 || response.statusCode == 201) {
        final data = jsonDecode(response.body);
        if (data.containsKey('access') && data.containsKey('refresh')) {
          await _storeTokens(data['access'], data['refresh']);
        } else {
          throw Exception('Invalid token response format');
        }
      } else {
        _handleErrorResponse(response, 'Login failed');
      }
    } on http.ClientException {
      throw Exception('No internet connection.');
    } on TimeoutException {
      throw Exception('The server took too long to respond.');
    } on FormatException {
      throw Exception('Invalid response format.');
    }
  }

  // ===========================
  // 🔵 GOOGLE SIGN-IN
  // ===========================

  /// Sign in with Google
  Future<User> signInWithGoogle() async {
    try {
      // Trigger Google Sign-In flow
      final GoogleSignInAccount? googleUser = await _googleSignIn.signIn();

      if (googleUser == null) {
        throw Exception('Google sign-in was cancelled');
      }

      // Get authentication details
      final GoogleSignInAuthentication googleAuth = await googleUser.authentication;

      if (googleAuth.idToken == null) {
        throw Exception(
          'Google did not return an ID token. Check the OAuth server client configuration.',
        );
      }

      // The backend verifies the ID token and ignores client-supplied identity.
      final url = Uri.parse('${ApiConfig.baseUrl}/api/auth/google/');

      final response = await http.post(
        url,
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
        },
        body: jsonEncode({
          'id_token': googleAuth.idToken,
        }),
      ).timeout(const Duration(seconds: 30));

      if (response.statusCode == 200 || response.statusCode == 201) {
        final data = jsonDecode(response.body);

        if (data.containsKey('access') && data.containsKey('refresh')) {
          await _storeTokens(data['access'], data['refresh']);
          return await getUserProfile();
        } else {
          throw Exception('Invalid token response from server');
        }
      } else {
        return _handleErrorResponse(response, 'Google sign-in failed');
      }
    } on http.ClientException {
      throw Exception('No internet connection.');
    } on TimeoutException {
      throw Exception('The server took too long to respond.');
    }
  }

  /// Check if user is signed in with Google
  Future<bool> isSignedInWithGoogle() async {
    return await _googleSignIn.isSignedIn();
  }

  /// Sign out from Google
  Future<void> signOutFromGoogle() async {
    try {
      if (await _googleSignIn.isSignedIn()) {
        await _googleSignIn.signOut();
      }
    } catch (_) {
      // Local session cleanup must not fail because Google is unavailable.
    }
  }

  /// Disconnect Google account completely
  Future<void> disconnectGoogle() async {
    try {
      if (await _googleSignIn.isSignedIn()) {
        await _googleSignIn.disconnect();
      }
    } catch (_) {
      // Disconnect is best-effort.
    }
  }

  /// Get current Google user
  GoogleSignInAccount? getCurrentGoogleUser() {
    return _googleSignIn.currentUser;
  }

  // ===========================
  // 👤 USER PROFILE
  // ===========================

  /// ✅ Uses ApiClient - auto token refresh on 401
  Future<User> getUserProfile() async {
    final response = await _apiClient.get(
      ApiConfig.fullUrl(ApiConfig.profile),
    );

    if (response.statusCode == 200) {
      final data = jsonDecode(response.body);
      return User.fromJson(data);
    } else {
      throw Exception('Failed to get profile');
    }
  }

  /// ✅ Uses ApiClient - auto token refresh on 401
  Future<void> changePassword(String currentPassword, String newPassword) async {
    final response = await _apiClient.post(
      '${ApiConfig.baseUrl}${ApiConfig.passwordChange}',
      body: {
        'current_password': currentPassword,
        'new_password': newPassword,
      },
    );

    if (response.statusCode != 200) {
      _handleErrorResponse(response, 'Failed to change password');
    }
  }

  /// ✅ Uses ApiClient - auto token refresh on 401
  Future<User> updateProfile({
    String? firstName,
    String? lastName,
    String? username,
    String? avatar,
  }) async {
    final body = <String, dynamic>{};
    if (firstName != null) body['first_name'] = firstName;
    if (lastName != null) body['last_name'] = lastName;
    if (username != null) body['username'] = username;
    if (avatar != null) body['avatar'] = avatar;

    final response = await _apiClient.patch(
      '${ApiConfig.baseUrl}${ApiConfig.profile}',
      body: body,
    );

    if (response.statusCode == 200) {
      try {
        final decoded = jsonDecode(response.body);
        if (decoded is Map<String, dynamic>) {
          return User.fromJson(decoded);
        } else {
          throw Exception('Invalid response format');
        }
      } catch (e) {
        throw Exception('Failed to parse updated profile: $e');
      }
    } else {
      return _handleErrorResponse(response, 'Failed to update profile');
    }
  }

  /// ✅ Uses ApiClient - auto token refresh on 401
  Future<void> deleteAccount({String? password, String? confirmation}) async {
    final body = <String, dynamic>{};
    if (password != null && password.isNotEmpty) {
      body['password'] = password;
    }
    if (confirmation != null && confirmation.isNotEmpty) {
      body['confirmation'] = confirmation;
    }

    final refreshToken = await getRefreshToken();
    if (refreshToken != null) {
      body['refresh'] = refreshToken;
    }

    final response = await _apiClient.post(
      ApiConfig.fullUrl(ApiConfig.deleteAccount),
      body: body,
    );

    if (response.statusCode == 200 || response.statusCode == 204) {
      await logout();
    } else {
      _handleErrorResponse(response, 'Failed to delete account');
    }
  }

  Future<void> requestPasswordReset(String email) async {
    final response = await http.post(
      Uri.parse('${ApiConfig.baseUrl}${ApiConfig.passwordResetRequest}'),
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode({'email': email.trim()}),
    ).timeout(const Duration(seconds: 30));

    if (response.statusCode != 200) {
      _handleErrorResponse(response, 'Could not request a password reset');
    }
  }

  Future<void> confirmPasswordReset({
    required String email,
    required String code,
    required String newPassword,
  }) async {
    final response = await http.post(
      Uri.parse('${ApiConfig.baseUrl}${ApiConfig.passwordResetConfirm}'),
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode({
        'email': email.trim(),
        'code': code.trim(),
        'new_password': newPassword,
      }),
    ).timeout(const Duration(seconds: 30));

    if (response.statusCode != 200) {
      _handleErrorResponse(response, 'Could not reset the password');
    }
  }

  Future<void> requestEmailVerification(String email) async {
    final response = await http.post(
      Uri.parse('${ApiConfig.baseUrl}${ApiConfig.emailVerificationRequest}'),
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode({'email': email.trim()}),
    ).timeout(const Duration(seconds: 30));

    if (response.statusCode != 200) {
      _handleErrorResponse(response, 'Could not send a verification code');
    }
  }

  Future<void> confirmEmailVerification({
    required String email,
    required String code,
  }) async {
    final response = await http.post(
      Uri.parse('${ApiConfig.baseUrl}${ApiConfig.emailVerificationConfirm}'),
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode({
        'email': email.trim(),
        'code': code.trim(),
      }),
    ).timeout(const Duration(seconds: 30));

    if (response.statusCode != 200) {
      _handleErrorResponse(response, 'Could not verify the email');
    }
  }

  // ===========================
  // 🔐 TOKEN MANAGEMENT
  // ===========================

  Future<void> _storeTokens(String accessToken, String refreshToken) async {
    await _secureStorage.write(key: 'access_token', value: accessToken);
    await _secureStorage.write(key: 'refresh_token', value: refreshToken);
  }

  Future<String?> getAccessToken() async =>
      await _secureStorage.read(key: 'access_token');

  Future<String?> getRefreshToken() async =>
      await _secureStorage.read(key: 'refresh_token');

  Future<bool> hasStoredSession() async {
    final accessToken = await getAccessToken();
    final refreshToken = await getRefreshToken();
    return accessToken != null || refreshToken != null;
  }

  Future<void> logout() async {
    final refreshToken = await getRefreshToken();
    if (refreshToken != null) {
      try {
        await _apiClient.post(
          ApiConfig.fullUrl(ApiConfig.logout),
          body: {'refresh': refreshToken},
        );
      } catch (_) {
        // Continue local logout even if server blacklist fails.
      }
    }

    try {
      await signOutFromGoogle();
    } finally {
      await _secureStorage.deleteAll();
      await _clearLocalUserData();
    }
  }

  Future<String?> getValidAccessToken() async {
    String? accessToken = await getAccessToken();
    if (accessToken == null) {
      // An access token may have been removed while the refresh token remains.
      final refreshToken = await getRefreshToken();
      return refreshToken == null ? null : refreshAccessToken();
    }

    try {
      final parts = accessToken.split('.');
      if (parts.length != 3) return null;

      final payload = jsonDecode(
        utf8.decode(base64Url.decode(base64Url.normalize(parts[1]))),
      );
      final exp = payload['exp'];
      final now = DateTime.now().millisecondsSinceEpoch ~/ 1000;

      if (exp < now) {
        final refreshed = await refreshAccessToken();
        return refreshed;
      }

      return accessToken;
    } catch (e) {
      await logout();
      return null;
    }
  }

  /// Token refresh - uses direct http (not ApiClient) to avoid circular dependency
  Future<String?> refreshAccessToken() async {
    final refreshToken = await getRefreshToken();
    if (refreshToken == null) return null;

    final url = Uri.parse('${ApiConfig.baseUrl}${ApiConfig.tokenRefresh}');
    try {
      final response = await http.post(
        url,
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
        },
        body: jsonEncode({'refresh': refreshToken}),
      ).timeout(const Duration(seconds: 30));

      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        if (data.containsKey('access')) {
          final newAccess = data['access'];
          await _secureStorage.write(key: 'access_token', value: newAccess);

          // Also update refresh token if server rotates it
          if (data.containsKey('refresh')) {
            await _secureStorage.write(key: 'refresh_token', value: data['refresh']);
          }

          return newAccess;
        } else {
          throw Exception('Invalid token refresh response');
        }
      } else {
        await logout();
        return null;
      }
    } on http.ClientException {
      throw Exception('No internet connection.');
    } on TimeoutException {
      throw Exception('The server took too long to respond.');
    } on FormatException {
      throw Exception('Invalid token refresh response format.');
    }
  }

  // ===========================
  // 🛠️ ERROR HANDLING
  // ===========================

  dynamic _handleErrorResponse(http.Response response, String defaultMessage) {
    String message = defaultMessage;
    try {
      final errorData = jsonDecode(response.body);
      if (errorData is Map<String, dynamic>) {
        final detail = errorData['detail'];
        final nonField = errorData['non_field_errors'];
        final error = errorData['error'];
        final apiMessage = errorData['message'];

        if (detail != null) {
          message = detail.toString();
        } else if (nonField is List && nonField.isNotEmpty) {
          message = nonField.first.toString();
        } else if (error != null) {
          message = error is List ? error.join('\n') : error.toString();
        } else if (apiMessage != null) {
          message = apiMessage.toString();
        } else {
          final errors = <String>[];
          errorData.forEach((key, value) {
            if (value is List && value.isNotEmpty) {
              errors.add('$key: ${value.join(', ')}');
            } else if (value is String && value.isNotEmpty) {
              errors.add('$key: $value');
            }
          });
          if (errors.isNotEmpty) message = errors.join('\n');
        }
      }
    } catch (_) {
      // Fall back to the supplied message; never surface an HTML error page.
    }
    throw Exception(message);
  }
}