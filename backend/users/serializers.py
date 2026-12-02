# users/serializers.py

from django.contrib.auth import get_user_model, authenticate
from django.contrib.auth.password_validation import validate_password as django_validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    profile_image_url = serializers.SerializerMethodField()
    has_usable_password = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id',
            'email',
            'username',
            'first_name',
            'last_name',
            'full_name',
            'date_joined',
            'is_active',
            'email_verified',
            'profile_image_url',
            'has_usable_password',
        ]
        read_only_fields = ['id', 'date_joined', 'is_active', 'email_verified']

    def get_profile_image_url(self, obj):
        """Return the absolute URL for the profile image."""
        request = self.context.get('request')
        if obj.profile_image and hasattr(obj.profile_image, 'url'):
            if request:
                return request.build_absolute_uri(obj.profile_image.url)
            return obj.profile_image.url
        return None

    def get_has_usable_password(self, obj):
        return obj.has_usable_password()


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    password_confirm = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ['email', 'username', 'first_name', 'last_name', 'password', 'password_confirm']

    def validate(self, data):
        if data['password'] != data['password_confirm']:
            raise serializers.ValidationError({"password": "Passwords do not match."})

        candidate = User(
            email=data.get('email', ''),
            username=data.get('username', ''),
            first_name=data.get('first_name', ''),
            last_name=data.get('last_name', ''),
        )
        try:
            django_validate_password(data['password'], user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'password': list(exc.messages)})

        return data

    def create(self, validated_data):
        validated_data.pop('password_confirm')
        return User.objects.create_user(
            email=User.objects.normalize_email(validated_data['email']).lower(),
            username=validated_data['username'].strip(),
            first_name=validated_data.get('first_name', '').strip(),
            last_name=validated_data.get('last_name', '').strip(),
            password=validated_data['password'],
            email_verified=False,
        )


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, data):
        email = (data.get('email') or '').strip().lower()
        password = data.get('password')

        if email and password:
            user = authenticate(request=self.context.get('request'), email=email, password=password)
            if not user:
                # Support legacy mixed-case addresses without weakening auth.
                candidate = User.objects.filter(email__iexact=email).first()
                if candidate and candidate.check_password(password):
                    user = candidate
            if not user:
                raise serializers.ValidationError("Invalid email or password.")
            if not user.is_active:
                raise serializers.ValidationError("User account is disabled.")
            if not user.email_verified:
                raise serializers.ValidationError({
                    'email': 'Please verify your email address before signing in.'
                })
            data['email'] = email
            data['user'] = user
        else:
            raise serializers.ValidationError("Must include 'email' and 'password'.")
        return data

    def create(self, validated_data):
        user = validated_data['user']
        refresh = RefreshToken.for_user(user)
        return {
            'refresh': str(refresh),
            'access': str(refresh.access_token),
            'user': UserSerializer(user, context=self.context).data
        }


class DeleteAccountSerializer(serializers.Serializer):
    password = serializers.CharField(required=False, allow_blank=True, write_only=True)
    confirmation = serializers.CharField(required=False, allow_blank=True)

    def validate(self, data):
        user = self.context['request'].user

        if user.has_usable_password():
            password = data.get('password', '')
            if not password:
                raise serializers.ValidationError({'password': 'Password is required.'})
            if not user.check_password(password):
                raise serializers.ValidationError({'password': 'Invalid password.'})
        else:
            if data.get('confirmation') != 'DELETE':
                raise serializers.ValidationError({
                    'confirmation': 'Type DELETE to confirm account removal.'
                })

        return data


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(min_length=6, max_length=6)
    new_password = serializers.CharField(min_length=8, write_only=True)

    def validate(self, data):
        email = data['email'].strip().lower()
        user = User.objects.filter(email__iexact=email).first()
        reset_code = (
            user.password_reset_codes.filter(used=False).order_by('-created_at').first()
            if user
            else None
        )

        if not user or not reset_code or not reset_code.verify(data['code'].strip()):
            raise serializers.ValidationError(
                {'code': 'Invalid or expired reset code.'}
            )

        try:
            django_validate_password(data['new_password'], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'new_password': list(exc.messages)})

        data['user'] = user
        data['reset_code'] = reset_code
        return data


class EmailVerificationRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class EmailVerificationConfirmSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(min_length=6, max_length=6)

    def validate(self, data):
        email = data['email'].strip().lower()
        user = User.objects.filter(email__iexact=email).first()
        verification_code = (
            user.email_verification_codes.filter(used=False).order_by('-created_at').first()
            if user
            else None
        )

        if not user or not verification_code or not verification_code.verify(data['code'].strip()):
            raise serializers.ValidationError(
                {'code': 'Invalid or expired verification code.'}
            )

        data['user'] = user
        data['verification_code'] = verification_code
        return data