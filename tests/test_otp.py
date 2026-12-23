import base64

import pytest

from authenticator.otp import Account, OtpError, normalize_secret, parse_uri

# RFC 6238, appendix B: each algorithm uses its own key length.
KEYS = {
    "SHA1": b"12345678901234567890",
    "SHA256": b"12345678901234567890123456789012",
    "SHA512": b"1234567890123456789012345678901234567890123456789012345678901234",
}


@pytest.mark.parametrize(
    ("now", "algorithm", "expected"),
    [
        (59, "SHA1", "94287082"),
        (59, "SHA256", "46119246"),
        (59, "SHA512", "90693936"),
        (1111111109, "SHA1", "07081804"),
        (1111111109, "SHA256", "68084774"),
        (1111111109, "SHA512", "25091201"),
        (1111111111, "SHA1", "14050471"),
        (1234567890, "SHA1", "89005924"),
        (2000000000, "SHA256", "90698825"),
        (20000000000, "SHA1", "65353130"),
        (20000000000, "SHA256", "77737706"),
        (20000000000, "SHA512", "47863826"),
    ],
)
def test_rfc_6238_vectors(now, algorithm, expected):
    secret = base64.b32encode(KEYS[algorithm]).decode()
    account = Account("RFC", "", secret, algorithm=algorithm, digits=8)
    assert account.code(now) == expected


def test_code_changes_on_the_period_boundary():
    account = Account("X", "", "JBSWY3DPEHPK3PXP")
    assert account.code(30) == account.code(59.9) != account.code(60)
    assert account.seconds_left(30) == 30
    assert account.seconds_left(59) == 1


def test_secret_accepts_spaces_dashes_lower_case_and_padding():
    assert normalize_secret(" jbsw y3dp-ehpk 3pxp== ") == "JBSWY3DPEHPK3PXP"


@pytest.mark.parametrize("bad", ["", "   ", "JBSW1", "0000", "A", "ABC", "é234", "hello!"])
def test_bad_secrets_are_rejected(bad):
    with pytest.raises(OtpError):
        normalize_secret(bad)


def test_repr_hides_the_secret():
    assert "JBSWY3DPEHPK3PXP" not in repr(Account("X", "", "JBSWY3DPEHPK3PXP"))


def test_parse_full_uri():
    account = parse_uri(
        "otpauth://totp/ACME%20Co:jo%40example.com?secret=JBSWY3DPEHPK3PXP"
        "&issuer=ACME%20Co&algorithm=SHA256&digits=8&period=60"
    )
    assert (account.issuer, account.name) == ("ACME Co", "jo@example.com")
    assert (account.algorithm, account.digits, account.period) == ("SHA256", 8, 60)


@pytest.mark.parametrize(
    ("label", "issuer", "name"),
    [
        ("GitHub%3Ajo", "GitHub", "jo"),
        ("GitHub:%20jo", "GitHub", "jo"),
        ("jo", "", "jo"),
    ],
)
def test_parse_label_without_issuer_parameter(label, issuer, name):
    account = parse_uri(f"otpauth://totp/{label}?secret=JBSWY3DPEHPK3PXP")
    assert (account.issuer, account.name) == (issuer, name)
    assert (account.algorithm, account.digits, account.period) == ("SHA1", 6, 30)


@pytest.mark.parametrize(
    "uri",
    [
        "https://example.com",
        "otpauth://hotp/X?secret=JBSWY3DPEHPK3PXP&counter=1",
        "otpauth-migration://offline?data=abc",
        "otpauth://totp/X",
        "otpauth://totp/X?secret=JBSWY3DPEHPK3PXP&digits=lots",
        "otpauth://totp/X?secret=JBSWY3DPEHPK3PXP&digits=20",
        "otpauth://totp/X?secret=JBSWY3DPEHPK3PXP&period=0",
        "otpauth://totp/X?secret=JBSWY3DPEHPK3PXP&algorithm=MD5",
        "otpauth://totp/?secret=JBSWY3DPEHPK3PXP",
        "otpauth://[bad",
    ],
)
def test_unusable_uris_are_rejected(uri):
    with pytest.raises(OtpError):
        parse_uri(uri)
