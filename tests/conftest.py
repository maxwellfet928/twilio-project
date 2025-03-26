import os

# Tests construct requests without a live Twilio token, so signature validation
# is explicitly disabled here and only here. Production defaults it on.
os.environ.setdefault("TWILIO_VALIDATE_SIGNATURE", "false")
os.environ.setdefault("APP_ENV", "test")
