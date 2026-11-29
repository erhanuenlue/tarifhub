#!/usr/bin/env bash
# Install every Matt Pocock skill (github.com/mattpocock/skills) into .claude/skills at one pinned
# commit, with the skills CLI that writes skills-lock.json. One method, copies only: no .agents/
# folder, no symlinks; the CLI's telemetry is off. Upstream skills/deprecated/ is left out.
# Run it again with the same commit and nothing changes. It installs nothing when the commit is
# not a full 40-character SHA (exit 2).
#
#   tools/skills/sync_matt_skills.sh [commit]   then   python3 tools/skills/verify_matt_skills.py [commit]
set -euo pipefail

COMMIT="${1:-bbadaa631c37af594e5a05c9cefacd9956136b18}"
# The CLI takes only a full SHA as a ref; any other suffix after @ installs from the default
# branch. The digits are listed, not a range: in a UTF-8 locale, bash 3.2 (macOS /bin/bash)
# matches the range a-f against uppercase letters as well.
case "$COMMIT" in
  ''|*[!0123456789abcdef]*) echo "sync: pass the full 40-character commit SHA, not '$COMMIT'" >&2; exit 2 ;;
esac
[ "${#COMMIT}" -eq 40 ] || { echo "sync: pass the full 40-character commit SHA, not '$COMMIT'" >&2; exit 2; }
CLI="skills@1.9.1"
SOURCE="mattpocock/skills@${COMMIT}"

cd "$(git rev-parse --show-toplevel)"
export DO_NOT_TRACK=1 DISABLE_TELEMETRY=1 CI=1

checkout="$(mktemp -d)"
trap 'rm -r "$checkout"' EXIT
git clone --quiet https://github.com/mattpocock/skills.git "$checkout/skills"
git -C "$checkout/skills" checkout --quiet --detach "$COMMIT"

names=()
while IFS= read -r path; do
  name="$(basename "$(dirname "$path")")"
  names+=("$name")
done < <(git -C "$checkout/skills" ls-tree -r --name-only HEAD skills \
  | grep '/SKILL.md$' | grep -v '^skills/deprecated/')

npx --yes "$CLI" add "$SOURCE" -a claude-code --copy -y --skill "${names[@]}"
echo "installed ${#names[@]} skills from $SOURCE"
