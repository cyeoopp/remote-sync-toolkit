#!/usr/bin/env python3
"""Expose a laptop proxy on a remote server through a managed SSH tunnel."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shlex
import shutil
import socket
import subprocess
import sys
import time


def port(value):
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("Port must be an integer")
    if not 1 <= number <= 65535:
        raise argparse.ArgumentTypeError("Port must be between 1 and 65535")
    return number


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("host", help="SSH destination: user@host or an SSH config alias")
    p.add_argument("local_port", type=port, help="Proxy port on this computer")
    p.add_argument("--remote-port", type=port, help="Server proxy port; defaults to local port")
    p.add_argument("--ssh-port", type=port, help="SSH port; otherwise use SSH config")
    p.add_argument("--action", choices=("start", "status", "stop", "env", "shell", "run"), default="start")
    p.add_argument("--proxy-type", choices=("http", "socks5h"), default="http")
    p.add_argument("--check-url", help="Optional HTTP(S) URL for end-to-end status verification")
    p.add_argument("--defer", action="store_true", help="Install macOS retry service even when SSH is currently unavailable")
    a = p.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9_@.:%\[\]-]+", a.host) or a.host.startswith("-"):
        p.error("Use a user@host destination or SSH alias, without spaces or shell commands")
    if a.check_url and not re.match(r"^https?://", a.check_url):
        p.error("--check-url must be an HTTP(S) URL")
    a.remote_port = a.remote_port or a.local_port
    return a


class Tunnel:
    def __init__(self, args):
        self.a = args
        # Identify the remote listening endpoint; changing the local target must
        # not accidentally install two services competing for one remote port.
        identity = json.dumps([args.host, args.ssh_port, args.remote_port])
        self.key = hashlib.sha256(identity.encode()).hexdigest()[:16]
        self.label = "com.ssh-proxy." + self.key
        self.domain = "gui/" + str(os.getuid())
        self.service = self.domain + "/" + self.label
        temp = "/private/tmp" if sys.platform == "darwin" else "/tmp"
        self.state = Path(temp) / ("ssh-proxy-" + str(os.getuid()))
        self.control = self.state / (self.key + ".sock")
        self.home = Path.home()
        self.agent = self.home / "Library/LaunchAgents" / (self.label + ".plist")
        self.install = self.home / ".local/share/ssh-proxy" / self.key
        self.logs = self.home / "Library/Logs/SSHProxy" / self.key

    def private_dir(self, directory):
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        if directory.is_symlink() or directory.stat().st_uid != os.getuid():
            raise RuntimeError("Unsafe state directory: " + str(directory))
        directory.chmod(0o700)

    def ssh(self, control=True):
        command = ["/usr/bin/ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
                   "-o", "ServerAliveInterval=20", "-o", "ServerAliveCountMax=3"]
        if self.a.ssh_port:
            command += ["-p", str(self.a.ssh_port)]
        if control:
            command += ["-S", str(self.control)]
        return command

    def forward_command(self):
        return self.ssh() + ["-M", "-NT", "-o", "ControlPersist=no", "-o",
            "ExitOnForwardFailure=yes", "-R",
            "127.0.0.1:%d:127.0.0.1:%d" % (self.a.remote_port, self.a.local_port), self.a.host]

    def remote_command(self, command):
        # OpenSSH sends a single remote-shell string; quote every argument.
        return self.ssh() + [self.a.host, shlex.join(command)]

    def check(self):
        try:
            r = subprocess.run(self.ssh() + ["-O", "check", self.a.host],
                               capture_output=True, text=True, timeout=3)
            return r.returncode == 0
        except subprocess.TimeoutExpired:
            return False

    def launchctl(self, *args):
        return subprocess.run(["/bin/launchctl", *args], capture_output=True, text=True)

    def proxy_env(self):
        url = "%s://127.0.0.1:%d" % (self.a.proxy_type, self.a.remote_port)
        return {"HTTP_PROXY": url, "HTTPS_PROXY": url, "ALL_PROXY": url,
                "http_proxy": url, "https_proxy": url, "all_proxy": url,
                "NO_PROXY": "localhost,127.0.0.1,::1", "no_proxy": "localhost,127.0.0.1,::1"}

    def description(self):
        return "%s:127.0.0.1:%d -> this computer:127.0.0.1:%d" % (
            self.a.host, self.a.remote_port, self.a.local_port)

    def start(self):
        if sys.platform != "darwin":
            raise RuntimeError("Automatic background service currently supports macOS. Use --action run for foreground SSH on Linux.")
        self.private_dir(self.state)
        if self.agent.exists():
            spec = plistlib.loads(self.agent.read_bytes())
            expected = [self.a.host, str(self.a.local_port), "--remote-port", str(self.a.remote_port)]
            arguments = spec.get("ProgramArguments", [])
            if arguments[2:6] != expected:
                raise RuntimeError("This remote endpoint has a different local-port configuration. Stop the existing service before changing it.")
        if self.check():
            print("Tunnel already running: " + self.description())
            return
        with socket.create_connection(("127.0.0.1", self.a.local_port), timeout=3):
            pass
        # Fail clearly for missing credentials/host trust instead of installing
        # an unattended service that can never authenticate.
        ready = True
        try:
            subprocess.run(self.ssh(False) + [self.a.host, "true"], check=True, timeout=20)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            if not self.a.defer:
                raise
            ready = False
        self.private_dir(self.install)
        self.private_dir(self.logs)
        target = self.install / "ssh_proxy.py"
        if Path(__file__).resolve() != target.resolve():
            shutil.copyfile(Path(__file__).resolve(), target)
        target.chmod(0o700)
        command = [sys.executable, str(target), self.a.host, str(self.a.local_port),
                   "--remote-port", str(self.a.remote_port), "--action", "run"]
        if self.a.ssh_port:
            command += ["--ssh-port", str(self.a.ssh_port)]
        spec = dict(Label=self.label, ProgramArguments=command, RunAtLoad=True,
                    KeepAlive=True, ThrottleInterval=30, ProcessType="Background",
                    StandardOutPath=str(self.logs/"stdout.log"),
                    StandardErrorPath=str(self.logs/"stderr.log"))
        self.agent.parent.mkdir(parents=True, exist_ok=True)
        self.agent.write_bytes(plistlib.dumps(spec))
        self.agent.chmod(0o600)
        if self.launchctl("print", self.service).returncode == 0:
            result = self.launchctl("kickstart", self.service)
        else:
            result = self.launchctl("bootstrap", self.domain, str(self.agent))
        if result.returncode:
            raise RuntimeError("Unable to start user service: " + result.stderr.strip())
        if not ready:
            print("Service configured; SSH is currently unavailable: " + self.description())
            print("Automatic retries enabled using existing SSH credentials and host trust.")
            print("Logs: " + str(self.logs))
            return
        for _ in range(30):
            if self.check():
                print("Tunnel running: " + self.description())
                print("Automatic reconnect and login startup enabled.")
                print("Server application proxy: " + self.proxy_env()["HTTPS_PROXY"])
                print("Logs: " + str(self.logs))
                return
            time.sleep(0.5)
        self.launchctl("bootout", self.service)
        self.agent.unlink(missing_ok=True)
        raise RuntimeError("Tunnel did not start; automatic retries disabled. Check " + str(self.logs/"stderr.log"))

    def status(self):
        if not self.check():
            print("Tunnel is not connected: " + self.description())
            if sys.platform == "darwin" and self.launchctl("print", self.service).returncode == 0:
                print("The background service is installed and will retry. Logs: " + str(self.logs))
            return 1
        print("Tunnel connected: " + self.description())
        if self.a.check_url:
            command = ["curl", "--proxy", self.proxy_env()["HTTPS_PROXY"], "--noproxy", "",
                       "--connect-timeout", "5", "--max-time", "20", "--silent", "--show-error",
                       "--output", "/dev/null", "--write-out", "HTTP %{http_code}\\n", self.a.check_url]
            r = subprocess.run(self.remote_command(command), capture_output=True, text=True, timeout=35)
            print(r.stdout.strip())
            if r.returncode:
                print(r.stderr.strip(), file=sys.stderr)
            return r.returncode
        return 0

    def stop(self):
        if sys.platform == "darwin":
            result = self.launchctl("print", self.service)
            if result.returncode == 0:
                result = self.launchctl("bootout", self.service)
                if result.returncode:
                    raise RuntimeError("Unable to stop service: " + result.stderr.strip())
            self.agent.unlink(missing_ok=True)
        if self.check():
            subprocess.run(self.ssh() + ["-O", "exit", self.a.host], check=True)
        print("Tunnel stopped; login startup disabled for this endpoint.")

    def shell(self):
        if not self.check():
            raise RuntimeError("Start the tunnel before opening the proxy-enabled shell")
        assignments = [k + "=" + v for k, v in self.proxy_env().items()]
        command = ["env", *assignments, "bash", "--noprofile", "--norc", "-i"]
        return subprocess.call(self.ssh() + ["-t", self.a.host, shlex.join(command)])


def main(argv=None):
    args = parse_args(argv)
    t = Tunnel(args)
    if args.action == "env":
        for k, v in t.proxy_env().items():
            print("export " + k + "=" + shlex.quote(v))
    elif args.action == "run":
        t.private_dir(t.state)
        os.execv("/usr/bin/ssh", t.forward_command())
    else:
        return getattr(t, args.action)() or 0
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, subprocess.SubprocessError, ValueError) as e:
        print("Error: " + str(e), file=sys.stderr)
        sys.exit(1)
