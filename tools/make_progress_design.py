"""Renders the PixieDust attack-screen progress design mockup as a PNG.

Run:  py tools/make_progress_design.py
Out:  progress_design_v1.png
"""
from PIL import Image, ImageDraw, ImageFont

S = 2  # supersampling
W, H = 1080 * S, 2340 * S

BG = "#0B0D12"
CARD = "#12151D"
BORDER = "#262A36"
TEXT = "#D7DEE8"
DIM = "#8B93A3"
FAINT = "#4A5162"
GREEN = "#5FE0B0"
AMBER = "#FFC24B"
RED = "#FF6B6B"
CYAN = "#5AD1E6"
WHITE = "#E8EDF5"
TERM_BG = "#05070A"

FONT_DIR = "C:/Windows/Fonts/"
MONO = FONT_DIR + "consola.ttf"
MONO_B = FONT_DIR + "consolab.ttf"
UI = FONT_DIR + "segoeui.ttf"
UI_B = FONT_DIR + "segoeuib.ttf"
UI_SB = FONT_DIR + "seguisb.ttf"


def f(path, size):
    return ImageFont.truetype(path, int(size * S))


img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)


def px(v):
    return int(v * S)


def rr(x, y, w, h, r, fill=None, outline=None, width=1):
    d.rounded_rectangle([px(x), px(y), px(x + w), px(y + h)],
                        radius=px(r), fill=fill, outline=outline, width=px(width))


def text(x, y, s, font, fill, anchor="la"):
    d.text((px(x), px(y)), s, font=font, fill=fill, anchor=anchor)


def tag_and_body(line):
    for tag, kind in (("[*]", "info"), ("[+]", "ok"), ("[!]", "warn"),
                      ("[-]", "err"), ("[P]", "param")):
        if line.startswith(tag + " "):
            return tag + " ", line[len(tag) + 1:], kind
    return "", line, "info"


TAG_COLOR = {"info": WHITE, "ok": GREEN, "warn": AMBER, "err": RED, "param": CYAN}
BODY_COLOR = {"info": TEXT, "ok": GREEN, "warn": AMBER, "err": RED, "param": TEXT}

# ---------------------------------------------------------------- header
# back chevron
d.line([(px(58), px(96)), (px(40), px(112)), (px(58), px(128))],
       fill=DIM, width=px(2.5), joint="curve")
text(84, 74, "PixieDust", f(UI_SB, 30), TEXT)
text(84, 116, "attack", f(UI, 19), DIM)

# target
text(56, 196, "TP-LINK_4ADED2", f(UI_SB, 34), TEXT)
text(56, 246, "98:DA:C4:A5:C5:7E   ·   channel 6   ·   WPS 1.0", f(MONO, 17), DIM)

# live pill, top right
rr(880, 202, 144, 40, 20, fill="#17201C", outline="#28463A", width=1)
d.ellipse([px(900), px(216), px(910), px(226)], fill=GREEN)
text(920, 210, "LIVE", f(MONO_B, 16), GREEN)

# ----------------------------------------------------------- progress card
rr(56, 306, 968, 342, 24, fill=CARD, outline=BORDER, width=1)

# big percentage
text(88, 334, "62", f(UI_B, 64), WHITE)
pct_w = d.textlength("62", font=f(UI_B, 64)) / S
text(88 + pct_w + 6, 366, "%", f(UI_SB, 34), DIM)

# right meta
text(1000, 342, "00:41", f(MONO_B, 26), TEXT, anchor="ra")
text(1000, 382, "attempt 1 / 2", f(MONO, 17), DIM, anchor="ra")

# segmented rail
seg_y = 466
seg_h = 10
seg_w = (968 - 2 * 32 - 3 * 10) / 4
segs = [
    ("Capture M1–M3", 1.0, GREEN, GREEN),
    ("Offline search", 1.0, GREEN, GREEN),
    ("M4–M7 verify", 0.55, AMBER, AMBER),
    ("PSK", 0.0, FAINT, DIM),
]
for i, (label, pct, bar, label_color) in enumerate(segs):
    x = 88 + i * (seg_w + 10)
    rr(x, seg_y, seg_w, seg_h, 5, fill="#232833")
    if pct > 0:
        rr(x, seg_y, seg_w * pct, seg_h, 5, fill=bar)
    # label with index dot
    dot = label_color if pct > 0 else FAINT
    d.ellipse([px(x), px(seg_y + 24), px(x + 8), px(seg_y + 32)], fill=dot)
    active = i == 2
    text(x + 16, seg_y + 18, label, f(UI_B if active else UI, 16),
         label_color if pct > 0 else FAINT)

# status line
pulse_x, pulse_y = 96, 566
d.ellipse([px(pulse_x - 6), px(pulse_y - 6), px(pulse_x + 6), px(pulse_y + 6)],
          fill=AMBER)
text(116, 548, "Trying PIN '12345670'", f(MONO_B, 22), TEXT)
text(116, 586, "M3 captured · E-Hash1/E-Hash2 verified · sending M4",
     f(UI, 16), DIM)

# small chevrons / calculated stats at right of status
text(1000, 556, "0.84s", f(MONO, 18), CYAN, anchor="ra")
text(1000, 586, "mode RTL819x", f(MONO, 15), DIM, anchor="ra")

# ------------------------------------------------------------- terminal
term_x, term_y, term_w, term_h = 56, 672, 968, 1448
rr(term_x, term_y, term_w, term_h, 20, fill=TERM_BG, outline="#1A1F2A", width=1)

lines = [
    ("[*] Running PixieDust…", ),
    ("[*] Target: TP-LINK_4ADED2 (98:DA:C4:A5:C5:7E)  ch 6", ),
    ("[*] Scanning…", ),
    ("[*] Associating with AP…", ),
    ("[+] Associated with 98:DA:C4:A5:C5:7E (ESSID: TP-LINK_4ADED2)", ),
    ("[*] Sending EAPOL Start…", ),
    ("[*] Received Identity Request", ),
    ("[*] Sending Identity Response…", ),
    ("", ),
    ("[*] Received WPS Message M1", ),
    ("[P] E-Nonce: 3f9a1c7d0b2e4a86", ),
    ("[*] Sending WPS Message M2…", ),
    ("[P] PKR: 0b7ce21a4f6d9038b5e7c1a2d4f6083e41a", ),
    ("[P] PKE: 9d22c4f0a8b3615e7d29f0c4a1b8e63d7c30", ),
    ("[P] AuthKey: 51af0c93d7e24b68a1f5c30d9e7b2a8f9be2", ),
    ("", ),
    ("[*] Received WPS Message M3", ),
    ("[P] E-Hash1: 8c41f09a2d7b63e5c1a84f0d92b7e63a2f7a", ),
    ("[P] E-Hash2: d9037b1e5a2c8f4069d1e7b3a5c92f846b15", ),
    ("[*] Running Pixiewps…", ),
    ("[P] Mode: 3 (RTL819x)", ),
    ("[+] WPS pin: 12345670", ),
    ("[*] Time taken: 0.84s", ),
    ("[*] Trying PIN '12345670'…", ),
    ("[*] Sending WPS Message M4…", ),
    ("[+] The first half of the PIN is valid", ),
    ("[*] Sending WPS Message M6…", ),
]

font_mono = f(MONO, 19)
lh = 38
tx = term_x + 30
ty = term_y + 28
max_y = term_y + term_h - 40
last_end = tx
for (raw,) in lines:
    if ty + lh > max_y:
        break
    if not raw:
        ty += int(lh * 0.55)
        continue
    tag, body, kind = tag_and_body(raw)
    if tag:
        text(tx, ty, tag, f(MONO_B, 19), TAG_COLOR[kind])
        tw = d.textlength(tag + " ", font=f(MONO_B, 19)) / S
        text(tx + tw, ty, body, font_mono, BODY_COLOR[kind])
        last_end = tx + tw + d.textlength(body, font=font_mono) / S
    else:
        text(tx, ty, body, font_mono, BODY_COLOR[kind])
        last_end = tx + d.textlength(body, font=font_mono) / S
    ty += lh

# caret after the last line, exactly like the live terminal
d.rectangle([px(last_end + 7), px(ty - lh + 5), px(last_end + 17), px(ty - lh + 29)],
            fill=DIM)

# ---------------------------------------------------------- stop button
rr(56, 2152, 968, 92, 22, fill="#141820", outline="#39404F", width=1)
text(540, 2152 + 46, "Stop attack", f(UI_SB, 20), DIM, anchor="mm")

# bottom home indicator
rr(490, 2292, 100, 5, 2.5, fill="#2A3040")

out = img.resize((W // S, H // S), Image.LANCZOS)
out.save("progress_design_v1.png", "PNG")
print("wrote progress_design_v1.png", out.size)
