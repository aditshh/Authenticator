import pytest

from authenticator import vault as vault_module
from authenticator.otp import Account, OtpError
from authenticator.vault import Vault, VaultError

SECRET = "JBSWY3DPEHPK3PXP"


@pytest.fixture
def path(tmp_path):
    return tmp_path / "data" / "accounts.vault"


def test_accounts_survive_reopening_and_sort_by_title(path):
    vault = Vault(path)
    github = Account("GitHub", "jo", SECRET, algorithm="SHA512", digits=8, period=60)
    vault.add(github)
    vault.add(Account("amazon", "jo", SECRET))
    vault.add(Account("GitHub", "work", SECRET))

    accounts = Vault(path).accounts
    assert [(a.issuer, a.name) for a in accounts] == [
        ("amazon", "jo"),
        ("GitHub", "jo"),
        ("GitHub", "work"),
    ]
    assert accounts[1] == github


def test_file_does_not_contain_readable_data(path):
    Vault(path).add(Account("GitHub", "jo", SECRET))
    raw = path.read_bytes()
    assert SECRET.encode() not in raw
    assert b"GitHub" not in raw


def test_rename_and_remove(path):
    vault = Vault(path)
    account = Account("GitHub", "jo", SECRET)
    vault.add(account)
    vault.rename(account.id, "GitLab", "sam")
    [renamed] = Vault(path).accounts
    assert (renamed.id, renamed.issuer, renamed.name) == (account.id, "GitLab", "sam")
    vault.remove(account.id)
    assert Vault(path).accounts == []


def test_duplicate_is_rejected(path):
    vault = Vault(path)
    vault.add(Account("GitHub", "jo", SECRET))
    with pytest.raises(OtpError):
        vault.add(Account("GitHub", "jo", SECRET))
    assert len(vault.accounts) == 1


@pytest.mark.parametrize("damage", [b"", b"garbage", b"AUTHVLT1garbage"])
def test_damaged_file_raises_and_is_left_alone(path, damage):
    path.parent.mkdir()
    path.write_bytes(damage)
    with pytest.raises(VaultError):
        Vault(path)
    assert path.read_bytes() == damage


def test_failed_save_keeps_the_old_state(path, monkeypatch):
    vault = Vault(path)
    vault.add(Account("GitHub", "jo", SECRET))
    before = path.read_bytes()

    def fail(*_):
        raise OSError("disk full")

    monkeypatch.setattr(vault_module.os, "replace", fail)
    with pytest.raises(VaultError):
        vault.add(Account("Amazon", "jo", SECRET))
    assert [a.issuer for a in vault.accounts] == ["GitHub"]
    assert path.read_bytes() == before
