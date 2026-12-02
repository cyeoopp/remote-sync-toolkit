#!/usr/bin/env python3
"""Run on a Linux server to configure this user's application proxy."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('port', type=int)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('invalid proxy port')
    if sys.platform != 'linux':
        parser.error('run this script on the Linux server through SSH')
    home = Path.home()
    proxy = 'http://127.0.0.1:%d' % args.port
    backup = home/'.local/state/remote-toolkit'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    backup.mkdir(parents=True, mode=0o700)
    envfile = home/'.config/remote-toolkit/proxy.env'
    envfile.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if envfile.exists():
        shutil.copy2(envfile, backup/'proxy.env')
    variables = {k: proxy for k in ('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','http_proxy','https_proxy','all_proxy')}
    variables.update(NO_PROXY='localhost,127.0.0.1,::1', no_proxy='localhost,127.0.0.1,::1')
    envfile.write_text(''.join('export %s=%s\n' % (k, shlex.quote(v)) for k,v in variables.items()))
    envfile.chmod(0o600)
    bashrc = home/'.bashrc'
    content = bashrc.read_text() if bashrc.exists() else ''
    marker = '# BEGIN remote-toolkit proxy environment'
    if marker not in content:
        if bashrc.exists():
            shutil.copy2(bashrc, backup/'bashrc')
        bashrc.write_text(content.rstrip()+'\n\n'+marker+'\n[ ! -f "$HOME/.config/remote-toolkit/proxy.env" ] || . "$HOME/.config/remote-toolkit/proxy.env"\n# END remote-toolkit proxy environment\n')
    settings = home/'.vscode-server/data/Machine/settings.json'
    previous = settings.read_text() if settings.exists() else '{}\n'
    pattern = r'(?m)^(\s*"http\.proxy"\s*:\s*)"(?:\\.|[^"\\])*"'
    matches = list(re.finditer(pattern, previous))
    if len(matches) == 1:
        updated = re.sub(pattern, lambda m: m.group(1)+json.dumps(proxy), previous)
    else:
        try:
            data = json.loads(previous)
        except ValueError:
            raise RuntimeError('VS Code settings contain comments and no unique proxy key; environment configured, set http.proxy manually to '+proxy)
        if not isinstance(data, dict):
            raise RuntimeError('Expected a JSON object in VS Code settings')
        data['http.proxy'] = proxy
        data['http.proxySupport'] = 'override'
        updated = json.dumps(data, indent=4, ensure_ascii=False)+'\n'
    if updated != previous:
        if settings.exists():
            shutil.copy2(settings, backup/'vscode-settings.json')
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_text(updated)
    print('Server proxy configured:', proxy)
    print('Current terminal: source ~/.config/remote-toolkit/proxy.env')
    print('VS Code: Developer: Reload Window')
    print('Configuration backup:', backup)


if __name__ == '__main__':
    main()
