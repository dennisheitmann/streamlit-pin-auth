"""
Allowlist of email addresses permitted to log in.
Source of truth: config/allowed_emails.txt (one address per line, '#' starts a comment).
The file is re-read on every check, so edits apply without a restart.
"""

from pathlib import Path

ALLOWLIST_PATH = Path(__file__).resolve().parent.parent / "config" / "allowed_emails.txt"


def normalize_email(email: str) -> str:
    return email.strip().lower()


def load_allowed_emails(path: Path = ALLOWLIST_PATH) -> set[str]:
    if not path.exists():
        raise RuntimeError(f"Allowlist file not found: {path}")

    emails = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        emails.add(normalize_email(line))

    # Fail loudly rather than running with no access rules at all
    if not emails:
        raise RuntimeError(f"Allowlist contains no addresses: {path}")
    return emails


def is_allowed(email: str) -> bool:
    return normalize_email(email) in load_allowed_emails()