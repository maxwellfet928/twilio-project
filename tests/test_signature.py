"""Signature validation tests.

We re-enable validation locally (conftest disables it globally) by computing a
real Twilio signature with a known token, then asserting fail-closed behavior on
tampering.
"""
import pytest
from twilio.request_validator import RequestValidator

from app.config import get_settings
from app.core import signature

TOKEN = "test_auth_token_0123456789abcdef"
URL = "https://doorline.example.com/v1/webhooks/sms"
PARAMS = {
    "MessageSid": "SM00000000000000000000000000000001",
    "From": "+14155551234",
    "To": "+18445559999",
    "Body": "my kitchen sink is leaking",
}


@pytest.fixture(autouse=True)
def _enable_validation(monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("TWILIO_VALIDATE_SIGNATURE", "true")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _good_signature() -> str:
    return RequestValidator(TOKEN).compute_signature(URL, PARAMS)


def test_valid_signature_passes():
    signature.validate_signature(
        auth_token=TOKEN, signature=_good_signature(), url=URL, params=PARAMS
    )


def test_missing_signature_rejected():
    with pytest.raises(signature.SignatureError):
        signature.validate_signature(auth_token=TOKEN, signature=None, url=URL, params=PARAMS)


def test_wrong_token_rejected():
    with pytest.raises(signature.SignatureError):
        signature.validate_signature(
            auth_token="not_the_token", signature=_good_signature(), url=URL, params=PARAMS
        )


def test_tampered_body_rejected():
    sig = _good_signature()
    tampered = dict(PARAMS, Body="STOP")  # attacker swaps the body
    with pytest.raises(signature.SignatureError):
        signature.validate_signature(auth_token=TOKEN, signature=sig, url=URL, params=tampered)


def test_no_auth_token_rejected():
    with pytest.raises(signature.SignatureError):
        signature.validate_signature(
            auth_token="", signature=_good_signature(), url=URL, params=PARAMS
        )
