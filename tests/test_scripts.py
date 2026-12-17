from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


manifest = load("build_source_manifest", ROOT / "scripts" / "build_source_manifest.py")
validator = load("validate_pack", ROOT / "scripts" / "validate_pack.py")


class ManifestTests(unittest.TestCase):
    def test_manifest_is_stable_and_skips_word_lock_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "b.md").write_text("b", encoding="utf-8")
            (root / "A.txt").write_text("a", encoding="utf-8")
            (root / "~$draft.docx").write_bytes(b"lock")
            rows = manifest.build(root)
            self.assertEqual([r["relative_path"] for r in rows], ["A.txt", "b.md"])
            self.assertEqual([r["source_id"] for r in rows], ["S001", "S002"])

    def test_fixture_manifest_matches_expected(self):
        materials = ROOT / "tests" / "fixtures" / "materials"
        expected = json.loads(
            (ROOT / "tests" / "fixtures" / "expected-source-manifest.json").read_text(encoding="utf-8")
        )
        self.assertEqual(manifest.build(materials), expected["sources"])


class PackValidationTests(unittest.TestCase):
    def test_valid_fixture(self):
        text = (ROOT / "tests" / "fixtures" / "sample-pack.md").read_text(encoding="utf-8")
        self.assertEqual(validator.validate(text), [])

    def test_rejects_unsupported_certainty_and_missing_source(self):
        text = """[Q-001] [Must] [简答题] 示例\n\n这道题几乎一定考。\n"""
        errors = validator.validate(text)
        self.assertTrue(any("no 来源" in error for error in errors))
        self.assertTrue(any("unsupported certainty" in error for error in errors))

    def test_rejects_unknown_manifest_source(self):
        text = """[Q-001] [Must] [简答题] 示例\n\n来源：S099 不存在\n"""
        errors = validator.validate(text, {"S001", "S002"})
        self.assertTrue(any("unknown source ID S099" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
