"""Scoped DRF throttles for sensitive endpoints."""
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class AuthRateThrottle(AnonRateThrottle):
    scope = "auth"


class PasswordRateThrottle(UserRateThrottle):
    scope = "password"


class AIRateThrottle(UserRateThrottle):
    scope = "ai"


class UploadRateThrottle(UserRateThrottle):
    scope = "upload"
