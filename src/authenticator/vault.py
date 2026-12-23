"""The encrypted file that holds every account."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, replace
from pathlib import Path

from . import dpapi
from .otp import Account, OtpError

_MAGIC = b"AUTHVLT1"


class VaultError(Exception):
    """The vault cannot be read or written. The message is shown to the user."""


class Vault:
    """Accounts in memory, written to disk on every change.

    A change is kept in memory only once it is safely on disk. A vault that cannot be
    read raises VaultError and is never overwritten.
    """

    def __init__(self, path: Path) -> None:
        self.path = path
        self._accounts = self._read()

    @property
    def accounts(self) -> list[Account]:
        return sorted(self._accounts, key=lambda a: (a.title.casefold(), a.subtitle.casefold()))

    def add(self, account: Account) -> None:
        for existing in self._accounts:
            if (existing.secret, existing.issuer, existing.name) == (
                account.secret,
                account.issuer,
                account.name,
            ):
                raise OtpError(f"{account.title} is already in your list.")
        self._write([*self._accounts, account])

    def rename(self, account_id: str, issuer: str, name: str) -> None:
        self._write(
            [
                replace(a, issuer=issuer, name=name) if a.id == account_id else a
                for a in self._accounts
            ]
        )

    def remove(self, account_id: str) -> None:
        self._write([a for a in self._accounts if a.id != account_id])

    def _read(self) -> list[Account]:
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            return []
        except OSError as error:
            raise VaultError(f"Your accounts file couldn't be opened: {error}") from error

        if not raw.startswith(_MAGIC):
            raise VaultError("Your accounts file is damaged or was made by a different version.")
        try:
            document = json.loads(dpapi.unprotect(raw[len(_MAGIC) :]))
            return [Account(**item) for item in document["accounts"]]
        except OSError as error:
            raise VaultError(
                "Your accounts file couldn't be decrypted. It only opens for the Windows user "
                "who created it, on the same PC."
            ) from error
        except (ValueError, KeyError, TypeError) as error:
            raise VaultError("Your accounts file is damaged.") from error

    def _write(self, accounts: list[Account]) -> None:
        document = {"accounts": [asdict(a) for a in accounts]}
        temporary = self.path.with_suffix(".tmp")
        try:
            data = _MAGIC + dpapi.protect(json.dumps(document).encode())
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # Write a full copy first, so a crash midway can't damage the real file.
            with open(temporary, "wb") as file:
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, self.path)
        except OSError as error:
            raise VaultError(f"Your change couldn't be saved: {error}") from error
        self._accounts = accounts
