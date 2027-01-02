import sys
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.recordingPen import RecordingPen, DecomposingRecordingPen

RED, BLUE, WHITE = "#C6363C", "#0C4076", "#FFFFFF"
font = TTFont("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
gs = font.getGlyphSet()
name = font.getBestCmap()[ord("Š")]
rec = DecomposingRecordingPen(gs); gs[name].draw(rec)
# split into contours
contours, cur = [], []
for op, args in rec.value:
    cur.append((op, args))
    if op in ("closePath", "endPath"):
        contours.append(cur); cur = []
def bbox(c):
    pts = [p for _, a in c for p in a]
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)
allb = [bbox(c) for c in contours]
x0 = min(b[0] for b in allb); y0 = min(b[1] for b in allb); x1 = max(b[2] for b in allb); y1 = max(b[3] for b in allb)
s_bottom_top = min(b[3] for b in allb)  # S top lower than caron
# caron = contours whose min y is above the S's top region
S_top = max(b[3] for b in allb if b[1] < (y0 + y1) / 2)
caron = [c for c, b in zip(contours, allb) if b[1] > S_top - 1]
body = [c for c, b in zip(contours, allb) if b[1] <= S_top - 1]

# target box inside bubble: height 34 units, centered at (54, 49)
H = 24.0
sc = H / (y1 - y0)
w = (x1 - x0) * sc
ox = 54 - w / 2 - x0 * sc
oy = 49 + H / 2 + y0 * sc  # y flip: Y = oy - y*sc
def path(cs):
    pen = SVGPathPen(None)
    tp = TransformPen(pen, (sc, 0, 0, -sc, ox, oy))
    for c in cs:
        for op, args in c:
            getattr(tp, op)(*args)
    return pen.getCommands()
P_BODY, P_CARON = path(body), path(caron)

# speech bubble: rounded rect + tail (bottom-left)
BUBBLE = ("M44,33 H64 A9,9 0 0 1 73,42 V56 A9,9 0 0 1 64,65 H52 L43,73 L44,65 "
          "A9,9 0 0 1 35,56 V42 A9,9 0 0 1 44,33 Z")

def svg(size=512, masked=True):
    clip = '<clipPath id="m"><circle cx="54" cy="54" r="36"/></clipPath>' if masked else ""
    g = 'clip-path="url(#m)"' if masked else ""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="{'18 18 72 72' if masked else '0 0 108 108'}">
<defs>{clip}</defs><g {g}>
<rect x="0" y="0" width="108" height="42" fill="{RED}"/>
<rect x="0" y="42" width="108" height="24" fill="{BLUE}"/>
<rect x="0" y="66" width="108" height="42" fill="{WHITE}"/>
<path d="{BUBBLE}" fill="{WHITE}" stroke="{BLUE}" stroke-width="2" stroke-linejoin="round"/>
<path d="{P_BODY}" fill="{BLUE}"/><path d="{P_CARON}" fill="{RED}"/>
</g></svg>'''

open("icon_preview.svg", "w").write(svg())
open("icon_square.svg", "w").write(svg(masked=False))

RES = sys.argv[1]
import os
os.makedirs(f"{RES}/drawable", exist_ok=True); os.makedirs(f"{RES}/mipmap-anydpi-v26", exist_ok=True)
hdr = '<?xml version="1.0" encoding="utf-8"?>\n<vector xmlns:android="http://schemas.android.com/apk/res/android"\n    android:width="108dp" android:height="108dp"\n    android:viewportWidth="108" android:viewportHeight="108">\n'
open(f"{RES}/drawable/ic_launcher_background.xml", "w").write(hdr + f'''    <path android:fillColor="{RED}" android:pathData="M0,0h108v42h-108z"/>
    <path android:fillColor="{BLUE}" android:pathData="M0,42h108v24h-108z"/>
    <path android:fillColor="{WHITE}" android:pathData="M0,66h108v42h-108z"/>
</vector>
''')
fg = f'''    <path android:fillColor="{WHITE}" android:strokeColor="{BLUE}" android:strokeWidth="2" android:strokeLineJoin="round" android:pathData="{BUBBLE}"/>
    <path android:fillColor="{BLUE}" android:pathData="{P_BODY}"/>
    <path android:fillColor="{RED}" android:pathData="{P_CARON}"/>
</vector>
'''
open(f"{RES}/drawable/ic_launcher_foreground.xml", "w").write(hdr + fg)
open(f"{RES}/drawable/ic_launcher_monochrome.xml", "w").write(hdr + f'''    <path android:fillColor="#00000000" android:strokeColor="#FFFFFFFF" android:strokeWidth="2" android:strokeLineJoin="round" android:pathData="{BUBBLE}"/>
    <path android:fillColor="#FFFFFFFF" android:pathData="{P_BODY}"/>
    <path android:fillColor="#FFFFFFFF" android:pathData="{P_CARON}"/>
</vector>
''')
# in-app logo: full icon clipped to a circle, same art
open(f"{RES}/drawable/srpski_logo.xml", "w").write(hdr + f'''    <group>
        <clip-path android:pathData="M54,18a36,36 0 1,1 0,72a36,36 0 1,1 0,-72z"/>
        <path android:fillColor="{RED}" android:pathData="M0,0h108v42h-108z"/>
        <path android:fillColor="{BLUE}" android:pathData="M0,42h108v24h-108z"/>
        <path android:fillColor="{WHITE}" android:pathData="M0,66h108v42h-108z"/>
    </group>
''' + fg)
adaptive = '''<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@drawable/ic_launcher_background"/>
    <foreground android:drawable="@drawable/ic_launcher_foreground"/>
    <monochrome android:drawable="@drawable/ic_launcher_monochrome"/>
</adaptive-icon>
'''
for n in ("ic_launcher", "ic_launcher_round"):
    open(f"{RES}/mipmap-anydpi-v26/{n}.xml", "w").write(adaptive)
print("ok", len(body), len(caron))
