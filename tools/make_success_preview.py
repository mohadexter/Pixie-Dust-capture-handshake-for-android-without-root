"""Preview of the redesigned success dialog (PIL, not HTML).

Run: py tools/make_success_preview.py
Out: design_success_v3.png  (1080x2340)

Mirrors SuccessSheet: small coloured label on top, the value large and
monospace right underneath, a divider between the PIN and the password.
"""
from PIL import Image, ImageDraw, ImageFont

S = 2
W, H = 1080, 2340

PAPER = "#FAF9F5"
SURFACE = "#FFFFFF"
INK = "#101828"
INK_SOFT = "#475467"
FAINT = "#667085"
LINE = "#E9E6DC"
MONO_BG = "#F4F2EA"
INDIGO = "#3B36C9"
GREEN = "#0E7A55"

FD = "C:/Windows/Fonts/"
MONO = FD + "consola.ttf"
MONO_B = FD + "consolab.ttf"
UI = FD + "segoeui.ttf"
UI_B = FD + "segoeuib.ttf"
UI_SB = FD + "seguisb.ttf"

_f = {}


def F(path, size):
    key = (path, round(size, 1))
    if key not in _f:
        _f[key] = ImageFont.truetype(path, int(size * S))
    return _f[key]


def px(v):
    return int(round(v * S))


class P:
    def __init__(self):
        self.img = Image.new("RGB", (W * S, H * S), PAPER)
        self.d = ImageDraw.Draw(self.img)

    def rr(self, x, y, w, h, r, fill=None, outline=None, width=1):
        self.d.rounded_rectangle([px(x), px(y), px(x + w), px(y + h)], radius=px(r),
                                 fill=fill, outline=outline, width=px(width))

    def rect(self, x, y, w, h, fill=None):
        self.d.rectangle([px(x), px(y), px(x + w), px(y + h)], fill=fill)

    def ell(self, x0, y0, x1, y1, fill=None, outline=None, width=1):
        self.d.ellipse([px(x0), px(y0), px(x1), px(y1)], fill=fill, outline=outline,
                       width=px(width))

    def line(self, pts, fill, width=2):
        self.d.line([(px(a), px(b)) for a, b in pts], fill=fill, width=px(width), joint="curve")

    def txt(self, x, y, s, font, fill, anchor="la"):
        self.d.text((px(x), px(y)), s, font=font, fill=fill, anchor=anchor)

    def tw(self, s, font):
        return self.d.textlength(s, font=font) / S


def check(p, cx, cy, size=52, color=GREEN, w=6):
    p.line([(cx - size * 0.34, cy + size * 0.02), (cx - size * 0.08, cy + size * 0.30),
            (cx + size * 0.38, cy - size * 0.30)], color, w)


# ---------------------------------------------------------------- backdrop
p = P()
# a dimmed hint of the result screen behind the card
p.rect(0, 0, W, 180, fill="#F3F1E8")
p.txt(56, 92, "Result", F(UI_B, 34), "#8A8578")
for i, y in enumerate((300, 700, 1050)):
    p.rr(56, y, 968, 240, 26, fill="#EFECE1")
p.rect(0, 0, W, H, fill="#101828")
p.d = ImageDraw.Draw(p.img, "RGBA")
p.d.rectangle([0, 0, W * S, H * S], fill=(16, 24, 40, 97))  # 38% dim

# ---------------------------------------------------------------- card
cw, pad = 949, 60
cx = (W - cw) / 2
inner = cw - pad * 2

# measure content first
label_h = 30
pin_v = 71
psk_v = 63
box_pad = 49
div_gap = 38
box_h = box_pad + label_h + 14 + pin_v + div_gap + 1 + div_gap + label_h + 14 + psk_v + box_pad
head_h = 126 + 33 + 70 + 8 + 30 + 26
foot_h = 36 + 1 + 66
card_h = head_h + box_h + foot_h
cy = (H - card_h) / 2

p.rr(cx, cy, cw, card_h, 30, fill=SURFACE, outline="#E3DFD2", width=1)

y = cy + 66
# badge
p.ell(W / 2 - 63, y - 63, W / 2 + 63, y + 63, fill="#E4F5EE")
check(p, W / 2, y, 56)
y += 63 + 33

p.txt(W / 2, y, "PixieDust attack succeeded", F(UI_B, 55), INK, anchor="ma")
y += 70 + 8
p.txt(W / 2, y, "TP-LINK_4ADED2", F(MONO, 30), FAINT, anchor="ma")
y += 30 + 26

# rows box
p.rr(cx + pad, y, inner, box_h, 16, fill=MONO_BG)
bx = cx + pad + box_pad
by = y + box_pad

# PIN
p.txt(W / 2, by, "PIN", F(UI_SB, 30), INDIGO, anchor="ma")
by += label_h + 14
pin_txt = "1234 5670"
p.txt(W / 2, by + pin_v / 2, pin_txt, F(MONO_B, pin_v), INK, anchor="mm")
by += pin_v + div_gap

p.rect(cx + pad + box_pad, by, inner - box_pad * 2, 1, fill="#DCD7C8")
by += div_gap + 1

# PASSWORD
p.txt(W / 2, by, "WIFI PASSWORD", F(UI_SB, 30), GREEN, anchor="ma")
by += label_h + 14
p.txt(W / 2, by + psk_v / 2, "PixieDust!2026", F(MONO_B, psk_v), INK, anchor="mm")

# footer
fy = y + box_h + 36
p.rect(cx + pad, fy, inner, 1, fill=LINE)
fy += 20
p.txt(cx + cw - pad, fy, "Copy", F(UI_SB, 36), INDIGO, anchor="ra")
p.txt(cx + cw - pad - p.tw("Copy", F(UI_SB, 36)) - 44, fy, "Close", F(UI_SB, 36),
      INK_SOFT, anchor="ra")

out = p.img.resize((W, H), Image.LANCZOS)
out.save("design_success_v3.png", "PNG")
print("wrote design_success_v3.png", out.size)
