"""Design previews for the Tools entry and the aircrack-style cracker terminal.

Run: py tools/make_v2_designs.py
Out: design_tools_v1.png
     design_crack_terminal_v1.png

No app code is touched: this only draws the intended screens.
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_crack_preview as m  # noqa: E402

W, H = m.W, m.H
px = m.px
F = m.F
UI, UI_B, UI_SB = m.UI, m.UI_B, m.UI_SB
MONO, MONO_B = m.MONO, m.MONO_B
INK, INK_SOFT, FAINT, LINE = m.INK, m.INK_SOFT, m.FAINT, m.LINE
PAPER, SURFACE, MONO_BG = m.PAPER, m.SURFACE, m.MONO_BG
INDIGO, GREEN, GREEN_SOFT = m.INDIGO, m.GREEN, m.GREEN_SOFT
TERM_BG, TERM_TEXT, TERM_INFO = m.TERM_BG, m.TERM_TEXT, m.TERM_INFO
TERM_OK, TERM_WARN, TERM_ERR, TERM_DIM = m.TERM_OK, m.TERM_WARN, m.TERM_ERR, "#8B93A3"
AMBER, RED = "#D98A00", "#B42318"
INDIGO_SOFT = "#ECEBFB"


# ------------------------------------------------------------------ glyphs

def chevron(p, x, y, colour=INK_SOFT, size=6):
    p.d.line([(px(x - size / 2), px(y - size)), (px(x + size / 2), px(y)),
              (px(x - size / 2), px(y + size))],
             fill=colour, width=max(1, int(round(px(1.5)))), joint="curve")


def icon_plane(p, x, y, s, colour):
    p.d.polygon([(px(x), px(y + s * 0.45)), (px(x + s), px(y + s * 0.2)),
                 (px(x + s * 0.42), px(y + s)), (px(x + s * 0.36), px(y + s * 0.55))],
                fill=colour)
    p.d.line([(px(x + s * 0.36), px(y + s * 0.55)), (px(x + s), px(y + s * 0.2))],
             fill=colour, width=max(1, int(round(px(0.6)))))


def icon_clock(p, cx, cy, r, colour):
    p.d.ellipse([px(cx - r), px(cy - r), px(cx + r), px(cy + r)],
                outline=colour, width=max(1, int(round(px(1.4)))))
    p.d.line([(px(cx), px(cy)), (px(cx), px(cy - r * 0.6))], fill=colour,
             width=max(1, int(round(px(1.4)))))
    p.d.line([(px(cx), px(cy)), (px(cx + r * 0.55), px(cy + r * 0.2))], fill=colour,
             width=max(1, int(round(px(1.4)))))


def icon_toolbox(p, cx, cy, s, colour):
    # a compact toolbox: lid, body, latch
    p.rr(cx - s * 0.5, cy - s * 0.1, s, s * 0.55, 1.5, outline=colour,
         width=1.4)
    p.rr(cx - s * 0.24, cy - s * 0.38, s * 0.48, s * 0.28, 1.5, outline=colour,
         width=1.4)
    p.d.line([(px(cx - s * 0.5), px(cy + s * 0.16)), (px(cx + s * 0.5), px(cy + s * 0.16))],
             fill=colour, width=max(1, int(round(px(1.4)))))
    p.d.line([(px(cx - s * 0.1), px(cy + s * 0.16)), (px(cx + s * 0.1), px(cy + s * 0.16))],
             fill=colour, width=max(1, int(round(px(2.2)))))


def icon_gear(p, cx, cy, r, colour):
    p.d.ellipse([px(cx - r * 0.45), px(cy - r * 0.45), px(cx + r * 0.45), px(cy + r * 0.45)],
                outline=colour, width=max(1, int(round(px(1.4)))))
    for i in range(8):
        a = math.pi * i / 4
        p.d.line([(px(cx + r * 0.6 * math.cos(a)), px(cy + r * 0.6 * math.sin(a))),
                  (px(cx + r * math.cos(a)), px(cy + r * math.sin(a)))],
                 fill=colour, width=max(1, int(round(px(1.4)))))


def icon_sliders(p, cx, cy, s, colour):
    """Three rails with a knob each: unambiguous 'settings' at 20sp."""
    for i, (dy, kx) in enumerate(((-0.62, 0.28), (0.0, -0.3), (0.62, 0.12))):
        y = cy + s * dy * 0.5
        p.d.line([(px(cx - s * 0.5), px(y)), (px(cx + s * 0.5), px(y))],
                 fill=colour, width=max(1, int(round(px(1.5)))))
        p.d.ellipse([px(cx + s * kx - s * 0.15), px(y - s * 0.15),
                     px(cx + s * kx + s * 0.15), px(y + s * 0.15)],
                    fill=colour)


def icon_git(p, cx, cy, s, colour):
    top = (cx - s * 0.28, cy - s * 0.33)
    bottom = (cx - s * 0.28, cy + s * 0.33)
    branch = (cx + s * 0.3, cy - s * 0.05)
    p.d.line([(px(top[0]), px(top[1])), (px(bottom[0]), px(bottom[1]))],
             fill=colour, width=max(1, int(round(px(1.6)))))
    p.d.line([(px(top[0]), px(top[1])), (px(top[0] + s * 0.25), px(top[1] + s * 0.2)),
              (px(branch[0]), px(branch[1]))],
             fill=colour, width=max(1, int(round(px(1.6)))), joint="curve")
    for (x, y) in (top, bottom, branch):
        p.d.ellipse([px(x - s * 0.13), px(y - s * 0.13), px(x + s * 0.13), px(y + s * 0.13)],
                    fill=colour)


def icon_key(p, x, y, s, colour):
    p.d.ellipse([px(x), px(y), px(x + s * 0.52), px(y + s * 0.52)],
                outline=colour, width=max(1, int(round(px(1.6)))))
    p.d.line([(px(x + s * 0.44), px(y + s * 0.44)), (px(x + s), px(y + s))],
             fill=colour, width=max(1, int(round(px(1.6)))))
    p.d.line([(px(x + s * 0.72), px(y + s * 0.82)), (px(x + s * 0.84), px(y + s * 0.70))],
             fill=colour, width=max(1, int(round(px(1.6)))))
    p.d.line([(px(x + s * 0.84), px(y + s * 0.94)), (px(x + s * 0.96), px(y + s * 0.82))],
             fill=colour, width=max(1, int(round(px(1.6)))))


def check_badge(p, cx, cy, r):
    p.d.ellipse([px(cx - r), px(cy - r), px(cx + r), px(cy + r)], fill=GREEN)
    p.d.line([(px(cx - r * 0.42), px(cy + r * 0.02)),
              (px(cx - r * 0.1), px(cy + r * 0.34)),
              (px(cx + r * 0.45), px(cy - r * 0.3))],
             fill="#FFFFFF", width=max(2, int(round(px(3.2)))),
             joint="curve")


# ------------------------------------------------------------------ pieces

def status(p):
    m.status(p)


def scan_header(p, count="4"):
    p.rr(20, 36, 40, 40, 12, fill=INDIGO)
    p.text(40, 45, "P", F(UI_B, 19), "#FFFFFF", anchor="ma")
    p.text(72, 38, "Scan network", F(UI_B, 20), INK)
    p.text(72, 65, f"{count} networks", F(UI, 11.5), FAINT)
    icon_plane(p, 254, 54, 16, INK_SOFT)
    icon_clock(p, 308, 60, 7, INK_SOFT)
    icon_toolbox(p, 360, 60, 18, INK_SOFT)


def banner(p, y):
    p.rr(20, y, 353, 34, 12, fill=MONO_BG)
    p.rr(32, y + 10, 7, 12, 2, fill=INK_SOFT)
    p.rr(30, y + 21, 11, 3, 1, fill=INK_SOFT)
    p.text(48, y + 9, "Adapter ready - wlan1", F(UI, 10.5), INK_SOFT)
    p.text(360, y + 9, "12s", F(UI, 10.5), FAINT, anchor="ra")


def bars(p, x, y, level, colour):
    for i in range(4):
        h = 4 + i * 4
        p.rr(x + i * 6, y + 20 - h, 4, h, 1,
             fill=colour if i < level else "#E3E0D6")


def network_row(p, y, ssid, bssid, band, level, colour):
    p.rr(14, y, 365, 72, 14, fill=SURFACE, outline=LINE)
    p.text(28, y + 12, ssid, F(UI_SB, 14.5), INK)
    p.text(28, y + 33, bssid, F(MONO, 9.2), INK_SOFT)
    p.text(28, y + 50, band, F(UI, 9.8), FAINT)
    bars(p, 336, y + 24, level, colour)


def bottom_bar(p):
    p.rr(14, 792, 168, 44, 20, outline=LINE)
    p.text(98, 807, "Drivers", F(UI_SB, 12.5), INK, anchor="ma")
    p.rr(192, 792, 187, 44, 22, fill=INDIGO)
    p.text(285, 807, "Scan", F(UI_SB, 13), "#FFFFFF", anchor="ma")


def tools_header(p):
    p.d.line([(px(28), px(36)), (px(22), px(42)), (px(28), px(48))],
             fill=INK, width=max(1, int(round(px(1.6)))))
    p.text(42, 26, "TOOLS", F(UI_SB, 11), FAINT)
    p.text(42, 40, "Tools", F(UI_B, 21), INK)
    p.text(42, 70, "Offline tools and preferences", F(UI, 11), INK_SOFT)


def tools_card(p, y, icon, title, sub, soft=MONO_BG):
    p.rr(20, y, 353, 76, 16, fill=SURFACE, outline=LINE)
    p.rr(30, y + 18, 40, 40, 20, fill=soft)
    icon(p, 50, y + 38)
    p.text(84, y + 15, title, F(UI_SB, 14.5), INK)
    p.text(84, y + 37, sub, F(UI, 10.2), FAINT)
    chevron(p, 356, y + 38)


# ------------------------------------------------------------------ screens

def screen_scan():
    p = m.Phone()
    status(p)
    scan_header(p)
    banner(p, 90)

    # far networks are kept: one weak row is visible at the bottom
    network_row(p, 136, "TP-LINK_4ADED2", "aa:bb:cc:dd:ee:ff",
                "2.4 GHz - ch 6 - WPA2", 4, INDIGO)
    network_row(p, 216, "Orange-5G-9C21", "11:22:33:44:55:66",
                "5 GHz - ch 44 - WPA2", 3, AMBER)
    network_row(p, 296, "DIRECT-HP-M428", "02:1a:2b:3c:4d:5e",
                "2.4 GHz - ch 11 - WPA2", 2, RED)
    network_row(p, 376, "CafeMaroc_Free", "44:55:66:77:88:99",
                "2.4 GHz - ch 1 - WPA2 - far", 1, RED)

    bottom_bar(p)
    p.save("_v2_scan.png")


def screen_tools():
    p = m.Phone()
    status(p)
    tools_header(p)

    tools_card(p, 108,
               lambda q, cx, cy: icon_key(q, cx - 10, cy - 10, 20, INDIGO),
               "WPA cracker", ".hc22000 + wordlist, CPU only",
               soft=INDIGO_SOFT)
    tools_card(p, 194,
               lambda q, cx, cy: icon_sliders(q, cx, cy, 18, INK_SOFT),
               "Settings", "Language, storage, update checks")
    tools_card(p, 280,
               lambda q, cx, cy: icon_git(q, cx, cy, 20, INK_SOFT),
               "Project on GitHub", "Source code, releases, issues")

    # a quiet mono note, same shape as the adapter banner on the scan screen
    p.rr(20, 382, 353, 36, 12, fill=MONO_BG)
    p.text(196.5, 394, "These tools work without the USB adapter.",
           F(UI, 10.2), INK_SOFT, anchor="ma")

    p.text(196.5, 812, "Pixie Dust 1.0.9", F(UI, 10), FAINT, anchor="ma")
    p.save("_v2_tools.png")


# ------------------------------------------------------ cracker screen v2

def crack_header(p):
    p.d.line([(px(28), px(38)), (px(22), px(44)), (px(28), px(50))],
             fill=INK, width=max(1, int(round(px(1.6)))))
    p.text(42, 28, "WPA CRACKER", F(UI_SB, 11), FAINT)
    p.text(42, 44, "hashcat -m 22000, dictionary", F(UI, 11.5), INK)


def inputs_card(p):
    y = 88
    p.rr(20, y, 353, 100, 16, fill=SURFACE, outline=LINE)
    p.text(34, y + 10, "HASHES", F(UI_SB, 8.5), FAINT)
    p.text(34, y + 25, "capture_4ADED2.hc22000", F(UI_SB, 13.5), INK)
    chevron(p, 356, y + 32)
    p.d.line([(px(34), px(y + 50)), (px(359), px(y + 50))],
             fill=LINE, width=1)
    p.text(34, y + 60, "WORDLIST", F(UI_SB, 8.5), FAINT)
    p.text(34, y + 75, "rockyou.txt", F(UI_SB, 13.5), INK)
    p.text(356, y + 76, "14,344,391", F(MONO, 8.8), FAINT, anchor="ra")


def progress_card(p, pct, tried, speed, left):
    y = 200
    p.rr(20, y, 353, 128, 16, fill=SURFACE, outline=LINE)
    p.text(34, y + 12, "RUN", F(UI_SB, 8.5), FAINT)
    p.text(34, y + 28, "%.1f%%" % pct, F(MONO_B, 27), INDIGO)
    p.text(360, y + 36, "%s/s" % speed, F(MONO, 12), INK, anchor="ra")
    p.text(360, y + 56, left + " left", F(UI, 9.5), FAINT, anchor="ra")

    p.rr(34, y + 82, 325, 8, 4, fill="#ECE9DF")
    p.rr(34, y + 82, max(8, 325 * pct / 100), 8, 4, fill=INDIGO)

    p.text(34, y + 100, "%s / 14,344,391 keys tested" % tried,
           F(MONO, 8.8), INK_SOFT)


def terminal_box(p, y, h, lines):
    p.rr(20, y, 353, h, 14, fill=TERM_BG)
    ty = y + 20
    for item in lines:
        if item is None:
            ty += 9
            continue
        text, font, colour, anchor, x = item
        p.text(x, ty, text, font, colour, anchor=anchor)
        ty += 17


def running_terminal(p):
    lines = [
        ("WPA CRACKER 1.0", F(MONO_B, 9.6), TERM_INFO, "ma", 196.5),
        ("hashcat -m 22000 -a 0  (dictionary)", F(MONO, 8.4), TERM_DIM, "ma", 196.5),
        None,
        ("[00:09:41] 4,500,112/14,344,391 keys tested (509.8/s)",
         F(MONO, 8.5), TERM_DIM, "la", 32),
        ("[00:10:41] 5,100,221/14,344,391 keys tested (511.2/s)",
         F(MONO, 8.5), TERM_DIM, "la", 32),
        ("[00:11:41] 5,800,004/14,344,391 keys tested (512.0/s)",
         F(MONO, 8.5), TERM_DIM, "la", 32),
        ("[00:12:41] 6,214,912/14,344,391 keys tested (512.4/s)",
         F(MONO, 8.5), TERM_TEXT, "la", 32),
        None,
        ("Time left: 7 hours, 46 minutes", F(MONO, 8.4), TERM_TEXT, "la", 32),
        ("43.3%", F(MONO_B, 8.6), TERM_INFO, "ra", 360),
        None,
        ("Testing  TP-LINK_4ADED2", F(MONO, 8.4), TERM_TEXT, "la", 32),
        ("         aa:bb:cc:dd:ee:ff", F(MONO, 8.5), TERM_DIM, "la", 32),
        ("Handshake  M2+M3", F(MONO, 8.5), TERM_DIM, "la", 32),
    ]
    terminal_box(p, 340, 300, lines)


def found_terminal(p):
    """The final aircrack block, kept short so the sheet does not cover it."""
    y = 340
    p.rr(20, y, 353, 168, 14, fill=TERM_BG)
    p.text(196.5, y + 12, "WPA CRACKER 1.0", F(MONO_B, 9.6), TERM_INFO, anchor="ma")
    p.text(196.5, y + 28, "hashcat -m 22000 -a 0  (dictionary)",
           F(MONO, 8.4), TERM_DIM, anchor="ma")
    p.text(32, y + 52, "[00:16:41] 8,204,331/14,344,391 keys tested (512.4/s)",
           F(MONO, 8.4), TERM_DIM)
    p.text(196.5, y + 74, "KEY FOUND! [ hunter2-2019 ]", F(MONO_B, 12), TERM_OK,
           anchor="ma")
    p.text(32, y + 104, "SSID       : TP-LINK_4ADED2", F(MONO, 8.6), TERM_TEXT)
    p.text(32, y + 122, "BSSID      : aa:bb:cc:dd:ee:ff", F(MONO, 8.6), TERM_TEXT)
    p.text(32, y + 140, "Handshake  : M2+M3", F(MONO, 8.6), TERM_TEXT)


def note_and_button(p, label):
    p.text(196.5, 662, "CPU only: no root, no OpenCL.", F(UI, 10), FAINT, anchor="ma")
    p.text(196.5, 674, "About a hundred guesses per second per core.",
           F(UI, 10), FAINT, anchor="ma")
    p.rr(20, 700, 353, 50, 25, fill=INDIGO)
    p.text(196.5, 719, label, F(UI_SB, 13.5), "#FFFFFF", anchor="ma")


def screen_running():
    p = m.Phone()
    status(p)
    crack_header(p)
    inputs_card(p)
    progress_card(p, 43.3, "6,214,912", "512", "7h 46m")
    running_terminal(p)
    note_and_button(p, "Stop")
    p.save("_v2_running.png")


def dim(p, alpha=120):
    base = p.img.convert("RGBA")
    overlay = Image.new("RGBA", base.size, (11, 13, 18, alpha))
    p.img = Image.alpha_composite(base, overlay).convert("RGB")
    p.d = ImageDraw.Draw(p.img)


def success_sheet(p):
    dim(p)
    # sheet, rounded at the top only
    p.rr(12, 520, 369, 360, 24, fill=SURFACE)
    p.rr(177, 533, 39, 4, 2, fill="#DCD8CC")

    check_badge(p, 196.5, 572, 22)
    p.text(196.5, 606, "PASSWORD FOUND", F(UI_SB, 10.5), GREEN, anchor="ma")
    p.text(196.5, 622, "TP-LINK_4ADED2", F(UI_SB, 16), INK, anchor="ma")
    p.text(196.5, 643, "aa:bb:cc:dd:ee:ff  -  M2+M3", F(UI, 9.6), FAINT, anchor="ma")

    p.rr(34, 664, 325, 84, 14, fill=GREEN_SOFT, outline=GREEN)
    p.text(48, 675, "PASSWORD", F(UI_SB, 8.8), GREEN)
    p.text(48, 690, "hunter2-2019", F(MONO_B, 23), GREEN)

    p.rr(34, 762, 152, 44, 22, outline=LINE)
    p.text(110, 776, "Copy", F(UI_SB, 12.5), INK, anchor="ma")
    p.rr(196, 762, 163, 44, 22, fill=GREEN)
    p.text(277.5, 776, "Save to history", F(UI_SB, 12.5), "#FFFFFF", anchor="ma")

    p.text(196.5, 826, "The run stops here. The phone vibrates once.",
           F(UI, 9.2), FAINT, anchor="ma")


def screen_found():
    p = m.Phone()
    status(p)
    crack_header(p)
    inputs_card(p)
    progress_card(p, 57.2, "8,204,331", "512", "5h 05m")
    found_terminal(p)
    success_sheet(p)
    p.save("_v2_found.png")


# ------------------------------------------------------------------ sheets

def compose(left, right, title_left, title_right, out):
    a = Image.open(left)
    b = Image.open(right)
    pad, gap, top = 90, 80, 140
    canvas = Image.new("RGB", (pad * 2 + W * 2 + gap, top + H + 90), "#E9E6DC")
    d = ImageDraw.Draw(canvas)
    d.text((pad, 58), title_left, font=ImageFont.truetype(UI_SB, 34),
           fill="#1B2430")
    d.text((pad + W + gap, 58), title_right, font=ImageFont.truetype(UI_SB, 34),
           fill="#1B2430")
    canvas.paste(a, (pad, top))
    canvas.paste(b, (pad + W + gap, top))
    canvas.save(out, "PNG")
    print("wrote", out, canvas.size)


def main():
    screen_scan()
    screen_tools()
    screen_running()
    screen_found()
    compose("_v2_scan.png", "_v2_tools.png",
            "Scan: tools icon, indigo signal, all networks",
            "Tools: cracker, settings, GitHub", "design_tools_v1.png")
    compose("_v2_running.png", "_v2_found.png",
            "Cracker: aircrack-ng style terminal",
            "Cracker: password found", "design_crack_terminal_v1.png")
    for name in ("_v2_scan.png", "_v2_tools.png", "_v2_running.png", "_v2_found.png"):
        try:
            os.remove(name)
        except OSError:
            pass


if __name__ == "__main__":
    main()
