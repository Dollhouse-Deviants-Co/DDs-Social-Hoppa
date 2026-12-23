"""Platform-abstraction layer (stub, Batch 0).

Route 2 packaging decision (Dec 22, 2026): Capacitor on Android, Tauri on
desktop. The React app and the backend talk to shells/platforms only through
thin seams like this one, so swapping a shell later is re-plumbing three
touchpoints — OAuth return, push registration, secure storage — not a
rebuild. Batch 0 defines the interface; real adapters land with Batch 3.
"""
from dataclasses import dataclass, field
from typing import Optional, Protocol


@dataclass
class OAuthReturn:
    """How an OAuth flow hands control back to the app on a given shell."""
    mechanism: str  # "deep_link" | "loopback" | "same_tab"
    uri: str


@dataclass
class PushRegistration:
    platform: str  # "android" | "desktop" | "web"
    token: str
    extra: dict = field(default_factory=dict)


class ShellAdapter(Protocol):
    """Interface every shell (Capacitor / Tauri / web) implements client-side;
    the backend mirrors these contracts so the two never drift apart."""

    def oauth_return(self) -> OAuthReturn:
        ...

    def register_push(self) -> Optional[PushRegistration]:
        ...

    def secure_store(self, key: str, value: str) -> None:
        ...

    def secure_fetch(self, key: str) -> Optional[str]:
        ...


class WebShellAdapter:
    """Default web implementation used by the Batch 0 shell.

    OAuth returns to the same tab (full-page redirect — the pattern no
    platform's embedded-webview ban can touch). Secure storage is a no-op on
    the server side of the seam: session secrets belong in HttpOnly cookies,
    never in web storage.
    """

    def oauth_return(self) -> OAuthReturn:
        return OAuthReturn(mechanism="same_tab", uri="/auth/complete")

    def register_push(self) -> Optional[PushRegistration]:
        return None  # Web Push subscription is created client-side in Batch 3+.

    def secure_store(self, key: str, value: str) -> None:
        raise NotImplementedError("Web shell keeps secrets in HttpOnly cookies, not storage.")

    def secure_fetch(self, key: str) -> Optional[str]:
        return None
