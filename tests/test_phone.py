import pytest

from app.core.phone import InvalidPhoneNumber, to_e164


def test_bare_us_number_gets_country_code():
    assert to_e164("4155551234") == "+14155551234"


def test_formatted_us_number():
    assert to_e164("(415) 555-1234") == "+14155551234"


def test_already_e164_passthrough():
    assert to_e164("+14155551234") == "+14155551234"


def test_rejects_too_short():
    with pytest.raises(InvalidPhoneNumber):
        to_e164("12345")
