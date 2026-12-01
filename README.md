# PIN Auth

A minimal Streamlit demo of email one-time-code (OTP) login. A user enters an email address, receives a 6-digit code by Amazon SES, and enters it to get a signed session cookie. Only addresses listed in `config/allowed_emails.txt` can log in.

The app is a template: the login gate in `auth/` is meant to be reused in other Streamlit apps.

## Project layout

```
pin-auth/
├── app_minimal.py          Demo page protected by the login gate
├── settings.py             App name, SES settings, and secret loading
├── start-app.sh            Loads secrets and starts the app
├── .gitignore              Keeps secrets, caches and virtualenvs out of git
├── config/
│   └── allowed_emails.txt  Allowlist: one address per line, # starts a comment
└── auth/
    ├── __init__.py         Logger setup for the auth package
    ├── allowlist.py        Reads the allowlist from disk on every check
    ├── otp.py              One-time codes: HMAC-hashed, expiring, limited attempts
    ├── session.py          Signed session tokens for the browser cookie
    ├── mailer.py           Sends codes through Amazon SES
    └── gate.py             Login UI and require_login()
```

## Requirements

- Python 3.11 or later
- Streamlit 1.65 or later (`st.iframe`, `st.context.cookies`)
- Mail backend, chosen by `MAIL_BACKEND` in `settings.py` (default `ses`):
  - `ses`: `boto3`, with AWS credentials that allow `ses:SendEmail` in the SES region. The sender identity must be verified in that region. In SES sandbox mode, each recipient must be verified too.
  - `sendmail`: no `boto3` needed. A sendmail-compatible binary must be installed and accept `-t -i -f`. Test it first with `echo test | /usr/sbin/sendmail -t`.

There is no requirements file in this folder yet. Pin the versions above in one before deploying.

## Setup

### 1. Create the secrets file

Run this on the server, outside the repository:

```bash
python -c "import secrets; print('OTP_SECRET=' + secrets.token_urlsafe(32))" > ~/.pin_auth_secrets.env
python -c "import secrets; print('SESSION_SECRET=' + secrets.token_urlsafe(32))" >> ~/.pin_auth_secrets.env
chmod 600 ~/.pin_auth_secrets.env
```

The two values must differ. Never commit this file or paste its values into chat.

### 2. Set the allowlist

Edit `config/allowed_emails.txt`:

```
# Allowed login emails. One address per line. Lines starting with # are ignored.
you@example.com
```

Changes apply on the next login request. No restart is needed.

### 3. Set the app name and SES values

Check these values in `settings.py`:

| Setting | Default | Effect |
|---|---|---|
| `APP_NAME` | `"PIN Auth"` | Page titles, headings, and the email subject |
| `APP_SLUG` | `"pin_auth"` | Cookie name `<APP_SLUG>_session`. Changing it logs out every user. |
| `SES_REGION` | `eu-north-1` | SES region. Overridable with the environment variable of the same name. |
| `SES_SENDER` | `noreply@example.com` | Verified sender address. Overridable with the environment variable of the same name. |
| `SESSION_SECRET` | from environment | Signs session tokens. Empty means login fails. |
| `OTP_SECRET` | from environment | Hashes login codes. Empty means codes cannot be issued or checked. |
| `MAIL_BACKEND` | `ses` | `ses` sends through Amazon SES. `sendmail` pipes the message to a local sendmail-compatible binary. Set it in the environment. |
| `SENDMAIL_PATH` | `/usr/sbin/sendmail` | Binary used when `MAIL_BACKEND` is `sendmail`. Must accept `-t -i -f`. |

## Running

```bash
sh start-app.sh
```

The script loads `~/.pin_auth_secrets.env` (or the file named by `SECRETS_FILE`), checks that both secrets are set, and starts `app_minimal.py` on port 9999. It stops with an error before Streamlit starts if a secret is missing.

Open `http://localhost:9999`.

## How login works

1. The user enters an email address.
2. If the address is allowlisted and no code was requested in the last 60 seconds, a 6-digit code is generated and sent by SES. The code is stored only as an HMAC hash.
3. The form always shows the same message, so it does not reveal whether an address is allowlisted.
4. The user enters the code. A code is valid for 10 minutes, for 5 attempts, and only once.
5. On success, a signed token is stored in the browser cookie `<APP_SLUG>_session` and in session state.
6. The cookie lasts 5 days. Each visit with less than 2 days left renews it.

Every request re-checks the allowlist, so removing an address blocks that user on their next request, even with a valid cookie.

## Security notes

- **Cookie flags:** the cookie is set from JavaScript, so it is not `HttpOnly`. It is not `Secure` either, and it uses `SameSite=Lax`. Serve the app over HTTPS.
- **Secrets:** `OTP_SECRET` hashes pending codes. `SESSION_SECRET` signs cookies. Changing `SESSION_SECRET` logs out every user.
- **Logs:** in the log, an address shows only the first two characters of the part before `@`, followed by `***` and the full domain. Codes are never logged.
- **Timing:** each login request waits a random 0.42 to 1.23 seconds, so response time does not reveal whether an address is allowlisted. This only reduces the timing difference. It does not remove it. On the allowlisted path the SES call runs before the pause, so a slow SES response can still be visible.
- **Guessing limits:** each address can request a new code once per 60 seconds, and each code allows 5 guesses. That is up to about 300 guesses per hour per address.

## Known limitations

- **Memory-only OTP state.** Pending codes, the cooldown timers, and attempt counts are held in memory. A restart clears them, and they are not shared between worker processes. Run one process.
- **No hourly request cap.** A new code can be requested every 60 seconds per address. This is accepted for a small internal allowlist.
- **Cookie-based refresh only.** Sessions cannot be revoked individually, except by removing the address from the allowlist.

## Adding your own pages

Call `require_login()` after `st.set_page_config(...)` and before any other content:

```python
import streamlit as st
from auth.gate import require_login
from settings import APP_NAME

st.set_page_config(page_title=APP_NAME)
user_email = require_login()

st.title(APP_NAME)
```

Every page that must be protected needs this call. Streamlit serves each file under `pages/` at its own URL, so the check must be on each page.

## Test checklist

1. Run `sh start-app.sh` with the secrets file missing. The script should print an error and exit.
2. Run it with the file present. Log in with an allowlisted address, confirm the code arrives, and reload. You should stay logged in.
3. Click **Log out**, then reload. The login form should return.
4. Request a code for an unlisted address. The message should match the allowlisted one, no email should arrive, and the log should show "address not on allowlist".