import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

REMOTE = Path(__file__).resolve().parents[1]


class ProxyEntryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='proxy entry ')
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.capture = base / 'arguments.json'
        interpreter = base / 'python capture'
        interpreter.write_text('''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
Path(os.environ['PROXY_TEST_CAPTURE']).write_text(json.dumps(sys.argv[1:]))
''')
        interpreter.chmod(0o700)
        self.env = os.environ.copy()
        self.env.update(LOCAL_PYTHON_BIN=str(interpreter), REMOTE_USER_HOST='configured@server',
                        PROXY_LOCAL_PORT='7890', PROXY_REMOTE_PORT='', PROXY_SSH_PORT='',
                        PROXY_TYPE='http', PROXY_TEST_CAPTURE=str(self.capture))

    def invoke(self, *args):
        return subprocess.run(['bash', str(REMOTE/'proxy.sh'), *args], env=self.env,
                              capture_output=True, text=True, timeout=5)

    def options(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('entry_test_proxy', REMOTE/'ssh_proxy.py')
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        arguments = json.loads(self.capture.read_text())
        self.assertEqual(Path(arguments[0]), REMOTE/'ssh_proxy.py')
        return m.parse_args(arguments[1:])

    def test_shared_configuration_used_without_positionals(self):
        self.env.update(PROXY_REMOTE_PORT='17890', PROXY_SSH_PORT='2222', PROXY_TYPE='socks5h')
        result = self.invoke('env')
        self.assertEqual(result.returncode, 0, result.stderr)
        args = self.options()
        self.assertEqual((args.host, args.local_port, args.remote_port, args.ssh_port, args.proxy_type),
                         ('configured@server', 7890, 17890, 2222, 'socks5h'))
        self.assertEqual(args.action, 'env')

    def test_explicit_arguments_override_configuration(self):
        self.env.update(PROXY_REMOTE_PORT='17890', PROXY_SSH_PORT='2222')
        result = self.invoke('status', 'explicit@other', '7891', '--remote-port', '27890',
                             '--ssh-port', '2200', '--check-url', 'https://example.com/')
        self.assertEqual(result.returncode, 0, result.stderr)
        args = self.options()
        self.assertEqual((args.host, args.local_port, args.remote_port, args.ssh_port),
                         ('explicit@other', 7891, 27890, 2200))
        self.assertEqual(args.check_url, 'https://example.com/')

    def test_help_and_bad_action_do_not_start_python_or_ssh(self):
        result = self.invoke('--help')
        self.assertEqual(result.returncode, 0)
        self.assertIn('Usage:', result.stdout)
        result = self.invoke('unrecognized')
        self.assertEqual(result.returncode, 2)
        self.assertFalse(self.capture.exists())

    def test_ssh_destination_is_not_evaluated_as_shell(self):
        marker = Path(self.temp.name)/'MUST_NOT_EXIST'
        destination = 'host; touch ' + str(marker)
        result = self.invoke('env', destination, '7890')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(self.capture.read_text())[1], destination)
        self.assertFalse(marker.exists())


if __name__ == '__main__':
    unittest.main()
