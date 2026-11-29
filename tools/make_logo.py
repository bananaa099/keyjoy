"""Renders the ZimByte logo (same design as icon.ico: orange rounded square, dark shield with a check)
at high resolution. icon.ico itself is only 32x32, which looks soft when scaled up.

    python tools\\make_logo.py          ->  logo.png (256 px, used by the app)
                                           site\\project-dev\\img\\logo.png (128 px, used by the website)
"""
import os
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = 2048                      # supersampled canvas
TOP_LEFT = (247, 124, 53)     # colours sampled from icon.ico
BOTTOM_RIGHT = (208, 82, 15)
INK = (16, 14, 16)
U = S * 15.7 / 32 / 20        # pixels per unit of the 24-grid shield path


def pt(x, y):
    return (S / 2 + (x - 12) * U, S / 2 + (y - 12) * U)


def bezier(p0, p1, p2, p3, n=60):
    out = []
    for i in range(n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t ** 2, t ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def build() -> Image.Image:
    # diagonal gradient
    grad = Image.new("RGB", (S, S))
    px = grad.load()
    for y in range(S):
        for x in range(S):
            t = (x + y) / (2 * S - 2)
            px[x, y] = tuple(round(a + (b - a) * t) for a, b in zip(TOP_LEFT, BOTTOM_RIGHT))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, S - 1, S - 1), radius=int(S * 0.22), fill=255)
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    img.paste(grad, (0, 0), mask)

    d = ImageDraw.Draw(img)
    w = int(2.2 * U)
    outline = [(12, 22)]
    outline += bezier((12, 22), (12, 22), (20, 18), (20, 12))[1:]
    outline += [(20, 5), (12, 2), (4, 5), (4, 12)]
    outline += bezier((4, 12), (4, 18), (12, 22), (12, 22))[1:]
    pts = [pt(*p) for p in outline]
    check = [pt(9, 12), pt(11, 14), pt(15, 10)]
    r = w / 2
    for path in (pts + [pts[0]], check):
        d.line(path, fill=INK, width=w)
        for cx, cy in path:            # round joins: no seams between segments
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=INK)
    return img


if __name__ == "__main__":
    big = build()
    big.resize((256, 256), Image.LANCZOS).save(os.path.join(ROOT, "logo.png"), optimize=True)
    site_img = os.path.join(ROOT, "site", "project-dev", "img")
    os.makedirs(site_img, exist_ok=True)
    big.resize((128, 128), Image.LANCZOS).save(os.path.join(site_img, "logo.png"), optimize=True)
    print("logo.png written")
