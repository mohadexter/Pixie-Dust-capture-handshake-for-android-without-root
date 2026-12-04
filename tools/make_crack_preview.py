"""Preview of the offline cracker screen, laid out in dp like the real XML.

Run: py tools/make_crack_preview.py
Out: design_crack_v1.png  (ready state + found state, side by side)
"""
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 2340          # a 393 x 851 dp phone, so 1dp = 2.748px
D = W / 393.0
S = 2                      # supersample for clean edges

PAPER = "#FAF9F5"
SURFACE = "#FFFFFF"
INK = "#101828"
INK_SOFT = "#475467"
FAINT = "#8A93A3"
LINE = "#E9E6DC"
MONO_BG = "#F4F2EA"
INDIGO = "#3B36C9"
GREEN = "#0E7A55"
GREEN_SOFT = "#E4F5EE"
TERM_BG = "#0B0D12"
TERM_TEXT = "#D7DEE8"
TERM_INFO = "#E8EDF5"
TERM_OK = "#5FE0B0"
TERM_WARN = "#FFC24B"
TERM_ERR = "#FF6B6B"

FD = "C:/Windows/Fonts/"
MONO = FD + "consola.ttf"
MONO_B = FD + "consolab.ttf"
UI = FD + "segoeui.ttf"
UI_B = FD + "segoeuib.ttf"
UI_SB = FD + "seguisb.ttf"

_f = {}


def F(path, sp):
    key = (path, sp)
    if key not in _f:
        _f[key] = ImageFont.truetype(path, max(1, int(round(sp * D * S))))
    return _f[key]


def px(v):
    return v * D * S


class Phone:
    def __init__(self):
        self.img = Image.new("RGB", (W * S, H * S), PAPER)
        self.d = ImageDraw.Draw(self.img)

    def rr(self, x, y, w, h, r, fill=None, outline=None, width=1):
        self.d.rounded_rectangle([px(x), px(y), px(x + w), px(y + h)],
                                 radius=px(r), fill=fill, outline=outline,
                                 width=max(1, int(round(px(width)))))

    def rect(self, x, y, w, h, fill):
        self.d.rectangle([px(x), px(y), px(x + w), px(y + h)], fill=fill)

    def line(self, points, fill, width=1):
        self.d.line([(px(x), px(y)) for x, y in points], fill=fill,
                    width=max(1, int(round(px(width)))), joint="curve")

    def text(self, x, y, s, font, fill, anchor="la"):
        self.d.text((px(x), px(y)), s, font=font, fill=fill, anchor=anchor)

    def width(self, s, font):
        return self.d.textlength(s, font=font) / (D * S)

    def save(self, path):
        self.img.resize((W, H), Image.LANCZOS).save(path)


def status(p):
    p.text(20, 8, "9:41", F(UI_SB, 12.5), INK)
    p.rr(352, 10, 12, 6, 1.5, outline=INK, width=1)
    p.rr(353.5, 11.5, 9, 3, 0.8, fill=INK)


def header(p, sub="hashcat -m 22000, dictionary only"):
    p.line([(28, 34), (23, 40), (28, 46)], INK, 1.6)
    p.text(40, 30, "WPA CRACKER", F(UI_SB, 12), FAINT)
    p.text(40, 44, sub, F(UI, 12), INK)


def card(p, y, h):
    p.rr(20, y, 353, h, 16, fill=SURFACE, outline=LINE)


def outlined_button(p, y, label):
    p.rr(26, y, 341, 40, 20, outline=LINE)
    p.text(196.5, y + 11, label, F(UI_SB, 12.5), INDIGO, anchor="ma")


def file_card(p, y, label, name, meta, hint, button):
    h = 154
    card(p, y, h)
    p.text(26, y + 15, label, F(UI_SB, 11), FAINT)
    p.text(26, y + 33, name, F(UI_SB, 15.5), INK)
    p.text(26, y + 58, meta, F(UI, 11.5), INK_SOFT)
    p.text(26, y + 76, hint, F(UI, 10.5), FAINT)
    outlined_button(p, y + 100, button)


def progress(p, x, y, w, ratio, color=INDIGO):
    p.rr(x, y, w, 4, 2, fill=MONO_BG)
    if ratio > 0:
        p.rr(x, y, max(6, w * ratio), 4, 2, fill=color)


def terminal(p, y, h, lines):
    p.rr(20, y, 353, h, 12, fill=TERM_BG)
    ty = y + 10
    for tag, text, color in lines:
        p.text(28, ty, tag, F(MONO_B, 8.5), color)
        p.text(44, ty, text, F(MONO, 8.5), TERM_TEXT)
        ty += 12.5


LOG_READY = [
    ("[*]", "hashcat -m 22000 -a 0 capture_4ADED2.hc22000 rockyou.txt", TERM_INFO),
    ("[*]", "2 hash line(s) for capture_4ADED2.hc22000", TERM_INFO),
    ("[*]", "14,344,391 candidates, 4 thread(s)", TERM_INFO),
]

LOG_FOUND = [
    ("[*]", "hashcat -m 22000 -a 0 capture_4ADED2.hc22000 rockyou.txt", TERM_INFO),
    ("[*]", "2 hash line(s) for capture_4ADED2.hc22000", TERM_INFO),
    ("[*]", "14,344,391 candidates, 4 thread(s)", TERM_INFO),
    ("[+]", "passphrase found: hunter2-2019", TERM_OK),
    ("[+]", "  TP-LINK_4ADED2 - aa:bb:cc:dd:ee:ff - M2+M3", TERM_OK),
    ("[*]", "1,204,331 tried in 41m 49s", TERM_INFO),
]


def bottom(p):
    p.text(196.5, 758, "CPU only: no root, no OpenCL.", F(UI, 10), FAINT, anchor="ma")
    p.text(196.5, 770, "About a hundred guesses per second per core.",
           F(UI, 10), FAINT, anchor="ma")
    p.rr(20, 788, 353, 46, 23, fill=INDIGO)
    p.text(196.5, 806, "Start cracking", F(UI_SB, 13), "#FFFFFF", anchor="ma")


def screen_ready():
    p = Phone()
    status(p)
    header(p)
    file_card(p, 96, "HASHES", "capture_4ADED2.hc22000",
              "2 hash lines - TP-LINK_4ADED2 - M2+M3",
              "a .hc22000 file, exactly as hashcat writes it.",
              "Choose .hc22000")
    file_card(p, 262, "WORDLIST", "rockyou.txt", "14,344,391 candidates",
              "one candidate per line, plain text.", "Choose wordlist")

    card(p, 428, 96)
    p.text(26, 443, "RUN", F(UI_SB, 11), FAINT)
    p.text(26, 462, "Ready - 14,344,391 candidates, about 8h 18m at 480/s.",
           F(MONO, 9.5), INDIGO)
    progress(p, 26, 492, 341, 0)

    terminal(p, 536, 210, LOG_READY)
    bottom(p)
    p.save("_crack_ready.png")


def screen_found():
    p = Phone()
    status(p)
    header(p)
    file_card(p, 88, "HASHES", "capture_4ADED2.hc22000",
              "2 hash lines - TP-LINK_4ADED2 - M2+M3",
              "a .hc22000 file, exactly as hashcat writes it.",
              "Choose .hc22000")
    file_card(p, 250, "WORDLIST", "rockyou.txt", "14,344,391 candidates",
              "one candidate per line, plain text.", "Choose wordlist")

    card(p, 406, 96)
    p.text(26, 421, "RUN", F(UI_SB, 11), FAINT)
    p.text(26, 440, "1,204,331 / 14,344,391 - 480/s - 0s left",
           F(MONO, 9.5), INDIGO)
    progress(p, 26, 470, 341, 1.0, GREEN)

    # result card
    y = 512
    h = 142
    p.rr(20, y, 353, h, 16, fill=GREEN_SOFT, outline=GREEN)
    p.text(26, y + 12, "PASSPHRASE", F(UI_SB, 11), GREEN)
    p.d.rectangle([px(347), px(y + 14), px(357), px(y + 24)], outline=GREEN,
                  width=max(1, int(round(px(1.4)))))
    p.d.rectangle([px(344), px(y + 17), px(354), px(y + 27)], outline=GREEN,
                  width=max(1, int(round(px(1.4)))))
    p.text(26, y + 28, "hunter2-2019", F(MONO_B, 22), GREEN)
    p.text(26, y + 62, "TP-LINK_4ADED2 - aa:bb:cc:dd:ee:ff - M2+M3",
           F(UI, 10.5), GREEN)
    p.rr(26, y + 88, 341, 40, 20, outline=GREEN)
    p.text(196.5, y + 99, "Save to history", F(UI_SB, 12), GREEN, anchor="ma")

    terminal(p, 662, 106, LOG_FOUND)

    p.text(196.5, 771, "CPU only: no root, no OpenCL.", F(UI, 10), FAINT, anchor="ma")
    p.text(196.5, 782, "About a hundred guesses per second per core.",
           F(UI, 10), FAINT, anchor="ma")
    p.rr(20, 800, 353, 44, 22, fill=INDIGO)
    p.text(196.5, 817, "Start cracking", F(UI_SB, 13), "#FFFFFF", anchor="ma")
    p.save("_crack_found.png")


def compose():
    screen_ready()
    screen_found()
    a = Image.open("_crack_ready.png")
    b = Image.open("_crack_found.png")
    pad, gap, top = 90, 80, 140
    canvas = Image.new("RGB", (pad * 2 + W * 2 + gap, top + H + 90), "#E9E6DC")
    d = ImageDraw.Draw(canvas)
    d.text((pad, 58), "Cracker: files ready", font=ImageFont.truetype(UI_SB, 34),
           fill="#1B2430")
    d.text((pad + W + gap, 58), "Cracker: passphrase found",
           font=ImageFont.truetype(UI_SB, 34), fill="#1B2430")
    canvas.paste(a, (pad, top))
    canvas.paste(b, (pad + W + gap, top))
    canvas.save("design_crack_v1.png", "PNG")
    print("wrote design_crack_v1.png", canvas.size)


if __name__ == "__main__":
    compose()
