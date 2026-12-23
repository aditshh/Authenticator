# Authenticator

A Windows desktop app that shows two-factor sign-in codes for as many accounts as you add.
It works offline and never connects to the internet.

## Using it

- **Add account**: scan the QR code shown on your screen, paste an `otpauth://` link, or type the
  setup key.
- **Copy** puts the current code on the clipboard. It stays out of Windows clipboard history and is
  cleared after 30 seconds if the app is still open.
- **•••** on an account renames or deletes it.
- `Ctrl+F` searches and `Ctrl+N` adds an account.

Works with time-based (TOTP) accounts: SHA-1, SHA-256 or SHA-512, 6 to 8 digits. Counter-based
(HOTP) accounts and Google Authenticator export codes are not supported.

Codes depend on the PC's clock. If a website rejects them, turn on automatic time in Windows.

## Where accounts are kept

`%LOCALAPPDATA%\Authenticator\accounts.vault`, encrypted with Windows DPAPI for your Windows user.

- Another Windows user, or someone who copies the file to another PC, can't open it.
- A program running under your own Windows sign-in could. There is no master password.
- **There is no backup yet.** If you lose the PC or the Windows profile, the accounts are lost, so
  keep each website's recovery codes or a second authenticator.

## Development

Needs [uv](https://docs.astral.sh/uv/) on Windows.

```powershell
uv sync                                                          # install
$env:AUTHENTICATOR_DATA_DIR = "$PWD\build\dev-data"              # keep away from real accounts
uv run authenticator                                             # run
uv run pytest                                                    # test
uv run ruff check .                                              # lint
powershell -ExecutionPolicy Bypass -File packaging\build.ps1     # build dist\Authenticator.exe
```

| File in `src/authenticator` | Purpose |
| --- | --- |
| `otp.py` | Accounts, code generation, `otpauth://` links |
| `vault.py`, `dpapi.py` | Encrypted storage |
| `qr.py` | QR codes on screen |
| `window.py`, `dialogs.py` | User interface |
| `app.py` | Start-up |
