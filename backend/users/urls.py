# users/urls.py
from django.urls import path        # Django function to define URL patterns
from . import views                # Import views from the current app

from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import (
    ProfileImageView,
    delete_account,
    email_verification_confirm,
    email_verification_request,
    google_login,
    login_user,
    logout_user,
    password_reset_confirm,
    password_reset_request,
    register_user,
    user_profile,
)

urlpatterns = [
    path('register/', register_user, name='register'),
    path('login/', login_user, name='login'),
    path('logout/', logout_user, name='logout'),
    path('email/verify/request/', email_verification_request, name='email-verification-request'),
    path('email/verify/confirm/', email_verification_confirm, name='email-verification-confirm'),
    path('password-reset/request/', password_reset_request, name='password-reset-request'),
    path('password-reset/confirm/', password_reset_confirm, name='password-reset-confirm'),
    path('me/', user_profile, name='user-profile'),
    path('me/delete/', delete_account, name='delete-account'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    path('auth/google/', google_login, name='google_login'),
    path('profile/image/', ProfileImageView.as_view(), name='profile-image'),
]