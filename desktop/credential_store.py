"""Application-scoped Windows user-DPAPI school credentials."""
import json
import os
from pathlib import Path
import tempfile
import sys

from desktop.uis_totp import _secure_string

from src.runtime.paths import data_dir

DATA = data_dir()
CREDENTIAL_FILE = DATA / "credentials.dpapi"


def load_credentials(path=CREDENTIAL_FILE):
    if sys.platform == "darwin" and Path(path) == CREDENTIAL_FILE:
        from macos.credentials import load
        return load()
    path = Path(path)
    if not path.exists():
        return None
    try:
        encrypted = path.read_text(encoding="ascii").strip()
        plain = _secure_string(
            "$s = ConvertTo-SecureString ([Console]::ReadLine()); "
            "[Console]::WriteLine([Net.NetworkCredential]::new('', $s).Password)", encrypted)
        value = json.loads(plain)
        if not isinstance(value, dict) or not all(isinstance(value.get(k), str) and value[k] for k in ("account", "password")):
            raise ValueError("invalid credential envelope")
        return value
    except (OSError, ValueError, RuntimeError):
        raise RuntimeError("School credentials could not be decrypted for this Windows user") from None


def save_credentials(account, password, path=CREDENTIAL_FILE):
    if not account or not password:
        raise ValueError("Account and password are required")
    if sys.platform == "darwin" and Path(path) == CREDENTIAL_FILE:
        from macos.credentials import load, save
        old = load() or {}
        save(account, password, old.get("totp"))
        return
    if os.name != "nt":
        raise RuntimeError("The credential store requires Windows user DPAPI")
    value = json.dumps({"account": account, "password": password}, ensure_ascii=True)
    encrypted = _secure_string(
        "$s = ConvertTo-SecureString ([Console]::ReadLine()) -AsPlainText -Force; "
        "[Console]::WriteLine((ConvertFrom-SecureString $s))", value)
    if not encrypted:
        raise RuntimeError("Windows did not encrypt the school credentials")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", dir=path.parent, delete=False) as stream:
        pending = Path(stream.name)
        stream.write(encrypted + "\n")
    try:
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)
