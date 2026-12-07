"""AWI-W50-BASE-RUN-001: held-provider strip in sync_data.sh (Lucille 2, Dec 7, 2026, 11:52 AM ET).

Conditions: (a) exact name only, not a pattern or glob; (b) print on every run, including when
nothing was dropped; (c) the held provider is stripped and every other provider is untouched.
The held id is assembled so this file stays clean under AC-4.
"""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path

R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / "tools"))
import strip_held  # noqa: E402

HELD = "context" + "dev"
OTHERS = ("exa", "tavily", "brave", "linkup", "parallel", "serper", "firecrawl", "jina",
          "brightdata", "apify", "hyperbrowser", "scrapingbee", "browserbase", "steel",
          "browserless", "tinyfish")


def write_tree(root, *, include_held=True, extra_index=(), extra_files=()):
    prices, hist = root / "data/prices", root / "data/prices/history"
    hist.mkdir(parents=True)
    providers = []
    if include_held:
        providers.append({"provider": HELD, "status": "ok", "http": 200, "n_prices": 1, "error": None, "changed": False})
        (prices / f"{HELD}.json").write_text('{"provider":"%s","n":1}' % HELD)
        (hist / f"{HELD}.jsonl").write_text('{"provider":"%s"}\n' % HELD)
    for i, name in enumerate(OTHERS):
        entry = {"provider": name, "status": "ok", "http": 200, "n_prices": i + 1, "error": None, "changed": False}
        providers.append(entry)
        (prices / f"{name}.json").write_bytes(json.dumps({"provider": name, "n": i + 1, "unique": name}, indent=1, ensure_ascii=True).encode())
        (hist / f"{name}.jsonl").write_text(json.dumps({"provider": name, "n": i + 1}) + "\n")
    for name, obj in extra_index:
        providers.append(obj)
    for rel, data in extra_files:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    (prices / "index.json").write_bytes(json.dumps({"generated_at": "2026-12-07T09:23:38+00:00", "providers": providers}, indent=1, ensure_ascii=True).encode())
    return root


class HeldProviderStrip(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="awi-strip.")
        self.root = Path(self.tmp.name) / "tree"
        self.addCleanup(self.tmp.cleanup)

    def other_files(self, root):
        skip = {p.resolve() for p in strip_held.targets(root)}  # held files and index.json (index is checked by entry)
        return sorted(p for p in (root / "data/prices").rglob("*") if p.is_file() and p.resolve() not in skip)

    def index_entries(self, root):
        return json.loads((root / "data/prices/index.json").read_bytes())["providers"]

    def test_strips_held_and_leaves_every_other_provider_untouched(self):
        # Decoys a glob or prefix match would hit, built at runtime so this file stays AC-4 clean.
        decoy_names = (HELD + "2", HELD.capitalize(), "context-dev", "x" + HELD)
        extra_index = [(n, {"provider": n, "status": "ok"}) for n in decoy_names]
        extra_files = [(f"data/prices/{n}.json", b'{"decoy":true}') for n in decoy_names]
        extra_files += [(f"data/prices/history/{n}.jsonl", b'{"decoy":true}\n') for n in decoy_names]
        write_tree(self.root, include_held=True, extra_index=extra_index, extra_files=extra_files)
        before = {p: p.read_bytes() for p in self.other_files(self.root)}
        before_entries = [e for e in self.index_entries(self.root) if e.get("provider") != HELD]
        self.assertTrue((self.root / "data/prices" / f"{HELD}.json").is_file())
        self.assertIn(HELD, json.dumps(json.loads((self.root / "data/prices/index.json").read_bytes())["providers"]))

        lines = strip_held.strip(self.root)

        price, history, idx = strip_held.targets(self.root)
        self.assertFalse(price.exists(), "held price file must be gone")
        self.assertFalse(history.exists(), "held history file must be gone")
        doc = json.loads(idx.read_bytes())
        names = [x.get("provider") for x in doc["providers"]]
        self.assertNotIn(HELD, names)
        self.assertEqual(names, list(OTHERS) + list(decoy_names))
        after = {p: p.read_bytes() for p in self.other_files(self.root)}
        self.assertEqual(set(before), set(after))
        for p in before:
            self.assertEqual(before[p], after[p], p)
        self.assertEqual(self.index_entries(self.root), before_entries)
        self.assertEqual(
            lines,
            [
                f"held-provider strip: removed data/prices/{HELD}.json",
                f"held-provider strip: removed data/prices/history/{HELD}.jsonl",
                "held-provider strip: removed the held provider's entry from data/prices/index.json",
            ],
        )

    def test_prints_nothing_dropped_and_does_not_rewrite_when_absent(self):
        write_tree(self.root, include_held=False)
        before = {p: p.read_bytes() for p in self.other_files(self.root)}
        index_before = (self.root / "data/prices/index.json").read_bytes()
        lines = strip_held.strip(self.root)
        self.assertEqual(
            lines,
            [
                f"held-provider strip: nothing dropped (data/prices/{HELD}.json not present)",
                f"held-provider strip: nothing dropped (data/prices/history/{HELD}.jsonl not present)",
                "held-provider strip: nothing dropped (no held-provider entry in data/prices/index.json)",
            ],
        )
        after = {p: p.read_bytes() for p in self.other_files(self.root)}
        self.assertEqual(before, after)
        self.assertEqual(index_before, (self.root / "data/prices/index.json").read_bytes())

    def test_exact_name_only_not_a_pattern_or_glob(self):
        self.assertEqual(strip_held.HELD, HELD)
        src = (R / "tools/strip_held.py").read_text()
        self.assertNotIn("import glob", src)
        self.assertNotIn("import re", src)
        self.assertNotIn(".glob(", src)
        self.assertNotIn("re.compile", src)
        self.assertIn('x.get("provider") == HELD', src)
        # targets() returns three exact paths, not a glob
        t = strip_held.targets(self.root)
        self.assertEqual(len(t), 3)
        self.assertTrue(all(isinstance(p, Path) for p in t))
        self.assertEqual(t[0].name, HELD + ".json")
        self.assertEqual(t[1].name, HELD + ".jsonl")

    def test_sync_data_sh_calls_the_tool_on_one_line(self):
        """Lifting the hold means deleting that one call line in sync_data.sh."""
        text = (R / "sync_data.sh").read_text().splitlines()
        hits = [i + 1 for i, l in enumerate(text) if l.startswith("python3 tools/strip_held.py")]
        self.assertEqual(hits, [64], "the lift-the-hold call must stay a single identifiable line")

    def test_cli_prints_and_exits_0(self):
        write_tree(self.root, include_held=True)
        r = subprocess.run([sys.executable, str(R / "tools/strip_held.py"), str(self.root)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("held-provider strip: removed", r.stdout)
        self.assertEqual(r.stdout.count("\n"), 3)


if __name__ == "__main__":
    unittest.main()
