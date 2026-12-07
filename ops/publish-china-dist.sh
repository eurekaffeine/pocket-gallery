#!/usr/bin/env bash
set -euo pipefail

dist=$(cd "${1:?expected built site directory}" && pwd -P)
sha=${GITHUB_SHA:?expected source commit}
repo=${GITHUB_REPOSITORY:?expected source repository}
[[ "$sha" =~ ^[a-f0-9]{40}$ && "$repo" =~ ^eurekaffeine/(pocket-gallery|sapphire-star-codex)$ ]]
test "$(git rev-parse HEAD)" = "$sha"
test -s "$dist/index.html"
test -z "$(find "$dist" \( -type l -o -name '.git' -o -name '.github' -o -name '.env' -o -name '.env.*' \) -print -quit)"

remote="https://github.com/$repo.git"
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
git -C "$stage" init -q --initial-branch=china-dist
git -C "$stage" remote add origin "$remote"
previous=$(git ls-remote --heads "$remote" refs/heads/china-dist)
if [[ -n "$previous" ]]; then
  git -C "$stage" fetch -q --depth=1 origin refs/heads/china-dist
  git -C "$stage" reset --soft FETCH_HEAD
fi
cp -R "$dist/." "$stage/"
printf '{"commit":"%s","repository":"%s"}\n' "$sha" "$repo" > "$stage/version.json"
git -C "$stage" add --all --force -- .
if git -C "$stage" diff --cached --quiet; then
  echo "China static output already published for $sha"
  exit 0
fi
git -C "$stage" -c user.name=github-actions -c user.email=41898282+github-actions[bot]@users.noreply.github.com commit -qm "Publish China site for $sha"
latest=$(git ls-remote --exit-code "$remote" refs/heads/china-version)
if [[ "${latest%%$'\t'*}" != "$sha" ]]; then
  echo "A newer China revision supersedes $sha"
  exit 0
fi
git -C "$stage" push origin HEAD:refs/heads/china-dist
