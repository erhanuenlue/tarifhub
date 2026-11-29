#!/usr/bin/env bash
# Install every Matt Pocock skill (github.com/mattpocock/skills) into .claude/skills at one pinned
# commit, with the skills CLI that writes skills-lock.json. One method, copies only: no .agents/
# folder, no symlinks; the CLI's telemetry is off. Upstream skills/deprecated/ is left out.
# Run it again with the same commit and nothing changes. It installs into the checkout that
# holds it, wherever it is run from and whatever repository inherited Git variables name, and
# installs nothing when the commit is not a full 40-character SHA (exit 2), when an upstream
# skill would install under the name of a project skill or its name cannot be read as the CLI
# reads it (exit 3), or when that checkout cannot be found (exit 4).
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

# A Git hook or a wrapper can pass on GIT_DIR, GIT_WORK_TREE, GIT_INDEX_FILE and the other
# repository-local variables; every git call below, and the CLI's, would act on the repository
# they name. Git lists them, and they go before any of those calls.
local_vars="$(git rev-parse --local-env-vars)"
unset $local_vars  # one name per line, split on purpose

# The checkout that holds this script, not the one it is run from. An empty answer stops here:
# macOS /bin/bash 3.2 takes cd "" as success and would stay in the current folder.
here="$(cd -P "$(dirname "${BASH_SOURCE[0]}")" && pwd)" || here=""
root=""
if [ -n "$here" ]; then root="$(git -C "$here" rev-parse --show-toplevel)" || root=""; fi
if [ -z "$root" ] || [ ! -d "$root" ]; then
  echo "sync: cannot find the Git checkout that holds this script; nothing installed" >&2
  exit 4
fi
cd "$root"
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

# A folder here that skills-lock.json does not record is a project skill: stop before the CLI
# replaces it. The CLI installs a skill under its frontmatter name, sanitized (sanitizeName in
# skills@1.9.1), not under its folder name, and its --skill filter matches names loosely, so
# the destination of every SKILL.md upstream is checked. A name that is not one plain "name:"
# line stops the sync too: YAML could read it otherwise than this check does.
python3 -I - "$checkout/skills" <<'PY' || exit 3
import json
import os
import re
import sys

FRONTMATTER = re.compile(r"\ufeff?---\r?\n([\s\S]*?)\r?\n---")  # as the CLI finds it
KEY = re.compile(r"([A-Za-z0-9_][A-Za-z0-9_.-]*)[ \t]*:(?:[ \t]|$)")
NAME = re.compile(r"name[ \t]*:[ \t]+([A-Za-z0-9][A-Za-z0-9 ._-]*?)[ \t]*")


def sanitize(name):
    """The folder name skills@1.9.1 installs a skill under (its sanitizeName)."""
    name = re.sub(r"[^a-z0-9._]+", "-", name.lower())
    return re.sub(r"\A[.-]+|[.-]+\Z", "", name)[:255] or "unnamed-skill"


def destination(text):
    """Where a SKILL.md installs: None when the CLI skips it, "" when not read here."""
    frontmatter = FRONTMATTER.match(text)
    if not frontmatter:
        return None
    key, names = None, []
    for line in re.split(r"\r\n|\r|\n", frontmatter.group(1)):
        if not line.strip(" \t") or line.lstrip(" \t").startswith("#"):
            continue
        if line[0] in " \t":  # belongs to the key above; a first line or a name may not have it
            if key in (None, "name"):
                return ""
            continue
        keyed = KEY.match(line)
        if not keyed:
            return ""
        key = keyed.group(1)
        if key == "name":
            names.append(line)
    if not names:
        return None
    plain = NAME.fullmatch(names[0]) if len(names) == 1 else None
    return sanitize(plain.group(1)) if plain else ""


upstream = sys.argv[1]
recorded = set()
if os.path.exists("skills-lock.json"):
    with open("skills-lock.json", encoding="utf-8") as lock:
        recorded = {sanitize(name) for name in json.load(lock)["skills"]}
problems = []
for folder, subfolders, files in os.walk(upstream):
    subfolders[:] = sorted(sub for sub in subfolders if sub != ".git")
    for file in sorted(files):
        if file.lower() != "skill.md":
            continue
        rel = os.path.relpath(os.path.join(folder, file), upstream)
        with open(os.path.join(folder, file), encoding="utf-8", errors="replace") as skill:
            name = destination(skill.read())
        if name == "":
            problems.append(
                f"sync: cannot read the name in {rel} as the skills CLI does; nothing installed"
            )
        elif name and name not in recorded and os.path.lexists(f".claude/skills/{name}"):
            problems.append(
                f"sync: upstream skill '{name}' has the name of a project skill;"
                f" nothing installed ({rel})"
            )
for problem in problems:
    print(problem, file=sys.stderr)
sys.exit(3 if problems else 0)
PY

npx --yes "$CLI" add "$SOURCE" -a claude-code --copy -y --skill "${names[@]}"
echo "installed ${#names[@]} skills from $SOURCE"
