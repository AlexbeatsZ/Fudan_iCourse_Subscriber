import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import desktop.downloader as downloader


class DownloaderDiagnosticsTests(unittest.TestCase):
    def test_campus_subtitles_require_coverage_and_preserve_existing(self):
        from unittest.mock import Mock
        client = Mock()
        with tempfile.TemporaryDirectory() as directory, patch.object(
            downloader, "_video_duration", return_value=6000
        ):
            video = Path(directory) / "lesson.mp4"
            dest = video.with_suffix(".vtt")
            segments = [dict(start_ms=t, end_ms=t, text="word")
                        for t in range(0, 6000000, 300000)]
            for bad in [None, [], segments[:3], segments[6:], segments[:2] + segments[-2:]]:
                client.get_transcript_segments.return_value = bad
                self.assertFalse(downloader.fill_missing_subtitle(client, "1", video))
                self.assertFalse(dest.exists())
            client.get_transcript_segments.return_value = segments
            self.assertTrue(downloader.fill_missing_subtitle(client, "1", video))
            self.assertEqual(dest.read_text().count("-->"), len(segments))
            dest.write_text("already here")
            self.assertFalse(downloader.fill_missing_subtitle(client, "1", video))
            self.assertEqual(dest.read_text(), "already here")

    def test_review_gate_allows_populated_7001_payload_for_url_lookup(self):
        self.assertTrue(downloader._sub_info_allows_url_lookup({"code": 0, "data": {}}))
        self.assertTrue(downloader._sub_info_allows_url_lookup({
            "code": 7001, "data": {"video_list": {"now": 123}},
        }))
        self.assertFalse(downloader._sub_info_allows_url_lookup({"code": 7001, "data": {}}))
        self.assertFalse(downloader._sub_info_allows_url_lookup({
            "code": 7002, "data": {"video_list": {"now": 123}},
        }))
        self.assertFalse(downloader._sub_info_allows_url_lookup(None))

    def test_not_watchable_remains_deferred_even_after_scheduled_time(self):
        self.assertTrue(downloader._playback_is_pending(
            {"can_watch": False, "replay_open_at": 900}))
        self.assertEqual(downloader._replay_open_at(
            {"can_watch": False, "replay_open_at": 900}), 900)
        self.assertEqual(downloader._replay_open_at(
            {"can_watch": False, "replay_open_at": 2000}), 2000)
        self.assertFalse(downloader._playback_is_pending(
            {"can_watch": True, "replay_open_at": 2000}))
        self.assertIsNone(downloader._replay_open_at({"can_watch": True}))
        self.assertTrue(downloader._playback_is_pending({"can_watch": False}))
        self.assertIsNone(downloader._replay_open_at({"can_watch": False}))

    def test_error_log_records_context_and_redacts_secrets(self):
        with tempfile.TemporaryDirectory() as directory:
            error = RuntimeError(
                "HTTP 403 for https://cdn.example/video.mp4?token=signed-secret "
                "Authorization: Bearer bearer-secret password=hunter2"
            )
            error.response = SimpleNamespace(status_code=403)
            with patch.object(downloader, "RUNTIME", Path(directory)):
                record = downloader._record_download_error(
                    stage="video_download", error=error, course_id="37695",
                    course_title="Quantum chemistry", lesson_number=25,
                    sub_id="718938", lesson_title="2026-11-30 lecture",
                )
            saved = json.loads((Path(directory) / "download-errors.jsonl").read_text(encoding="utf-8"))
            self.assertEqual(saved, record)
            self.assertEqual(saved["http_status"], 403)
            self.assertEqual(saved["course_id"], "37695")
            self.assertEqual(saved["lesson_number"], 25)
            self.assertEqual(saved["stage"], "video_download")
            self.assertIn("https://cdn.example/video.mp4", saved["message"])
            self.assertIn("token=<redacted>", saved["message"])
            for secret in ("signed-secret", "bearer-secret", "hunter2"):
                self.assertNotIn(secret, json.dumps(saved))

    def test_diagnostic_urls_keep_host_and_path_but_redact_signed_query_values(self):
        value = downloader._redact_diagnostic_text(
            "GET https://cdn.example/video/lesson.mp4?part=2&token=signed-secret"
        )
        self.assertIn("https://cdn.example/video/lesson.mp4", value)
        self.assertIn("part=2", value)
        self.assertIn("token=<redacted>", value)
        self.assertNotIn("signed-secret", value)


    def test_download_defers_future_review_gated_lesson_without_error(self):
        class FakeResponse:
            status_code = 200
            def raise_for_status(self):
                pass
            def json(self):
                return {"code": 7001, "data": {"video_list": {"now": 123}}}

        class FakeSession:
            closed = False
            def close(self):
                self.closed = True

        class FakeVPN:
            def __init__(self):
                self.session = FakeSession()
            def get(self, *args, **kwargs):
                return FakeResponse()

        class FakeClient:
            base_url = "https://icourse.example"
            def __init__(self):
                self.vpn = FakeVPN()
                self.video_url_calls = 0
            def check_alive(self):
                return True
            def get_sub_detail(self, course_id, sub_id):
                return {"can_watch": False, "replay_open_at": int(__import__("time").time()) + 3600}
            def get_video_url(self, course_id, sub_id):
                self.video_url_calls += 1
                raise AssertionError("future replay must be deferred before URL extraction")

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runtime = root / "runtime"
            client = FakeClient()
            detail = {
                "title": "Test course",
                "lectures": [{
                    "has_playback": True, "sub_id": "718938",
                    "date": "2026-11-30", "sub_title": "Test lecture",
                }],
            }
            config = {
                "destination": str(root / "destination"),
                "fallback": str(root / "fallback"),
                "courses": ["37695"],
            }
            with patch.object(downloader, "RUNTIME", runtime), \
                 patch.object(downloader, "ensure_network_share"), \
                 patch.object(downloader, "login", return_value=client), \
                 patch.object(downloader, "course_detail_with_retry", return_value=(client, detail)), \
                 patch.object(downloader, "roots", return_value=[root / "destination", root / "fallback"]):
                errors = downloader.download(config)

            self.assertEqual(errors, [])
            self.assertEqual(client.video_url_calls, 0)
            self.assertTrue(client.vpn.session.closed)
            deferred = (runtime / "download-deferred.jsonl").read_text(encoding="utf-8")
            self.assertIn('"status": "not_ready"', deferred)
            self.assertIn('"course_id": "37695"', deferred)
            self.assertFalse((runtime / "download-errors.jsonl").exists())

    def test_deferred_log_records_beijing_release_time(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(downloader, "RUNTIME", Path(directory)):
                record = downloader._record_download_deferred(
                    course_id="37695", course_title="Quantum chemistry",
                    lesson_number=25, sub_id="718938",
                    lesson_title="2026-11-30 lecture", replay_open_at=1796109000,
                )
            saved = json.loads((Path(directory) / "download-deferred.jsonl").read_text(encoding="utf-8"))
            self.assertEqual(saved, record)
            self.assertEqual(saved["status"], "not_ready")
            self.assertEqual(saved["replay_open_at_beijing"], "2026-12-01 15:10:00")


if __name__ == "__main__":
    unittest.main()
