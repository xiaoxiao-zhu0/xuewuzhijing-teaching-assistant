"""Retired unscoped file session store. Use owner-scoped dialogue_service."""
class ContextService:
    def __getattr__(self, name):
        raise RuntimeError("Legacy context storage is disabled; use authorized dialogue_service")
context_service = ContextService()
