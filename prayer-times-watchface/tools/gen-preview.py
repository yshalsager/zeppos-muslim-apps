"""Renders each target's watchface preview (also its icon): the store preview (render.store_preview, the
main page in English) at its devices.json picker preview size, so the picker and the store match.

Run: python3 -I tools/gen-preview.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I drops the script dir
from PIL import Image  # noqa: E402

from render import ROOT, TARGETS, device, store_preview  # noqa: E402


def main():
    for target in TARGETS:
        dev = device(target)
        dest = dev.assets / "icon.png"
        out = store_preview(dev).resize(dev.preview, Image.LANCZOS)  # the same image as the store's
        out.save(dest)
        print(f"wrote {dest.relative_to(ROOT)} {out.size}")


if __name__ == "__main__":
    main()
