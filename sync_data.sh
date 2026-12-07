#!/bin/bash
# Refresh the vendored data/ copy from a committed agentwebindex (bench/collectors/data) sha.
# Usage: ./sync_data.sh <full-40-hex-agentwebindex-sha> [repo-url-or-path] [recorded-url]
#   default repo: https://github.com/hazeydata/agentwebindex.git
#   The repo recorded in data/_upstream/SOURCE is never a local path: for a remote URL it is that URL; for a local clone
#   it is [recorded-url], else $AWI_RECORD_URL, else the canonical https://github.com/hazeydata/agentwebindex.git.
# Fetches the repo into a temp dir, exports data/ + the upstream config files at exactly that sha
# with git archive (no working-tree state involved), and records the resolved sha in data/_upstream/SOURCE.
# Also regenerates tests/data_pin_manifest.json (tools/data_manifest.py). After re-pinning, edit pins.json "data" to the same sha.
# After the vendor copy, strip only .diff.text_diff from each data/prices/*.json (not history/). Every other
# field, including the rest of diff, stays. Formatting matches the upstream files: json.dumps(indent=1,
# ensure_ascii=True), no trailing newline. The field stays in the agentwebindex data repo; the site does not
# vendor it (Lucille 2 pick (a), Dec 1, 2026, 4:54 PM ET). Those site files therefore no longer match the pin
# sha for that one path. Routes are unchanged. data_pin_manifest.json still hashes only latest.json and
# data/_upstream/* (still equal to the pin).
# In addition to Lucille 2's pick (a) text_diff strip: the site does not vendor the held provider's price files or its
# data/prices/index.json entry (tools/strip_held.py, exact id, not a pattern or glob). Lucille 2, Dec 7, 2026, 11:52 AM ET,
# kept this strip on three conditions: (a) exact name only, (b) print what was dropped on every run, including when nothing
# was dropped, (c) a test proves the held provider is stripped and every other provider is untouched. The daily upstream
# snapshot writes the files back into the data repo, which would otherwise fail AC-4 and leave untracked files that build.py
# copies into dist. Routes are unchanged. data_pin_manifest.json still hashes only latest.json and data/_upstream/* (unchanged).
# To lift the hold later, delete the one `python3 tools/strip_held.py` line below (the call after the text_diff strip).
set -euo pipefail
SHA="${1:?usage: $0 <full-40-hex-agentwebindex-sha> [repo-url-or-path]}"
[[ "$SHA" =~ ^[0-9a-f]{40}$ ]] || { echo "sha must be exactly 40 lowercase hex characters (a full commit sha, not a branch, ref or short sha): $SHA" >&2; exit 2; }
CANON="https://github.com/hazeydata/agentwebindex.git"
REPO="${2:-$CANON}"
if [ -n "${3:-}" ]; then RECORD="$3"
elif [ -n "${AWI_RECORD_URL:-}" ]; then RECORD="$AWI_RECORD_URL"
elif [[ "$REPO" == *://* || "$REPO" == git@* ]]; then RECORD="$REPO"
else RECORD="$CANON"; fi
[[ "$RECORD" == *://* || "$RECORD" == git@* ]] || { echo "recorded repo must be a URL, not a path: $RECORD" >&2; exit 2; }
cd "$(dirname "$0")"
T="$(mktemp -d "${TMPDIR:-/tmp}/awi-sync.XXXXXX")"; trap 'rm -rf "$T"' EXIT
git init -q "$T/src"
git -C "$T/src" fetch -q --filter=blob:none "$REPO" '+refs/heads/*:refs/remotes/origin/*'
git -C "$T/src" cat-file -e "$SHA^{commit}" 2>/dev/null || git -C "$T/src" fetch -q "$REPO" "$SHA" 2>/dev/null || true   # e.g. a PR head that is on no branch
FULL="$(git -C "$T/src" rev-parse --verify --quiet "$SHA^{commit}")" && [ "$FULL" = "$SHA" ] || { echo "commit $SHA not found in $REPO" >&2; exit 1; }
mkdir "$T/out"
git -C "$T/src" archive "$FULL" data collectors/providers.json bench/tos_matrix.yaml bench/pricing.yaml | tar -x -C "$T/out"
[ -f "$T/out/data/benchmarks/latest.json" ] || { echo "no data/benchmarks/latest.json at $FULL"; exit 1; }
rm -rf data && mv "$T/out/data" data && rm -rf data/cache   # page-text cache never vendored
mkdir -p data/_upstream
cp "$T/out/collectors/providers.json" "$T/out/bench/tos_matrix.yaml" "$T/out/bench/pricing.yaml" data/_upstream/
printf 'repo %s\nsha %s\n' "$RECORD" "$FULL" > data/_upstream/SOURCE
python3 tools/data_manifest.py "$T/src" "$FULL" tests/data_pin_manifest.json   # AC7: hashes of the upstream bytes at this sha
python3 - "$T" <<'PY'
"""Delete only .diff.text_diff from vendored data/prices/*.json. Leave every other key and every file."""
import json, sys
from pathlib import Path
root = Path("data/prices")
n = 0
for p in sorted(root.glob("*.json")):
    raw = p.read_bytes()
    obj = json.loads(raw)
    if not (isinstance(obj, dict) and isinstance(obj.get("diff"), dict) and "text_diff" in obj["diff"]):
        continue
    del obj["diff"]["text_diff"]
    p.write_bytes(json.dumps(obj, indent=1, ensure_ascii=True).encode())
    n += 1
    print(f"stripped diff.text_diff from {p}")
print(f"stripped diff.text_diff from {n} data/prices/*.json file(s)")
PY
python3 tools/strip_held.py   # Lucille 2, Dec 7, 2026, 11:52 AM ET: lift the hold by deleting this line
echo "synced data/ from $REPO @ $FULL (recorded repo: $RECORD)"
