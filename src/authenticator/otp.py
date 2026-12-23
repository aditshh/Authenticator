"""Accounts and time-based one-time passwords (RFC 6238), plus otpauth:// links."""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import uuid
from dataclasses import dataclass, field
from urllib.parse import parse_qs, unquote, urlsplit

ALGORITHMS = {"SHA1": hashlib.sha1, "SHA256": hashlib.sha256, "SHA512": hashlib.sha512}
MIN_DIGITS, MAX_DIGITS = 6, 8
MIN_PERIOD, MAX_PERIOD = 5, 300


class OtpError(ValueError):
    """Account details that cannot be used. The message is shown to the user."""


def normalize_secret(text: str) -> str:
    """Return a setup key as unpadded upper-case base32, or raise OtpError."""
    secret = re.sub(r"[\s\-]", "", text).rstrip("=").upper()
    if not secret:
        raise OtpError("Enter the setup key.")
    try:
        _decode_secret(secret)
    except ValueError:
        raise OtpError(
            "That setup key isn't valid. Keys only use the letters A–Z and the digits 2–7."
        ) from None
    return secret


def _decode_secret(secret: str) -> bytes:
    return base64.b32decode(secret + "=" * (-len(secret) % 8))


@dataclass(frozen=True)
class Account:
    issuer: str
    name: str
    secret: str = field(repr=False)
    algorithm: str = "SHA1"
    digits: int = 6
    period: int = 30
    id: str = field(default_factory=lambda: uuid.uuid4().hex)

    def __post_init__(self) -> None:
        object.__setattr__(self, "issuer", self.issuer.strip())
        object.__setattr__(self, "name", self.name.strip())
        object.__setattr__(self, "secret", normalize_secret(self.secret))
        if not (self.issuer or self.name):
            raise OtpError("Enter a service or an account name.")
        if self.algorithm not in ALGORITHMS:
            raise OtpError(f"Unsupported algorithm: {self.algorithm}.")
        if not MIN_DIGITS <= self.digits <= MAX_DIGITS:
            raise OtpError(f"Codes must have {MIN_DIGITS} to {MAX_DIGITS} digits.")
        if not MIN_PERIOD <= self.period <= MAX_PERIOD:
            raise OtpError(f"The period must be {MIN_PERIOD} to {MAX_PERIOD} seconds.")

    @property
    def title(self) -> str:
        return self.issuer or self.name

    @property
    def subtitle(self) -> str:
        return self.name if self.issuer else ""

    def code(self, now: float) -> str:
        counter = int(now // self.period).to_bytes(8, "big")
        digest = hmac.new(_decode_secret(self.secret), counter, ALGORITHMS[self.algorithm]).digest()
        offset = digest[-1] & 0x0F
        number = int.from_bytes(digest[offset : offset + 4], "big") & 0x7FFFFFFF
        return str(number % 10**self.digits).zfill(self.digits)

    def seconds_left(self, now: float) -> float:
        return self.period - now % self.period


def parse_uri(uri: str) -> Account:
    """Build an account from the otpauth:// link inside a set-up QR code."""
    try:
        parts = urlsplit(uri.strip())
    except ValueError:
        raise OtpError("That link isn't a valid authenticator link.") from None

    if parts.scheme == "otpauth-migration":
        raise OtpError(
            "Google Authenticator export codes aren't supported yet. Add each account separately."
        )
    if parts.scheme != "otpauth":
        raise OtpError("That isn't an authenticator link. It should start with otpauth://")
    if parts.netloc.lower() != "totp":
        raise OtpError("Only time-based (TOTP) accounts are supported.")

    query = {key.lower(): values[0] for key, values in parse_qs(parts.query).items()}
    label = unquote(parts.path.lstrip("/"))
    prefix, colon, rest = label.partition(":")
    label_issuer, name = (prefix, rest) if colon else ("", label)

    # Some services write the algorithm as "SHA-256" or "HmacSHA256".
    algorithm = query.get("algorithm", "SHA1").upper().replace("-", "").removeprefix("HMAC")
    try:
        digits = int(query.get("digits", 6))
        period = int(query.get("period", 30))
    except ValueError:
        raise OtpError("That link has an invalid digits or period value.") from None

    return Account(
        issuer=query.get("issuer") or label_issuer,
        name=name,
        secret=query.get("secret", ""),
        algorithm=algorithm,
        digits=digits,
        period=period,
    )
