# users/models.py

import secrets
from datetime import timedelta

from django.contrib.auth.hashers import check_password as check_code_hash
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    email = models.EmailField(unique=True)
    username = models.CharField(max_length=150, unique=True)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    date_joined = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    # Existing accounts and accounts created directly in admin/tests are
    # treated as verified. New self-service registrations set this to False.
    email_verified = models.BooleanField(default=True)

    # ✅ Profile image field
    profile_image = models.ImageField(
        upload_to='profile_images/',
        null=True,
        blank=True
    )

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username', 'first_name', 'last_name']

    def __str__(self):
        return self.email

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()


class PasswordResetCode(models.Model):
    """Short-lived, single-use email code for password recovery."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='password_reset_codes',
    )
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    used = models.BooleanField(default=False)
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'created_at'], name='pwd_reset_user_created_idx'),
        ]

    def __str__(self):
        return f"Password reset for {self.user.email}"

    @classmethod
    def issue(cls, user):
        cls.objects.filter(user=user, used=False).update(used=True)
        code = f'{secrets.randbelow(1_000_000):06d}'
        cls.objects.create(
            user=user,
            code_hash=make_password(code),
            expires_at=timezone.now() + timedelta(minutes=15),
        )
        return code

    def verify(self, code):
        if self.used or self.expires_at <= timezone.now():
            return False
        if self.attempts >= 5:
            return False
        if not check_code_hash(str(code), self.code_hash):
            self.attempts += 1
            self.save(update_fields=['attempts'])
            return False
        return True

    def mark_used(self):
        self.used = True
        self.save(update_fields=['used'])


class EmailVerificationCode(models.Model):
    """Short-lived, single-use email code proving address ownership."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='email_verification_codes',
    )
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    used = models.BooleanField(default=False)
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'created_at'], name='email_verify_user_created_idx'),
        ]

    def __str__(self):
        return f"Email verification for {self.user.email}"

    @classmethod
    def issue(cls, user):
        cls.objects.filter(user=user, used=False).update(used=True)
        code = f'{secrets.randbelow(1_000_000):06d}'
        cls.objects.create(
            user=user,
            code_hash=make_password(code),
            expires_at=timezone.now() + timedelta(minutes=15),
        )
        return code

    def verify(self, code):
        if self.used or self.expires_at <= timezone.now():
            return False
        if self.attempts >= 5:
            return False
        if not check_code_hash(str(code), self.code_hash):
            self.attempts += 1
            self.save(update_fields=['attempts'])
            return False
        return True

    def mark_used(self):
        self.used = True
        self.save(update_fields=['used'])