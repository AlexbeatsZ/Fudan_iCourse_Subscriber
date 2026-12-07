from src.api.icourse import _find_mp4_url
import unittest


class VideoURLExtractionTests(unittest.TestCase):
    def test_finds_preview_url_inside_video_list(self):
        expected = "https://cdn.example/lecture.mp4"
        self.assertEqual(_find_mp4_url({"1": {"preview_url": expected}}), expected)

    def test_finds_playback_url_inside_list_payload(self):
        expected = "https://cdn.example/lecture.mp4?token=temporary"
        self.assertEqual(_find_mp4_url([{"url": expected}]), expected)

    def test_accepts_signed_mp4_with_query_string(self):
        expected = "https://cdn.example/lecture.mp4?expires=123&signature=abc"
        self.assertEqual(_find_mp4_url({"playback": {"url": expected}}), expected)

    def test_ignores_non_mp4_and_empty_payloads(self):
        self.assertIsNone(_find_mp4_url({"url": "https://cdn.example/lecture.m3u8"}))
        self.assertIsNone(_find_mp4_url([]))
        self.assertIsNone(_find_mp4_url(None))


if __name__ == "__main__":
    unittest.main()
