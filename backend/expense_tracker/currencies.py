"""Shared currency definitions used across the API.

Keeping one source of truth avoids the previous mismatch where Flutter
forms, the settings model, and the transaction serializer each accepted a
different set of ISO currency codes.
"""

CURRENCY_LABELS = {
    "USD": "US Dollar",
    "EUR": "Euro",
    "GBP": "British Pound",
    "JPY": "Japanese Yen",
    "CAD": "Canadian Dollar",
    "AUD": "Australian Dollar",
    "CHF": "Swiss Franc",
    "CNY": "Chinese Yuan",
    "INR": "Indian Rupee",
    "MXN": "Mexican Peso",
    "BRL": "Brazilian Real",
    "ZAR": "South African Rand",
    "CFA": "CFA Franc",
    "NGN": "Nigerian Naira",
}

SUPPORTED_CURRENCIES = tuple(CURRENCY_LABELS.keys())
CURRENCY_CHOICES = [(code, label) for code, label in CURRENCY_LABELS.items()]
DEFAULT_CURRENCY = "USD"


def is_supported_currency(code):
    return isinstance(code, str) and code.upper() in SUPPORTED_CURRENCIES


def normalize_currency(code):
    if not isinstance(code, str):
        return DEFAULT_CURRENCY
    normalized = code.strip().upper()
    return normalized if normalized in SUPPORTED_CURRENCIES else DEFAULT_CURRENCY
