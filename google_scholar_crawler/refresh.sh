#!/bin/bash
# Fetch public citation counts from this machine when the hosted job is blocked.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
repo="${CITATION_REPOSITORY:-$(git -C "$here" remote get-url origin)}"
python="${PYTHON:-$here/.venv/bin/python}"
if [[ ! -x "$python" ]]; then
    python=python3
fi
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cd "$work"
export GIT_TERMINAL_PROMPT=0
export GIT_SSH_COMMAND="ssh -o BatchMode=yes -o ConnectTimeout=15"
git clone --quiet --depth 1 --single-branch --branch google-scholar-stats "$repo" results

"$python" "$here/main.py" --if-needed

cd results
git add -- gs_data.json gs_data_shieldsio.json
if git diff --cached --quiet; then
    exit 0
fi
git commit --quiet -m "Refresh Google Scholar citations"
git push origin HEAD:google-scholar-stats
