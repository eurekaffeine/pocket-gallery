import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch


OPS = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('receiver', OPS / 'activate-china-dist.py')
receiver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(receiver)


class ChinaReleaseTest(unittest.TestCase):
    def test_activation_and_recovery(self):
        with tempfile.TemporaryDirectory() as temp:
            srv = Path(temp).resolve()
            tip = 'a' * 40
            for name in receiver.SITES:
                with self.subTest(name=name):
                    base = srv / name
                    releases = base / 'releases'
                    old = releases / 'old'
                    old.mkdir(parents=True)
                    (old / 'index.html').write_text('old')
                    current = base / 'current'
                    current.symlink_to(old)
                    marker = {'repository': 'eurekaffeine/' + name, 'commit': 'b' * 40}
                    archive = srv / (name + '.tgz')
                    root = name + '-' + tip
                    with tarfile.open(archive, 'w:gz') as tar:
                        for file, content in [('index.html', 'new'), ('version.json', json.dumps(marker))]:
                            info = tarfile.TarInfo(root + '/' + file)
                            data = content.encode()
                            info.size = len(data)
                            tar.addfile(info, io.BytesIO(data))

                    def download(args, **kwargs):
                        shutil.copyfile(archive, args[args.index('--output') + 1])

                    with patch.object(receiver, 'branch_tip', return_value=tip), patch.object(receiver.subprocess, 'run', side_effect=download):
                        receiver.reconcile(name, True, srv)
                        self.assertEqual(current.resolve(), old)
                        with patch.object(receiver, 'verify_origin', side_effect=ValueError('unhealthy')):
                            with self.assertRaises(ValueError):
                                receiver.reconcile(name, srv=srv)
                            self.assertEqual(current.resolve(), old)
                        with patch.object(receiver, 'verify_origin') as health:
                            receiver.reconcile(name, srv=srv)
                            receiver.reconcile(name, srv=srv)
                            self.assertEqual(health.call_count, 2)
                        active = current.resolve()
                        self.assertEqual(active.name, 'dist-' + tip)
                        journal = base / '.china-dist-pending'
                        journal.write_text(json.dumps({'previous': 'old', 'candidate': active.name}))
                        with patch.object(receiver, 'verify_origin', side_effect=ValueError('unhealthy')):
                            with self.assertRaises(ValueError):
                                receiver.recover_switch(base, releases, receiver.SITES[name], marker['repository'])
                        self.assertEqual(current.resolve(), old)
                        self.assertFalse(journal.exists())
                    with tarfile.open(archive, 'w:gz') as tar:
                        tar.addfile(tarfile.TarInfo(root + '/../escape'))
                    with self.assertRaises(ValueError):
                        receiver.unpack(archive, srv / 'bad', root)

    def test_branch_publication(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            repo = 'eurekaffeine/sapphire-star-codex'
            env = dict(os.environ, GIT_CONFIG_GLOBAL=str(folder / 'gitconfig'), GIT_CONFIG_NOSYSTEM='1',
                       GIT_AUTHOR_NAME='Test', GIT_AUTHOR_EMAIL='test@example.invalid',
                       GIT_COMMITTER_NAME='Test', GIT_COMMITTER_EMAIL='test@example.invalid', GITHUB_REPOSITORY=repo)
            remote = folder / 'remote.git'
            src = folder / 'src'
            src.mkdir()
            dist = folder / 'dist'
            dist.mkdir()

            def run(*args):
                return subprocess.check_output(args, cwd=src, env=env, text=True).strip()

            def publish():
                env['GITHUB_SHA'] = run('git', 'rev-parse', 'HEAD')
                run('bash', OPS / 'publish-china-dist.sh', dist)

            run('git', 'init', '-q', '--bare', remote)
            run('git', 'config', '--global', f'url.{remote.as_uri()}.insteadOf', f'https://github.com/{repo}.git')
            run('git', 'init', '-q', '-b', 'china-version')
            run('git', 'commit', '-qm', 'first', '--allow-empty')
            run('git', 'push', '-q', remote, 'china-version')
            (dist / 'index.html').write_text('site')
            (dist / 'obsolete').touch()
            publish()
            publish()
            run('git', 'commit', '-qm', 'second', '--allow-empty')
            run('git', 'push', '-q', remote, 'china-version')
            (dist / 'obsolete').unlink()
            publish()
            self.assertEqual(run('git', '--git-dir', remote, 'ls-tree', 'china-dist', 'obsolete'), '')
            marker = json.loads(run('git', '--git-dir', remote, 'show', 'china-dist:version.json'))
            self.assertEqual(marker, {'commit': env['GITHUB_SHA'], 'repository': repo})
            run('git', 'checkout', '-q', 'HEAD~1')
            publish()
            self.assertEqual(run('git', '--git-dir', remote, 'rev-list', '--count', 'china-dist'), '2')


if __name__ == '__main__':
    unittest.main()
