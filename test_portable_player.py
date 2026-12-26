"""Integration checks for the independently deployable player."""
import json
import os
from pathlib import Path
import re
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, ProxyHandler, build_opener

from portable import player
from portable.export_player import copy_md3, export

MD3 = Path(__file__).parent / "portable" / "md3"


class PortablePlayerTests(unittest.TestCase):
    def setUp(self):
        temp_root = (Path(os.environ["LOCALAPPDATA"]) / "Temp" / ".agents") if os.name == "nt" else Path("/tmp/.agents")
        temp_root.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="icourse-player-test-", dir=temp_root)
        self.root = Path(self.temp.name)
        self.media = self.root / "videos"
        folder = self.media / "Course"
        folder.mkdir(parents=True)
        (folder / "第01节.mp4").write_bytes(b"0123456789")
        (folder / "第01节.vtt").write_text("WEBVTT\n\n00:00.000 --> 00:01.000\n字幕\n", encoding="utf-8")
        (folder / "第01节.lesson.json").write_text(json.dumps({"date": "2026-10-01", "video": "wrong.mp4"}), encoding="utf-8")
        (folder / "第02节.mp4").write_bytes(b"next lesson")
        (folder / "第02节.lesson.json").write_text("interrupted metadata", encoding="utf-8")
        assets = folder / "第01节.assets"
        assets.mkdir()
        (assets / "timeline.json").write_text('[{"time":0,"file":"001.jpg"},{"time":5,"file":"001.jpg"}]')
        (assets / "001.jpg").write_bytes(b"slide")
        (self.root / "app").mkdir()
        (self.root / "app" / "index.html").write_text("<!doctype html><title>Player</title>")
        (self.root / "settings.json").write_text(json.dumps({"destination": str(self.media), "port": 8765}))
        self.server = player.make_app(self.root, port=0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        self.opener = build_opener(ProxyHandler({}))

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.temp.cleanup()

    def get(self, path, headers=None, method="GET"):
        return self.opener.open(Request(self.base + path, headers=headers or {}, method=method), timeout=5)

    def post(self, path, value, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["X-Course-Token"] = token
        return self.opener.open(Request(self.base + path, data=json.dumps(value).encode(), headers=headers), timeout=5)

    def test_library_identities_and_timed_assets(self):
        with self.get("/api/library") as response:
            library = json.load(response)
        self.assertFalse(library["archiveControls"])
        course = library["courses"][0]
        self.assertEqual((course["root"], course["folder"]), (0, "Course"))
        self.assertEqual([lesson["number"] for lesson in course["lessons"]], [1, 2])
        self.assertEqual(course["lessons"][0]["video"], "第01节.mp4")
        self.assertTrue(course["lessons"][0]["subtitle"])
        self.assertEqual(course["lessons"][0]["thumbnail"], "第01节.assets/001.jpg")
        with self.get("/media/0/Course/" + quote("第01节.assets/timeline.json")) as response:
            self.assertEqual([page["time"] for page in json.load(response)], [0, 5])
        with self.get("/media/0/Course/" + quote("第01节.vtt")) as response:
            self.assertIn("text/vtt", response.headers["Content-Type"])
            self.assertIn("字幕", response.read().decode("utf-8"))

    def test_browser_seeking_head_and_invalid_range(self):
        path = "/media/0/Course/" + quote("第01节.mp4")
        for header, body, content_range in [("bytes=2-4", b"234", "bytes 2-4/10"),
                                             ("bytes=-3", b"789", "bytes 7-9/10"),
                                             ("bytes=8-", b"89", "bytes 8-9/10")]:
            with self.get(path, {"Range": header}) as response:
                self.assertEqual(response.status, 206)
                self.assertEqual(response.headers["Content-Range"], content_range)
                self.assertEqual(response.read(), body)
        with self.get(path, method="HEAD") as response:
            self.assertEqual(response.headers["Content-Length"], "10")
            self.assertEqual(response.read(), b"")
        with self.assertRaises(HTTPError) as raised:
            self.get(path, {"Range": "bytes=10-"})
        self.assertEqual(raised.exception.code, 416)
        self.assertEqual(raised.exception.headers["Content-Range"], "bytes */10")
        raised.exception.close()

    def test_media_and_host_boundaries(self):
        for path in ("/settings.json", "/media/0/Course/%2e%2e/%2e%2e/settings.json",
                     "/media/0/Course/%2e%2e%5c%2e%2e%5csettings.json", "/media/1/Course/file.mp4"):
            with self.assertRaises(HTTPError) as raised:
                self.get(path)
            self.assertEqual(raised.exception.code, 404)
            raised.exception.close()
        with self.assertRaises(HTTPError) as raised:
            self.get("/api/library", {"Host": "example.com"}, method="HEAD")
        self.assertEqual(raised.exception.code, 403)
        raised.exception.close()

    def test_settings_and_no_download_worker(self):
        with self.get("/api/library") as response:
            token = json.load(response)["token"]
        with self.assertRaises(HTTPError) as raised:
            self.post("/api/settings", {"destination": str(self.media)})
        self.assertEqual(raised.exception.code, 403)
        raised.exception.close()
        empty = self.root / "empty"
        empty.mkdir()
        with self.post("/api/settings", {"destination": str(empty)}, token) as response:
            self.assertTrue(json.load(response)["ok"])
        with self.get("/api/library") as response:
            self.assertEqual(json.load(response)["courses"], [])
        with self.assertRaises(HTTPError) as raised:
            self.post("/api/run", {"command": "download"}, token)
        self.assertEqual(raised.exception.code, 404)
        raised.exception.close()

    def test_preview_prefers_cached_still_without_changing_identity(self):
        still = self.media / "Course" / "第01节.assets" / "preview.jpg"
        still.write_bytes(b"video still")
        with self.get("/api/library") as response:
            course = json.load(response)["courses"][0]
        self.assertEqual(course["folder"], "Course")
        self.assertEqual(course["lessons"][0]["name"], "第01节")
        self.assertEqual(course["lessons"][0]["thumbnail"], "第01节.assets/preview.jpg")
        with self.get("/media/0/Course/" + quote("第01节.assets/preview.jpg")) as response:
            self.assertEqual(response.read(), b"video still")

    def test_export_keeps_playback_and_removes_remote_operations(self):
        runtime = self.root / "runtime"
        runtime.mkdir()
        (runtime / "python.exe").touch()
        destination = self.root / "portable"
        export(destination, runtime_directory=runtime)
        self.assertFalse((destination / "app" / "index.html").exists())
        self.assertEqual(json.loads((destination / "deployment.json").read_text())["version"], player.VERSION)
        ui = destination / "app" / "md3"
        html = (ui / "index.html").read_text(encoding="utf-8") + (ui / "md3.js").read_text(encoding="utf-8")
        for required in ("last_played", "projection_alignment", "originalCues", "lightboxNext", "ended", "requestPictureInPicture"):
            self.assertIn(required, html)
        for absent in ("/api/run", 'id="download"', 'name="password"', "FUDAN_UISPSW", "管理课程", "经典界面"):
            self.assertNotIn(absent, html)

    def test_md3_is_the_only_front_end(self):
        copy_md3(self.root)
        self.assertFalse((self.root / "app" / "index.html").exists())
        for path in ("/md3", "/md3/"):
            with self.get(path) as response:
                self.assertEqual(response.url, self.base + "/")
        with self.get("/") as response:
            self.assertIn("text/html", response.headers["Content-Type"])
            self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])
            self.assertIn("/md3/md3.js", response.read().decode("utf-8"))
        with self.get("/favicon.ico") as response:
            self.assertEqual(response.headers["Content-Type"], "image/svg+xml")
        for name, kind in (("md3.js", "javascript"), ("md3.css", "text/css"), ("theme.js", "javascript")):
            with self.get("/md3/" + name) as response:
                self.assertIn(kind, response.headers["Content-Type"])
                self.assertIn("style-src 'self'", response.headers["Content-Security-Policy"])
        for path in ("/classic/", "/index.html", "/md3/index.js", "/md3/%2e%2e/settings.json", "/md3/../player.py"):
            with self.assertRaises(HTTPError) as raised:
                self.get(path)
            self.assertEqual(raised.exception.code, 404)
            raised.exception.close()

    def test_md3_projection_has_full_width_at_every_breakpoint(self):
        css = (MD3 / "md3.css").read_text(encoding="utf-8")
        # No breakpoint should reserve a separate column for the content list.
        layouts = re.findall(r"\.player-layout\s*\{([^}]+)\}", css)
        columns = [value.replace(" ", "") for rule in layouts
                   for value in re.findall(r"grid-template-columns\s*:\s*([^;]+)", rule)]
        self.assertTrue(columns)
        self.assertTrue(all(value == "minmax(0,1fr)" for value in columns), columns)
        card_rules = re.findall(r"\.side-card\s*\{([^}]+)\}", css)
        self.assertTrue(card_rules)
        self.assertFalse(any(re.search(r"position\s*:\s*sticky", rule) for rule in card_rules))

    def test_md3_page_contract(self):
        html = (MD3 / "index.html").read_text(encoding="utf-8")
        script = (MD3 / "md3.js").read_text(encoding="utf-8")
        assets = html + script + (MD3 / "md3.css").read_text(encoding="utf-8") + (MD3 / "theme.js").read_text(encoding="utf-8")
        # The CSP forbids inline styles and the player works offline.
        self.assertNotRegex(html, r"\sstyle=|<style")
        self.assertNotRegex(assets, r"https?://|@import|url\(")
        ids = set(re.findall(r'id="([^"]+)"', html))
        used = set(re.findall(r"\$\('([A-Za-z]+)'\)", script))
        used |= {p + d for p in ("slide", "lightbox") for d in ("Prev", "Next")}
        used |= {t + s for t in ("cues", "pages", "lessons") for s in ("Tab", "Panel")}
        self.assertFalse(used - ids, "md3.js references missing elements")
        # Same browser storage as the classic page, so progress carries over.
        for key in ("progress/", "duration/", "offset/", "'last_played'", "'playback_speed'",
                    "'autoplay_next'", "'slide_focus'", "'projection_alignment'", "icourse-handout-seek"):
            self.assertIn(key, script)
        self.assertIn("'icourse_theme'", (MD3 / "theme.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
