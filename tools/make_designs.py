"""Design mockups for the PixieDust app, rendered as PNG (not HTML).

Run:  py tools/make_designs.py
Out:  design_home_v2.png, design_attack_v2.png,
      design_tools_v1.png, design_result_v2.png
"""
from PIL import Image, ImageDraw, ImageFont, ImageFilter

S = 2
W, H = 1080, 2340

# ---------------------------------------------------------------- palette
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
GREEN_SOFT = "#E4F5EE"
AMBER = "#D98A00"
AMBER_SOFT = "#FDF3DF"
RED = "#B42318"
RED_SOFT = "#FDECEA"

DARK_BG = "#0B0D12"
DARK_CARD = "#12151D"
DARK_LINE = "#262A36"
DARK_TEXT = "#D7DEE8"
DARK_DIM = "#8B93A3"
T_GREEN = "#5FE0B0"
T_AMBER = "#FFC24B"
T_RED = "#FF6B6B"
T_CYAN = "#5AD1E6"
TERM = "#05070A"

FD = "C:/Windows/Fonts/"
MONO = FD + "consola.ttf"
MONO_B = FD + "consolab.ttf"
UI = FD + "segoeui.ttf"
UI_B = FD + "segoeuib.ttf"
UI_SB = FD + "seguisb.ttf"

_fonts = {}


def F(path, size):
    key = (path, round(size, 1))
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(path, int(size * S))
    return _fonts[key]


def px(v):
    return int(round(v * S))


class Phone:
    def __init__(self, bg=PAPER, dark=False):
        self.dark = dark
        self.img = Image.new("RGB", (W * S, H * S), bg)
        self.d = ImageDraw.Draw(self.img)

    def out(self):
        return self.img.resize((W, H), Image.LANCZOS)

    # ---- primitives
    def rr(self, x, y, w, h, r, fill=None, outline=None, width=1):
        self.d.rounded_rectangle(
            [px(x), px(y), px(x + w), px(y + h)],
            radius=px(r), fill=fill, outline=outline, width=px(width))

    def rect(self, x, y, w, h, fill=None, outline=None, width=1):
        self.d.rectangle([px(x), px(y), px(x + w), px(y + h)],
                         fill=fill, outline=outline, width=px(width))

    def ell(self, x0, y0, x1, y1, fill=None, outline=None, width=1):
        self.d.ellipse([px(x0), px(y0), px(x1), px(y1)],
                       fill=fill, outline=outline, width=px(width))

    def line(self, pts, fill, width=2):
        self.d.line([(px(a), px(b)) for a, b in pts], fill=fill,
                    width=px(width), joint="curve")

    def txt(self, x, y, s, font, fill, anchor="la"):
        self.d.text((px(x), px(y)), s, font=font, fill=fill, anchor=anchor)

    def tw(self, s, font):
        return self.d.textlength(s, font=font) / S


# ---------------------------------------------------------------- icons
def chevron(p, x, y, size=10, color=FAINT, w=3, direction="right"):
    if direction == "right":
        p.line([(x, y), (x + size * 0.6, y + size * 0.6), (x, y + size * 1.2)], color, w)
    elif direction == "left":
        p.line([(x + size * 0.6, y), (x, y + size * 0.6), (x + size * 0.6, y + size * 1.2)], color, w)
    elif direction == "up":
        p.line([(x, y + size * 0.6), (x + size * 0.6, y), (x + size * 1.2, y + size * 0.6)], color, w)
    else:
        p.line([(x, y), (x + size * 0.6, y + size * 0.6), (x + size * 1.2, y)], color, w)


def wifi(p, cx, cy, size=26, color=INDIGO, w=3.2):
    for r in (size * 0.34, size * 0.66, size * 0.98):
        p.d.arc([px(cx - r), px(cy - r), px(cx + r), px(cy + r)],
                start=215, end=325, fill=color, width=px(w))
    p.ell(cx - w, cy - w, cx + w, cy + w, fill=color)


def lock(p, cx, cy, size=26, color=INDIGO, w=3):
    bw, bh = size * 0.78, size * 0.58
    p.rr(cx - bw / 2, cy - bh * 0.15, bw, bh, 3, fill=color)
    p.d.arc([px(cx - bw * 0.34), px(cy - bh * 0.95),
             px(cx + bw * 0.34), px(cy + bh * 0.1)],
            start=180, end=360, fill=color, width=px(w))
    p.ell(cx - 1.6, cy + bh * 0.14, cx + 1.6, cy + bh * 0.14 + 3.2, fill=PAPER)


def clock(p, cx, cy, size=24, color=FAINT, w=2.6):
    p.ell(cx - size / 2, cy - size / 2, cx + size / 2, cy + size / 2,
          outline=color, width=w)
    p.line([(cx, cy - size * 0.26), (cx, cy), (cx + size * 0.2, cy + size * 0.12)], color, w)


def sliders(p, cx, cy, size=24, color=INK_SOFT, w=2.4):
    for k, off in enumerate((-size * 0.28, 0, size * 0.28)):
        p.line([(cx - size * 0.5, cy + off), (cx + size * 0.5, cy + off)], color, w)
        knob = (-0.18, 0.16, -0.02)[k]
        p.ell(cx + size * knob - 3, cy + off - 3, cx + size * knob + 3, cy + off + 3,
              fill=color)


def grid(p, cx, cy, size=22, color=INK_SOFT):
    s = size * 0.42
    for dx in (-s, s * 0.16):
        for dy in (-s, s * 0.16):
            p.rr(cx + dx - s * 0.36, cy + dy - s * 0.36, s * 0.72, s * 0.72, 2, fill=color)


def shield(p, cx, cy, size=24, color=GREEN, w=2.4):
    pts = [(cx, cy - size * 0.55), (cx + size * 0.5, cy - size * 0.32),
           (cx + size * 0.42, cy + size * 0.25), (cx, cy + size * 0.58),
           (cx - size * 0.42, cy + size * 0.25), (cx - size * 0.5, cy - size * 0.32)]
    p.line(pts + [pts[0]], color, w)


def qr(p, x, y, size=24, color=INK, n=25):
    """Plausible QR: finder patterns + timing rows + deterministic data modules."""
    cell = size / n
    grid = [[0] * n for _ in range(n)]

    def finder(ox, oy):
        for r in range(7):
            for c in range(7):
                edge = r in (0, 6) or c in (0, 6)
                core = 2 <= r <= 4 and 2 <= c <= 4
                grid[oy + r][ox + c] = 1 if (edge or core) else 0
                if 0 <= oy + r < n and 0 <= ox + c < n:
                    grid[oy + r][ox + c] = 1 if (edge or core) else 0
        # quiet ring
        for r in range(-1, 8):
            for c in range(-1, 8):
                rr_, cc_ = oy + r, ox + c
                if 0 <= rr_ < n and 0 <= cc_ < n and (r in (-1, 7) or c in (-1, 7)):
                    grid[rr_][cc_] = 0

    finder(0, 0)
    finder(n - 7, 0)
    finder(0, n - 7)

    for i in range(8, n - 8):
        grid[6][i] = i % 2
        grid[i][6] = (i + 1) % 2

    seed = 0x5EED1234
    for r in range(n):
        for c in range(n):
            if grid[r][c]:
                continue
            if (r < 9 and c < 9) or (r < 9 and c > n - 10) or (r > n - 10 and c < 9):
                continue
            seed = (1103515245 * seed + 12345) & 0xFFFFFFFF
            grid[r][c] = 1 if (seed >> 16) & 1 else 0

    for r in range(n):
        for c in range(n):
            if grid[r][c]:
                p.d.rectangle(
                    [px(x + c * cell), px(y + r * cell),
                     px(x + c * cell + cell + 0.35), px(y + r * cell + cell + 0.35)],
                    fill=color)


def copy_icon(p, cx, cy, size=20, color=INK_SOFT):
    p.rr(cx - size * 0.42, cy - size * 0.5, size * 0.62, size * 0.7, 2,
         outline=color, width=1.8)
    p.rr(cx - size * 0.12, cy - size * 0.2, size * 0.62, size * 0.7, 2,
         fill=PAPER, outline=color, width=1.8)


def share_icon(p, cx, cy, size=20, color=INK_SOFT):
    r = size * 0.11
    p.ell(cx - size * 0.42 - r, cy - r, cx - size * 0.42 + r, cy + r, fill=color)
    p.ell(cx + size * 0.42 - r, cy - size * 0.34 - r, cx + size * 0.42 + r,
          cy - size * 0.34 + r, fill=color)
    p.ell(cx + size * 0.42 - r, cy + size * 0.34 - r, cx + size * 0.42 + r,
          cy + size * 0.34 + r, fill=color)
    p.line([(cx - size * 0.3, cy - size * 0.03), (cx + size * 0.3, cy - size * 0.3)], color, 1.8)
    p.line([(cx - size * 0.3, cy + size * 0.03), (cx + size * 0.3, cy + size * 0.3)], color, 1.8)


def chart_icon(p, cx, cy, size=22, color=INDIGO):
    for i, h in enumerate((0.35, 0.62, 0.45, 0.85)):
        x = cx - size * 0.42 + i * size * 0.25
        p.rr(x, cy + size * 0.45 - size * h, size * 0.14, size * h, 1.5, fill=color)


def terminal_icon(p, cx, cy, size=22, color=INK_SOFT):
    p.rr(cx - size * 0.55, cy - size * 0.42, size * 1.1, size * 0.84, 3,
         outline=color, width=1.8)
    p.line([(cx - size * 0.22, cy - size * 0.12), (cx - size * 0.04, cy + size * 0.06),
            (cx - size * 0.22, cy + size * 0.24)], color, 1.8)
    p.line([(cx + size * 0.08, cy + size * 0.24), (cx + size * 0.3, cy + size * 0.24)], color, 1.8)


def signal(p, x, y, bars=4, color=INK, base=18, w=3, gap=3):
    heights = [base * 0.28, base * 0.48, base * 0.7, base * 1.0]
    for i in range(bars):
        p.rr(x + i * (w + gap), y + base - heights[i], w, heights[i], 1, fill=color)


def status_bar(p, dark=False):
    fg = DARK_TEXT if dark else INK
    dim = DARK_DIM if dark else INK_SOFT
    p.txt(56, 26, "9:41", F(UI_SB, 21), fg)
    # signal
    for i, h in enumerate((6, 9, 12, 15)):
        p.rr(870 + i * 8, 40 - h, 5, h, 1, fill=fg)
    # wifi
    for r in (5, 9.5, 14):
        p.d.arc([px(930 - r), px(46 - r), px(930 + r), px(46 + r)],
                start=215, end=325, fill=fg, width=px(2.2))
    p.ell(928.5, 44.5, 931.5, 47.5, fill=fg)
    # battery
    p.rr(966, 30, 34, 16, 4, outline=fg, width=1.8)
    p.rr(970, 34, 25, 8, 2, fill=fg)
    p.rr(1002, 35, 3, 6, 1, fill=fg)
    # home indicator
    p.rr(490, 2312, 100, 5, 2.5, fill="#2A3040" if dark else "#D0CCC0")


# ---------------------------------------------------------------- widgets
def pill(p, x, y, label, fg, bg, size=14, h=32, pad=14, outline=None, bold=True):
    f = F(UI_SB if bold else UI, size)
    w = p.tw(label, f) + pad * 2
    p.rr(x, y, w, h, h / 2, fill=bg, outline=outline, width=1)
    p.txt(x + pad, y + h / 2, label, f, fg, anchor="lm")
    return w


def section_label(p, x, y, label, color=FAINT):
    p.txt(x, y, label, F(UI_SB, 13), color)


def nav_bar(p, active):
    p.rect(0, 2186, W, H - 2186, fill=SURFACE)
    p.rect(0, 2186, W, 1, fill=LINE)
    items = [("Scan", "scan"), ("Vault", "vault"), ("Tools", "tools")]
    for i, (label, kind) in enumerate(items):
        cx = 180 + i * 360
        on = kind == active
        col = INDIGO if on else FAINT
        if on:
            p.rr(cx - 34, 2214, 68, 34, 17, fill=INDIGO_SOFT)
        if kind == "scan":
            wifi(p, cx, 2226, 20, col, 2.6)
        elif kind == "vault":
            lock(p, cx, 2232, 20, col, 2.4)
        else:
            grid(p, cx, 2231, 18, col)
        p.txt(cx, 2262, label, F(UI_SB if on else UI, 14), col, anchor="ma")


def header(p, title, subtitle=None, back=False, right=None, dark=False):
    fg = DARK_TEXT if dark else INK
    dim = DARK_DIM if dark else INK_SOFT
    x = 56
    if back:
        chevron(p, 58, 92, 12, fg, 3, "left")
        x = 96
    p.txt(x, 82, title, F(UI_B, 34), fg)
    if subtitle:
        p.txt(x, 128, subtitle, F(UI, 17), dim)
    if right == "gear":
        sliders(p, 1000, 108, 24, dim, 2.2)
    elif right == "share":
        share_icon(p, 1000, 106, 24, dim)
    elif right == "dots":
        for i in range(3):
            p.ell(996, 96 + i * 8, 1002, 102 + i * 8, fill=dim)


def card(p, x, y, w, h, r=24, fill=SURFACE, outline=LINE):
    p.rr(x, y, w, h, r, fill=fill, outline=outline, width=1)


# ---------------------------------------------------------------- SCREEN: home
NETS = [
    ("TP-LINK_4ADED2", "98:DA:C4:A5:C5:7E", 6, "2.4 GHz", 1, 4, "PIXIE"),
    ("MarocTelecom_5G", "4C:1B:86:22:9A:10", 44, "5 GHz", 0, 3, "WPS"),
    ("Orange-3F2A", "A0:2B:B8:3F:2A:11", 1, "2.4 GHz", 2, 4, "PIXIE"),
    ("inwi-Home", "5C:E2:8C:71:04:BB", 11, "2.4 GHz", 0, 2, "WPS"),
    ("TP-LINK_A21C", "10:27:F5:6A:21:C3", 3, "2.4 GHz", 0, 3, "LOCKED"),
    ("MEDIACOM-8821", "E8:94:F6:88:21:0A", 9, "2.4 GHz", 1, 2, "WPS"),
    ("HUAWEI-B315", "D4:6E:0E:B3:15:77", 6, "2.4 GHz", 0, 3, "PIXIE"),
    ("D-Link_DIR-615", "B8:A3:86:44:0D:21", 1, "2.4 GHz", 0, 1, "WPS"),
    ("Netgear_5G", "2C:30:33:7A:1E:92", 149, "5 GHz", 1, 2, "WPS"),
    ("TP-LINK_E8F0", "50:C7:BF:E8:F0:12", 8, "2.4 GHz", 0, 4, "WPS"),
    ("MarocTelecom_2G", "00:1D:AA:4B:7C:30", 4, "2.4 GHz", 2, 2, "PIXIE"),
    ("SFR_8C21", "3C:A6:2F:8C:21:9D", 13, "2.4 GHz", 0, 1, "WPS"),
]


def screen_home():
    p = Phone(PAPER)
    status_bar(p)
    header(p, "Networks", "12 nearby · 7 WPS · 4 Pixie-ready", right="gear")

    # adapter strip
    p.rr(56, 186, 968, 58, 14, fill=MONO_BG)
    p.ell(78, 208, 88, 218, fill=GREEN)
    p.txt(102, 186 + 19, "Realtek 8812AU  ·  monitoring ch 6", F(MONO, 16), INK_SOFT)
    p.txt(992, 186 + 19, "Change", F(UI_SB, 16), INDIGO, anchor="ra")

    # filters
    x = 56
    x += pill(p, x, 272, "All 12", SURFACE, INDIGO) + 10
    x += pill(p, x, 272, "Pixie 4", GREEN, GREEN_SOFT) + 10
    x += pill(p, x, 272, "Locked 1", RED, RED_SOFT) + 10
    x += pill(p, x, 272, "5 GHz 2", INK_SOFT, SURFACE, outline=LINE) + 10
    p.txt(978, 272 + 7, "Sort", F(UI_SB, 15), FAINT)
    chevron(p, 1017, 276, 8, FAINT, 2.4, "down")

    # list card
    top, lh = 336, 122
    card(p, 40, top, 1000, lh * 12 + 2, r=26)
    for i, (ssid, mac, ch, band, clients, sig, kind) in enumerate(NETS):
        y = top + i * lh
        if i:
            p.rect(72, y, 936, 1, fill=LINE)
        color = GREEN if kind == "PIXIE" else (RED if kind == "LOCKED" else INDIGO)
        signal(p, 76, y + 50, sig, color, 20, 3.4, 3.6)
        p.txt(118, y + 24, ssid, F(UI_SB, 25), INK)
        meta = f"{mac}  ·  ch {ch}  ·  {band}"
        if clients:
            meta += f"  ·  {clients} client" + ("s" if clients > 1 else "")
        p.txt(118, y + 66, meta, F(MONO, 15.5), FAINT)

        label = kind
        fg, bg = (GREEN, GREEN_SOFT) if kind == "PIXIE" else (
            (RED, RED_SOFT) if kind == "LOCKED" else (INDIGO, INDIGO_SOFT))
        w = p.tw(label, F(UI_SB, 12.5)) + 22
        pill(p, 986 - w, y + 46, label, fg, bg, size=12.5, h=30, pad=11)
        chevron(p, 1006, y + 55, 9, "#B9B4A6", 2.6)

    # scan button
    p.txt(540, 1928, "Last scan 12 s ago  ·  next in 18 s", F(MONO, 14), FAINT, anchor="ma")
    p.rr(56, 1982, 968, 82, 22, fill=INDIGO)
    wifi(p, 486, 2023, 20, "#FFFFFF", 2.8)
    p.txt(516, 2023, "Scan again", F(UI_SB, 20), "#FFFFFF", anchor="lm")

    nav_bar(p, "scan")
    return p.out()


# ---------------------------------------------------------------- SCREEN: attack
ATTACK_LINES = [
    ("[*] Running PixieDust…", "info"),
    ("[*] Target: TP-LINK_4ADED2 (98:DA:C4:A5:C5:7E)  ch 6", "info"),
    ("[*] Associating with AP…", "info"),
    ("[+] Associated with 98:DA:C4:A5:C5:7E (ESSID: TP-LINK_4ADED2)", "ok"),
    ("[*] Sending EAPOL Start…", "info"),
    ("[*] Received Identity Request", "info"),
    ("[*] Sending Identity Response…", "info"),
    ("", None),
    ("[*] Received WPS Message M1", "info"),
    ("[P] E-Nonce: 3f9a1c7d0b2e4a86", "param"),
    ("[*] Sending WPS Message M2…", "info"),
    ("[P] PKR: 0b7ce21a4f6d9038b5e7c1a2d4f6083e…", "param"),
    ("[P] PKE: 9d22c4f0a8b3615e7d29f0c4a1b8e63d…", "param"),
    ("[P] AuthKey: 51af0c93d7e24b68a1f5c30d9e7b2a8f…", "param"),
    ("", None),
    ("[*] Received WPS Message M3", "info"),
    ("[P] E-Hash1: 8c41f09a2d7b63e5c1a84f0d92b7e63a…", "param"),
    ("[P] E-Hash2: d9037b1e5a2c8f4069d1e7b3a5c92f84…", "param"),
    ("[*] Running Pixiewps…", "info"),
    ("[P] Mode: 3 (RTL819x)", "param"),
    ("[+] WPS pin: 12345670", "ok"),
    ("[*] Time taken: 0.84s", "info"),
    ("[*] Trying PIN '12345670'…", "info"),
    ("[*] Sending WPS Message M4…", "info"),
    ("[*] Received WSC NACK", "info"),
    ("[-] Error: wrong PIN code", "err"),
    ("", None),
    ("[*] Running Pixiewps…", "info"),
    ("[P] Mode: 5 (eCos simple)", "param"),
    ("[+] WPS pin: 87654321", "ok"),
    ("[*] Time taken: 1.12s", "info"),
    ("[*] Trying PIN '87654321'…", "info"),
    ("[*] Received WPS Message M1", "info"),
    ("[P] E-Nonce: 7b21e0f4c9a83d56", "param"),
    ("[*] Sending WPS Message M2…", "info"),
    ("[P] PKR: 3c90a7e1f5d24b68c0e9a13d7f4b2658…", "param"),
    ("[P] PKE: 6a1f93c0d7b248e5a9c30f1d6b8e274c…", "param"),
    ("[P] AuthKey: f0c31a9d7e24b685c1f0a3d9e7b2658a…", "param"),
    ("[*] Received WPS Message M3", "info"),
    ("[P] E-Hash1: 2b7e63a2f7a8c41f09a2d7b63e5c1a84…", "param"),
    ("[P] E-Hash2: 6b15d9037b1e5a2c8f4069d1e7b3a5c9…", "param"),
    ("[*] Sending WPS Message M4…", "info"),
    ("[*] Received WPS Message M5", "info"),
    ("[+] The first half of the PIN is valid", "ok"),
    ("[*] Sending WPS Message M6…", "info"),
    ("[*] Received WPS Message M7", "info"),
    ("[+] WPS PIN: 87654321", "ok"),
    ("[*] Decrypting settings…", "info"),
]
TAG_COL = {"info": DARK_TEXT, "ok": T_GREEN, "warn": T_AMBER, "err": T_RED, "param": T_CYAN}
BODY_COL = {"info": DARK_TEXT, "ok": T_GREEN, "warn": T_AMBER, "err": T_RED, "param": DARK_TEXT}


def screen_attack():
    p = Phone(DARK_BG, dark=True)
    status_bar(p, dark=True)

    # header
    chevron(p, 58, 92, 12, DARK_TEXT, 3, "left")
    p.txt(96, 80, "TP-LINK_4ADED2", F(UI_B, 31), DARK_TEXT)
    p.txt(96, 124, "98:DA:C4:A5:C5:7E  ·  ch 6", F(MONO, 15), DARK_DIM)
    p.rr(884, 92, 140, 42, 21, fill="#16251F", outline="#2C4A3D", width=1)
    p.ell(904, 109, 914, 119, fill=T_GREEN)
    p.txt(924, 112, "LIVE", F(MONO_B, 15), T_GREEN, anchor="lm")

    # progress block
    p.txt(56, 204, "92", F(UI_B, 62), DARK_TEXT)
    p.txt(56 + p.tw("92", F(UI_B, 62)) + 4, 238, "%", F(UI_SB, 30), DARK_DIM)
    p.txt(1024, 214, "01:12", F(MONO_B, 25), DARK_TEXT, anchor="ra")
    p.txt(1024, 252, "attempt 2 / 2", F(MONO, 15), DARK_DIM, anchor="ra")

    segs = [("Capture M1–M3", 1.0, T_GREEN), ("Offline search", 1.0, T_GREEN),
            ("M4–M7 verify", 1.0, T_GREEN), ("PSK", 0.45, T_AMBER)]
    gap = 10
    seg_w = (968 - 3 * gap) / 4
    for i, (label, pct, col) in enumerate(segs):
        x = 56 + i * (seg_w + gap)
        p.rr(x, 318, seg_w, 9, 4.5, fill="#232833")
        if pct:
            p.rr(x, 318, seg_w * pct, 9, 4.5, fill=col)
        dot = col if pct else "#39404F"
        p.ell(x, 348, x + 7, 355, fill=dot)
        active = i == 3
        p.txt(x + 14, 340, label, F(UI_SB if active else UI, 14.5),
              col if pct else "#6B7385")

    p.ell(61, 411, 73, 423, fill=T_AMBER)
    p.txt(86, 398, "Decrypting WPS M7…", F(MONO_B, 21), DARK_TEXT)
    p.txt(86, 430, "PIN accepted · reading the encrypted settings", F(UI, 15), DARK_DIM)
    p.txt(1024, 402, "1.12s", F(MONO, 16), T_CYAN, anchor="ra")
    p.txt(1024, 430, "mode eCos", F(MONO, 14), DARK_DIM, anchor="ra")

    # terminal, edge to edge
    top = 488
    p.rect(0, top, W, 2340 - top, fill=TERM)
    p.rect(0, top, W, 1, fill="#161B26")
    tx, ty, lh = 48, top + 22, 33
    for raw, kind in ATTACK_LINES:
        if not raw:
            ty += 15
            continue
        tag, body = raw.split(" ", 1)
        tf = F(MONO_B, 17.5)
        p.txt(tx, ty, tag, tf, TAG_COL[kind])
        ox = p.tw(tag + " ", tf)
        p.txt(tx + ox, ty, body, F(MONO, 17.5), BODY_COL[kind])
        ty += lh
    p.rect(tx, ty + 2, 9, 21, fill=DARK_DIM)

    # bottom action bar
    p.rect(0, 2136, W, 204, fill="#0E1118")
    p.rect(0, 2136, W, 1, fill="#1C2230")
    p.rr(56, 2160, 968, 78, 20, fill="#141A22", outline="#3A2A2E", width=1)
    p.txt(540, 2199, "Stop attempt", F(UI_SB, 19), T_RED, anchor="mm")
    return p.out()


# ---------------------------------------------------------------- SCREEN: tools
def screen_tools():
    p = Phone(PAPER)
    status_bar(p)
    header(p, "Tools", "Everything that does not need an attack", right="dots")

    # featured
    card(p, 56, 178, 968, 150, r=26, fill=INDIGO_SOFT, outline="#DAD8FA")
    p.rr(84, 208, 56, 56, 18, fill=SURFACE)
    # calculator glyph
    p.rr(100, 224, 24, 26, 3, outline=INDIGO, width=2)
    p.line([(106, 232), (118, 232)], INDIGO, 1.8)
    for r in range(2):
        for c in range(2):
            p.ell(105 + c * 7, 238 + r * 6, 108 + c * 7, 241 + r * 6, fill=INDIGO)
    p.txt(160, 202, "WPS PIN calculator", F(UI_SB, 24), INK)
    p.txt(160, 236, "Default PINs from a BSSID — 12 vendor algorithms", F(UI, 16), INK_SOFT)
    pill(p, 160, 270, "OFFLINE", INDIGO, SURFACE, size=12, h=28, pad=10)
    chevron(p, 980, 244, 11, INDIGO, 2.8)

    section_label(p, 56, 364, "QUICK TOOLS")

    tools = [
        ("Wi-Fi QR", "Scan to join", "qr", GREEN, GREEN_SOFT),
        ("Hashcat export", ".22000 + command", "hash", AMBER, AMBER_SOFT),
        ("Channel graph", "2.4 / 5 GHz load", "chart", INDIGO, INDIGO_SOFT),
        ("Log export", "Share a run as .txt", "term", INK_SOFT, MONO_BG),
    ]
    cw, ch = 468, 196
    for i, (title, sub, kind, col, soft) in enumerate(tools):
        x = 56 + (i % 2) * (cw + 32)
        y = 392 + (i // 2) * (ch + 24)
        card(p, x, y, cw, ch, r=24)
        p.rr(x + 26, y + 26, 52, 52, 16, fill=soft)
        cx, cy = x + 52, y + 52
        if kind == "qr":
            qr(p, cx - 13, cy - 13, 26, col)
        elif kind == "hash":
            p.txt(cx, cy, "#", F(MONO_B, 26), col, anchor="mm")
        elif kind == "chart":
            chart_icon(p, cx, cy, 26, col)
        else:
            terminal_icon(p, cx, cy, 25, col)
        p.txt(x + 26, y + 96, title, F(UI_SB, 20), INK)
        p.txt(x + 26, y + 126, sub, F(UI, 15), INK_SOFT)
        chevron(p, x + cw - 34, y + 102, 9, "#B9B4A6", 2.4)

    section_label(p, 56, 858, "ADAPTER TOOLS")

    rows = [
        ("Batch queue", "One attempt per network, in order", "clock", AMBER),
        ("Channel analyser", "Live RSSI + congestion per channel", "chart", INDIGO),
        ("Adapter diagnostics", "Chipset, driver and USB health", "term", INK_SOFT),
    ]
    for i, (title, sub, kind, col) in enumerate(rows):
        y = 888 + i * 96
        card(p, 56, y, 968, 84, r=20)
        cx, cy = 96, y + 42
        if kind == "clock":
            clock(p, cx, cy, 24, col, 2.4)
        elif kind == "chart":
            chart_icon(p, cx, cy, 22, col)
        else:
            terminal_icon(p, cx, cy, 21, col)
        p.txt(134, y + 18, title, F(UI_SB, 18), INK)
        p.txt(134, y + 46, sub, F(UI, 14), INK_SOFT)
        chevron(p, 980, y + 36, 9, "#B9B4A6", 2.4)

    # safety note
    card(p, 56, 1244, 968, 112, r=22, fill=GREEN_SOFT, outline="#CDEBDD")
    shield(p, 100, 1300, 28, GREEN, 2.4)
    p.txt(134, 1268, "One attempt per run", F(UI_SB, 18), GREEN)
    p.txt(134, 1298, "No retries, no lockout bypass, no hidden traffic.", F(UI, 15), GREEN)

    # recent
    section_label(p, 56, 1404, "RECENT")
    recent = [
        ("PIN 1234 5670", "TP-LINK_4ADED2  ·  2 h ago", "copy"),
        ("Handshake  .pcap", "4C:1B:86:22:9A:10  ·  yesterday", "copy"),
        ("Hashcat export", "3 days ago  ·  .22000", "copy"),
    ]
    for i, (title, sub, kind) in enumerate(recent):
        y = 1436 + i * 96
        card(p, 56, y, 968, 84, r=20)
        copy_icon(p, 96, y + 42, 18, INK_SOFT) if kind == "copy" else None
        p.txt(134, y + 18, title, F(UI_SB, 18), INK)
        p.txt(134, y + 46, sub, F(UI, 14), INK_SOFT)
        chevron(p, 980, y + 36, 9, "#B9B4A6", 2.4)

    # vendor database
    card(p, 56, 1730, 968, 92, r=20, fill=MONO_BG, outline=MONO_BG)
    p.txt(88, 1748, "Vendor database", F(UI_SB, 17), INK)
    p.txt(88, 1778, "12 algorithms  ·  updated Nov 2026", F(MONO, 14), INK_SOFT)
    chevron(p, 980, 1766, 9, FAINT, 2.4)

    nav_bar(p, "tools")
    return p.out()


# ---------------------------------------------------------------- SCREEN: pin calculator
def screen_pin():
    p = Phone(PAPER)
    status_bar(p)
    header(p, "WPS PIN calculator", "Offline · no adapter needed", back=True)

    card(p, 56, 186, 968, 148, r=24)
    section_label(p, 88, 208, "BSSID")
    p.txt(88, 236, "98:DA:C4:A5:C5:7E", F(MONO_B, 25), INK)
    p.rr(842, 216, 150, 48, 14, fill=MONO_BG)
    p.txt(852, 230, "Paste", F(UI_SB, 14), INK_SOFT)
    p.txt(920, 230, "Scan", F(UI_SB, 14), INDIGO)

    card(p, 56, 356, 968, 118, r=24)
    p.txt(88, 378, "Detected vendor", F(UI, 15), FAINT)
    p.txt(88, 404, "TP-Link  ·  2 default algorithms", F(UI_SB, 20), INK)
    pill(p, 862, 396, "MATCH", GREEN, GREEN_SOFT, size=12, h=30, pad=11)

    section_label(p, 56, 512, "CANDIDATE PINS")
    pins = [("ComputePIN (TP-Link)", "12345670", True),
            ("D-Link / CAME", "24680135", False),
            ("Arris / Motorola", "88123409", False)]
    for i, (name, pin, best) in enumerate(pins):
        y = 542 + i * 118
        card(p, 56, y, 968, 106, r=22,
             fill=GREEN_SOFT if best else SURFACE,
             outline="#CDEBDD" if best else LINE)
        p.txt(88, y + 20, name, F(UI_SB, 17), INK)
        p.txt(88, y + 52, pin, F(MONO_B, 30), INDIGO if best else INK)
        p.rr(852, y + 28, 138, 50, 14, fill=SURFACE if best else MONO_BG)
        copy_icon(p, 886, y + 53, 18, INK_SOFT)
        p.txt(906, y + 53, "Copy", F(UI_SB, 14), INK_SOFT, anchor="lm")

    # note
    p.rr(56, 930, 968, 96, 20, fill=MONO_BG)
    p.txt(84, 950, "Nothing is sent to the router.", F(UI_SB, 16), INK)
    p.txt(84, 978, "A wrong default PIN still costs a lockout slot if used live.", F(UI, 14), INK_SOFT)

    # use it
    p.rr(56, 1062, 968, 82, 22, fill=INDIGO)
    p.txt(540, 1103, "Use this PIN in a run", F(UI_SB, 19), "#FFFFFF", anchor="mm")

    # recent calculations
    section_label(p, 56, 1204, "RECENTLY CALCULATED")
    recents = [
        ("TP-LINK_A21C", "10:27:F5:6A:21:C3", "12345670", "2 h ago"),
        ("HUAWEI-B315", "D4:6E:0E:B3:15:77", "24680135", "yesterday"),
        ("D-Link_DIR-615", "B8:A3:86:44:0D:21", "88123409", "3 days ago"),
    ]
    for i, (ssid, mac, pin, when) in enumerate(recents):
        y = 1236 + i * 100
        card(p, 56, y, 968, 88, r=20)
        p.txt(88, y + 16, ssid, F(UI_SB, 17), INK)
        p.txt(88, y + 46, mac, F(MONO, 14), FAINT)
        p.txt(900, y + 22, pin, F(MONO_B, 19), INDIGO, anchor="ra")
        p.txt(900, y + 50, when, F(UI, 13), FAINT, anchor="ra")

    # algorithm card
    card(p, 56, 1556, 968, 150, r=22)
    p.txt(88, 1576, "How the default PIN is built", F(UI_SB, 17), INK)
    p.txt(88, 1610, "MAC  →  OUI map  →  vendor algorithm", F(MONO, 14), INK_SOFT)
    p.txt(88, 1636, "check 8th digit = WPS checksum", F(MONO, 14), INK_SOFT)
    p.txt(88, 1662, "0 frames sent  ·  < 1 ms  ·  100% offline", F(MONO, 14), GREEN)

    nav_bar(p, "tools")
    return p.out()


# ---------------------------------------------------------------- SCREEN: result
def screen_result():
    p = Phone(PAPER)
    status_bar(p)
    header(p, "Result", back=True, right="share")

    # hero
    card(p, 56, 176, 968, 170, r=26)
    pill(p, 88, 204, "PIN + PSK recovered", GREEN, GREEN_SOFT, size=13, h=32, pad=12)
    p.txt(88, 252, "TP-LINK_4ADED2", F(UI_SB, 28), INK)
    p.txt(88, 292, "98:DA:C4:A5:C5:7E  ·  1 attempt  ·  41 s", F(MONO, 15), FAINT)
    signal(p, 940, 286, 4, GREEN, 22, 3.4, 3.6)

    # PSK card
    card(p, 56, 372, 968, 236, r=26)
    p.txt(88, 396, "WPA / WPA2 password", F(UI, 15), FAINT)
    p.txt(88, 426, "PixieDust!2026", F(MONO_B, 32), INK)
    p.rr(88, 494, 240, 48, 14, fill=MONO_BG)
    copy_icon(p, 118, 518, 18, INK_SOFT)
    p.txt(140, 518, "Copy", F(UI_SB, 15), INK_SOFT, anchor="lm")
    p.rr(340, 494, 200, 48, 14, fill=MONO_BG)
    qr(p, 360, 504, 26, INK_SOFT)
    p.txt(398, 518, "QR", F(UI_SB, 15), INK_SOFT, anchor="lm")
    p.rr(552, 494, 240, 48, 14, fill=MONO_BG)
    share_icon(p, 582, 518, 18, INK_SOFT)
    p.txt(604, 518, "Share", F(UI_SB, 15), INK_SOFT, anchor="lm")

    # PIN row
    card(p, 56, 634, 968, 116, r=24)
    p.txt(88, 660, "WPS PIN", F(UI, 15), FAINT)
    p.txt(88, 690, "1234 5670", F(MONO_B, 27), INK)
    p.rr(852, 666, 138, 50, 14, fill=MONO_BG)
    copy_icon(p, 886, 691, 18, INK_SOFT)
    p.txt(906, 691, "Copy", F(UI_SB, 14), INK_SOFT, anchor="lm")

    # details disclosure
    card(p, 56, 776, 968, 190, r=24)
    p.txt(88, 800, "Details", F(UI_SB, 18), INK)
    chevron(p, 980, 806, 9, FAINT, 2.6, "up")
    p.txt(88, 842, "Vendor     TP-Link", F(MONO, 15), INK_SOFT)
    p.txt(88, 872, "Model      Archer C50", F(MONO, 15), INK_SOFT)
    p.txt(88, 902, "Clients    1 connected", F(MONO, 15), INK_SOFT)
    p.txt(88, 932, "Capture    complete  ·  M1–M7", F(MONO, 15), INK_SOFT)

    # join QR
    card(p, 56, 996, 968, 320, r=26)
    qr(p, 88, 1030, 180, INK)
    p.txt(300, 1034, "Join from another device", F(UI_SB, 21), INK)
    p.txt(300, 1072, "Scan the code with a phone camera.", F(UI, 15), INK_SOFT)
    p.txt(300, 1104, "WIFI:T:WPA;", F(MONO, 13), FAINT)
    p.txt(300, 1128, "S:TP-LINK_4ADED2;", F(MONO, 13), FAINT)
    p.txt(300, 1152, "P:PixieDust!2026;;", F(MONO, 13), FAINT)
    pill(p, 300, 1192, "SAVE QR IMAGE", INDIGO, INDIGO_SOFT, size=12, h=30, pad=11)

    # next steps
    card(p, 56, 1346, 968, 330, r=26)
    section_label(p, 88, 1368, "NEXT STEPS")
    steps = [
        ("wifi", GREEN, GREEN_SOFT, "Join the network", "Copy the password or scan the QR"),
        ("shield", GREEN, GREEN_SOFT, "Turn WPS off", "Leaving it on keeps the router exposed"),
        ("lock", AMBER, AMBER_SOFT, "Saved to Vault", "Stays on this device · export anytime"),
    ]
    for i, (kind, col, soft, title, sub) in enumerate(steps):
        y = 1400 + i * 88
        if i:
            p.rect(88, y - 8, 904, 1, fill=LINE)
        p.rr(88, y + 12, 44, 44, 14, fill=soft)
        if kind == "wifi":
            wifi(p, 110, y + 34, 18, col, 2.2)
        elif kind == "shield":
            shield(p, 110, y + 34, 22, col, 2.2)
        else:
            lock(p, 110, y + 34, 20, col, 2.2)
        p.txt(150, y + 6, title, F(UI_SB, 17), INK)
        p.txt(150, y + 34, sub, F(UI, 14), INK_SOFT)

    p.txt(540, 1712, "Credentials never leave this device.", F(MONO, 13), FAINT, anchor="ma")

    # bottom actions
    p.rr(56, 2042, 968, 82, 22, fill=INDIGO)
    p.txt(540, 2083, "Done", F(UI_SB, 20), "#FFFFFF", anchor="mm")
    p.txt(540, 2142, "Run again", F(UI_SB, 16), FAINT, anchor="mm")

    nav_bar(p, "vault")
    return p.out()


# ---------------------------------------------------------------- compose
def compose_two(left, right, label_l, label_r, out, bg="#E9E6DC"):
    pad, gap, top = 90, 70, 130
    cw = 1080 * 2 + gap + pad * 2
    chh = 2340 + top + 70
    canvas = Image.new("RGB", (cw, chh), bg)
    d = ImageDraw.Draw(canvas)
    f = ImageFont.truetype(UI_SB, 30)
    d.text((pad, 52), label_l, font=f, fill="#1B2430")
    d.text((pad + 1080 + gap, 52), label_r, font=f, fill="#1B2430")
    canvas.paste(left, (pad, top))
    canvas.paste(right, (pad + 1080 + gap, top))
    canvas.save(out, "PNG")
    print("wrote", out, canvas.size)


if __name__ == "__main__":
    home = screen_home()
    home.save("design_home_v2.png", "PNG")
    print("wrote design_home_v2.png", home.size)

    attack = screen_attack()
    attack.save("design_attack_v2.png", "PNG")
    print("wrote design_attack_v2.png", attack.size)

    result = screen_result()
    result.save("design_result_v2.png", "PNG")
    print("wrote design_result_v2.png", result.size)

    compose_two(screen_tools(), screen_pin(), "Tools hub", "WPS PIN calculator",
                "design_tools_v1.png")
