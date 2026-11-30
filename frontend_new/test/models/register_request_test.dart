import 'package:flutter_test/flutter_test.dart';
import 'package:frontend_new/models/register_request.dart';

void main() {
  group('RegisterRequest', () {
    test('serializes password confirmation under the backend field name', () {
      final request = RegisterRequest(
        email: 'new@example.com',
        username: 'newuser',
        firstName: 'New',
        lastName: 'User',
        password: 'StrongPass123',
        password2: 'StrongPass123',
      );

      final json = request.toJson();

      expect(json['password_confirm'], 'StrongPass123');
      expect(json.containsKey('password2'), isFalse);
    });
  });
}
