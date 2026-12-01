"""Legacy import compatibility; all model calls use the shared mode gate.

To use another compatible provider explicitly, configure the shared optional
fallback settings. This module never reads independent provider credentials.
"""
from app.services.llm_service import llm_service


class DoubaoService:
    def chat(self, messages):
        return llm_service.chat(messages)

    def get_last_error(self):
        return llm_service.get_last_error()


doubao_service = DoubaoService()
