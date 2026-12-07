"""Independent campus polling with restart recovery and player controls."""
import argparse
import os
from pathlib import Path
import subprocess
import signal
import sys
import time

from macos.sync import BASE, RUNTIME, controls, settings, read_json, write_json
from src.runtime.paths import data_dir

INTERVALS = {"videos": 3600, "elearning": 21600}


def command(kind):
    return [sys.executable, "-u", "-m", "replay_library", "download"] if kind == "videos" else [
        sys.executable, "-u", "-m", "elearning_sync", "sync"]


def run_once(kind):
    RUNTIME.mkdir(parents=True, exist_ok=True)
    path = RUNTIME / (kind + "-status.json")
    previous = read_json(path, {})
    state = {"kind": kind, "network": "校园平台直抓", "last_success": previous.get("last_success")}
    def update(**values):
        state.update(values)
        state["time"] = time.time()
        write_json(path, state)
    if controls(kind).get("paused"):
        update(phase="paused", message="已暂停定时抓取")
        return False
    # Keep downloads and the player on the same user-selected archive root.
    if kind == "videos":
        cfg_path = data_dir() / "rog" / "settings.json"
        cfg = read_json(cfg_path, {})
        cfg["destination"] = settings()["destination"]
        write_json(cfg_path, cfg)
    update(phase="checking", message="正在独立检查和抓取")
    with (RUNTIME / (kind + "-archive.lock")).open("a+b") as lock:
        import fcntl
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        process = subprocess.Popen(command(kind), cwd=BASE)
        try:
            while process.poll() is None:
                if controls(kind).get("paused"):
                    process.terminate()
                    try:
                        process.wait(timeout=15)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                    update(phase="paused", message="已暂停，保留下载断点")
                    return False
                time.sleep(2)
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=15)
    result = read_json(data_dir() / ("rog" if kind == "videos" else "elearning") / "last-run.json", {})
    errors = result.get("errors", [])
    ok = process.returncode == 0 and not errors and not result.get("error")
    update(phase="idle" if ok else "error", message="已检查，等待下次定时抓取" if ok else "抓取未完成，15 分钟后重试",
           last_success=time.time() if ok else state.get("last_success"), result=result,
           next_run=time.time() + (INTERVALS[kind] if ok else 900))
    if kind == "videos":
        from courseware_handout import build_library
        summary = build_library(Path(settings()["destination"]))
        update(handouts=summary)
    return ok


def watch(kind):
    due, revision = 0, controls(kind).get("revision", 0)
    while True:
        current = controls(kind)
        if current.get("revision", 0) != revision:
            due, revision = 0, current.get("revision", 0)
        if not current.get("paused") and time.time() >= due:
            try:
                ok = run_once(kind)
            except Exception as error:
                print(f"Independent archive failed ({type(error).__name__})", flush=True)
                write_json(RUNTIME / (kind + "-status.json"), {"phase": "error", "message": "抓取未完成，15 分钟后重试", "time": time.time()})
                ok = False
            due = time.time() + (INTERVALS[kind] if ok else 900)
        time.sleep(3)


def main():
    def stop(_signum, _frame):
        # SystemExit passes through run_once's finally and stops its child.
        raise SystemExit(0)
    signal.signal(signal.SIGTERM, stop)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=list(INTERVALS))
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    if args.watch:
        watch(args.kind)
    else:
        raise SystemExit(0 if run_once(args.kind) else 1)


if __name__ == "__main__":
    main()
