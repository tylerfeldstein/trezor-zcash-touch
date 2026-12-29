#!/usr/bin/env bash
# Bring updates of Trezor's firmware into this repository.
#   zcash-touch/tools/update-from-trezor.sh                 is there a new release, and would it conflict?
#   zcash-touch/tools/update-from-trezor.sh check main      the same for unreleased code
#   zcash-touch/tools/update-from-trezor.sh merge [tag]     merge the release on a new branch
# Never pushes anything and never touches the main branch. See docs/05-maintenance/02-upstream.md.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
url=https://github.com/trezor/trezor-firmware.git
ours=main
action="${1:-check}"; target="${2:-}"
git() { command git -C "$root" "$@"; }
die() { echo "$*" >&2; exit 1; }
case "$action" in check | merge) ;; *) die "usage: $0 [check|merge] [core/vX.Y.Z|main]" ;; esac

# a fresh clone does not know Trezor's repository yet
if ! git remote get-url upstream >/dev/null 2>&1; then
  git remote add -t main upstream "$url"
  git remote set-url --push upstream DISABLED
fi
[ "$(git config remote.upstream.url)" = "$url" ] || die "upstream is not $url"

# nor Trezor's version tags
if ! git describe --tags --match 'core/v*' --abbrev=0 "$ours" >/dev/null 2>&1; then
  git fetch --quiet --no-tags --recurse-submodules=no upstream 'refs/tags/core/v*:refs/tags/core/v*'
fi
base=$(git describe --tags --match 'core/v*' --abbrev=0 "$ours")
latest=$(git ls-remote --tags --refs upstream 'core/v*' | sed 's|.*refs/tags/||' |
  grep -E '^core/v[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -1)
[ -n "$latest" ] || die "found no releases"
echo "ours is based on $base, latest release is $latest"
target="${target:-$latest}"

if [ "$target" = main ]; then
  [ "$action" = check ] || die "merge releases only, main is unfinished code"
  git fetch --quiet --no-tags upstream main
  commit=$(git rev-parse FETCH_HEAD)
else
  # fails if a tag we already have was changed
  git fetch --quiet --no-tags upstream "refs/tags/$target:refs/tags/$target"
  commit=$(git rev-parse "$target^{commit}")
fi
if git merge-base --is-ancestor "$commit" "$ours"; then echo "OK: nothing to update"; exit 0; fi

fork=$(git merge-base "$ours" "$commit")
# Trezor's releases can conflict with each other, in files that we never changed. There
# Trezor's new version is right.
changed_by_us() { ! git diff --quiet "$base" "$ours" -- "$1"; }
# Files that we removed stay removed.
removed_by_us() { ! git cat-file -e "$ours:$1" 2>/dev/null && git cat-file -e "$base:$1" 2>/dev/null; }
echo "$(git rev-list --count "$fork..$commit") new commits in $target"
echo; echo "Changes to look at closely:"
git diff --stat=100 "$fork" "$commit" -- core/src/apps/zcash core/src/apps/bitcoin \
  core/embed/projects/bootloader core/embed/sec common/protob/messages-zcash.proto | tail -25
mentions() { git grep -liE 'orchard|ironwood' "$1" -- core/src/apps core/embed/rust common/protob | sed 's/^[^:]*://' | sort; }
new=$(comm -13 <(mentions "$fork") <(mentions "$commit"))
if [ -n "$new" ]; then
  echo; echo "NOTE: Trezor added files about Orchard or Ironwood. Compare them with ours first:"; echo "$new" | sed 's/^/  /'
fi

if [ "$action" = check ]; then
  echo
  if result=$(git merge-tree --write-tree --name-only --no-messages "$ours" "$commit"); then
    echo "OK: would merge without conflicts"
  else
    [ $? = 1 ] || die "could not try the merge"
    echo "Conflicts to resolve by hand or by regenerating the file:"
    skipped=0
    while read -r file; do
      if removed_by_us "$file"; then continue; fi
      if changed_by_us "$file"; then echo "  $file"; else skipped=$((skipped + 1)); fi
    done < <(echo "$result" | tail -n +2)
    echo "($skipped more in files we never changed, merge takes Trezor's version)"
  fi
  exit 0
fi

# Our copy may lack the content of Trezor's files. Get all of it now, since a merge that
# loads files on demand also asks Trezor for the merged ones, and fails.
missing=$(git ls-tree -r "$commit" | awk '$2 == "blob" { print $3 }' | sort -u |
  GIT_NO_LAZY_FETCH=1 command git -C "$root" cat-file --batch-check | awk '$2 == "missing" { print $1 }')
if [ -n "$missing" ]; then
  echo "$missing" | git -c fetch.negotiationAlgorithm=noop fetch --quiet --no-tags --no-write-fetch-head \
    --recurse-submodules=no --filter=blob:none --stdin upstream
fi

[ -z "$(git status --porcelain)" ] || die "commit or remove your changes first"
branch="update/${target#core/}"
git switch --quiet --create "$branch" "$ours"
undo="git merge --abort; git switch $ours && git branch -D $branch"
output=$(git merge --no-commit --no-ff -m "Merge Trezor firmware $target" "$commit" 2>&1) || true
if ! git rev-parse -q --verify MERGE_HEAD >/dev/null; then
  echo "$output" | tail -20; die "The merge did not start. You are on branch $branch"
fi
while read -r file; do
  if removed_by_us "$file"; then git rm -q "$file"; continue; fi
  changed_by_us "$file" && continue
  if git cat-file -e "$commit:$file" 2>/dev/null; then git checkout "$commit" -- "$file"; else git rm -q --cached "$file"; rm -f "$root/${file:?}"; fi
done < <(git diff --name-only --diff-filter=U)
# Trezor's automation would only fail here, so new parts of it stay out as well
git rm -rqf --ignore-unmatch .github/workflows .github/actions .github/ISSUE_TEMPLATE
left=$(git diff --name-only --diff-filter=U)
if [ -n "$left" ]; then
  echo; echo "On branch $branch, resolve these files, then run: git commit"
  echo "$left" | sed 's/^/  /'
  echo "To give up: $undo"
else
  git commit --quiet --no-edit
  echo "OK: merged on branch $branch"
fi
echo "Continue with step 3 of zcash-touch/docs/05-maintenance/02-upstream.md"
