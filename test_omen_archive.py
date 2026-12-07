"""Recovery and credential boundaries for the local archive worker."""
from pathlib import Path
import json
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from desktop import credential_store, downloader
import replay_library


class LocalArchiveTests(unittest.TestCase):
    def test_local_archive_never_opens_an_smb_session(self):
        with patch('subprocess.run') as process:
            replay_library.ensure_network_share('D:/Videos/Icouse')
            replay_library.ensure_network_share('D:/Documents/Elearning')
        process.assert_not_called()

    @unittest.skipUnless(os.name == 'nt', 'Windows user DPAPI')
    def test_private_credentials_roundtrip_without_global_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'credentials.dpapi'
            before = dict(os.environ)
            credential_store.save_credentials('sample-user', 'sample-password-测试', path)
            encrypted = path.read_text(encoding='ascii')
            self.assertNotIn('sample-user', encrypted)
            self.assertNotIn('sample-password', encrypted)
            self.assertEqual(credential_store.load_credentials(path), {
                'account': 'sample-user', 'password': 'sample-password-测试'})
            self.assertEqual(dict(os.environ), before)

    def test_corrupt_credential_store_fails_without_exposing_its_content(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'credentials.dpapi'
            path.write_text('invalid-encrypted-data', encoding='ascii')
            with patch.object(credential_store, '_secure_string', return_value='not-json-secret'):
                with self.assertRaisesRegex(RuntimeError, '^School credentials could not be decrypted') as error:
                    credential_store.load_credentials(path)
            self.assertNotIn('not-json-secret', str(error.exception))

    def test_interrupted_media_is_preserved_and_reused_on_next_run(self):
        response = SimpleNamespace(raise_for_status=lambda: None, json=lambda: {'code': 0})
        client = SimpleNamespace(
            base_url='https://example.invalid',
            vpn=SimpleNamespace(session=SimpleNamespace(close=lambda: None), get=lambda *a, **k: response),
            check_alive=lambda: True,
            get_video_url=lambda *a: 'https://example.invalid/video.mp4',
            get_ppt_list=lambda *a: [],
        )
        detail = {'title': 'Recovery course', 'lectures': [{
            'has_playback': True, 'sub_id': '1', 'date': '2026-12-07', 'sub_title': 'Lecture'}]}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = {'destination': str(root / 'archive'), 'fallback': str(root / 'staging'), 'courses': ['1']}
            calls = []

            def interrupt(_client, _url, video):
                video.with_suffix('.mp4.part').write_bytes(b'validated-partial')
                video.with_suffix('.mp4.json').write_text(json.dumps({'total': 100, 'complete': False}))
                calls.append(video)
                raise OSError('simulated network interruption')

            def resume(_client, _url, video):
                self.assertEqual(video.with_suffix('.mp4.part').read_bytes(), b'validated-partial')
                video.with_suffix('.mp4.part').replace(video)
                video.with_suffix('.mp4.json').write_text(json.dumps({'total': video.stat().st_size, 'complete': True}))

            with patch.object(downloader, 'RUNTIME', root / 'runtime'), \
                 patch.object(downloader, 'login', return_value=client), \
                 patch.object(downloader, 'course_detail_with_retry', return_value=(client, detail)), \
                 patch.object(downloader.time, 'sleep'), \
                 patch.object(replay_library, 'transfer', return_value=0):
                with patch.object(downloader, 'download_video', side_effect=interrupt):
                    self.assertEqual(len(downloader.download(config)), 1)
                self.assertEqual(len(calls), 5)
                video = calls[-1]
                self.assertTrue(video.with_suffix('.mp4.part').exists())
                self.assertTrue(video.with_suffix('.lesson.json').exists())
                with patch.object(downloader, 'download_video', side_effect=resume):
                    self.assertEqual(downloader.download(config), [])
                self.assertTrue(replay_library.video_complete(video))


if __name__ == '__main__':
    unittest.main()
