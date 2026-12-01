"""Central app settings. Change APP_NAME, APP_SLUG, and the SES values here only.

Secrets are NOT stored in this file. They are read from the environment.
start-app.sh loads them from ~/.pin_auth_secrets.env before the app starts.

Create the secrets file (run on the server, not in the repo):

    python -c "import secrets; print('OTP_SECRET=' + secrets.token_urlsafe(32))" > ~/.pin_auth_secrets.env
    python -c "import secrets; print('SESSION_SECRET=' + secrets.token_urlsafe(32))" >> ~/.pin_auth_secrets.env
    chmod 600 ~/.pin_auth_secrets.env

Rules:
- Generate each value separately, so OTP_SECRET and SESSION_SECRET differ.
- Never paste the values into chat, code, or git.
- Changing OTP_SECRET invalidates pending login codes only.
- Changing SESSION_SECRET logs out every user.
"""

import os

# Display name shown in page titles and headings
APP_NAME = "PIN Auth"

# Short identifier used in code, such as the cookie name. Lowercase, no spaces.
APP_SLUG = "pin_auth"

# Amazon SES: region and verified sender address. Environment variables override these defaults.
SES_REGION = os.environ.get("SES_REGION", "eu-north-1")
SES_SENDER = os.environ.get("SES_SENDER", "noreply@example.com")

# Mail backend: "ses" (Amazon SES via boto3) or "sendmail" (local sendmail-compatible binary).
MAIL_BACKEND = os.environ.get("MAIL_BACKEND", "ses")

# Sender address for sendmail mode. Defaults to SES_SENDER.
MAIL_FROM = os.environ.get("MAIL_FROM", SES_SENDER)

# Path to a sendmail-compatible binary, used only when MAIL_BACKEND is "sendmail".
SENDMAIL_PATH = os.environ.get("SENDMAIL_PATH", "/usr/sbin/sendmail")

# Secret used to sign session cookies. Must be set in the environment, never hard-coded here.
SESSION_SECRET = os.environ.get("SESSION_SECRET", "")

# Secret used to hash one-time login codes. Must be set in the environment, never hard-coded here.
OTP_SECRET = os.environ.get("OTP_SECRET", "")