# users/views.py

import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from PIL import Image, UnidentifiedImageError
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from categories.models import Category
from expense_tracker.throttles import AuthRateThrottle, UploadRateThrottle

from .models import EmailVerificationCode, PasswordResetCode
from .serializers import (
    DeleteAccountSerializer,
    EmailVerificationConfirmSerializer,
    EmailVerificationRequestSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
    UserSerializer,
)

User = get_user_model()
logger = logging.getLogger(__name__)

ALLOWED_IMAGE_FORMATS = {'JPEG', 'PNG', 'WEBP'}
MAX_PROFILE_IMAGE_BYTES = 5 * 1024 * 1024

DEFAULT_CATEGORIES = [
    {'name': 'Food', 'type': 'expense', 'color': '#FF6B6B', 'icon': 'fastfood'},
    {'name': 'Transport', 'type': 'expense', 'color': '#4ECDC4', 'icon': 'directions_car'},
    {'name': 'Salary', 'type': 'income', 'color': '#45B7D1', 'icon': 'attach_money'},
    {'name': 'Utilities', 'type': 'expense', 'color': '#96CEB4', 'icon': 'bolt'},
    {'name': 'Entertainment', 'type': 'expense', 'color': '#FFEAA7', 'icon': 'movie'},
]


def create_default_categories(user):
    for cat_data in DEFAULT_CATEGORIES:
        Category.objects.create(user=user, **cat_data)


def verify_google_id_token(token_value):
    if not token_value:
        return None

    client_id = getattr(settings, 'GOOGLE_CLIENT_ID', None)
    if not client_id:
        return None

    try:
        return id_token.verify_oauth2_token(
            token_value,
            google_requests.Request(),
            client_id,
        )
    except (ValueError, TypeError):
        return None


def _unique_username(email):
    base = (email.split('@')[0] or 'user')[:140]
    candidate = base
    suffix = 1
    while User.objects.filter(username__iexact=candidate).exists():
        suffix += 1
        candidate = f'{base}{suffix}'[:150]
    return candidate


def _send_email_verification_code(user):
    code = EmailVerificationCode.issue(user)
    send_mail(
        subject='Verify your SmartSpend email',
        message=(
            f'Your SmartSpend verification code is {code}. '
            'It expires in 15 minutes. If you did not create this account, ignore this email.'
        ),
        from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@smartspend.local'),
        recipient_list=[user.email],
        fail_silently=True,
    )


@swagger_auto_schema(method='post', request_body=RegisterSerializer)
@api_view(['POST'])
@throttle_classes([AuthRateThrottle])
@permission_classes([AllowAny])
def register_user(request):
    serializer = RegisterSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        create_default_categories(user)
        _send_email_verification_code(user)

        return Response({
            'message': 'User registered successfully. Check your email for a verification code.',
            'verification_required': True,
            'user': UserSerializer(user, context={'request': request}).data
        }, status=status.HTTP_201_CREATED)

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(method='post', request_body=LoginSerializer)
@api_view(['POST'])
@throttle_classes([AuthRateThrottle])
@permission_classes([AllowAny])
def login_user(request):
    serializer = LoginSerializer(data=request.data, context={'request': request})
    if serializer.is_valid():
        tokens = serializer.create(serializer.validated_data)
        return Response(tokens, status=status.HTTP_200_OK)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@throttle_classes([AuthRateThrottle])
@permission_classes([AllowAny])
def google_login(request):
    """Handle Google Sign-In.

    The client-supplied email is never trusted. A valid Google ID token is
    mandatory, and an existing email/password account is not silently linked
    to Google because that would enable pre-registration account takeover.
    """
    client_id = getattr(settings, 'GOOGLE_CLIENT_ID', None)
    if not client_id:
        return Response(
            {'detail': 'Google sign-in is not configured on this server.'},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    google_token = request.data.get('id_token')
    if not google_token:
        return Response(
            {'detail': 'A Google ID token is required.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    token_info = verify_google_id_token(google_token)
    if not token_info:
        return Response(
            {'detail': 'Invalid Google ID token.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    email = (token_info.get('email') or '').strip().lower()
    if not email:
        return Response(
            {'detail': 'Google token did not include an email address.'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if not token_info.get('email_verified', False):
        return Response(
            {'detail': 'Google email address is not verified.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    display_name = token_info.get('name', '') or ''
    try:
        with transaction.atomic():
            user = User.objects.select_for_update().filter(email__iexact=email).first()
            created = False

            if user is None:
                user = User.objects.create_user(
                    email=email,
                    username=_unique_username(email),
                    first_name=display_name.split()[0] if display_name else '',
                    last_name=' '.join(display_name.split()[1:]) if display_name else '',
                    password=None,
                    email_verified=True,
                )
                user.set_unusable_password()
                user.save(update_fields=['password'])
                create_default_categories(user)
                created = True
            elif not user.email_verified:
                # Google has verified ownership of this address. Claim the
                # unverified password account and invalidate its old password
                # so a pre-registration attacker cannot retain access.
                user.email_verified = True
                user.set_unusable_password()
                user.save(update_fields=['email_verified', 'password'])
                _blacklist_user_tokens(user)
            elif user.has_usable_password():
                return Response(
                    {
                        'detail': (
                            'An account with this email already exists. '
                            'Sign in with your password before linking Google.'
                        )
                    },
                    status=status.HTTP_409_CONFLICT,
                )

        refresh = RefreshToken.for_user(user)
        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': UserSerializer(user, context={'request': request}).data,
            'created': created,
        })
    except IntegrityError:
        logger.warning('Google login username collision for an existing email')
        return Response(
            {'detail': 'Could not create the Google account. Please try again.'},
            status=status.HTTP_409_CONFLICT,
        )
    except Exception:
        logger.exception('Unexpected Google login failure')
        return Response(
            {'detail': 'Google sign-in failed. Please try again.'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


def _blacklist_user_tokens(user):
    for outstanding in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=outstanding)


@api_view(['POST'])
@throttle_classes([AuthRateThrottle])
@permission_classes([AllowAny])
def email_verification_request(request):
    serializer = EmailVerificationRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    email = serializer.validated_data['email'].strip().lower()
    user = User.objects.filter(
        email__iexact=email,
        is_active=True,
        email_verified=False,
    ).first()
    if user:
        _send_email_verification_code(user)

    return Response(
        {'detail': 'If the account needs verification, a code has been sent.'},
        status=status.HTTP_200_OK,
    )


@api_view(['POST'])
@throttle_classes([AuthRateThrottle])
@permission_classes([AllowAny])
def email_verification_confirm(request):
    serializer = EmailVerificationConfirmSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    user = serializer.validated_data['user']
    verification_code = serializer.validated_data['verification_code']

    with transaction.atomic():
        user.email_verified = True
        user.save(update_fields=['email_verified'])
        verification_code.mark_used()

    return Response(
        {'message': 'Email verified successfully. You can now sign in.'},
        status=status.HTTP_200_OK,
    )



@api_view(['POST'])
@throttle_classes([AuthRateThrottle])
@permission_classes([AllowAny])
def password_reset_request(request):
    serializer = PasswordResetRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    email = serializer.validated_data['email'].strip().lower()
    user = User.objects.filter(email__iexact=email, is_active=True).first()
    if user:
        code = PasswordResetCode.issue(user)
        send_mail(
            subject='SmartSpend password reset code',
            message=(
                f'Your SmartSpend password reset code is {code}. '
                'It expires in 15 minutes. If you did not request this, ignore this email.'
            ),
            from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@smartspend.local'),
            recipient_list=[user.email],
            fail_silently=True,
        )

    # Do not reveal whether the email is registered.
    return Response(
        {'detail': 'If an account exists for that email, a reset code has been sent.'},
        status=status.HTTP_200_OK,
    )


@api_view(['POST'])
@throttle_classes([AuthRateThrottle])
@permission_classes([AllowAny])
def password_reset_confirm(request):
    serializer = PasswordResetConfirmSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    user = serializer.validated_data['user']
    reset_code = serializer.validated_data['reset_code']
    new_password = serializer.validated_data['new_password']

    if user.check_password(new_password):
        return Response(
            {'new_password': ['Choose a password that is different from the current one.']},
            status=status.HTTP_400_BAD_REQUEST,
        )

    with transaction.atomic():
        user.set_password(new_password)
        user.save(update_fields=['password'])
        reset_code.mark_used()
        _blacklist_user_tokens(user)

    return Response(
        {'message': 'Password reset successfully. Please sign in again.'},
        status=status.HTTP_200_OK,
    )


@swagger_auto_schema(method='get', responses={200: UserSerializer})
@swagger_auto_schema(method='put', request_body=UserSerializer)
@swagger_auto_schema(method='patch', request_body=UserSerializer)
@api_view(['GET', 'PUT', 'PATCH'])
@permission_classes([IsAuthenticated])
def user_profile(request):
    user = request.user
    if request.method == 'GET':
        serializer = UserSerializer(user, context={'request': request})
        return Response(serializer.data)

    serializer = UserSerializer(
        user,
        data=request.data,
        partial=True,
        context={'request': request},
    )
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


def _delete_user_account(user):
    """Delete a user and data that would otherwise block deletion.

    Category uses PROTECT against Transaction, so transactions must be removed
    explicitly before the user (and their categories) can be deleted.
    """
    profile_image = user.profile_image
    with transaction.atomic():
        user.recurring_transactions.all().delete()
        user.transactions.all().delete()
        user.delete()
    if profile_image:
        try:
            profile_image.delete(save=False)
        except Exception:
            logger.exception('Failed to delete profile image for deleted user')


@swagger_auto_schema(method='post', request_body=DeleteAccountSerializer)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def delete_account(request):
    serializer = DeleteAccountSerializer(data=request.data, context={'request': request})
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    refresh_token = request.data.get('refresh')
    if refresh_token:
        try:
            RefreshToken(refresh_token).blacklist()
        except TokenError:
            pass

    try:
        _delete_user_account(request.user)
    except ProtectedError:
        logger.exception('Account deletion blocked by protected relations')
        return Response(
            {'detail': 'Account data could not be deleted because it is still in use.'},
            status=status.HTTP_409_CONFLICT,
        )

    return Response(
        {'message': 'Account deleted successfully.'},
        status=status.HTTP_200_OK,
    )


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout_user(request):
    refresh_token = request.data.get('refresh')
    if refresh_token:
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
        except TokenError:
            pass

    return Response(
        {'message': 'Logged out successfully.'},
        status=status.HTTP_200_OK,
    )


class ProfileImageView(APIView):
    """Handle profile image upload and deletion."""
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [UploadRateThrottle]

    @swagger_auto_schema(
        operation_description="Upload a profile image",
        manual_parameters=[
            openapi.Parameter(
                'profile_image',
                openapi.IN_FORM,
                type=openapi.TYPE_FILE,
                required=True,
                description='Profile image file'
            )
        ],
        responses={200: "Image uploaded successfully"}
    )
    def post(self, request):
        profile_image = request.FILES.get('profile_image')

        if not profile_image:
            return Response(
                {'detail': 'No image provided'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if profile_image.size > MAX_PROFILE_IMAGE_BYTES:
            return Response(
                {'detail': 'Profile image must be 5 MB or smaller.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            image = Image.open(profile_image)
            image.verify()
            image_format = image.format
            profile_image.seek(0)
        except (UnidentifiedImageError, OSError, ValueError):
            return Response(
                {'detail': 'Upload a valid JPEG, PNG, or WebP image.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if image_format not in ALLOWED_IMAGE_FORMATS:
            return Response(
                {'detail': 'Only JPEG, PNG, and WebP profile images are supported.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = request.user

        if user.profile_image:
            user.profile_image.delete(save=False)

        user.profile_image = profile_image
        user.save()

        image_url = None
        if user.profile_image:
            image_url = request.build_absolute_uri(user.profile_image.url)

        return Response({
            'message': 'Profile image uploaded successfully',
            'profile_image_url': image_url
        }, status=status.HTTP_200_OK)

    @swagger_auto_schema(
        operation_description="Delete profile image",
        responses={204: "Image deleted successfully"}
    )
    def delete(self, request):
        user = request.user

        if user.profile_image:
            user.profile_image.delete(save=False)
            user.profile_image = None
            user.save()
            return Response(
                {'message': 'Profile image deleted successfully'},
                status=status.HTTP_204_NO_CONTENT
            )

        return Response(
            {'detail': 'No profile image to delete'},
            status=status.HTTP_404_NOT_FOUND
        )
