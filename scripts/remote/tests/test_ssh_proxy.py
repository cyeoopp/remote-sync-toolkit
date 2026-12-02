import contextlib
import importlib.util
import io
from pathlib import Path
import plistlib
import shlex
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("ssh_proxy", Path(__file__).resolve().parents[1] / "ssh_proxy.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class TunnelTests(unittest.TestCase):
    def make(self, *args):
        return m.Tunnel(m.parse_args(list(args)))

    def test_default_remote_port(self):
        t = self.make("user@host", "7890")
        self.assertEqual(t.a.remote_port, 7890)
        self.assertIn("127.0.0.1:7890:127.0.0.1:7890", t.forward_command())

    def test_custom_ports(self):
        t = self.make("my-server", "7890", "--remote-port", "17890", "--ssh-port", "2222")
        cmd = t.forward_command()
        self.assertEqual(cmd[cmd.index("-p") + 1], "2222")
        self.assertIn("127.0.0.1:17890:127.0.0.1:7890", cmd)
        self.assertIn("ExitOnForwardFailure=yes", cmd)
        self.assertIn("BatchMode=yes", cmd)

    def test_same_remote_endpoint_has_one_service_identity(self):
        a = self.make("user@host", "7890", "--remote-port", "17890")
        b = self.make("user@host", "7891", "--remote-port", "17890")
        c = self.make("user@other", "7890", "--remote-port", "17890")
        self.assertEqual(a.key, b.key)
        self.assertNotEqual(a.key, c.key)

    def test_reject_unsafe_hosts_and_invalid_ports(self):
        for args in [("-bad", "7890"), ("host;touch", "7890"), ("host name", "7890"),
                     ("host\nname", "7890"), ("host", "0"), ("host", "65536"), ("host", "oops")]:
            with self.subTest(args=args), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    m.parse_args(list(args))

    def test_remote_command_preserves_literal_shell_metacharacters(self):
        t = self.make("user@host", "7890")
        args = ["curl", "https://example.com/?q=';$(touch /tmp/SHOULD_NOT_EXIST);'"]
        self.assertEqual(shlex.split(t.remote_command(args)[-1]), args)

    def test_env_targets_remote_port_and_keeps_localhost_direct(self):
        t = self.make("host", "7890", "--remote-port", "17890", "--proxy-type", "socks5h")
        env = t.proxy_env()
        self.assertEqual(env["HTTPS_PROXY"], "socks5h://127.0.0.1:17890")
        self.assertEqual(env["https_proxy"], env["HTTPS_PROXY"])
        self.assertIn("127.0.0.1", env["NO_PROXY"])

    def test_private_state_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "link"
            p.symlink_to(tmp)
            with self.assertRaises(RuntimeError):
                self.make("host", "7890").private_dir(p)

    def test_status_disconnected_nonzero(self):
        t = self.make("host", "7890")
        with patch.object(t, "check", return_value=False), patch.object(t, "launchctl", return_value=subprocess.CompletedProcess([], 1)), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(t.status(), 1)

    def test_defer_installs_retry_service_without_claiming_connection(self):
        t = self.make("user@host", "7890", "--defer")
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            t.state = base / "state"
            t.install = base / "install"
            t.logs = base / "logs"
            t.agent = base / "agents/test.plist"
            output = io.StringIO()
            def launch(*args):
                return subprocess.CompletedProcess([], 1 if args[0] == "print" else 0, "", "")
            failure = subprocess.CalledProcessError(255, ["ssh"])
            with patch.object(m.sys, "platform", "darwin"), patch.object(t, "check", return_value=False), patch.object(t, "launchctl", side_effect=launch), patch.object(m.socket, "create_connection", return_value=contextlib.nullcontext()), patch.object(m.subprocess, "run", side_effect=failure), contextlib.redirect_stdout(output):
                t.start()
            agent = plistlib.loads(t.agent.read_bytes())
            self.assertTrue(agent["KeepAlive"])
            self.assertTrue((t.install / "ssh_proxy.py").is_file())
            self.assertIn("SSH is currently unavailable", output.getvalue())
            self.assertNotIn("Tunnel running", output.getvalue())

    def test_stop_unloads_own_service_before_stopping_tunnel(self):
        t = self.make("host", "7890")
        with tempfile.TemporaryDirectory() as tmp:
            t.agent = Path(tmp) / "managed.plist"
            t.agent.write_bytes(plistlib.dumps({"Label": t.label}))
            events = []
            with patch.object(m.sys, "platform", "darwin"), patch.object(t, "check", side_effect=lambda: events.append("check") or False), patch.object(t, "launchctl", side_effect=lambda *a: events.append(a[0]) or subprocess.CompletedProcess([], 0)), contextlib.redirect_stdout(io.StringIO()):
                t.stop()
            self.assertEqual(events, ["print", "bootout", "check"])
            self.assertFalse(t.agent.exists())


if __name__ == "__main__":
    unittest.main()
