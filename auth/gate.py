"""Login gate: email -> one-time code -> signed session cookie."""

import logging
import secrets
import time
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

import streamlit as st

from auth import allowlist, otp, session
from auth.mailer import send_login_code

log = logging.getLogger(__name__)

# Session-state keys. The auth_ prefix keeps them through the app's session-reset buttons.
PENDING_EMAIL_KEY = "auth_pending_email"
TOKEN_KEY = "auth_token"
LOGGED_OUT_KEY = "auth_logged_out"
PENDING_COOKIE_KEY = "auth_pending_cookie"


def _queue_cookie(value: str, expires_str: str) -> None:
    """Queue a cookie write. It is sent on the next page load, because a write made right before st.rerun() is often dropped."""
    st.session_state[PENDING_COOKIE_KEY] = (value, expires_str)


def _flush_cookie() -> None:
    """Write any queued cookie from the browser using an iframe script."""
    pending = st.session_state.pop(PENDING_COOKIE_KEY, None)
    if pending is None:
        return
    value, expires_str = pending
    st.iframe(
        f"""<script>
document.cookie = "{session.COOKIE_NAME}={value}; expires={expires_str}; path=/; SameSite=Lax";
</script>""",
        height=1,
    )


def _write_cookie(token: str) -> None:
    expires = datetime.now(timezone.utc) + timedelta(seconds=session.SESSION_TTL_SECONDS)
    _queue_cookie(token, format_datetime(expires, usegmt=True))


def _clear_cookie() -> None:
    _queue_cookie("", "Thu, 01 Jan 1970 00:00:00 GMT")


def require_login() -> str:
    """Return the logged-in email, or render the login form and stop the script."""
    _flush_cookie()  # write any cookie queued by the previous run (login or logout)
    token = st.session_state.get(TOKEN_KEY)
    if token is None and not st.session_state.get(LOGGED_OUT_KEY):
        token = st.context.cookies.get(session.COOKIE_NAME)
    data = session.validate_token(token)

    if data is None:
        st.session_state.pop(TOKEN_KEY, None)
        if token:  # an invalid or expired token is still in the browser: remove it
            _clear_cookie()
            _flush_cookie()
        _render_login()
        st.stop()

    if session.needs_refresh(data):
        token = session.issue_token(data["email"])
        st.session_state[TOKEN_KEY] = token
        _write_cookie(token)
        _flush_cookie()  # send the renewed cookie now, not on the next run

    with st.sidebar:
        if st.button("🚪 Log out", key="auth_logout", use_container_width=True):
            _clear_cookie()
            st.session_state.pop(TOKEN_KEY, None)
            st.session_state.pop(PENDING_EMAIL_KEY, None)
            st.session_state[LOGGED_OUT_KEY] = True
            st.rerun()

    return data["email"]


def _render_login() -> None:
    st.title("🔐 Log in")
    pending = st.session_state.get(PENDING_EMAIL_KEY)

    if pending is None:
        with st.form("auth_email_form"):
            email = st.text_input("Email address")
            submitted = st.form_submit_button("Send code")
        if submitted and email.strip():
            _send_code(email)
            st.session_state[PENDING_EMAIL_KEY] = allowlist.normalize_email(email)
            st.rerun()
        return

    st.info(
        "If this address is authorized, a 6-digit code has been sent. "
        "The code expires in 10 minutes. If no code arrives, check your spam folder. "
        "If you requested a code in the last minute, wait 60 seconds before requesting another."
    )
    with st.form("auth_code_form"):
        code = st.text_input("6-digit code", max_chars=6)
        submitted = st.form_submit_button("Log in")

    if submitted:
        if otp.verify_code(pending, code):
            token = session.issue_token(pending)
            st.session_state[TOKEN_KEY] = token
            st.session_state[LOGGED_OUT_KEY] = False
            _write_cookie(token)
            st.session_state.pop(PENDING_EMAIL_KEY, None)
            st.rerun()
        else:
            st.error("Invalid or expired code.")

    if st.button("Use a different email", key="auth_back"):
        st.session_state.pop(PENDING_EMAIL_KEY, None)
        st.rerun()


def _send_code(email: str) -> None:
    """Send a code if the address is allowlisted. Never reveal the outcome to the user.

    A random pause runs on every path, so response time does not reveal whether
    the address is allowlisted. The pause is only a partial fix: see the notes.
    """
    try:
        code = otp.request_code(email)
        if code is None:
            return
        send_login_code(allowlist.normalize_email(email), code)
        log.info("Login code sent via SES to %s", otp.mask_email(email))
    except Exception:
        # Log without the code or the address
        log.exception("Failed to send login code")
    finally:
        time.sleep(secrets.SystemRandom().uniform(0.42, 1.23))