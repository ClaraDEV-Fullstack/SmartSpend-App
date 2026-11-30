from rest_framework import serializers

from categories.models import Category
from categories.serializers import CategorySerializer
from expense_tracker.currencies import (
    DEFAULT_CURRENCY,
    SUPPORTED_CURRENCIES,
    is_supported_currency,
)

from .models import RecurringTransaction, Transaction


class TransactionSerializer(serializers.ModelSerializer):
    """Create/update transactions while enforcing user and category ownership."""

    category = CategorySerializer(read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(),
        source='category',
        write_only=True,
        required=True,
        allow_null=False,
    )

    is_recurring = serializers.BooleanField(required=False, default=False)
    recurrence = serializers.CharField(required=False, allow_null=True, allow_blank=True)

    class Meta:
        model = Transaction
        fields = [
            'id',
            'type',
            'amount',
            'description',
            'date',
            'category',
            'category_id',
            'currency',
            'is_recurring',
            'recurrence',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than zero.")
        return value

    def validate_currency(self, value):
        normalized = (value or DEFAULT_CURRENCY).upper()
        if not is_supported_currency(normalized):
            raise serializers.ValidationError(
                f"Unsupported currency. Choose one of: {', '.join(SUPPORTED_CURRENCIES)}."
            )
        return normalized

    def validate(self, attrs):
        user = self.context['request'].user
        category = attrs.get('category', getattr(self.instance, 'category', None))
        transaction_type = attrs.get('type', getattr(self.instance, 'type', None))

        if not category:
            raise serializers.ValidationError("Category is required.")
        if category.user != user:
            raise serializers.ValidationError("You can only use your own categories.")
        if transaction_type and category.type != transaction_type:
            raise serializers.ValidationError(
                "The selected category must match the transaction type."
            )

        attrs['currency'] = (
            attrs.get('currency')
            or getattr(self.instance, 'currency', None)
            or DEFAULT_CURRENCY
        ).upper()
        return attrs

    def create(self, validated_data):
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)


class RecurringTransactionSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    # Read/write: accepts a PK on input and returns the PK on output so the
    # Flutter model can keep using a simple categoryId.
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(),
        source='category',
        required=True,
        allow_null=False,
    )
    anchor_day = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1,
        max_value=31,
    )

    class Meta:
        model = RecurringTransaction
        fields = [
            'id',
            'type',
            'amount',
            'description',
            'category',
            'category_id',
            'currency',
            'frequency',
            'next_run_date',
            'anchor_day',
            'end_date',
            'total_executions',
            'execution_count',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'execution_count']

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than zero.")
        return value

    def validate_currency(self, value):
        normalized = (value or DEFAULT_CURRENCY).upper()
        if not is_supported_currency(normalized):
            raise serializers.ValidationError(
                f"Unsupported currency. Choose one of: {', '.join(SUPPORTED_CURRENCIES)}."
            )
        return normalized

    def validate(self, attrs):
        user = self.context['request'].user
        category = attrs.get('category', getattr(self.instance, 'category', None))
        transaction_type = attrs.get('type', getattr(self.instance, 'type', None))
        next_run_date = attrs.get('next_run_date', getattr(self.instance, 'next_run_date', None))
        end_date = attrs.get('end_date', getattr(self.instance, 'end_date', None))

        if not category:
            raise serializers.ValidationError({'category_id': 'Category is required.'})
        if category.user != user:
            raise serializers.ValidationError(
                {'category_id': 'You can only use your own categories.'}
            )
        if transaction_type and category.type != transaction_type:
            raise serializers.ValidationError(
                {'category_id': 'The selected category must match the transaction type.'}
            )
        if end_date and next_run_date and end_date < next_run_date:
            raise serializers.ValidationError(
                {'end_date': 'End date cannot be before the next run date.'}
            )

        attrs['currency'] = (
            attrs.get('currency')
            or getattr(self.instance, 'currency', None)
            or DEFAULT_CURRENCY
        ).upper()
        return attrs

    def _set_anchor_day(self, validated_data):
        if 'next_run_date' in validated_data and 'anchor_day' not in validated_data:
            validated_data['anchor_day'] = validated_data['next_run_date'].day

    def create(self, validated_data):
        validated_data['user'] = self.context['request'].user
        self._set_anchor_day(validated_data)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        self._set_anchor_day(validated_data)
        return super().update(instance, validated_data)
