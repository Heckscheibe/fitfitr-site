#!/usr/bin/env python3
"""Rebuilds assets/press/ from the app repository. Standard library only, macOS only.

usage: python3 scripts/update_press_assets.py --app /path/to/FitFitr --raw /path/to/screenshots-raw

  --app   a checkout of the app repository
  --raw   uncaptioned captures, written by `bundle exec fastlane screenshots compose:false`
          (fastlane/screenshots-raw). Capture them from the released build.
  --ref   where the captioned images, preview videos and icons are read from (origin/develop)

Needs git-lfs, cwebp, optipng and Icon Composer from Xcode 27.3 or later: older versions draw the
line ends of the icon square. Compare the Classic icon with the App Store after a refresh.

The new set is built beside assets/press/ and replaces it only once it is complete, so a failed run
leaves the old files as they were.

Every refresh adds the whole set to the repository's history again, so refresh rarely.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRESS = ROOT / "assets" / "press"
LOCALES = {"en": "en-US", "de": "de-DE"}
DEVICES = {"iphone": "iPhone 17 Pro Max", "ipad": "iPad Pro 13-inch (M5)"}
PREVIEW = "01-spike-IPHONE_67.mp4"
SCREENS = ["01-Spike", "02-Preview", "03-Averages", "04-Cut", "05-Merge", "06-Share"]
ICONS = ["classic", "workbench", "blushPastel", "vibrant",
         "stealthGraphite", "swissBlueprint", "electricPrism", "calmPastel"]


def run(*command, **kwargs):
    return subprocess.run(command, check=True, **kwargs)


def from_app(app, ref, path, destination):
    """Writes the file at ref:path to destination, resolving a Git LFS pointer."""
    blob = run("git", "-C", app, "show", f"{ref}:{path}", capture_output=True).stdout
    if blob.startswith(b"version https://git-lfs"):
        blob = run("git", "-C", app, "lfs", "smudge", input=blob, capture_output=True).stdout
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(blob)


def optimize(png):
    """Lossless, and keeps every chunk so a color profile survives."""
    run("optipng", "-quiet", "-o2", str(png))


def webp(source, destination, width):
    destination.parent.mkdir(parents=True, exist_ok=True)
    run("cwebp", "-quiet", "-q", "85", "-resize", str(width), "0", "-metadata", "icc",
        str(source), "-o", str(destination))


def icon_tool():
    developer = run("xcode-select", "-p", capture_output=True, text=True).stdout.strip()
    contents = Path(developer).parent
    version = run("defaults", "read", str(contents / "Info"), "CFBundleShortVersionString",
                  capture_output=True, text=True).stdout.strip()
    if tuple(int(part) for part in version.split(".")[:2]) < (27, 3):
        sys.exit(f"Icon export needs Xcode 27.3 or later, but {version} is selected.")
    return contents / "Applications" / "Icon Composer.app" / "Contents" / "Executables" / "ictool"


def icons(app, ref, press):
    tool = icon_tool()
    with tempfile.TemporaryDirectory() as temporary:
        archive = run("git", "-C", app, "archive", ref, "FitFitr/AppIcons", capture_output=True).stdout
        run("tar", "-x", "-C", temporary, input=archive)
        for name in ICONS:
            png = press / "icons" / f"fitfitr-icon-{name.lower()}.png"
            png.parent.mkdir(parents=True, exist_ok=True)
            run(str(tool), str(Path(temporary) / "FitFitr" / "AppIcons" / f"{name}.icon"),
                "--export-image", "--output-file", str(png), "--platform", "iOS",
                "--rendition", "Default", "--width", "1024", "--height", "1024", "--scale", "1",
                stdout=subprocess.DEVNULL)
            optimize(png)
            webp(png, press / "icons" / "thumbs" / f"{png.stem}.webp", 192)


def screenshots(app, ref, raw, press):
    for lang, locale in LOCALES.items():
        folder = press / lang
        for device, simulator in DEVICES.items():
            for screen in SCREENS:
                source = raw / locale / f"{simulator}-{screen}.png"
                if not source.is_file():
                    sys.exit(f"missing capture: {source}")
                stem = f"fitfitr-{device}-{screen.lower()}-{lang}"

                plain = folder / "screens" / f"{stem}.png"
                plain.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, plain)
                optimize(plain)
                webp(plain, folder / "thumbs" / f"{stem}.webp", 440 if device == "iphone" else 600)

                captioned = folder / "captioned" / f"{stem}-captioned.png"
                from_app(app, ref, f"fastlane/screenshots/{locale}/{simulator}-{screen}.png", captioned)
                optimize(captioned)

        from_app(app, ref, f"fastlane/app_previews/{locale}/{PREVIEW}",
                 folder / f"fitfitr-preview-{lang}.mp4")
        webp(folder / "captioned" / f"fitfitr-iphone-01-spike-{lang}-captioned.png",
             folder / f"fitfitr-preview-{lang}.webp", 440)


def expected_files():
    """Every file of a complete set, relative to assets/press/."""
    for name in ICONS:
        yield Path("icons", f"fitfitr-icon-{name.lower()}.png")
        yield Path("icons", "thumbs", f"fitfitr-icon-{name.lower()}.webp")
    for lang in LOCALES:
        for device in DEVICES:
            for screen in SCREENS:
                stem = f"fitfitr-{device}-{screen.lower()}-{lang}"
                yield Path(lang, "screens", f"{stem}.png")
                yield Path(lang, "thumbs", f"{stem}.webp")
                yield Path(lang, "captioned", f"{stem}-captioned.png")
        yield Path(lang, f"fitfitr-preview-{lang}.mp4")
        yield Path(lang, f"fitfitr-preview-{lang}.webp")


def replace(new, previous):
    """Puts the set in new in place of assets/press/, which moves to previous."""
    missing = [str(path) for path in expected_files()
               if not (new / path).is_file() or (new / path).stat().st_size == 0]
    if missing:
        sys.exit(f"incomplete set, assets/press/ is unchanged. Missing or empty: {', '.join(missing)}")

    if PRESS.exists():
        PRESS.rename(previous)
    try:
        new.rename(PRESS)
    except BaseException:
        if previous.exists():
            previous.rename(PRESS)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--app", required=True)
    parser.add_argument("--raw", required=True, type=Path)
    parser.add_argument("--ref", default="origin/develop")
    args = parser.parse_args()

    PRESS.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=PRESS.parent, prefix=".press-") as temporary:
        new = Path(temporary) / "new"
        icons(args.app, args.ref, new)
        screenshots(args.app, args.ref, args.raw, new)
        replace(new, Path(temporary) / "previous")

    total = sum(f.stat().st_size for f in PRESS.rglob("*") if f.is_file())
    print(f"wrote {PRESS.relative_to(ROOT)}: {total / 1_000_000:.1f} MB")


if __name__ == "__main__":
    main()
