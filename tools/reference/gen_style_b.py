"""Style B (floating islands) feed posts and Stories for @rocketpowertech.

Usage:
  python3 gen_style_b.py CONTENT_JSON FONTS_DIR OUT_DIR [N ...]

CONTENT_JSON  list of posts (see cycle2_content.json)
FONTS_DIR     folder holding node_modules/@fontsource (npm i @fontsource/space-grotesk @fontsource/inter)
OUT_DIR       where html, png and jpg files are written
N ...         optional post numbers to render (default: all)

Renders with headless Chrome (/usr/bin/google-chrome) through Playwright, then runs
an in page layout check: text must stay inside the canvas, must not overflow its box,
and no blob may sit under any text. Problems are printed and the exit code is 1.
"""
import asyncio, json, math, random, sys, os
from playwright.async_api import async_playwright
from PIL import Image

CONTENT, FONTS, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
ONLY = {int(x) for x in sys.argv[4:]}
os.makedirs(OUT, exist_ok=True)

INK = "#15152B"; BLUE = "#2F45E0"; ORANGE = "#FFB547"; LIME = "#C6F432"
LAV = "#AFC0FF"; OFF = "#F5F4F0"; GREY = "#3B3B55"
FS = f"{FONTS}/node_modules/@fontsource"

HEAD = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><style>
@font-face{{font-family:"Space Grotesk";font-weight:700;src:url("file://{FS}/space-grotesk/files/space-grotesk-latin-700-normal.woff2") format("woff2");}}
@font-face{{font-family:"Inter";font-weight:500;src:url("file://{FS}/inter/files/inter-latin-500-normal.woff2") format("woff2");}}
@font-face{{font-family:"Inter";font-weight:600;src:url("file://{FS}/inter/files/inter-latin-600-normal.woff2") format("woff2");}}
html,body{{margin:0}}
</style></head><body>'''


def rocket(size, body, window="#FFFFFF"):
    return (f'<svg width="{size}" height="{size}" viewBox="-20 -20 240 240" aria-hidden="true"><g transform="rotate(42 100 105)">'
            '<path d="M100 160 C114 174 113 190 100 204 C87 190 86 174 100 160 Z" fill="#FF7A1A"></path>'
            '<path d="M100 168 C107 177 107 187 100 196 C93 187 93 177 100 168 Z" fill="#FFB547"></path>'
            '<rect x="82" y="146" width="36" height="14" rx="5" fill="#15152B"></rect>'
            '<path d="M64 108 L38 136 Q32 144 40 150 L64 150 Z" fill="#15152B"></path>'
            '<path d="M136 108 L162 136 Q168 144 160 150 L136 150 Z" fill="#15152B"></path>'
            f'<path d="M100 16 C130 34 140 70 140 108 L140 142 Q140 150 132 150 L68 150 Q60 150 60 142 L60 108 C60 70 70 34 100 16 Z" fill="{body}"></path>'
            f'<circle cx="100" cy="88" r="19" fill="{window}" stroke="#15152B" stroke-width="7"></circle></g></svg>')


def blob_path(cx, cy, r, seed, pts=7, wobble=0.22):
    """Smooth organic closed shape: jittered radii joined with a Catmull Rom spline."""
    rnd = random.Random(seed)
    start = rnd.uniform(0, 2 * math.pi)
    P = []
    for i in range(pts):
        a = start + 2 * math.pi * i / pts + rnd.uniform(-0.18, 0.18)
        rr = r * (1 + rnd.uniform(-wobble, wobble))
        P.append((cx + rr * math.cos(a), cy + rr * math.sin(a) * 0.92))
    d = f"M{P[0][0]:.1f} {P[0][1]:.1f} "
    n = len(P)
    for i in range(n):
        p0, p1, p2, p3 = P[(i - 1) % n], P[i], P[(i + 1) % n], P[(i + 2) % n]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f"C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f} "
    return d + "Z"


# Blob layouts for feed posts (cx, cy, r, colour). Kept in the corners, away from text.
POST_LAYOUTS = [
    [(1000, 90, 330, LAV), (975, 1235, 95, LIME), (545, 40, 32, ORANGE)],
    [(1030, 40, 280, ORANGE), (1050, 1215, 165, LAV), (1075, 900, 70, LIME)],
    [(990, 110, 300, LIME), (1035, 1250, 140, ORANGE), (550, 45, 34, LAV)],
    [(1020, 70, 320, LAV), (1000, 1240, 110, LIME), (610, 45, 42, ORANGE)],
    [(1010, 80, 260, BLUE), (1040, 1230, 150, ORANGE), (600, 60, 40, LIME)],
]
# Story layouts on a dark background.
STORY_LAYOUTS = [
    [(1010, 120, 260, LAV), (60, 1830, 220, ORANGE), (980, 1760, 90, LIME)],
    [(60, 110, 230, ORANGE), (1040, 1800, 240, LIME), (1000, 260, 70, LAV)],
    [(1000, 90, 240, LIME), (40, 1850, 200, LAV), (90, 300, 60, ORANGE)],
]


def blobs_svg(layout, w, h, seed):
    paths = "".join(f'<path class="blob" d="{blob_path(cx, cy, r, seed * 31 + i)}" fill="{c}"/>'
                    for i, (cx, cy, r, c) in enumerate(layout))
    return f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="position:absolute;inset:0" aria-hidden="true">{paths}</svg>'


def post_html(p, layout):
    brand = (f'<div class="txt pillish" style="align-self:flex-start;display:flex;align-items:center;gap:14px;background:{INK};color:#FFFFFF;'
             'border-radius:999px;padding:12px 28px 12px 12px;font-family:\'Space Grotesk\';font-weight:700;font-size:24px;letter-spacing:3px;">'
             '<span style="width:48px;height:48px;border-radius:999px;background:#FFFFFF;display:flex;align-items:center;justify-content:center;">'
             f'{rocket(40, INK)}</span>ROCKET POWER TECH</div>')
    middle = (f'<div style="display:flex;flex-direction:column;">'
              f'<div class="txt" style="font-size:38px;font-weight:500;color:{GREY};line-height:1.3;">{p["kicker"]}</div>'
              f'<div class="txt headline" style="margin-top:20px;font-family:\'Space Grotesk\';font-weight:700;font-size:112px;line-height:1.0;letter-spacing:-3px;text-wrap:balance;">{p["headline"]}</div>'
              f'<div class="txt pillish" style="margin-top:48px;align-self:flex-start;background:{BLUE};color:#FFFFFF;border-radius:999px;padding:22px 40px;font-size:34px;font-weight:600;">{p["pill"]}</div>'
              '</div>')
    bottom = ('<div style="display:flex;flex-direction:column;gap:22px;">'
              '<div style="display:flex;align-items:center;gap:28px;">'
              '<div class="txt" style="width:132px;height:132px;border-radius:999px;background:#FFFFFF;box-shadow:0 10px 30px rgba(21,21,43,0.12);display:flex;align-items:center;justify-content:center;flex:0 0 auto;">'
              f'{rocket(106, BLUE)}</div>'
              '<div style="display:flex;flex-direction:column;gap:6px;">'
              '<span class="txt" style="font-family:\'Space Grotesk\';font-weight:700;font-size:38px;">Charles</span>'
              f'<span class="txt" style="font-size:29px;color:{GREY};">Former fighter, Sydney web developer</span></div></div>'
              f'<div class="txt" style="align-self:flex-start;font-size:26px;font-weight:600;color:{GREY};">@rocketpowertech</div>'
              '</div>')
    return (f'<div class="stage" style="width:1080px;height:1350px;position:relative;overflow:hidden;background:{OFF};font-family:Inter,sans-serif;color:{INK};">'
            + blobs_svg(layout, 1080, 1350, p["n"]) +
            '<div style="position:absolute;inset:0;padding:96px 96px 64px;box-sizing:border-box;display:flex;flex-direction:column;">'
            + brand + '<div style="flex:1.5 1 0"></div>' + middle + '<div style="flex:1 1 0;min-height:56px"></div>' + bottom +
            '</div></div>')


def story_html(p, img, layout, bg):
    return (f'<div class="stage" style="width:1080px;height:1920px;position:relative;overflow:hidden;background:{bg};font-family:Inter,sans-serif;color:#FFFFFF;">'
            + blobs_svg(layout, 1080, 1920, p["n"] + 100) +
            '<div style="position:absolute;inset:0;padding:250px 96px 330px;box-sizing:border-box;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:64px;text-align:center;">'
            f'<div class="txt pillish" style="background:#FFFFFF;color:{BLUE};border-radius:999px;padding:16px 34px;font-family:\'Space Grotesk\';font-weight:700;font-size:30px;letter-spacing:4px;">NEW POST</div>'
            f'<img class="txt" src="file://{img}" alt="Today\'s post from Rocket Power Tech" style="width:620px;height:775px;object-fit:cover;border-radius:44px;border:10px solid #FFFFFF;box-sizing:border-box;transform:rotate(-4deg);box-shadow:0 40px 80px rgba(10,14,40,0.35);">'
            f'<h1 class="txt headline" style="margin:0;font-family:\'Space Grotesk\';font-weight:700;font-size:84px;line-height:1.04;letter-spacing:-2px;max-width:860px;text-wrap:balance;">{p["story_line"]}</h1>'
            '<p class="txt" style="margin:0;font-size:34px;font-weight:600;color:#DCE2FF;">@rocketpowertech</p>'
            '</div></div>')


# Fit the headline to at most max_lines, then report any text outside the canvas,
# overflowing its box, or sitting on top of a blob.
CHECK_JS = r'''([maxLines, minSize]) => {
  const stage = document.querySelector('.stage');
  const H = stage.getBoundingClientRect();
  const hl = document.querySelector('.headline');
  let size = parseFloat(getComputedStyle(hl).fontSize);
  const lh = () => parseFloat(getComputedStyle(hl).lineHeight);
  while (Math.round(hl.getBoundingClientRect().height / lh()) > maxLines && size > minSize) {
    size -= 4; hl.style.fontSize = size + 'px';
  }
  const issues = [];
  const blobs = [...document.querySelectorAll('path.blob')];
  for (const el of document.querySelectorAll('.txt')) {
    const r = el.getBoundingClientRect();
    const label = (el.innerText || el.tagName).slice(0, 40);
    // Test the real line boxes of the text, not the full width block around it.
    let boxes = [r];
    if (el.tagName !== 'IMG' && el.innerText && el.innerText.trim()) {
      const rg = document.createRange(); rg.selectNodeContents(el);
      boxes = [...rg.getClientRects()].filter(b => b.width > 0 && b.height > 0);
      if (el.classList.contains('pillish')) boxes = [r];
    }
    if (r.left < H.left || r.top < H.top || r.right > H.right || r.bottom > H.bottom) issues.push('outside canvas: ' + label);
    if (el.scrollWidth > el.clientWidth + 1 || (!el.classList.contains('headline') && el.scrollHeight > el.clientHeight + 1)) issues.push('overflow: ' + label);
    if (el.tagName === 'IMG') continue;
    for (const b of blobs) {
      let hit = false;
      for (const q of boxes)
        for (let x = q.left - 12; x <= q.right + 12 && !hit; x += 8)
          for (let y = q.top - 12; y <= q.bottom + 12 && !hit; y += 8) {
            const pt = new DOMPoint(x - H.left, y - H.top);
            if (b.isPointInFill(pt)) hit = true;
          }
      if (hit) issues.push('blob under text: ' + label);
    }
  }
  // Islands should float apart, not touch each other.
  for (let i = 0; i < blobs.length; i++) for (let j = i + 1; j < blobs.length; j++) {
    const a = blobs[i].getBBox(), b = blobs[j].getBBox();
    const x0 = Math.max(a.x, b.x) - 16, x1 = Math.min(a.x + a.width, b.x + b.width) + 16;
    const y0 = Math.max(a.y, b.y) - 16, y1 = Math.min(a.y + a.height, b.y + b.height) + 16;
    let touch = false;
    for (let x = x0; x <= x1 && !touch; x += 6) for (let y = y0; y <= y1 && !touch; y += 6) {
      const near = (bl) => [[0,0],[16,0],[-16,0],[0,16],[0,-16]].some(([dx,dy]) => bl.isPointInFill(new DOMPoint(x+dx, y+dy)));
      if (blobs[i].isPointInFill(new DOMPoint(x, y)) && near(blobs[j])) touch = true;
    }
    if (touch) issues.push('blobs touching: ' + i + ' and ' + j);
  }
  return {size, lines: Math.round(hl.getBoundingClientRect().height / lh()), issues};
}'''


async def shoot(page, html_path, png, jpg, max_lines, min_size):
    await page.goto(f"file://{html_path}")
    await page.evaluate("document.fonts.ready")
    await page.wait_for_timeout(250)
    res = await page.evaluate(CHECK_JS, [max_lines, min_size])
    await page.locator(".stage").screenshot(path=png)
    Image.open(png).convert("RGB").save(jpg, quality=92)
    return res


async def main():
    data = json.load(open(CONTENT))
    posts = [p for p in data["posts"] if not ONLY or p["n"] in ONLY]
    bad = 0
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--allow-file-access-from-files"])
        pp = await b.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=1)
        sp = await b.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
        for i, p in enumerate(posts):
            n = p["n"]
            idx = data["posts"].index(p)
            layout = p.get("layout")
            lay = POST_LAYOUTS[(layout if layout is not None else idx) % len(POST_LAYOUTS)]
            hp = f"{OUT}/post{n}.html"
            open(hp, "w").write(HEAD + post_html(p, lay) + "</body></html>")
            r1 = await shoot(pp, hp, f"{OUT}/post{n}.png", f"{OUT}/rpt-post-{n}.jpg", 3, 88)
            bg = [INK, BLUE][idx % 2]
            hs = f"{OUT}/story{n}.html"
            open(hs, "w").write(HEAD + story_html(p, f"{OUT}/post{n}.png", STORY_LAYOUTS[idx % len(STORY_LAYOUTS)], bg) + "</body></html>")
            r2 = await shoot(sp, hs, f"{OUT}/story{n}.png", f"{OUT}/rpt-story-{n}.jpg", 2, 64)
            print(n, "post", r1, "story", r2)
            bad += len(r1["issues"]) + len(r2["issues"])
        await b.close()
    sys.exit(1 if bad else 0)

asyncio.run(main())
