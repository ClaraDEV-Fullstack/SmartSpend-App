# categories/serializers.py

import re

from rest_framework import serializers

from .models import Category

HEX_COLOR_RE = re.compile(r'^#[0-9A-Fa-f]{6}$')


class CategorySerializer(serializers.ModelSerializer):
    """Serialize user-owned categories with safe validation."""

    class Meta:
        model = Category
        fields = [
            'id',
            'name',
            'type',
            'color',
            'icon',
            'created_at',
            'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate_name(self, value):
        """Ensure category names are unique per user, excluding self on edit."""
        user = self.context['request'].user
        queryset = Category.objects.filter(user=user, name__iexact=value.strip())
        if self.instance is not None:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("You already have a category with this name.")
        return value.strip()

    def validate_color(self, value):
        if not HEX_COLOR_RE.match(value or ''):
            raise serializers.ValidationError("Color must be a six-digit hex value such as #FF6B6B.")
        return value.upper()

    def validate_type(self, value):
        if value not in {'expense', 'income'}:
            raise serializers.ValidationError("Type must be 'expense' or 'income'.")
        if (
            self.instance is not None
            and value != self.instance.type
            and self.instance.transactions.exists()
        ):
            raise serializers.ValidationError(
                "Category type cannot change while it is used by transactions."
            )
        return value

    def create(self, validated_data):
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)