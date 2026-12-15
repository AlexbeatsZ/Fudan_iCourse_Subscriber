"""Install the shared Material 3 player without changing archive settings."""
from portable.export_player import copy_md3
from macos.sync import RUNTIME, DEFAULT, write_json


def build():
    copy_md3(RUNTIME)
    if not (RUNTIME / "settings.json").exists():
        write_json(RUNTIME / "settings.json", DEFAULT)
    print("Built Mac player:", RUNTIME / "app" / "md3" / "index.html")


if __name__ == "__main__":
    build()
