"""Opaque browser identities for unauthenticated local visitors."""
from contextvars import ContextVar

guest_key: ContextVar[str] = ContextVar('sana_guest_key', default='legacy')


def current_guest_key() -> str:
    return guest_key.get()
