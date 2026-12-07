"""Exercise independent worker behavior, including pause and failure recovery."""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import Mock,patch
from macos import archive
from src.runtime.paths import data_dir

class MacArchiveTests(unittest.TestCase):
    def test_platform_data_directory(self):
        with patch.dict('os.environ',{},clear=True),patch('sys.platform','darwin'):
            self.assertEqual(data_dir(),Path.home()/'Library/Application Support/iCourse')
    def test_worker_command_needs_no_other_host(self):
        for kind in archive.INTERVALS:
            command=archive.command(kind)
            self.assertNotIn('ssh',' '.join(command))
            self.assertNotIn('macos.sync',command)
            self.assertIn('-m',command)
    def test_canvas_webvpn_pagination_stays_in_canvas(self):
        from elearning.client import Client, CanvasError
        from src.api.webvpn import get_vpn_url
        client=Client();client.via_vpn=True
        try:
            original='https://elearning.fudan.edu.cn/api/v1/courses?page=2'
            self.assertEqual(client._url(get_vpn_url(original)),original)
            with self.assertRaises(CanvasError):client._url(get_vpn_url('https://outside.invalid/files'))
        finally:client.close()
    def test_canvas_retries_whole_login_after_network_failure(self):
        import requests
        from elearning.client import Client
        client=Client()
        try:
            with patch.object(client,'_login_once',side_effect=[requests.ConnectionError(),client]) as login,patch('elearning.client.time.sleep'):
                self.assertIs(client.login(),client)
                self.assertEqual(login.call_count,2)
        finally:client.close()
    def test_shutdown_during_active_run_terminates_child(self):
        process=Mock();process.poll.return_value=None
        with tempfile.TemporaryDirectory() as tmp,patch.object(archive,'RUNTIME',Path(tmp)),patch.object(archive,'controls',return_value={}),patch.object(archive.subprocess,'Popen',return_value=process),patch.object(archive.time,'sleep',side_effect=SystemExit(0)):
            with self.assertRaises(SystemExit):archive.run_once('elearning')
            process.terminate.assert_called_once()
            process.wait.assert_called_once_with(timeout=15)
    def test_paused_worker_does_not_spawn(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(archive,'RUNTIME',Path(tmp)),patch.object(archive,'controls',return_value={'paused':True}),patch.object(archive.subprocess,'Popen') as spawn:
            self.assertFalse(archive.run_once('elearning'))
            spawn.assert_not_called()
    def test_exit_failure_is_not_reported_as_success(self):
        process=Mock();process.poll.return_value=1;process.returncode=1
        with tempfile.TemporaryDirectory() as tmp,patch.object(archive,'RUNTIME',Path(tmp)),patch.object(archive,'controls',return_value={}),patch.object(archive.subprocess,'Popen',return_value=process):
            self.assertFalse(archive.run_once('elearning'))
            state=archive.read_json(Path(tmp)/'elearning-status.json',{})
            self.assertEqual(state['phase'],'error')
            self.assertIsNone(state['last_success'])
            self.assertIn('15',state['message'])

if __name__=='__main__':unittest.main()
