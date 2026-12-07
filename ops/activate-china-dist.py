#!/usr/bin/env python3
"""Reconcile one existing Nginx site with its public GitHub china-dist branch."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile


SITES = {
    "pocket-gallery": "www.pocket-gallery.cn",
    "sapphire-star-codex": "sapphire-star-codex.pocket-gallery.cn",
}
BRANCH = "refs/heads/china-dist"


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def branch_tip(repo):
    result = output("git", "-c", "http.lowSpeedLimit=1024", "-c", "http.lowSpeedTime=20",
                    "ls-remote", "--exit-code", "https://github.com/" + repo + ".git", BRANCH)
    commit, ref = result.split()
    if ref != BRANCH or not re.fullmatch("[a-f0-9]{40}", commit):
        raise ValueError("Unexpected distribution branch response")
    return commit


def unpack(archive, site, root):
    total = 0
    seen = set()
    with tarfile.open(archive, "r:gz") as bundle:
        for member in bundle:
            parts = member.name.rstrip("/").split("/")
            if parts[0] != root or any(part in ("", ".", "..", ".git", ".github") for part in parts):
                raise ValueError("Unexpected archive path")
            if not (member.isdir() or member.isfile()) or (len(parts) == 1 and not member.isdir()):
                raise ValueError("Expected regular static files and directories")
            target = site.joinpath(*parts[1:])
            if target in seen or len(seen) >= 50000:
                raise ValueError("Invalid archive contents")
            seen.add(target)
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            total += member.size
            if total > 256 * 1024 * 1024:
                raise ValueError("Static site exceeds extraction limit")
            target.parent.mkdir(parents=True, exist_ok=True)
            with bundle.extractfile(member) as source, target.open("xb") as dest:
                shutil.copyfileobj(source, dest)


def read_version(path, repo):
    marker = json.loads((path / "version.json").read_text())
    if marker.get("repository") != repo or not re.fullmatch("[0-9a-f]{40}", marker.get("commit", "")):
        raise ValueError("Release marker does not identify the expected repository and commit")
    if (path / "index.html").stat().st_size == 0:
        raise ValueError("Empty homepage")
    return marker


def verify_origin(host, marker):
    def fetch(route):
        return output("curl", "--noproxy", "*", "--fail", "--silent", "--show-error", "--max-time", "15",
                      "--resolve", f"{host}:443:127.0.0.1", f"https://{host}/{route}")
    if json.loads(fetch("version.json")) != marker or not fetch(""):
        raise ValueError("Nginx did not serve the expected release")


def switch(base, target, work):
    link = work / "next"
    link.symlink_to(target)
    os.replace(link, base / "current")


def recover_switch(base, releases, host, repo):
    journal = base / ".china-dist-pending"
    if not journal.exists():
        return
    state = json.loads(journal.read_text())
    previous = (releases / state["previous"]).resolve(strict=True)
    candidate = (releases / state["candidate"]).resolve(strict=True)
    if previous.parent != releases or candidate.parent != releases:
        raise ValueError("Unexpected recovery paths")
    active = (base / "current").resolve(strict=True)
    if active == candidate:
        try:
            verify_origin(host, read_version(candidate, repo))
        except BaseException:
            with tempfile.TemporaryDirectory(dir=base) as temporary:
                switch(base, previous, Path(temporary))
            journal.unlink()
            raise
    elif active != previous:
        raise RuntimeError("The active release changed outside this deployment")
    journal.unlink()


def reconcile(name, check_only=False, srv=Path("/srv")):
    repo = "eurekaffeine/" + name
    base = srv / name
    releases = (base / "releases").resolve(strict=True)
    host = SITES[name]
    with (base / "deploy.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not check_only:
            recover_switch(base, releases, host, repo)
        current = base / "current"
        previous = current.resolve(strict=True)
        if not current.is_symlink() or previous.parent != releases or not (previous / "index.html").is_file():
            raise ValueError("Expected an existing release symlink for " + name)
        tip = branch_tip(repo)
        release = releases / ("dist-" + tip)
        if previous == release:
            verify_origin(host, read_version(release, repo))
            print(f"{name} already serves {tip}")
            return
        with tempfile.TemporaryDirectory(prefix=".incoming-", dir=releases) as temporary:
            work = Path(temporary)
            site = work / "site"
            if not release.exists():
                archive = work / "site.tar.gz"
                subprocess.run(["curl", "--fail", "--silent", "--show-error", "--location", "--proto", "=https",
                                "--proto-redir", "=https", "--max-time", "90", "--retry", "1", "--max-filesize", "134217728",
                                "--output", str(archive), f"https://codeload.github.com/{repo}/tar.gz/{tip}"], check=True)
                site.mkdir(mode=0o755)
                unpack(archive, site, name + "-" + tip)
                marker = read_version(site, repo)
            else:
                if release.is_symlink():
                    raise ValueError("Unexpected release symlink")
                marker = read_version(release, repo)
            if check_only:
                print(f"Verified {name} artifact {tip} for source {marker['commit']}")
                return
            if branch_tip(repo) != tip:
                raise RuntimeError("A newer distribution is available. Retry this deployment.")
            if site.exists():
                site.rename(release)
            state = work / "pending"
            state.write_text(json.dumps({"previous": previous.name, "candidate": release.name}))
            os.replace(state, base / ".china-dist-pending")
            switch(base, release, work)
            recover_switch(base, releases, host, repo)
            print(f"Activated {name} source {marker['commit']}, previous release {previous.name}")
            retained = sorted((path for path in releases.glob("dist-*") if re.fullmatch(r"dist-[0-9a-f]{40}", path.name)
                               and stat.S_ISDIR(path.lstat().st_mode)), key=lambda path: path.stat().st_mtime, reverse=True)
            for old in retained[7:]:
                if old not in (release, previous):
                    shutil.rmtree(old)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", choices=SITES)
    parser.add_argument("--check", action="store_true", help="validate the download without switching current")
    options = parser.parse_args()
    os.umask(0o022)
    os.environ["GIT_TERMINAL_PROMPT"] = "0"
    reconcile(options.site, options.check)
