"""Preview of the two changes: signal-coloured scan rows and the
one-dialog attack flow (no plan page).

Run: py tools/make_update_preview.py
Out: design_update_v1.png  (two 1080x2340 phones side by side)
"""
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 2340
S = 1

PAPER = "#FAF9F5"
SURFACE = "#FFFFFF"
INK = "#101828"
INK_SOFT = "#475467"
FAINT = "#667085"
LINE = "#E9E6DC"
MONO_BG = "#F4F2EA"
INDIGO = "#3B36C9"
INDIGO_SOFT = "#ECEBFB"
GREEN = "#0E7A55"
AMBER = "#D98A00"
RED = "#B42318"
BLUE = "#2563EB"

FD = "C:/Windows/Fonts/"
MONO = FD + "consola.ttf"
MONO_B = FD + "consolab.ttf"
UI = FD + "segoeui.ttf"
UI_B = FD + "segoeuib.ttf"
UI_SB = FD + "seguisb.ttf"

_f = {}


def F(p, s):
    k = (p, s)
    if k not in _f:
        _f[k] = ImageFont.truetype(p, int(s))
    return _f[k]


class Phone:
    def __init__(self, bg=PAPER):
        self.img = Image.new("RGB", (W, H), bg)
        self.d = ImageDraw.Draw(self.img)

    def rr(self, x, y, w, h, r, fill=None, outline=None, width=1):
        self.d.rounded_rectangle([x, y, x + w, y + h], radius=r, fill=fill,
                                 outline=outline, width=width)

    def rect(self, x, y, w, h, fill):
        self.d.rectangle([x, y, x + w, y + h], fill=fill)

    def ell(self, x0, y0, x1, y1, fill=None, outline=None, width=1):
        self.d.ellipse([x0, y0, x1, y1], fill=fill, outline=outline, width=width)

    def txt(self, x, y, s, f, fill, anchor="la"):
        self.d.text((x, y), s, font=f, fill=fill, anchor=anchor)


def bars(p, x, y, level, base=44, bw=6, gap=4):
    color = BLUE if level >= 3 else (AMBER if level == 2 else RED)
    fr = (0.32, 0.52, 0.76, 1.0)
    for i in range(4):
        h = base * fr[i]
        p.rr(x + i * (bw + gap), y + base - h, bw, h, 2,
             fill=color if i < level else "#D6D2C4")


def wrap(p, text, font, max_w):
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if not cur or p.d.textlength(trial, font=font) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


NETS = [
    ("TP-LINK_4ADED2", "WPA2  \u00b7  ch 6  \u00b7  -42 dBm", 4, "PIXIE"),
    ("MarocTelecom_5G", "WPA2  \u00b7  ch 44  \u00b7  -58 dBm", 3, "WPS"),
    ("Orange-3F2A", "WPA2  \u00b7  ch 1  \u00b7  -70 dBm", 2, "WPS"),
    ("inwi-Home", "WPA2  \u00b7  ch 11  \u00b7  -80 dBm", 1, "WPS"),
    ("TP-LINK_A21C", "WPA2  \u00b7  ch 3  \u00b7  -86 dBm", 1, "LOCKED"),
    ("HUAWEI-B315", "WPA2  \u00b7  ch 6  \u00b7  -63 dBm", 3, "PIXIE"),
    ("MEDIACOM-8821", "WPA2  \u00b7  ch 9  \u00b7  -74 dBm", 2, "WPS"),
]


def draw_list(p, dim=False):
    p.txt(56, 56, "Networks", F(UI_B, 40), INK)
    p.txt(56, 106, "7 nearby  \u00b7  6 WPS  \u00b7  2 Pixie-ready", F(UI, 19), INK_SOFT)

    p.rr(56, 160, 968, 56, 14, fill=MONO_BG)
    p.ell(78, 180, 88, 190, fill=GREEN)
    p.txt(102, 178, "Realtek 8812AU  \u00b7  monitoring ch 6", F(MONO, 16), INK_SOFT)

    p.txt(56, 240, "SIGNAL", F(UI_SB, 13), FAINT)
    for i, (ssid, meta, lvl, pill) in enumerate(NETS):
        y = 272 + i * 132
        p.rr(40, y - 10, 1000, 118, 20, fill=SURFACE, outline=LINE)
        bars(p, 72, y + 22, lvl)
        p.txt(132, y + 4, ssid, F(UI_SB, 27), INK)
        # meta with the dBm in the signal colour
        head, _, tail = meta.rpartition("  \u00b7  ")
        p.txt(132, y + 48, head + "  \u00b7  ", F(MONO, 16), FAINT)
        x = 132 + p.d.textlength(head + "  \u00b7  ", font=F(MONO, 16))
        p.txt(x, y + 48, tail, F(MONO_B, 16),
              BLUE if lvl >= 3 else (AMBER if lvl == 2 else RED))
        fg, bg = (GREEN, "#E4F5EE") if pill == "PIXIE" else (
            (RED, "#FDECEA") if pill == "LOCKED" else (INDIGO, INDIGO_SOFT))
        tw = p.d.textlength(pill, font=F(UI_SB, 13))
        p.rr(986 - tw - 24, y + 40, tw + 24, 32, 16, fill=bg)
        p.txt(986 - 12 - tw / 2, y + 48, pill, F(UI_SB, 13), fg, anchor="ma")

    p.rr(56, 2100, 968, 80, 22, fill=INDIGO)
    p.txt(W / 2, 2140, "Scan again", F(UI_SB, 21), "#FFFFFF", anchor="mm")


def status(p):
    p.txt(56, 18, "9:41", F(UI_SB, 20), INK)
    p.rr(966, 24, 34, 16, 4, outline=INK, width=2)
    p.rr(970, 28, 24, 8, 2, fill=INK)


def phone_scan():
    p = Phone()
    status(p)
    draw_list(p)
    p.img.save("_scan_tmp.png")


def phone_dialog():
    p = Phone()
    status(p)
    draw_list(p)
    # dim
    overlay = Image.new("RGBA", (W, H), (16, 24, 40, 110))
    p.img = Image.alpha_composite(p.img.convert("RGBA"), overlay).convert("RGB")
    p.d = ImageDraw.Draw(p.img)

    body_font = F(UI, 20)
    body = ("This runs one WPS attempt with the recovered PIN on TP-LINK_4ADED2. "
            "It can consume one slot of the router's WPS lockout budget. Continue "
            "only if you own this network or have written permission to test it.")
    note = "WPS is reported locked: the attempt may fail at once."

    cw = 900
    inner = cw - 96
    lines = wrap(p, body, body_font, inner)
    note_lines = wrap(p, note, F(MONO, 15), inner)

    lh = 32
    ch = 48 + 40 + 26 + len(lines) * lh + 34 + 1 + 34 + len(note_lines) * 24 + 90
    cx, cy = (W - cw) / 2, (H - ch) / 2
    p.rr(cx, cy, cw, ch, 28, fill=SURFACE)

    p.txt(cx + 48, cy + 42, "One attempt, your network", F(UI_B, 28), INK)
    ty = cy + 96
    for line in lines:
        p.txt(cx + 48, ty, line, body_font, INK_SOFT)
        ty += lh

    ty += 6
    p.rect(cx + 48, ty, inner, 1, LINE)
    ty += 26
    for line in note_lines:
        p.txt(cx + 48, ty, line, F(MONO, 15), AMBER)
        ty += 24

    p.txt(cx + cw - 300, cy + ch - 66, "CANCEL", F(UI_SB, 18), INK_SOFT)
    p.txt(cx + cw - 48, cy + ch - 66, "RUN ONE ATTEMPT", F(UI_SB, 18), INDIGO,
          anchor="ra")

    tip = "after agreeing the attack starts at once - no plan page"
    p.txt(W / 2, cy + ch + 26, tip, F(MONO, 15), "#C9C4B6", anchor="ma")
    p.img.save("_dialog_tmp.png")


def compose():
    phone_scan()
    phone_dialog()
    a = Image.open("_scan_tmp.png")
    b = Image.open("_dialog_tmp.png")
    pad, gap, top = 90, 80, 140
    canvas = Image.new("RGB", (pad * 2 + W * 2 + gap, top + H + 90), "#E9E6DC")
    d = ImageDraw.Draw(canvas)
    d.text((pad, 60), "Scan: signal colours", font=ImageFont.truetype(UI_SB, 34),
           fill="#1B2430")
    d.text((pad + W + gap, 60), "Tap PixieDust: one dialog, then it runs",
           font=ImageFont.truetype(UI_SB, 34), fill="#1B2430")
    canvas.paste(a, (pad, top))
    canvas.paste(b, (pad + W + gap, top))
    canvas.save("design_update_v1.png", "PNG")
    print("wrote design_update_v1.png", canvas.size)


if __name__ == "__main__":
    compose()
