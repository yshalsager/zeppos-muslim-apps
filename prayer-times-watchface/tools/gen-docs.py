"""Renders README screenshots from the face's real layout and logic (tools/docs-data.mjs).

Writes ../docs/watchface/pages.png (the three pages + always-on display), countdown.png
(countdown line states) and menu.png (settings menu screens, from tools/docs-menu.mjs, which runs
the real menu code on stub @zos modules); pages-en.png and menu-en.png show the mirrored
left-to-right layout in English, and store/<lang>.png the Zepp store preview (prayers page, full
screen size) in every face language. They show the first devices.json target. They live outside this folder so zeus doesn't pack them into the .zab. Run: python3 -I tools/gen-docs.py (via `mise run :gen`).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I drops the script dir
from PIL import Image, ImageDraw  # noqa: E402

from render import AOD, DIM, GOLD, RED, ROOT, WHITE, Canvas, device, docs_data, header, prayers, rounded, store_preview  # noqa: E402

DEV = device(os.environ.get("ZOS_TARGET"))  # another devices.json target, to check its layout
L = DEV.L

LANGS = {"ar": "", "en": "-en"}  # lib/i18n language → file suffix

OUT = Path(os.environ.get("DOCS_OUT") or ROOT.parent / "docs" / "watchface")  # DOCS_OUT: elsewhere, for checks; repo-level docs/, so zeus does not pack them into the .zab
BEZEL = (58, 58, 64, 255)


def extras(d, s):  # page 2: same 3-column grid as watchface/index.js buildPages()
    c = Canvas(DEV, rtl=d["rtl"])
    header(c, d, s["time"], s["title"], DIM)
    for it, b in zip(s["items"], L["extras"]):
        c.label(b["name"], it["name"], GOLD if it["on"] else DIM)
        c.label(b["time"], it["time"], GOLD if it["on"] else WHITE, system=True)
    return c


def makruh(d, s):  # page 3: label first in reading order, then the range
    c = Canvas(DEV, rtl=d["rtl"])
    header(c, d, s["time"], s["title"], RED)
    for r, b in zip(s["rows"], L["makruh"]):
        c.label(b["label"], r["label"], RED if r["on"] else DIM)
        c.label(b["range"], r["range"], RED if r["on"] else WHITE)
    return c


def aod(d, s):  # watchface/index.js buildAod(): dim text only
    c = Canvas(DEV, rtl=d["rtl"])
    a = L["aod"]
    c.label(a["hijri"], d["hijri"], AOD)
    c.label(a["time"], s["time"], AOD, system=True)
    c.label(a["greg"], d["greg"], AOD)
    c.label(a["next"], s["next"], AOD)
    return c


def face(c, crop=None):
    """Black rounded screen with a thin bezel, on a transparent background."""
    W, H, R = DEV.w, DEV.h, DEV.radius
    im = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    im.alpha_composite(c.image())
    im = rounded(im, R)
    pad = 6
    out = Image.new("RGBA", (W + pad * 2, H + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(out).rounded_rectangle([0, 0, W + pad * 2 - 1, H + pad * 2 - 1], radius=R + pad, fill=BEZEL)
    out.alpha_composite(im, (pad, pad))
    if crop:
        out = out.crop(crop)
    return out


def menu(widgets, rtl):
    """A settings-menu screen from the widgets tools/docs-menu.mjs recorded."""
    c = Canvas(DEV, rtl=rtl)
    for w in widgets:
        if w["type"] == "IMG" and "src" in w:  # an IMG without src is an invisible tap area
            c.paste_image(DEV.assets / w["src"], w["x"], w["y"])
        elif w["type"] == "TEXT" and w.get("text"):
            s = w["text"]
            system = not w.get("font")
            color = w.get("color", 0xFFFFFF)
            c.text((w["x"], w["y"], w["w"], w["h"]), s, w["size"], (color >> 16, (color >> 8) & 255, color & 255),
                   system=system, ltr=s[0] in "+-")
    return c


def row(images, gap=28):
    w = sum(i.width for i in images) + gap * (len(images) - 1)
    out = Image.new("RGBA", (w, max(i.height for i in images)), (0, 0, 0, 0))
    x = 0
    for i in images:
        out.alpha_composite(i, (x, 0))
        x += i.width + gap
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    written = []
    if not os.environ.get("STORE_ONLY"):  # STORE_ONLY: just the store previews (other listings' sizes)
        for lang, suffix in LANGS.items():
            d = docs_data(lang)
            s = d["scenes"]
            pages = row([face(prayers(DEV, d, s["prayers"])), face(extras(d, s["extras"])),
                         face(makruh(d, s["makruh"])), face(aod(d, s["aod"]))])
            pages.save(OUT / f"pages{suffix}.png", optimize=True)
            screens = json.loads(subprocess.check_output(
                ["node", "--import", "./tools/zos-stub/register.mjs", str(ROOT / "tools" / "docs-menu.mjs"), lang], cwd=ROOT))
            row([face(menu(screens[k], d["rtl"])) for k in ("root", "method", "value", "index")]).save(OUT / f"menu{suffix}.png", optimize=True)
            written += [f"pages{suffix}.png", f"menu{suffix}.png"]
            if lang == "ar":
                # countdown states: top part of the face (date, clock, countdown line, progress bar)
                top = (0, 0, DEV.w + 12, L["bar"]["y"] + 13)  # down to just below the progress bar
                states = row([face(prayers(DEV, d, s[k]), top) for k in ("prayers", "urgent", "iqama", "lastThird")])
                states.save(OUT / "countdown.png", optimize=True)
                written.append("countdown.png")
    # Zepp store preview, one file per listing language but the same English image in each: the
    # store rejects a preview that differs from the watch's picker image (tools/gen-preview.py)
    langs = json.loads(subprocess.check_output(
        ["node", "-e", "import('./lib/i18n/index.js').then((m) => console.log(JSON.stringify(m.LANG_CODES)))"], cwd=ROOT))
    (OUT / "store").mkdir(exist_ok=True)
    im = store_preview(DEV)
    for lang in langs:
        im.save(OUT / "store" / f"{lang}.png", optimize=True)
        written.append(f"store/{lang}.png")
    for f in written:
        im = Image.open(OUT / f)
        print(f"wrote {(OUT / f).resolve().relative_to(ROOT.parent)} {im.size} {(OUT / f).stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
