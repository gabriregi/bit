"""
Genera gli sprite di "Bit", il robottino-fagiolo.  Uso:  py tools/gen_sprites.py
Richiede Pillow (pip install pillow). Scrive in sprites/<stato>/<n>.png (32x36, pixel art).
"""
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "sprites"
S = 32          # larghezza
H = 36          # altezza

FLAT = True                    # stile piatto: niente contorni, ombre né riflessi
INK = (43, 25, 46, 255)        # bocca, antenna, dettagli scuri
EDGE = None if FLAT else INK   # contorni
BODY = (255, 158, 107, 255)    # pesca
SHADE = (255, 158, 107, 255) if FLAT else (232, 112, 84, 255)    # ombra
LIGHT = (255, 158, 107, 255) if FLAT else (255, 206, 168, 255)   # riflesso
VISOR = (36, 28, 52, 255)      # visore
VISOR_HI = (36, 28, 52, 255) if FLAT else (70, 58, 98, 255)
GLOW = (255, 244, 224, 255)    # occhi
CHEEK = (255, 110, 150, 255)
PHONE = (80, 70, 120, 255)
PHONE_HI = (150, 110, 255, 255)
PHONE_BAND = (60, 50, 90, 255)
GLASS = (210, 210, 230, 255)
BOOK = (70, 110, 220, 255)
PAGE = (250, 248, 240, 255)
GLOVE = (225, 50, 60, 255)
GLOVE_HI = (255, 140, 140, 255)
FLAME_HOT = (255, 240, 170, 255)
FLAME = (255, 170, 60, 255)
FLAME_TIP = (255, 90, 70, 255)
NEON = (64, 240, 255, 255)     # bordo neon del telaio: pet.py lo riconosce, lo fa brillare e può cambiarne il colore
JET_METAL = (62, 66, 92, 255)
JET_DARK = (36, 38, 56, 255)
JET_HI = (132, 140, 178, 255)
PLASMA_CORE = (255, 255, 255, 255)
PLASMA = (120, 228, 255, 255)
PLASMA_TIP = (176, 110, 255, 255)
POP_RED = (230, 60, 70, 255)
POP_WHITE = (250, 245, 235, 255)
POP_CORN = (255, 248, 220, 255)
POP_BUTTER = (255, 210, 90, 255)
BULB = {"amber": (255, 204, 77, 255), "mint": (120, 245, 200, 255),
        "pink": (255, 120, 190, 255), "dim": (128, 110, 150, 255), "white": (255, 255, 255, 255)}


def px(d, x, y, c):
    d.point((x, y), fill=c)


def rect(d, x, y, w, h, c):
    d.rectangle((x, y, x + w - 1, y + h - 1), fill=c)


def frame(w=20, h=18, lift=0, look=0, eyes="open", mouth=None, bulb="amber", antenna=0,
          feet=(0, 0), blush=False, dots=0, shadow=True, phones=False, popcorn=0, jet=0,
          glasses=False, book=0, gloves=None):
    """w,h = corpo; lift = salto; look = spostamento visore; antenna = inclinazione (-2..2)."""
    img = Image.new("RGBA", (S, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = S // 2
    bottom = H - 3 - lift
    x0, x1 = cx - w // 2, cx - w // 2 + w - 1
    y0, y1 = bottom - h + 1, bottom

    if shadow and not FLAT:
        sw = max(6, w - 6 - lift)
        rect(d, cx - sw // 2, H - 1, sw, 1, (0, 0, 0, 55))

    # piedini (dietro al corpo), oppure jetpack a doppio propulsore quando vola
    if jet:
        py0, py1 = y0 + 5, y1 - 1
        for i, (pxl, side) in enumerate(((x0 - 3, -1), (x1 - 1, 1))):
            # pod del propulsore (dietro al corpo, sporge sui lati) con alettina e striscia neon
            d.rounded_rectangle((pxl, py0, pxl + 4, py1), radius=2, fill=JET_METAL)
            rect(d, pxl + (0 if side < 0 else 3), py0 + 2, 1, py1 - py0 - 4, JET_HI)
            rect(d, pxl + (1 if side < 0 else 2), py0 + 2, 1, py1 - py0 - 3, NEON)
            fx = pxl + (-2 if side < 0 else 4)
            rect(d, fx, py0 - 1, 3, 2, JET_DARK)                # aletta
            rect(d, fx + (0 if side < 0 else 2), py0 + 1, 1, 2, JET_DARK)
            rect(d, pxl, py1 + 1, 5, 1, JET_DARK)                # ugello
            # fiamma al plasma che sfarfalla: nucleo bianco, corpo azzurro, punta viola
            fl = 5 + ((i + jet) % 2) * 2
            nx = pxl + 1
            top = py1 + 2
            rect(d, nx - 1, top, 5, 2, PLASMA)
            rect(d, nx, top, 3, fl - 1, PLASMA)
            rect(d, nx + 1, top, 1, fl - 2, PLASMA_CORE)
            rect(d, nx, top, 3, 1, PLASMA_CORE)
            rect(d, nx + 1, top + fl - 1, 1, 2, PLASMA_TIP)
            px(d, nx, top + fl - 1, PLASMA_TIP)
            px(d, nx + 2, top + fl - 2, PLASMA_TIP)
            if jet == 2:
                px(d, nx - 1 if i == 0 else nx + 3, top + fl, PLASMA_TIP)
    for i, fx in enumerate((cx - 6, cx + 3) if not jet else ()):
        fy = bottom - 1 - feet[i]
        d.rounded_rectangle((fx, fy, fx + 3, fy + 2), radius=1, fill=SHADE, outline=EDGE)

    # antenna
    ax = cx + look // 2
    tip_x, tip_y = ax + antenna, y0 - 4          # tip_y = riga sotto la lampadina
    d.line((ax, y0, ax + antenna // 2, y0 - 2), fill=INK)
    d.line((ax + antenna // 2, y0 - 2, tip_x, tip_y), fill=INK)
    # cannone al plasma al posto della lampadina: canna metallica che punta avanti + sfera di plasma che brilla
    cx0, cy0 = tip_x - 2, tip_y - 3              # attacco della canna sull'antenna
    rect(d, cx0, cy0, 6, 3, JET_METAL)           # canna
    rect(d, cx0, cy0, 6, 1, JET_HI)              # riflesso sopra
    rect(d, cx0 - 1, cy0 + 1, 1, 2, JET_DARK)    # culatta
    rect(d, cx0 + 1, cy0 + 3, 2, 1, JET_DARK)    # supporto
    rect(d, cx0 + 6, cy0 - 1, 1, 5, JET_DARK)    # bocca svasata
    orb = {"dim": (JET_DARK, JET_DARK), "white": (PLASMA_CORE, PLASMA)}.get(bulb, (PLASMA, PLASMA_TIP))
    if bulb != "dim":                            # sfera di plasma (si illumina nel gioco)
        rect(d, cx0 + 7, cy0, 3, 3, PLASMA)
        px(d, cx0 + 8, cy0 + 1, PLASMA_CORE)
        px(d, cx0 + 7, cy0 + 1, PLASMA_CORE if bulb == "white" else PLASMA)
        px(d, cx0 + 10, cy0 + 1, PLASMA_TIP)
        px(d, cx0 + 8, cy0 - 1, PLASMA_TIP if bulb in ("pink", "white") else PLASMA)
    else:
        rect(d, cx0 + 7, cy0 + 1, 1, 1, JET_DARK)

    # corpo, col bordo neon del telaio
    d.rounded_rectangle((x0, y0, x1, y1), radius=min(w, h) // 2 - 1, fill=BODY, outline=NEON)
    d.rounded_rectangle((x0 + 2, y1 - 3, x1 - 2, y1 - 1), radius=1, fill=SHADE)
    rect(d, x0 + 3, y0 + 2, 2, 2, LIGHT)
    px(d, x0 + 3, y0 + 4, LIGHT)

    # visore
    vw, vh = min(w - 6, 14), 7 if h >= 14 else 5
    vx = cx - vw // 2 + look
    vy = y0 + max(3, (h - vh) // 2 - 2)
    d.rounded_rectangle((vx, vy, vx + vw - 1, vy + vh - 1), radius=2, fill=VISOR, outline=EDGE)
    rect(d, vx + 1, vy + 1, 2, 1, VISOR_HI)

    ey = vy + vh // 2
    exl, exr = vx + vw // 2 - 4, vx + vw // 2 + 2
    for ex in (exl, exr):
        if eyes == "open":
            rect(d, ex, ey - 1, 2, 3, GLOW)
        elif eyes == "blink":
            rect(d, ex, ey + 1, 2, 1, GLOW)
        elif eyes == "happy":
            px(d, ex - 1, ey + 1, GLOW); rect(d, ex, ey, 2, 1, GLOW); px(d, ex + 2, ey + 1, GLOW)
        elif eyes == "wide":
            rect(d, ex - 1, ey - 1, 3, 3, GLOW); px(d, ex, ey, VISOR)
        elif eyes == "closed":
            rect(d, ex - 1, ey, 3, 1, (150, 135, 175, 255))
        elif eyes == "down":
            rect(d, ex, ey + 1, 2, 2, GLOW)
        elif eyes == "up":
            rect(d, ex, ey - 2, 2, 2, GLOW)
        elif eyes == "heart":
            rect(d, ex - 1, ey - 1, 1, 1, CHEEK); rect(d, ex + 1, ey - 1, 1, 1, CHEEK)
            rect(d, ex - 1, ey, 3, 1, CHEEK); px(d, ex, ey + 1, CHEEK)
    if dots:
        for i in range(3):
            c = GLOW if i < dots else VISOR_HI
            px(d, vx + vw // 2 - 2 + i * 2, ey + 2, c)
    mx = vx + vw // 2 - 1
    my = vy + vh + 1
    if mouth == "smile":
        px(d, mx - 1, my, INK); rect(d, mx, my + 1, 2, 1, INK); px(d, mx + 2, my, INK)
    elif mouth == "open":
        d.rectangle((mx - 1, my, mx + 2, my + 2), fill=(120, 30, 60, 255), outline=EDGE)
    elif mouth == "o":
        d.rectangle((mx, my, mx + 1, my + 1), fill=INK)
    elif mouth == "flat":
        rect(d, mx, my, 2, 1, INK)
    elif mouth == "chew":
        rect(d, mx - 1, my, 4, 1, INK)
    if blush:
        rect(d, x0 + 2, my - 1, 2, 1, CHEEK)
        rect(d, x1 - 3, my - 1, 2, 1, CHEEK)

    if glasses:  # occhiali tondi sul visore
        for ex in (exl, exr):
            d.rectangle((ex - 2, ey - 2, ex + 3, ey + 3), outline=GLASS)
        rect(d, exl + 4, ey - 1, max(1, exr - exl - 5), 1, GLASS)

    if book:  # libro aperto tenuto davanti
        bx0, by0 = cx - 6, y1 - 6
        rect(d, bx0, by0, 12, 6, BOOK)
        rect(d, bx0 + 1, by0 + 1, 5, 4, PAGE)
        rect(d, bx0 + 6, by0 + 1, 5, 4, PAGE)
        if book == 2:                                  # pagina che gira
            rect(d, bx0 + 6, by0 - 2, 4, 3, PAGE)
        rect(d, cx, by0 + 1, 1, 4, BOOK)
        rect(d, bx0 - 2, by0 + 2, 2, 2, BODY); rect(d, bx0 + 12, by0 + 2, 2, 2, BODY)

    if gloves:  # guantoni: "guard", "jab" (avanti), "cross" (più lungo e basso), "up" (montante)
        gy = vy + 1
        def glove(x, y):
            d.rounded_rectangle((x, y, x + 4, y + 4), radius=1, fill=GLOVE)
            rect(d, x + 1, y + 1, 1, 1, GLOVE_HI)
        if gloves == "guard":
            glove(x1 - 3, gy + 2); glove(x0 - 1, gy + 3)
        elif gloves == "jab":
            glove(x1 + 2, gy + 1); glove(x0 - 1, gy + 3)
        elif gloves == "cross":
            glove(x1 + 2, gy + 4); glove(x1 - 5, gy + 1)
        elif gloves == "up":
            glove(x1 - 2, gy - 4); glove(x0 - 1, gy + 3)

    if phones:  # cuffie: archetto sopra la testa + padiglioni sui lati
        d.arc((x0 + 1, y0 - 4, x1 - 1, y0 + 8), 180, 360, fill=PHONE_BAND, width=2)
        cy = vy + 1
        for cxp in (x0 - 2, x1 - 1):
            d.rounded_rectangle((cxp, cy, cxp + 3, cy + 5), radius=1, fill=PHONE, outline=EDGE)
            px(d, cxp + 1, cy + 1, PHONE_HI)

    if popcorn:  # secchiello a strisce tenuto di lato, verso dove guarda
        bw_, bh_ = 8, 7
        bx0, by0 = x1 - 4, y1 - 5
        for i in range(bw_):
            col = POP_RED if (i // 2) % 2 == 0 else POP_WHITE
            rect(d, bx0 + i, by0 + 1, 1, bh_ - 2, col)
        if EDGE:
            d.rectangle((bx0, by0, bx0 + bw_ - 1, by0 + bh_ - 1), outline=EDGE)
        for kx, ky in ((1, -1), (3, -2), (5, -1), (6, -2), (2, -3), (4, -3)):
            px(d, bx0 + kx, by0 + ky, POP_CORN)
        px(d, bx0 + 3, by0 - 1, POP_BUTTER); px(d, bx0 + 5, by0 - 3, POP_BUTTER)
        rect(d, bx0 - 2, by0 + 2, 2, 2, BODY); px(d, bx0 - 3, by0 + 2, EDGE or BODY); px(d, bx0 - 3, by0 + 3, EDGE or BODY)
        if popcorn == 2:  # chicco verso la bocca
            px(d, mx + 4, my, POP_CORN); px(d, mx + 5, my, POP_BUTTER)
    return img


F = frame
STATES = {
    "idle": [F(), F(), F(20, 17), F(20, 17), F(), F(eyes="blink"), F(), F(look=1), F(look=1), F(20, 17, look=1)],
    "walk": [F(19, 19, 1, look=1, feet=(2, 0)), F(21, 17, look=1), F(19, 19, 1, look=1, feet=(0, 2)), F(21, 17, look=1)],
    "sleep": [F(24, 13, eyes="closed", bulb="dim", antenna=-2, mouth="flat"),
              F(25, 12, eyes="closed", bulb="dim", antenna=-2, mouth="flat")],
    "drag": [F(17, 22, eyes="wide", mouth="o", feet=(-2, -2), bulb="white", shadow=False),
             F(18, 21, eyes="wide", mouth="o", feet=(-3, -1), bulb="white", antenna=1, shadow=False)],
    "fall": [F(18, 20, eyes="wide", mouth="o", bulb="white", antenna=-1, shadow=False)],
    "happy": [F(19, 19, 4, eyes="happy", mouth="smile", bulb="pink", blush=True, antenna=1),
              F(20, 18, 2, eyes="happy", mouth="smile", bulb="pink", blush=True),
              F(22, 16, 0, eyes="happy", mouth="smile", bulb="pink", blush=True, antenna=-1),
              F(20, 18, 2, eyes="heart", mouth="smile", bulb="pink", blush=True)],
    "eat": [F(20, 18, eyes="happy", mouth="open", blush=True, bulb="pink"),
            F(21, 17, eyes="happy", mouth="chew", blush=True, bulb="pink")],
    "talk": [F(mouth="open", bulb="mint"), F(mouth="smile", bulb="mint"),
             F(mouth="o", bulb="mint"), F(mouth="smile", bulb="mint", eyes="blink")],
    "dance": [F(19, 19, 3, look=-1, eyes="happy", mouth="smile", bulb="pink", phones=True, feet=(2, 0), antenna=-2),
              F(21, 17, 0, look=0, eyes="happy", mouth="open", bulb="mint", phones=True, antenna=-1),
              F(19, 19, 3, look=1, eyes="happy", mouth="smile", bulb="amber", phones=True, feet=(0, 2), antenna=2),
              F(21, 17, 0, look=0, eyes="blink", mouth="open", bulb="pink", phones=True, antenna=1),
              F(20, 18, 2, look=-1, eyes="happy", mouth="smile", bulb="mint", phones=True, blush=True, antenna=-2),
              F(22, 16, 0, look=1, eyes="happy", mouth="open", bulb="amber", phones=True, blush=True, antenna=2)],
    "popcorn": [F(mouth="chew", popcorn=1), F(20, 17, mouth="flat", popcorn=1),
                F(mouth="open", popcorn=2), F(20, 17, mouth="chew", popcorn=1, eyes="blink"),
                F(look=1, mouth="flat", popcorn=1), F(look=1, mouth="chew", popcorn=1)],
    "fly": [F(20, 17, 7, look=1, eyes="happy", mouth="smile", bulb="mint", jet=1, antenna=-2, shadow=False),
            F(20, 17, 8, look=1, eyes="happy", mouth="open", bulb="white", jet=2, antenna=-1, shadow=False),
            F(20, 17, 7, look=1, eyes="open", mouth="smile", bulb="mint", jet=1, antenna=-2, shadow=False),
            F(20, 17, 8, look=1, eyes="happy", mouth="smile", bulb="white", jet=2, antenna=-1, shadow=False)],
    "study": [F(eyes="down", glasses=True, book=1, bulb="mint"), F(eyes="down", glasses=True, book=1, bulb="mint"),
              F(20, 17, eyes="blink", glasses=True, book=1, bulb="mint"), F(eyes="down", glasses=True, book=2, bulb="white"),
              F(eyes="down", glasses=True, book=1, bulb="mint", look=1), F(eyes="down", glasses=True, book=1, bulb="mint")],
    "box": [F(19, 18, 1, gloves="guard", mouth="flat", eyes="open", bulb="pink"),
            F(19, 18, 0, gloves="jab", mouth="o", eyes="wide", bulb="white", look=1),
            F(19, 18, 1, gloves="guard", mouth="flat", eyes="open", bulb="pink"),
            F(20, 17, 0, gloves="cross", mouth="open", eyes="wide", bulb="white", look=1),
            F(19, 18, 2, gloves="guard", mouth="flat", eyes="open", bulb="pink"),
            F(19, 19, 1, gloves="up", mouth="o", eyes="wide", bulb="white")],
    "stretch": [F(20, 18, eyes="happy", mouth="smile", bulb="mint"), F(16, 24, eyes="closed", mouth="o", bulb="white", antenna=0),
                F(20, 18, eyes="happy", mouth="smile", bulb="mint"), F(25, 13, eyes="closed", mouth="flat", bulb="mint")],
    "think": [F(eyes="up", bulb="mint", dots=1), F(eyes="up", bulb="white", dots=2, antenna=1),
              F(eyes="up", bulb="mint", dots=3), F(eyes="up", bulb="white", dots=0, antenna=-1)],
}

if __name__ == "__main__":
    for state, frames in STATES.items():
        d = OUT / state
        d.mkdir(parents=True, exist_ok=True)
        for old in d.glob("*.png"):
            old.unlink()
        for i, im in enumerate(frames, 1):
            im.save(d / f"{i}.png")
    print("Sprite generati in", OUT)
