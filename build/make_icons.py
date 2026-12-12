"""Draw the app icons (run once; output is committed). Navy tile with a white calendar and bookmark."""
import os
from PIL import Image, ImageDraw
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "site", "static", "icons")
NAVY, WHITE, SOFT = (23, 74, 112), (255, 255, 255), (148, 194, 228)

def draw(size, safe):
    S = 1024
    im = Image.new("RGBA", (S, S), NAVY + (255,))
    d = ImageDraw.Draw(im)
    pad = int(S * (0.5 - safe / 2))           # glyph box inside the safe area
    w = S - 2 * pad
    x0, y0, x1, y1 = pad, pad + int(w * .08), S - pad, S - pad
    r = int(w * .09); lw = int(w * .07)
    d.rounded_rectangle([x0, y0, x1, y1], r, outline=WHITE, width=lw)
    d.rectangle([x0 + lw // 2, y0 + lw // 2, x1 - lw // 2, y0 + int(w * .24)], fill=WHITE)
    for fx in (.28, .72):                       # rings
        cx = x0 + int(w * fx)
        d.rounded_rectangle([cx - lw // 2, y0 - int(w * .1), cx + lw // 2, y0 + int(w * .08)], lw // 2, fill=WHITE)
    bx0, bx1 = x0 + int(w * .36), x0 + int(w * .64)  # bookmark (Save)
    by0, by1 = y0 + int(w * .38), y1 - int(w * .14)
    mid = (bx0 + bx1) // 2
    d.polygon([(bx0, by0), (bx1, by0), (bx1, by1), (mid, by1 - int(w * .12)), (bx0, by1)], fill=SOFT)
    return im.resize((size, size), Image.LANCZOS).convert("RGB")

os.makedirs(OUT, exist_ok=True)
draw(192, .62).save(f"{OUT}/icon-192.png")
draw(512, .62).save(f"{OUT}/icon-512.png")
draw(512, .5).save(f"{OUT}/maskable-512.png")    # glyph inside the 80% safe zone
draw(192, .5).save(f"{OUT}/maskable-192.png")
draw(180, .62).save(f"{OUT}/apple-touch-icon.png")
draw(48, .7).save(f"{OUT}/favicon-48.png")
print("icons written")
