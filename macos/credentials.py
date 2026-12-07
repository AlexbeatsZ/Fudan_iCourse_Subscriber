"""School credentials in the existing user's macOS login Keychain."""
import json

SERVICE = "com.meta.icourse.school"
ACCOUNT = "campus-archive"


def backend():
    # Select the native backend explicitly: never fall back to a plaintext store.
    from keyring.backends.macOS import Keyring
    return Keyring()


def load():
    value = backend().get_password(SERVICE, ACCOUNT)
    return json.loads(value) if value else None


def save(account, password, totp=None):
    if not account or not password:
        raise ValueError("School account and password are required")
    if totp:
        from src.api.webvpn import totp_code
        totp_code(totp)
    backend().set_password(SERVICE, ACCOUNT, json.dumps(
        {"account": account, "password": password, "totp": totp}, ensure_ascii=True))


def main():
    import getpass
    account = input("Fudan account: ").strip()
    password = getpass.getpass("Fudan password (hidden): ")
    totp = getpass.getpass("UIS TOTP setup key (hidden, optional): ").strip() or None
    save(account, password, totp)
    print("Saved school credentials to macOS login Keychain.")


if __name__ == "__main__":
    main()
