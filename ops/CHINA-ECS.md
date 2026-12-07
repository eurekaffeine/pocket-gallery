# Publishing the China websites

On a push to `china-version`, GitHub builds the site and publishes the generated
files plus `version.json` to `china-dist`. The marker identifies the source
repository and commit. PR builds have read-only permissions. The publish job
uses the repository’s short-lived `GITHUB_TOKEN` and skips superseded revisions.

The Hangzhou ECS instance hosts both sites. Each site has its own Nginx root at
`/srv/<site>/current` and its own release lock. The receiver reads the public
artifact branch, downloads the resolved commit, validates static files and the
version marker, and switches the symlink. A local HTTPS check uses production
SNI and the loopback address. A failed check restores the previous release.
An interrupted switch is checked on the next invocation. The receiver retains
seven recent artifact releases and preserves the active and preceding releases.

## One-time connection

In ECS → Cloud Assistant, choose the existing `cn-hangzhou` instance. Verify the
agent is healthy and select **deploy** as the execution user. Python 3.8+, Git,
curl, outbound HTTPS to GitHub and codeload.github.com, write access to the two
existing release directories, and the existing local Nginx HTTPS sites are required.

Install the reviewed `ops/activate-china-dist.py` from either repository in
`/home/deploy/.local/bin/activate-china-dist.py` with mode `0700`. The two
repositories ship identical copies. Pin the reviewed source commit and verify
the local and downloaded SHA-256 before installing. For example prepare the
following one-time console command on the Mac, then execute its printed text
in Cloud Assistant as `deploy`:

```bash
sha=$(git rev-parse origin/china-version)
blob=$(git show "$sha:ops/activate-china-dist.py" | shasum -a 256 | cut -d' ' -f1)
repo=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
cat <<EOF
#!/bin/bash
set -euo pipefail
test "\$(id -un)" = deploy
install -d -m 0700 /home/deploy/.local/bin
tmp=\$(mktemp /home/deploy/.local/bin/.receiver.XXXXXXXX)
trap 'rm -f -- "\$tmp"' EXIT
curl -fsSL --retry 2 --max-time 90 'https://raw.githubusercontent.com/$repo/$sha/ops/activate-china-dist.py' -o "\$tmp"
printf '%s  %s\n' '$blob' "\$tmp" | sha256sum -c -
chmod 0700 "\$tmp"
mv -T "\$tmp" /home/deploy/.local/bin/activate-china-dist.py
EOF
```

## Deploy on request

GitHub prepares the artifact on each merge. Activate the requested site through
Cloud Assistant using **Run once now** as **deploy**, with a five-minute timeout.
The personal Codex skill `$deploy-china-sites` checks the source, artifact and live
revisions and prepares a command pinned to the requested release. It can use a
temporary verified receiver on the first run. A preparation-only request ends
with the command file. Keep the invocation ID and verify the public site after
execution. Leave recurrence disabled.

```bash
/home/deploy/.local/bin/activate-china-dist.py pocket-gallery --check
/home/deploy/.local/bin/activate-china-dist.py sapphire-star-codex --check
```

## Verify and roll back

For the corresponding repository, compare `git rev-parse origin/china-version`
with `.commit` from the public marker. Verify the homepage and the changed page.

```bash
curl -fsS "https://www.pocket-gallery.cn/version.json?check=$(date +%s)"
curl -fsS "https://sapphire-star-codex.pocket-gallery.cn/version.json?check=$(date +%s)"
```

To reverse a content change, revert it on `china-version` and publish the new
revision through the same workflow, then request its activation. For immediate
manual rollback, acquire the site's `deploy.lock` and atomically repoint `current`
to the previously reported release. Verify its public marker and changed page.

Alibaba Cloud documents [running commands as a regular user](https://www.alibabacloud.com/help/en/ecs/user-guide/run-cloud-assistant-commands-as-a-regular-user),
[running a command once](https://www.alibabacloud.com/help/en/ecs/user-guide/run-a-command),
and [invocation results](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinvocationresults).
