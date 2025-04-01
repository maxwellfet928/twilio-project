"""X-Twilio-Signature validation — fail-closed.

Twilio signs each webhook with HMAC-SHA1 over the full request URL plus the POST
parameters (sorted by key and concatenated) keyed by the account auth token, then
base64-encodes it. We validate against the *subaccount* auth token for the org
that owns the receiving number, because messages for a subaccount are signed with
that subaccount's token.

Design rules baked in here:

1. **Fail-closed.** Any problem — missing header, unknown org, wrong token,
   malformed body — results in rejection, never a "let it through".
2. **Reconstruct the URL the way Twilio saw it.** Behind a TLS-terminating proxy
   the app sees http/internal-host, so we rebuild from the configured public base
   URL + the original path and query.
3. **Constant-time compare** via the SDK's validator (which uses hmac.compare_digest).
"""
from __future__ import annotations

from twilio.request_validator import RequestValidator

from app.config import get_settings
from app.logging import get_logger

log = get_logger(__name__)


class SignatureError(Exception):
    """Raised when an inbound webhook cannot be cryptographically trusted."""


def public_url_for(path: str, query_string: str = "") -> str:
    """Rebuild the externally-visible URL Twilio used to compute the signature."""
    base = get_settings().public_base_url.rstrip("/")
    url = f"{base}{path}"
    if query_string:
        url = f"{url}?{query_string}"
    return url


def validate_signature(
    *,
    auth_token: str,
    signature: str | None,
    url: str,
    params: dict[str, str],
) -> None:
    """Validate or raise SignatureError. Never returns a boolean — callers cannot
    accidentally ignore a falsy result."""
    settings = get_settings()
    if not settings.twilio_validate_signature:
        # Only ever true under unit tests; logged loudly so it can't hide in prod.
        log.warning("signature_validation_disabled")
        return

    if not signature:
        raise SignatureError("missing X-Twilio-Signature header")
    if not auth_token:
        raise SignatureError("no auth token available for receiving number")

    validator = RequestValidator(auth_token)
    if not validator.validate(url, params, signature):
        raise SignatureError("signature mismatch")
