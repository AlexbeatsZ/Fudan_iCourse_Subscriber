"""Export the existing UI and standalone server to a portable Windows directory."""
import argparse
import json
from pathlib import Path
import shutil
from urllib.request import urlopen
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
RUNTIME_VERSION = "3.13.16"
RUNTIME_URL = f"https://www.python.org/ftp/python/{RUNTIME_VERSION}/python-{RUNTIME_VERSION}-embed-amd64.zip"


MD3_FILES = ("index.html", "icon.svg", "md3.css", "md3.js", "theme.js")


def copy_md3(destination):
    """Install the single shared UI, retiring the generated legacy page last."""
    (destination / "app" / "md3").mkdir(parents=True, exist_ok=True)
    for name in MD3_FILES:
        shutil.copy2(HERE / "md3" / name, destination / "app" / "md3" / name)
    (destination / "app" / "index.html").unlink(missing_ok=True)


def export(destination, archive=None, runtime_directory=None):
    destination = destination.resolve()
    if (destination / "settings.json").exists():
        raise FileExistsError("An existing player deployment was found; preserve its settings before updating")
    (destination / "app").mkdir(parents=True, exist_ok=True)
    shutil.copy2(HERE / "player.py", destination / "app" / "player.py")
    shutil.copy2(HERE.parent / "courseware_handout.py", destination / "app" / "courseware_handout.py")
    copy_md3(destination)
    for name in ("start-player.ps1", "README.md"):
        shutil.copy2(HERE / name, destination / name)
    shutil.copy2(HERE / "start-player.vbs", destination / "播放器.vbs")
    (destination / "settings.json").write_text(
        json.dumps({"destination": r"D:\Videos\Icouse", "port": 8765}, indent=2) + "\n", encoding="utf-8")
    if runtime_directory:
        runtime_directory = Path(runtime_directory)
        if not (runtime_directory / "python.exe").is_file():
            raise ValueError("Runtime directory must contain the embedded python.exe")
        shutil.copytree(runtime_directory, destination / "runtime",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    else:
        if archive is None:
            raise ValueError("Provide an embedded runtime archive or directory")
        archive.parent.mkdir(parents=True, exist_ok=True)
        if not archive.exists():
            print(f"Downloading embedded Python {RUNTIME_VERSION}...", flush=True)
            with urlopen(RUNTIME_URL, timeout=60) as response, archive.open("wb") as output:
                shutil.copyfileobj(response, output)
        with ZipFile(archive) as package:
            package.extractall(destination / "runtime")
    (destination / "deployment.json").write_text(
        json.dumps({"application": "icourse-portable-player", "version": "1.5.0",
                    "runtime": RUNTIME_VERSION, "runtime_source": RUNTIME_URL}, indent=2) + "\n", encoding="utf-8")
    print(f"Deployed: {destination}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    runtime = parser.add_mutually_exclusive_group(required=True)
    runtime.add_argument("--runtime-archive", type=Path)
    runtime.add_argument("--runtime-directory", type=Path)
    args = parser.parse_args()
    export(args.destination, args.runtime_archive, args.runtime_directory)
