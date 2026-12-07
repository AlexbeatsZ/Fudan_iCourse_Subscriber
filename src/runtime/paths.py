"""Native application data locations; ICOURSE_DATA_DIR is a process override."""
import os
from pathlib import Path
import sys


def data_dir():
    if os.environ.get("ICOURSE_DATA_DIR"):
        return Path(os.environ["ICOURSE_DATA_DIR"]).expanduser()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "iCourse"
    if os.name == "nt":
        return Path(os.environ["LOCALAPPDATA"]) / "iCourse"
    # Keep the existing Actions/Linux database location compatible.
    return Path(__file__).resolve().parents[2] / "local-data"
