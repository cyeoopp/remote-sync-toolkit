import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REMOTE = Path(__file__).resolve().parents[1]


class PrivateConfigTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.remote = self.root/'scripts/remote'
        self.remote.mkdir(parents=True)
        for name in ('config.sh','lib.sh','push_to_server.sh','proxy.sh'):
            shutil.copyfile(REMOTE/name, self.remote/name)
        self.env = {k:v for k,v in os.environ.items() if not k.startswith(('REMOTE_','LOCAL_','PROXY_','LAION_','NSD_','OPENIMAGES_'))}

    def source(self):
        return subprocess.run(['bash','-c','source "$1"; printf "%s\\n" "$REMOTE_USER_HOST" "$REMOTE_DIR"',
                               'bash',str(self.remote/'config.sh')],env=self.env,capture_output=True,text=True,timeout=5)

    def test_public_checkout_has_no_actual_remote_default(self):
        result=self.source()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(result.stdout,'\n\n')
        result=subprocess.run(['bash',str(self.remote/'push_to_server.sh')],env=self.env,capture_output=True,text=True,timeout=5)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('Set REMOTE_USER_HOST',result.stderr)

    def test_local_config_loads_and_environment_still_wins(self):
        (self.remote/'config.local.sh').write_text('REMOTE_USER_HOST="${REMOTE_USER_HOST:-local@example.invalid}"\nREMOTE_DIR="${REMOTE_DIR:-/srv/local-project}"\n')
        result=self.source()
        self.assertEqual(result.stdout,'local@example.invalid\n/srv/local-project\n')
        self.env.update(REMOTE_USER_HOST='override@example.invalid',REMOTE_DIR='/srv/override')
        result=self.source()
        self.assertEqual(result.stdout,'override@example.invalid\n/srv/override\n')

    def test_private_config_is_excluded_from_default_sync(self):
        result=subprocess.run(['bash','-c','source "$1"; printf "%s\\n" "${RSYNC_EXCLUDES[@]}"','bash',str(self.remote/'config.sh')],env=self.env,capture_output=True,text=True,timeout=5)
        self.assertIn('--exclude=*.local.sh',result.stdout)
        self.assertIn('--exclude=.env',result.stdout)
        self.assertIn('--exclude=*.key',result.stdout)


if __name__=='__main__':
    unittest.main()
