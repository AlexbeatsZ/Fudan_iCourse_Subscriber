"""Application-scoped Windows user-DPAPI school credentials."""
import json
import os
from pathlib import Path
import tempfile

from desktop.uis_totp import _secure_string

BASE = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("ICOURSE_DATA_DIR", str(Path(os.environ["LOCALAPPDATA"]) / "iCourse") if os.name == "nt" else str(BASE / "local-data")))
CREDENTIAL_FILE = DATA / "credentials.dpapi"


def load_credentials(path=CREDENTIAL_FILE):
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
