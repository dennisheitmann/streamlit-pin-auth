"""Send login codes through Amazon SES or a local sendmail, chosen by settings.MAIL_BACKEND."""

import subprocess
from email.message import EmailMessage

from settings import APP_NAME, MAIL_BACKEND, MAIL_FROM, SENDMAIL_PATH, SES_REGION, SES_SENDER


def _login_body(code: str) -> str:
    """Plain-text body shared by every mail backend."""
    return (
        f"Your login code is: {code}\n\n"
        "It expires in 10 minutes. If you did not request this code, ignore this email."
    )


def _send_sendmail(to_email: str, code: str) -> None:
    """Send through a local sendmail-compatible binary, such as Postfix's or msmtp's sendmail wrapper."""
    msg = EmailMessage()
    msg["Subject"] = f"Your login code for {APP_NAME}"
    msg["From"] = MAIL_FROM
    msg["To"] = to_email
    msg.set_content(_login_body(code))
    subprocess.run(
        [SENDMAIL_PATH, "-t", "-i", "-f", MAIL_FROM],
        input=msg.as_bytes(),
        check=True,
        timeout=30,
    )


def send_login_code(to_email: str, code: str) -> None:
    """Send a login code using the backend set in settings.MAIL_BACKEND."""
    if MAIL_BACKEND == "sendmail":
        _send_sendmail(to_email, code)
    elif MAIL_BACKEND == "ses":
        _send_ses(to_email, code)
    else:
        raise RuntimeError(f"Unknown MAIL_BACKEND: {MAIL_BACKEND!r}")


def _send_ses(to_email: str, code: str) -> None:
    import boto3  # imported here so sendmail-only deployments do not need boto3

    client = boto3.client("sesv2", region_name=SES_REGION)
    client.send_email(
        FromEmailAddress=SES_SENDER,
        Destination={"ToAddresses": [to_email]},
        Content={
            "Simple": {
                "Subject": {"Data": f"Your login code for {APP_NAME}"},
                "Body": {
                    "Text": {"Data": _login_body(code)}
                },
            }
        },
    )