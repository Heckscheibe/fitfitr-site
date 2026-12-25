#!/usr/bin/env python3
"""A failed refresh leaves assets/press/ as it was. Standard library only.

usage: python3 scripts/test_update_press_assets.py
"""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import update_press_assets as press_assets


def write(path, data=b"new"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def fake_icons(app, ref, press):
    for name in press_assets.ICONS:
        write(press / "icons" / f"fitfitr-icon-{name.lower()}.png")
        write(press / "icons" / "thumbs" / f"fitfitr-icon-{name.lower()}.webp")


class RefreshTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.press = self.root / "assets" / "press"
        self.raw = self.root / "raw"
        write(self.press / "old.png", b"old")
        self.captures = [self.raw / locale / f"{simulator}-{screen}.png"
                         for locale in press_assets.LOCALES.values()
                         for simulator in press_assets.DEVICES.values()
                         for screen in press_assets.SCREENS]
        for capture in self.captures:
            write(capture)

    def refresh(self, icons=fake_icons):
        # The tools that need the app repository, Icon Composer, cwebp and optipng are stood in for.
        with mock.patch.multiple(press_assets, ROOT=self.root, PRESS=self.press, icons=icons,
                                 from_app=lambda app, ref, path, destination: write(destination),
                                 optimize=lambda png: None,
                                 webp=lambda source, destination, width: write(destination)), \
                mock.patch.object(sys, "argv", ["update_press_assets.py", "--app", "app", "--raw", str(self.raw)]), \
                contextlib.redirect_stdout(io.StringIO()):
            press_assets.main()

    def assert_unchanged(self):
        files = [path.relative_to(self.press.parent) for path in self.press.parent.rglob("*") if path.is_file()]
        self.assertEqual(files, [Path("press", "old.png")])
        self.assertEqual((self.press / "old.png").read_bytes(), b"old")

    def test_complete_set_replaces_the_old_one(self):
        self.refresh()

        written = {path.relative_to(self.press) for path in self.press.rglob("*") if path.is_file()}
        self.assertEqual(written, set(press_assets.expected_files()))
        self.assertEqual([path.name for path in self.press.parent.iterdir()], ["press"])

    def test_missing_last_capture_keeps_the_old_set(self):
        self.captures[-1].unlink()

        with self.assertRaisesRegex(SystemExit, "missing capture"):
            self.refresh()

        self.assert_unchanged()

    def test_failing_icon_export_keeps_the_old_set(self):
        def failing(app, ref, press):
            raise RuntimeError("ictool failed")

        with self.assertRaisesRegex(RuntimeError, "ictool failed"):
            self.refresh(icons=failing)

        self.assert_unchanged()

    def test_icon_export_that_writes_nothing_keeps_the_old_set(self):
        with self.assertRaisesRegex(SystemExit, "incomplete set"):
            self.refresh(icons=lambda app, ref, press: None)

        self.assert_unchanged()


if __name__ == "__main__":
    unittest.main()
