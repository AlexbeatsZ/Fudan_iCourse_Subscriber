from contextlib import closing
"""ROG video downloads and small encrypted cloud transcript synchronization."""
import json
import hashlib
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import zipfile
import traceback
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from local_replay import download_video, fetch_ppt, timeline, write_json
from replay_library import (RUNTIME, read_json, course_folder, roots, writable,
                            ensure_network_share, video_complete, lesson_stem, subtitle_text,
                            ordered_lectures, catalog)


def _redact_diagnostic_text(value):
    """Keep ordinary URL context while removing credentials and signed values."""
    text = str(value or "")

    sensitive_query = re.compile(
        r"(?:token|sig|signature|sign|ticket|auth|authorization|credential|password|passwd|pwd|secret|cookie|stuid|key|api[_-]?key|access[_-]?key)",
        re.IGNORECASE,
    )

    def sanitize_url(match):
        raw = match.group(0)
        try:
            parts = urlsplit(raw)
            if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
                return "<url:redacted>"
            query = []
            for key, value in parse_qsl(parts.query, keep_blank_values=True):
                if sensitive_query.search(key):
                    query.append((key, "<redacted>"))
                else:
                    query.append((key, value))
            host = parts.hostname
            if ":" in host and not host.startswith("["):
                host = f"[{host}]"
            netloc = host
            if parts.port is not None:
                netloc += f":{parts.port}"
            return urlunsplit((parts.scheme, netloc, parts.path, urlencode(query), parts.fragment))
        except ValueError:
            return "<url:redacted>"

    text = re.sub(r"(?i)https?://[^\s\"'<>]+", sanitize_url, text)
    text = re.sub(r"(?i)\bBearer\s+\S+", "Bearer <redacted>", text)
    text = re.sub(
        r"(?i)\b(password|passwd|pwd|secret|token|ticket|authorization|cookie|set-cookie|api[_-]?key|access[_-]?key|stuid)\b\s*[:=]\s*[^\s,;]+",
        r"\1=<redacted>", text,
    )
    return text[:500]


def _exception_diagnostic(error, stage):
    message = _redact_diagnostic_text(error)
    response = getattr(error, "response", None)
    status = getattr(response, "status_code", None)
    if not isinstance(status, int):
        match = re.search(r"\bHTTP\s+(\d{3})\b", message, re.IGNORECASE)
        status = int(match.group(1)) if match else None
    frames = traceback.extract_tb(error.__traceback__) if error.__traceback__ else []
    return {
        "stage": stage,
        "error_type": type(error).__name__,
        "error_module": type(error).__module__,
        "message": message,
        "http_status": status,
        "errno": getattr(error, "errno", None),
        "stack": [
            {"file": Path(frame.filename).name, "line": frame.lineno,
             "function": frame.name}
            for frame in frames[-8:]
        ],
    }


def _record_download_error(*, stage, error, course_id, course_title=None,
                           lesson_number=None, sub_id=None, lesson_title=None,
                           retry_failures=None):
    record = {
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "course_id": str(course_id),
        "course_title": _redact_diagnostic_text(course_title) if course_title else None,
        "lesson_number": lesson_number,
        "sub_id": str(sub_id) if sub_id is not None else None,
        "lesson_title": _redact_diagnostic_text(lesson_title) if lesson_title else None,
        **_exception_diagnostic(error, stage),
    }
    if retry_failures:
        record["retry_failures"] = retry_failures
    try:
        RUNTIME.mkdir(parents=True, exist_ok=True)
        log_path = RUNTIME / "download-errors.jsonl"
        if log_path.exists() and log_path.stat().st_size >= 2 * 1024 * 1024:
            rotated = log_path.with_name(log_path.name + ".1")
            rotated.unlink(missing_ok=True)
            log_path.replace(rotated)
        with log_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    except (OSError, TypeError, ValueError) as log_error:
        print(f"Download diagnostic log unavailable ({type(log_error).__name__})", flush=True)
    return record


def _sub_info_allows_url_lookup(response_data):
    """Allow normal responses and populated 7001 review-gate payloads to be inspected."""
    if not isinstance(response_data, dict):
        return False
    code = response_data.get("code")
    if code in (0, "0"):
        return True
    payload = response_data.get("data")
    return str(code) == "7001" and isinstance(payload, dict) and bool(payload)


class PlaybackNotReady(RuntimeError):
    def __init__(self, replay_open_at=None):
        self.replay_open_at = int(replay_open_at) if replay_open_at is not None else None
        super().__init__("platform still marks playback as unavailable")


def _playback_is_pending(detail):
    return isinstance(detail, dict) and detail.get("can_watch") in (False, 0, "0")


def _replay_open_at(detail):
    if not _playback_is_pending(detail):
        return None
    try:
        return int(detail.get("replay_open_at"))
    except (TypeError, ValueError):
        return None


def _record_download_deferred(*, course_id, course_title, lesson_number,
                              sub_id, lesson_title, replay_open_at):
    replay_open_at = int(replay_open_at) if replay_open_at is not None else None
    record = {
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "status": "not_ready",
        "course_id": str(course_id),
        "course_title": _redact_diagnostic_text(course_title) if course_title else None,
        "lesson_number": lesson_number,
        "sub_id": str(sub_id),
        "lesson_title": _redact_diagnostic_text(lesson_title) if lesson_title else None,
        "replay_open_at": replay_open_at,
        "replay_open_at_beijing": (
            time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(replay_open_at + 8 * 3600))
            if replay_open_at is not None else None
        ),
    }
    try:
        RUNTIME.mkdir(parents=True, exist_ok=True)
        with (RUNTIME / "download-deferred.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    except (OSError, TypeError, ValueError) as log_error:
        print(f"Download deferral log unavailable ({type(log_error).__name__})", flush=True)
    return record



def credentials():
    values = []
    for name in ("FUDAN_STUID", "FUDAN_UISPSW"):
        value = os.environ.get(name)
        if os.name == "nt":
            import winreg
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
                    value = winreg.QueryValueEx(key, name)[0]
            except OSError:
                pass
        values.append(value)
    if not all(values):
        from desktop.credential_store import load_credentials
        saved = load_credentials()
        if saved:
            values = [value or saved[key] for value, key in zip(values, ("account", "password"))]
    if not all(values):
        raise RuntimeError("请先设置 FUDAN_STUID 和 FUDAN_UISPSW")
    return values


def save_credentials(account, password):
    from desktop.credential_store import save_credentials as save
    save(account, password)


def login():
    from src.api.webvpn import SecondFactorError, WebVPNSession
    from src.api.icourse import ICourseClient
    from desktop.uis_totp import load_totp_secret

    account, password = credentials()
    totp_secret = load_totp_secret()
    for attempt in range(10):
        vpn = WebVPNSession(totp_secret=totp_secret)
        vpn.session.trust_env = False
        try:
            vpn.login(account, password)
            vpn.authenticate_icourse(account, password)
            client = ICourseClient(vpn)
            if not client.check_alive():
                raise RuntimeError("登录会话验证失败")
            return client
        except SecondFactorError:
            vpn.session.close()
            raise  # Configuration or verification required; retrying passwords cannot help.
        except Exception:
            vpn.session.close()
            if attempt == 9:
                raise RuntimeError("复旦登录失败，请检查账号或网络") from None
            time.sleep(3)


def _publish_cache(source, destination):
    # Windows preserves the ACL on a same-volume rename. A Python
    # private temp directory created via elevated SSH can exclude the user's
    # limited scheduled task. Stage beside the destination to inherit its ACL.
    if os.name != "nt":
        source.replace(destination)
        return
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as pending:
        staged = Path(pending.name)
    try:
        shutil.copyfile(source, staged)
        staged.replace(destination)
    finally:
        staged.unlink(missing_ok=True)


def cloud_database(config):
    """Return the decrypted cloud DB, or None before the first database upload.

    The data branch can legitimately contain only subscriptions.json after
    bootstrap.  Missing encrypted files must not be mistaken for a bad key.
    """
    import requests
    import gzip
    from src.data.crypto_box import (decrypt, is_gzip, is_sqlite,
                                     password_candidates)
    from src.data.sharder import load_index, reassemble_database
    repo = config["repository"]
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise ValueError("GitHub 仓库名无效")
    cache = Path(config["database"]) if "database" in config else RUNTIME/"cloud.db"
    version_path = (cache.with_name(cache.name + ".version.json")
                    if "database" in config else RUNTIME/"cloud-version.json")
    cache.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache.parent) as td:
        temp = Path(td)
        # Authenticate only the GitHub API request, never the archive or school requests.
        headers = {"Accept": "application/vnd.github+json"}
        token = os.environ.get("GITHUB_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        # A fork starts without a data branch. The Git refs endpoint returns
        # a reliable 404 in that case (the commits endpoint can return 422).
        response = requests.get(f"https://api.github.com/repos/{repo}/git/ref/heads/data",
                                headers=headers, timeout=30)
        response.raise_for_status()
        sha = response.json()["object"]["sha"]
        if "password_file" in config:
            password_options = {
                "db_password": Path(config["password_file"]).read_text(
                    encoding="utf-8-sig").rstrip("\r\n"),
            }
        else:
            account, password = credentials()
            password_options = {
                "stuid": account, "uispsw": password,
                "db_password": os.environ.get("DB_PASSWORD", ""),
                "previous_db_password": os.environ.get("DB_PASSWORD_PREVIOUS", ""),
                "dashscope": os.environ.get("DASHSCOPE_API_KEY", ""),
                "smtp": os.environ.get("SMTP_PASSWORD", ""),
            }
        keys = password_candidates(**password_options)
        preferred_key = keys[0][1]
        # A cache from a different key must not bypass credential verification.
        key_id = hashlib.sha256(("cache:" + preferred_key).encode()).hexdigest()
        version = read_json(version_path, {})
        if (cache.exists() and version.get("repository") == repo
                and version.get("sha") == sha and version.get("key_id") == key_id):
            config["_needs_rekey"] = version.get("needs_rekey", False)
            return cache
        response = requests.get(f"https://codeload.github.com/{repo}/zip/{sha}", timeout=120)
        response.raise_for_status()
        import io
        with zipfile.ZipFile(io.BytesIO(response.content)) as z:
            for member in z.infolist():
                parts = Path(member.filename).parts
                if member.is_dir() or len(parts) < 3 or parts[1] != "data":
                    continue
                relative = Path(*parts[2:])
                if relative.is_absolute() or ".." in relative.parts:
                    raise ValueError("非法云端路径")
                dest = temp/relative
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(z.read(member))
        result = temp/"cloud.db"
        index_file = temp/"icourse-index.enc"
        legacy_file = next((temp/name for name in ("icourse.db.gz.enc", "icourse.db.enc")
                            if (temp/name).is_file()), None)
        if index_file.is_file():
            for label, key, _ in keys:
                try:
                    index = load_index(str(index_file), key)
                    reassemble_database(index, str(temp/"shards"), str(result), key)
                    break
                except (ValueError, UnicodeDecodeError):
                    continue
            else:
                raise ValueError("云端数据库解密失败，请检查 DB_PASSWORD（若已设置）")
        elif legacy_file is not None:
            # Old forks may still store one encrypted SQLite file instead
            # of a sharded index.  Decode it before the normal v2 upload.
            old_keys = password_candidates(**password_options, include_legacy=True)
            blob = legacy_file.read_bytes()
            for label, key, iterations in old_keys:
                try:
                    plaintext = decrypt(blob, key, iterations)
                    if is_gzip(plaintext):
                        plaintext = gzip.decompress(plaintext)
                    if not is_sqlite(plaintext):
                        continue
                    result.write_bytes(plaintext)
                    break
                except (ValueError, OSError):
                    continue
            else:
                raise ValueError("云端数据库解密失败，请检查 DB_PASSWORD（若已设置）")
        else:
            # A new fork's data branch only contains subscriptions.json.
            # Do not hide malformed data: orphan encrypted shards without an
            # index are a corrupt store, not a fresh installation.
            if any(temp.rglob("*.enc")):
                raise FileNotFoundError("data 分支存在加密文件，但缺少数据库索引")
            print("Cloud database not initialized yet; first processing run will create it.",
                  flush=True)
            return None
        with closing(sqlite3.connect(result)) as db:
            if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("云端数据库不完整")
        needs_rekey = label != ("custom" if password_options.get("db_password") else "v2")
        pending_version = temp/"cloud-version.json"
        write_json(pending_version, {
            "repository": repo, "sha": sha, "key_id": key_id,
            "needs_rekey": needs_rekey,
        })
        previous = temp/"previous-cloud.db"
        if cache.exists():
            shutil.copyfile(cache, previous)
        try:
            _publish_cache(result, cache)
            _publish_cache(pending_version, version_path)
        except OSError:
            if previous.exists():
                _publish_cache(previous, cache)
            else:
                cache.unlink(missing_ok=True)
            raise
        config["_needs_rekey"] = needs_rekey
        return cache


def _video_duration(video):
    probe = shutil.which("ffprobe")
    if not probe and sys.platform == "darwin":
        # launchd does not normally include Homebrew in PATH.
        probe = next((p for p in ("/opt/homebrew/bin/ffprobe", "/usr/local/bin/ffprobe")
                      if Path(p).is_file()), None)
    if not probe:
        return None
    output = subprocess.check_output(
        [probe, "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(video)], timeout=20, stderr=subprocess.DEVNULL)
    return float(output)


def fill_missing_subtitle(client, sid, video):
    """Use a complete campus timeline while waiting for cloud ASR."""
    from src.data.transcripts import official_transcript_usable
    dest = video.with_suffix(".vtt")
    if dest.exists():
        return False
    duration = _video_duration(video)
    if not duration or duration <= 0:
        return False
    segments = client.get_transcript_segments(sid)
    if not official_transcript_usable(segments, duration_hint_s=duration):
        return False
    # The platform rounds timestamps to seconds, including short words.
    cues = [dict(seg, end_ms=seg["end_ms"] + 1000)
            if seg["start_ms"] == seg["end_ms"] else seg for seg in segments]
    last = max(seg["end_ms"] for seg in cues)
    if not 0.90 * duration <= last / 1000 <= duration + 5:
        return False
    content = subtitle_text(cues)
    if "-->" not in content:
        return False
    pending = dest.with_suffix(".vtt.tmp")
    pending.write_text(content, encoding="utf-8")
    pending.replace(dest)
    return True


def sync_subtitles(config):
    dbpath = cloud_database(config)
    if dbpath is None:
        return 0
    count = 0
    with closing(sqlite3.connect(dbpath)) as db:
        cols = {r[1] for r in db.execute("PRAGMA table_info(lectures)")}
        if "transcript_segments" not in cols:
            return 0
        for course in catalog(config):
            folder = roots(config)[course["root"]]/course["folder"]
            for lesson in course["lessons"]:
                row = db.execute("SELECT transcript_segments FROM lectures WHERE sub_id=?", (lesson.get("sub_id"),)).fetchone()
                if not row or not row[0]:
                    continue
                content = subtitle_text(json.loads(row[0]))
                dest = folder/(lesson["name"]+".vtt")
                if not dest.exists() or dest.read_text(encoding="utf-8") != content:
                    temp = dest.with_suffix(".vtt.tmp")
                    temp.write_text(content, encoding="utf-8"); temp.replace(dest)
                    count += 1
    from courseware_handout import build_library
    if Path(config["destination"]).is_dir():
        build_library(Path(config["destination"]))
    return count


def course_detail_with_retry(client, cid):
    """A stale/non-JSON course response must not abort the entire subscribed batch."""
    import requests
    for attempt in range(3):
        try:
            return client, client.get_course_detail(cid)
        except requests.exceptions.JSONDecodeError:
            if attempt == 2:
                client.vpn.session.close()
                raise
            client.vpn.session.close()
            client = login()


def download(config, only=None):
    try:
        ensure_network_share(config["destination"])
    except OSError:
        print("目标共享暂不可达，视频先保留在本机下载目录", flush=True)
    client = login()
    errors = []
    try:
        for cid in config["courses"]:
            try:
                client, detail = course_detail_with_retry(client, cid)
            except Exception as error:
                errors.append(f"课程 {cid}: {type(error).__name__}")
                _record_download_error(stage="course_detail", error=error, course_id=cid)
                print(f"课程 {cid} 枚举未完成 ({type(error).__name__})", flush=True)
                continue
            listing = ordered_lectures(detail["lectures"])
            for number, lecture in enumerate(listing, 1):
                if not lecture.get("has_playback") or (only and str(lecture["sub_id"]) != only):
                    continue
                sid, stem = str(lecture["sub_id"]), lesson_stem(number)
                folder = None
                for root in roots(config):
                    try:
                        if not root.exists():
                            continue
                        for candidate in root.glob("*/"+stem+".lesson.json"):
                            m = read_json(candidate, {})
                            if m.get("sub_id") == sid and m.get("course_id") == cid:
                                folder = candidate.parent
                                break
                    except OSError:
                        continue
                    if folder:
                        break
                if folder is None:
                    # Download onto local disk first so SMB outages cannot interrupt the media stream.
                    target = Path(config["fallback"])
                    target.mkdir(parents=True, exist_ok=True)
                    folder = course_folder(target, detail["title"], cid)
                record = folder/(stem+".lesson.json")
                old = read_json(record, {})
                if old and old.get("sub_id") != sid:
                    errors.append(f"{stem}: 课次顺序变化，保留原文件")
                    _record_download_error(
                        stage="lesson_identity",
                        error=RuntimeError("lesson identity changed; refusing to overwrite existing files"),
                        course_id=cid, course_title=detail.get("title"),
                        lesson_number=number, sub_id=sid,
                        lesson_title=lecture.get("sub_title"),
                    )
                    continue
                write_json(record, {"course_id": cid, "sub_id": sid, "number": number,
                                    "date": lecture.get("date", ""), "title": lecture.get("sub_title", "")})
                video = folder/(stem+".mp4")
                assets = folder/(stem+".assets")
                stage = "video_check"
                retry_failures = []
                try:
                    if not video_complete(video):
                        print(f"下载 {detail['title']} {stem}", flush=True)
                        max_dl_attempts = 5
                        for dl_attempt in range(max_dl_attempts):
                            try:
                                stage = "session_check"
                                if not client.check_alive():
                                    print("  WebVPN 会话已过期，重新建立连接...", flush=True)
                                    stage = "session_refresh"
                                    client = login()
                                stage = "video_permission_check"
                                check = client.vpn.get(client.base_url+"/courseapi/v3/portal-home-setting/get-sub-info",
                                                       params={"course_id": cid, "sub_id": sid}, timeout=30)
                                check.raise_for_status()
                                check_data = check.json()
                                if not _sub_info_allows_url_lookup(check_data):
                                    code = check_data.get("code") if isinstance(check_data, dict) else None
                                    raise RuntimeError(f"no playback permission (API code {code})")
                                if str(check_data.get("code")) == "7001":
                                    stage = "playback_availability"
                                    availability = client.get_sub_detail(cid, sid)
                                    if _playback_is_pending(availability):
                                        raise PlaybackNotReady(_replay_open_at(availability))
                                stage = "video_url"
                                url = client.get_video_url(cid, sid)
                                if not url:
                                    stage = "playback_availability"
                                    availability = client.get_sub_detail(cid, sid)
                                    if _playback_is_pending(availability):
                                        raise PlaybackNotReady(_replay_open_at(availability))
                                    raise RuntimeError("video URL unavailable")
                                stage = "video_download"
                                download_video(client, url, video)
                                break
                            except PlaybackNotReady:
                                raise
                            except Exception as dl_err:
                                retry_failures.append({
                                    "attempt": dl_attempt + 1,
                                    **_exception_diagnostic(dl_err, stage),
                                })
                                if video_complete(video):
                                    break
                                if dl_attempt < max_dl_attempts - 1:
                                    print(f"  {stem} 中断 ({type(dl_err).__name__})，保留断点后继续下载 (第 {dl_attempt+2}/{max_dl_attempts} 次尝试)...", flush=True)
                                    time.sleep(3)
                                else:
                                    raise
                    if not (assets/"timeline.json").exists():
                        stage = "ppt_list"
                        assets.mkdir(exist_ok=True)
                        pages = timeline(client.get_ppt_list(cid, sid))
                        for i, page in enumerate(pages):
                            stage = "ppt_image"
                            target = assets/f"{i+1:05}.jpg"
                            if not target.exists():
                                temp = target.with_suffix(".part")
                                temp.write_bytes(fetch_ppt(client.vpn, page["url"])); temp.replace(target)
                            page["file"] = target.name
                            page.pop("url", None)
                        stage = "ppt_index"
                        write_json(assets/"timeline.json", pages)
                    try:
                        if fill_missing_subtitle(client, sid, video):
                            print(f"{stem} 已补齐平台字幕", flush=True)
                    except Exception as exc:
                        # Optional fallback must not block the recording or cloud ASR.
                        print(f"{stem} 平台字幕暂不可用 ({type(exc).__name__})", flush=True)
                    # Publish each completed lecture while the batch still owns its
                    # queue lock; hours of later downloads must not delay Mac copies.
                    from replay_library import transfer
                    stage = "transfer"
                    transfer(config)
                except PlaybackNotReady as deferred:
                    if assets.exists():
                        for partial in assets.glob("*.part"):
                            partial.unlink()
                        if not any(assets.iterdir()):
                            assets.rmdir()
                    if not video.exists() and not video.with_suffix(".mp4.part").exists():
                        record.unlink(missing_ok=True)
                    _record_download_deferred(
                        course_id=cid, course_title=detail.get("title"),
                        lesson_number=number, sub_id=sid,
                        lesson_title=lecture.get("sub_title"),
                        replay_open_at=deferred.replay_open_at,
                    )
                    if deferred.replay_open_at is not None:
                        release_time = time.strftime(
                            "%Y-%m-%d %H:%M:%S",
                            time.gmtime(deferred.replay_open_at + 8 * 3600),
                        )
                        message = f"{stem} 尚未开放，预计北京时间 {release_time}，下次自动检查"
                    else:
                        message = f"{stem} 尚未开放，下次自动检查"
                    print(message, flush=True)
                    continue
                except Exception as e:
                    if assets.exists():
                        for partial in assets.glob("*.part"):
                            partial.unlink()
                        if not any(assets.iterdir()):
                            assets.rmdir()
                    if not video.exists() and not video.with_suffix(".mp4.part").exists():
                        record.unlink(missing_ok=True)
                    errors.append(f"{cid}/{stem}: {type(e).__name__}")
                    _record_download_error(
                        stage=stage, error=e, course_id=cid,
                        course_title=detail.get("title"), lesson_number=number,
                        sub_id=sid, lesson_title=lecture.get("sub_title"),
                        retry_failures=retry_failures,
                    )
                    print(f"{stem} 暂未完成，已保留断点与已完成文件 ({type(e).__name__})", flush=True)
    finally:
        client.vpn.session.close()
    return errors
