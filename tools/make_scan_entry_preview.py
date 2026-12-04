"""Preview of the scan screen with the new offline-cracker entry.

Run: py tools/make_scan_entry_preview.py
Out: design_scan_entry.png
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_crack_preview as m  # noqa: E402

W, H = m.W, m.H
px = m.px
F = m.F
UI, UI_B, UI_SB, MONO, MONO_B = m.UI, m.UI_B, m.UI_SB, m.MONO, m.MONO_B
INK, INK_SOFT, FAINT, LINE = m.INK, m.INK_SOFT, m.FAINT, m.LINE
INDIGO, PAPER, SURFACE, MONO_BG = m.INDIGO, m.PAPER, m.SURFACE, m.MONO_BG
TERM_BG = m.TERM_BG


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


def icon_gear(p, cx, cy, r, colour):
    p.d.ellipse([px(cx - r * 0.45), px(cy - r * 0.45), px(cx + r * 0.45), px(cy + r * 0.45)],
                outline=colour, width=max(1, int(round(px(1.4)))))
    import math
    for i in range(8):
        a = math.pi * i / 4
        p.d.line([(px(cx + r * 0.6 * math.cos(a)), px(cy + r * 0.6 * math.sin(a))),
                  (px(cx + r * math.cos(a)), px(cy + r * math.sin(a)))],
                 fill=colour, width=max(1, int(round(px(1.4)))))


def icon_key(p, x, y, s, colour):
    # a round bow and a shaft with two teeth
    p.d.ellipse([px(x), px(y), px(x + s * 0.52), px(y + s * 0.52)],
                outline=colour, width=max(1, int(round(px(1.5)))))
    p.d.line([(px(x + s * 0.44), px(y + s * 0.44)), (px(x + s), px(y + s))],
             fill=colour, width=max(1, int(round(px(1.5)))))
    p.d.line([(px(x + s * 0.72), px(y + s * 0.82)), (px(x + s * 0.84), px(y + s * 0.70))],
             fill=colour, width=max(1, int(round(px(1.5)))))
    p.d.line([(px(x + s * 0.84), px(y + s * 0.94)), (px(x + s * 0.96), px(y + s * 0.82))],
             fill=colour, width=max(1, int(round(px(1.5)))))


def bars(p, x, y, level, colour):
    for i in range(4):
        h = 4 + i * 4
        p.rr(x + i * 6, y + 20 - h, 4, h, 1,
             fill=colour if i < level else "#E3E0D6")


def row(p, y, ssid, bssid, band, level, colour):
    p.rr(14, y, 365, 74, 14, fill=SURFACE, outline=LINE)
    p.text(28, y + 13, ssid, F(UI_SB, 15), INK)
    p.text(28, y + 35, bssid, F(MONO, 9.5), INK_SOFT)
    p.text(28, y + 52, band, F(UI, 10), FAINT)
    bars(p, 336, y + 26, level, colour)


def main():
    p = m.Phone()
    m.status(p)

    # header
    p.rr(20, 36, 40, 40, 12, fill=INDIGO)
    p.text(40, 45, "P", F(UI_B, 19), "#FFFFFF", anchor="ma")
    p.text(72, 38, "Scan network", F(UI_B, 20), INK)
    p.text(72, 65, "3 networks", F(UI, 11.5), FAINT)

    icon_plane(p, 264, 54, 16, INK_SOFT)
    icon_clock(p, 315, 60, 7, INK_SOFT)
    icon_gear(p, 366, 60, 7, INK_SOFT)

    # adapter banner
    p.rr(20, 90, 353, 34, 12, fill=MONO_BG)
    p.rr(32, 100, 7, 12, 2, fill=INK_SOFT)
    p.rr(30, 111, 11, 3, 1, fill=INK_SOFT)
    p.text(48, 99, "Adapter ready - wlan1", F(UI, 10.5), INK_SOFT)
    p.text(360, 99, "12s", F(UI, 10.5), FAINT, anchor="ra")

    # new entry card
    y = 132
    p.rr(20, y, 353, 64, 14, fill=SURFACE, outline=LINE)
    icon_key(p, 32, y + 20, 22, INDIGO)
    p.text(66, y + 12, "Offline WPA cracker", F(UI_SB, 14.5), INK)
    p.text(66, y + 34, "Try a .hc22000 file against a wordlist", F(UI, 10.5), FAINT)
    p.d.line([(px(353), px(y + 26)), (px(358), px(y + 32)), (px(353), px(y + 38))],
             fill=INK_SOFT, width=max(1, int(round(px(1.5)))))

    row(p, 210, "TP-LINK_4ADED2", "aa:bb:cc:dd:ee:ff", "2.4 GHz - ch 6 - WPA2", 4, m.INDIGO)
    row(p, 292, "Orange-5G-9C21", "11:22:33:44:55:66", "5 GHz - ch 44 - WPA2", 3, "#D98A00")
    row(p, 374, "DIRECT-HP-M428", "02:1a:2b:3c:4d:5e", "2.4 GHz - ch 11 - WPA2", 1, "#B42318")

    # bottom bar
    p.rr(14, 792, 168, 44, 20, outline=LINE)
    p.text(98, 807, "Drivers", F(UI_SB, 12.5), INK, anchor="ma")
    p.rr(192, 792, 187, 44, 22, fill=INDIGO)
    p.text(285, 807, "Scan", F(UI_SB, 13), "#FFFFFF", anchor="ma")

    p.save("_scan_entry.png")

    phone = Image.open("_scan_entry.png")
    pad, top = 90, 140
    canvas = Image.new("RGB", (pad * 2 + W, top + H + 90), "#E9E6DC")
    d = ImageDraw.Draw(canvas)
    d.text((pad, 58), "Scan screen: offline cracker entry",
           font=ImageFont.truetype(UI_SB, 34), fill="#1B2430")
    canvas.paste(phone, (pad, top))
    canvas.save("design_scan_entry.png", "PNG")
    print("wrote design_scan_entry.png", canvas.size)


if __name__ == "__main__":
    main()
