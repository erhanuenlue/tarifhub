#!/usr/bin/env bash
# Install every Matt Pocock skill (github.com/mattpocock/skills) into .claude/skills at one pinned
# commit. The skills CLI never runs in the checkout or with the real home:
#   1. the pinned tree is cloned without a checkout and checked from its Git objects
#      (tools/skills/verify_matt_skills.py: no .env* path, no submodule, no stray link, plain and
#      unambiguous skill names), and no skill may land on a project skill or on a folder that
#      skills-lock.json does not record;
#   2. the CLI copies those skills into an empty scratch project, with a scratch home and a
#      minimal environment (no GH_HOST, no GITHUB_*, no Git variables), each name passed as
#      --skill=<name>;
#   3. the verifier checks that result against the pinned objects: every requested skill and
#      nothing else, byte for byte, with its lock entry;
#   4. only then this script copies the verified folders and skills-lock.json into the checkout
#      that holds it, replacing only folders that skills-lock.json records and never one of the
#      project's own skills (verify_matt_skills.PROJECT).
# Run it again with the same commit and nothing changes.
#
# Exit 2: the argument is not a full 40-character commit SHA (no argument: the pin below).
# Exit 3: the pinned tree or a skill in it is refused, or a skill would land on a project skill.
# Exit 4: the checkout that holds this script cannot be found.
# Exit 5: the CLI's result does not match the pinned tree; nothing is copied.
#
#   tools/skills/sync_matt_skills.sh [commit]   then   python3 tools/skills/verify_matt_skills.py [commit]
set -euo pipefail

if [ "$#" -eq 0 ]; then COMMIT=bbadaa631c37af594e5a05c9cefacd9956136b18; else COMMIT="$1"; fi
# The CLI takes only a full SHA as a ref; any other suffix after @ installs from the default
# branch. The digits are listed, not a range: in a UTF-8 locale, bash 3.2 (macOS /bin/bash)
# matches the range a-f against uppercase letters as well.
case "$COMMIT" in
  ''|*[!0123456789abcdef]*) echo "sync: pass the full 40-character commit SHA, not '$COMMIT'" >&2; exit 2 ;;
esac
[ "${#COMMIT}" -eq 40 ] || { echo "sync: pass the full 40-character commit SHA, not '$COMMIT'" >&2; exit 2; }
CLI="skills@1.9.1"
SOURCE="mattpocock/skills@${COMMIT}"
URL="https://github.com/mattpocock/skills.git"

# A Git hook or a wrapper can pass on GIT_DIR, GIT_WORK_TREE, GIT_INDEX_FILE and the other
# repository-local variables; every git call below would act on the repository they name. Git
# lists them, and they go before any of those calls.
local_vars="$(git rev-parse --local-env-vars)"
unset $local_vars  # one name per line, split on purpose

# The checkout that holds this script: the file itself, links resolved, not the folder it is run
# from. An empty answer stops here: macOS /bin/bash 3.2 takes cd "" as success.
script="$(python3 -I -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "${BASH_SOURCE[0]}")" || script=""
here="${script%/*}"
root=""
if [ -n "$script" ]; then root="$(git -C "$here" rev-parse --show-toplevel)" || root=""; fi
if [ -z "$root" ] || [ ! -d "$root" ]; then
  echo "sync: cannot find the Git checkout that holds this script; nothing installed" >&2
  exit 4
fi

scratch="$(mktemp -d)"
trap 'chmod -R u+w "$scratch" 2>/dev/null; rm -r "$scratch"' EXIT
mkdir "$scratch/project" "$scratch/home" "$scratch/tmp"

# Steps 1, 3 and 4, with the verifier's functions; run once before and once after the CLI.
IFS= read -r -d '' STEPS <<'PY' || true
import importlib.util
import json
import os
import shutil
import stat
import sys
from pathlib import Path

step, here, root, clone, commit = sys.argv[1:6]
here, root, clone = Path(here), Path(root), Path(clone)
spec = importlib.util.spec_from_file_location("verify_matt_skills", here / "verify_matt_skills.py")
verify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)

skills, problems = verify.inventory(clone, commit)
if not skills and not problems:
    problems = [f"no skill under skills/ at {commit}"]
base = root / ".claude" / "skills"
lock = root / "skills-lock.json"
recorded = set()
if os.path.lexists(lock):
    if not stat.S_ISREG(os.lstat(lock).st_mode):
        problems.append("skills-lock.json is not a regular file")
    else:
        recorded = set(json.loads(verify.read_regular(lock)).get("skills", {}))
for name in sorted(skills):
    if name in verify.PROJECT:
        problems.append(f"upstream skill '{name}' has the name of a project skill")
    elif os.path.lexists(base / name) and name not in recorded:
        problems.append(
            f"upstream skill '{name}' would replace .claude/skills/{name},"
            " which skills-lock.json does not record"
        )
if problems:
    for problem in problems:
        print(f"sync: {problem}; nothing installed", file=sys.stderr)
    sys.exit(3)
if step == "preflight":
    print("\n".join(sorted(skills)))
    sys.exit(0)

project = Path(sys.argv[6])
if os.path.isdir(project / ".claude" / "skills") and os.path.lexists(project / "skills-lock.json"):
    mismatch = verify.check(project, skills, commit, clone, project=frozenset())
else:
    mismatch = ["no .claude/skills or skills-lock.json written"]
if mismatch:
    for problem in mismatch:
        print(f"sync: the CLI's result: {problem}", file=sys.stderr)
    print("sync: the CLI's result does not match the pinned tree; nothing copied", file=sys.stderr)
    sys.exit(5)
base.mkdir(parents=True, exist_ok=True)
for name in sorted(skills):
    target = base / name
    if os.path.islink(target) or os.path.isfile(target):
        target.unlink()
    elif os.path.isdir(target):
        shutil.rmtree(target)
    shutil.copytree(project / ".claude" / "skills" / name, target, symlinks=True)
if os.path.lexists(lock):
    lock.unlink()
shutil.copyfile(project / "skills-lock.json", lock)
print(f"installed {len(skills)} skills from mattpocock/skills@{commit}")
PY

# Step 1: the pinned tree as Git objects only, so nothing upstream is written as a file.
git clone --no-checkout --quiet "$URL" "$scratch/upstream"
python3 -I -c "$STEPS" preflight "$here" "$root" "$scratch/upstream" "$COMMIT" > "$scratch/names" || exit $?
skill_args=()
while IFS= read -r name; do skill_args+=("--skill=$name"); done < "$scratch/names"

# Step 2: the CLI in the scratch project; a name can never be read as one of its options.
git init --quiet "$scratch/project"
(
  cd "$scratch/project"
  env -i PATH="$PATH" HOME="$scratch/home" TMPDIR="$scratch/tmp" \
    DO_NOT_TRACK=1 DISABLE_TELEMETRY=1 CI=1 \
    npx --yes "$CLI" add "$SOURCE" -a claude-code --copy -y "${skill_args[@]}"
)

# Steps 3 and 4: verify the result, then copy it into the checkout.
python3 -I -c "$STEPS" install "$here" "$root" "$scratch/upstream" "$COMMIT" "$scratch/project" || exit $?
