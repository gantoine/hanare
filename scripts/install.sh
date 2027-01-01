#!/bin/bash
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
profile="${1:-}"

if [[ -z "$profile" || ! -f "$profile/prefs.js" ]]; then
  echo "Usage: $0 <Firefox profile folder>" >&2
  echo "Find yours in about:profiles, under Root Directory." >&2
  exit 1
fi

# Programs Firefox starts, such as adb, can keep the lock file open after it quits.
holders="$(lsof -Fc -- "$profile/.parentlock" 2>/dev/null || true)"
if grep -qi '^cfirefox' <<<"$holders"; then
  echo "Quit Firefox first, then run this again." >&2
  exit 1
fi

profile="$(cd "$profile" && pwd)"
stamp="$(date +%Y%m%d-%H%M%S)"
cd "$root/profile"
find . -type f -name '*.js' -o -type f -name '*.css' | sed 's|^\./||' | while read -r file; do
  mkdir -p "$(dirname "$profile/$file")"
  if [[ -f "$profile/$file" ]] && ! cmp -s "$root/profile/$file" "$profile/$file"; then
    cp "$profile/$file" "$profile/$file.backup-$stamp"
    echo "Backed up $file to $file.backup-$stamp"
  fi
  cp "$root/profile/$file" "$profile/$file"
done

echo "Installed the settings and CSS in $profile"
