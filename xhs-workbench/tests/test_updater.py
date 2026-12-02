from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from desktop.updater import (
    compute_file_sha256,
    is_newer_version,
    parse_semver,
    parse_sha256sums,
    select_platform_asset,
)


class TestAutoUpdater(unittest.TestCase):
    def test_semver_comparison(self) -> None:
        self.assertEqual(parse_semver("v1.2.3"), (1, 2, 3))
        self.assertTrue(is_newer_version("v1.0.1", "1.0.0"))
        self.assertTrue(is_newer_version("v1.10.0", "v1.2.9"))
        self.assertFalse(is_newer_version("1.0.0", "v1.0.0"))
        self.assertFalse(is_newer_version("1.0.0", "1.0.1"))

    def test_select_platform_asset(self) -> None:
        assets = [
            {"name": "XhsWorkbench-v1.0.1-windows-x64-setup.exe", "browser_download_url": "https://example.com/setup.exe"},
            {"name": "XhsWorkbench-v1.0.1-windows-x64-portable.zip", "browser_download_url": "https://example.com/portable.zip"},
            {"name": "XhsWorkbench-v1.0.1-macos-arm64.dmg", "browser_download_url": "https://example.com/app.dmg"},
            {"name": "SHA256SUMS.txt", "browser_download_url": "https://example.com/SHA256SUMS.txt"},
        ]

        asset, mode, sha = select_platform_asset(assets, is_windows=True, is_macos=False, is_portable=False)
        self.assertEqual(mode, "windows_setup")
        self.assertEqual(asset["name"], "XhsWorkbench-v1.0.1-windows-x64-setup.exe")
        self.assertIsNotNone(sha)

        asset, mode, _ = select_platform_asset(assets, is_windows=True, is_macos=False, is_portable=True)
        self.assertEqual(mode, "windows_portable")
        self.assertEqual(asset["name"], "XhsWorkbench-v1.0.1-windows-x64-portable.zip")

        asset, mode, _ = select_platform_asset(assets, is_windows=False, is_macos=True, is_portable=False)
        self.assertEqual(mode, "macos_dmg")
        self.assertEqual(asset["name"], "XhsWorkbench-v1.0.1-macos-arm64.dmg")

    def test_sha256sums_parse_and_compute(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "sample.bin"
            p.write_bytes(b"hello-xhs-workbench")
            digest = compute_file_sha256(p)
            sums = parse_sha256sums(f"{digest}  dist/sample.bin\n")
            self.assertEqual(sums.get("sample.bin"), digest)


if __name__ == "__main__":
    unittest.main()
