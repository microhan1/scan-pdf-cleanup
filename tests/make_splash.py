"""Draw the start picture (assets/splash.png) the exe shows while it unpacks.

    python tests/make_splash.py assets/splash.png

Text is the one name all four languages share, scan-pdf-cleanup. The small
picture beside it is the tool's job: a yellowed page on the left, the same page
cleaned on the right. Kept tiny so the picture itself does not slow the start.
"""
import sys

from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding="utf-8")
SCALE = 4  # drawn large, then shrunk for smooth edges
W, H = 320, 104
INK, RULE = "#17202B", "#D9E0E6"
OLD_PAPER, OLD_INK = "#E9DDB5", "#8A8064"  # the scan as it comes
NEW_PAPER, NEW_INK = "#FFFFFF", "#17202B"  # after cleanup
ACCENT = "#0F766E"


def page(d, x0, y0, x1, y1, paper, ink, s):
    d.rectangle((x0, y0, x1, y1), fill=paper, outline=RULE, width=s)
    for k in range(5):
        yy = y0 + (8 + k * 8) * s
        d.rectangle((x0 + 6 * s, yy, x1 - (6 + (k == 4) * 10) * s, yy + 2 * s), fill=ink)


def main(path):
    s = SCALE
    img = Image.new("RGB", (W * s, H * s), "white")
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W * s - 1, H * s - 1), outline=RULE, width=s)
    page(d, 26 * s, 28 * s, 60 * s, 76 * s, OLD_PAPER, OLD_INK, s)
    page(d, 72 * s, 28 * s, 106 * s, 76 * s, NEW_PAPER, NEW_INK, s)
    # a small arrow between the two pages
    ax, ay = 66 * s, 52 * s
    d.line((ax - 4 * s, ay, ax + 4 * s, ay), fill=ACCENT, width=2 * s)
    d.polygon([(ax + 4 * s, ay - 3 * s), (ax + 7 * s, ay), (ax + 4 * s, ay + 3 * s)], fill=ACCENT)
    font = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 23 * s)
    d.text((122 * s, 52 * s), "scan-pdf-cleanup", font=font, fill=INK, anchor="lm")
    img.resize((W, H), Image.LANCZOS).save(path, optimize=True)
    print(path)


if __name__ == "__main__":
    main(sys.argv[1])
