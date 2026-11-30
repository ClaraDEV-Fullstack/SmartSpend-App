# ai/services/ai_manager.py

import logging

from django.conf import settings

from .huggingface_service import HuggingFaceService
from .local_service import LocalService

logger = logging.getLogger(__name__)


class AIManager:
    def __init__(self, user=None):
        self.user = user
        self.local = LocalService()
        self.ai = HuggingFaceService()

    def process(self, message: str, context: dict) -> dict:
        """Route precise/local queries first, then fall back to Hugging Face."""
        local_result = self.local.process(message, context)
        if local_result is not None:
            local_result['_service'] = 'local'
            return local_result

        result = self.ai.process(message, context)
        result['_service'] = 'huggingface'
        return result

    def get_status(self) -> dict:
        return {
            'local_service': True,
            'huggingface_configured': bool(settings.HUGGINGFACE_API_KEY),
            'model': settings.HUGGINGFACE_MODEL,
        }
