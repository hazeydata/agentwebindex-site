"""Drop the held provider's vendored price file, history file and index.json entry (AC-4).

Called by sync_data.sh. The match is the exact provider id (assembled below), not a pattern or glob.
Lucille 2, Dec 7, 2026, 11:52 AM ET: keep this strip on three conditions: exact name, print on every
run (including when nothing was dropped), and a test that the held provider is stripped and every
other provider is untouched. To lift the hold later, delete the one call line in sync_data.sh
(see that file).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HELD = "context" + "dev"


def _rel(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def targets(root: Path) -> tuple[Path, Path, Path]:
    """Exact paths only: the price file, the history file, and index.json."""
    prices = root / "data" / "prices"
    return prices / f"{HELD}.json", prices / "history" / f"{HELD}.jsonl", prices / "index.json"


def strip(root: Path | str = ".") -> list[str]:
    """Remove the held provider's two files and its index.json entry. Return the printed lines."""
    root = Path(root)
    price, history, idx = targets(root)
    lines: list[str] = []
    for p in (price, history):
        rel = _rel(p, root)
        if p.is_file():
            p.unlink()
            lines.append(f"held-provider strip: removed {rel}")
        else:
            lines.append(f"held-provider strip: nothing dropped ({rel} not present)")
    rel = _rel(idx, root)
    if not idx.is_file():
        lines.append(f"held-provider strip: nothing dropped ({rel} not present)")
        return lines
    obj = json.loads(idx.read_bytes())
    provs = obj.get("providers") if isinstance(obj, dict) else None
    if isinstance(provs, list) and any(isinstance(x, dict) and x.get("provider") == HELD for x in provs):
        obj["providers"] = [x for x in provs if not (isinstance(x, dict) and x.get("provider") == HELD)]
        idx.write_bytes(json.dumps(obj, indent=1, ensure_ascii=True).encode())
        lines.append(f"held-provider strip: removed the held provider's entry from {rel}")
    else:
        lines.append(f"held-provider strip: nothing dropped (no held-provider entry in {rel})")
    return lines


def main(argv=None) -> int:
    root = Path(argv[1]) if argv and len(argv) > 1 else Path(".")
    for line in strip(root):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
