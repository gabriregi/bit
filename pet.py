#!/usr/bin/env python3
"""
Homie — un desktop pet per Windows con un cervello AI.
PyQt6 · cervello: Google Gemini, Claude API, Claude Code (abbonamento) oppure Ollama in locale.
Reagisce a musica e video: balla con la musica, sgranocchia popcorn coi video.

Avvio senza console:  pyw pet.py      (debug con console:  py pet.py)
"""
from __future__ import annotations

import sys
import traceback
from pathlib import Path


def _early_hook(etype, value, tb):
    """Scrive in error.log anche gli errori che capitano prima che la finestra parta."""
    try:
        base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
        with (base / "error.log").open("a", encoding="utf-8") as f:
            f.write("".join(traceback.format_exception(etype, value, tb)) + "\n")
    except Exception:
        pass


sys.excepthook = _early_hook

import base64
import datetime as dt
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import media_watch
from PyQt6.QtCore import (QBuffer, QByteArray, QIODevice, QObject, QPoint, QPointF, QRect, QRectF, Qt, QTimer, QUrl,
                          pyqtSignal)
from PyQt6.QtGui import (QBrush, QColor, QCursor, QDesktopServices, QFont, QFontMetrics, QGuiApplication, QIcon, QRegion,
                         QImage, QImageReader, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                         QRadialGradient, QTextCharFormat, QTextCursor, QTextDocument, QTransform)
from PyQt6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFrame, QGraphicsDropShadowEffect,
                             QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QScrollArea, QSizePolicy,
                             QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget)

APP_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
CONFIG_PATH = APP_DIR / "config.json"
SAVE_PATH = APP_DIR / "save.json"
LOG_PATH = APP_DIR / "error.log"
NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW

# ═══════════════════════════════ CONFIG ═══════════════════════════════
DEFAULT_CONFIG = {
    "name": "Homie",
    "owner_name": "",
    "personality": ("a badass little robot with main-character energy who flips between two modes: chill, "
                    "goofy, wholesome sidekick most of the time, and spicy trash-talker every now and then "
                    "(\"catching hands\", \"weirdo\", \"skill issue\"); cocky about his own skills (parkour, "
                    "web-swinging, jetpack), dramatic and genuinely funny, secretly his human's biggest fan; talks in "
                    "internet slang (bruh, no cap, fr, lowkey, highkey, W, L, ratio, aura, NPC, it's giving, "
                    "ain't no way, bussin, cooked); loves cookies, hates being woken up"),
    "language": "English",
    "sprites_dir": "sprites",
    "sprites_face": "right",          # verso cui guardano gli sprite: "right" o "left"
    "scale": "auto",                  # "auto" oppure un numero (es. 2, 3, 0.5)
    "target_height": 110,             # altezza in px usata da scale="auto"
    "smooth_scaling": False,          # False = pixel art nitida
    "hd_sprites": True,               # «4K»: arrotonda la pixel art (Scale4x) e la disegna a risoluzione piena
    "neon": True,                     # bordo neon del telaio e jetpack che brillano
    "neon_color": "#40f0ff",          # colore del neon (es. "#ff4fd8" rosa, "#7dff6b" verde)
    "floor_offset": 0,                # px: positivo = più in basso
    "sheet_frames": {},               # es. {"walk": 6} per strip PNG con frame non quadrati
    "frame_ms": {"idle": 260, "walk": 120, "sleep": 600, "drag": 160, "fall": 140,
                 "happy": 120, "eat": 170, "talk": 140, "think": 220, "dance": 130, "popcorn": 210, "fly": 90,
                 "study": 420, "box": 160, "stretch": 450},
    "fps": 0,                         # 0 = come il monitor (60/120/144 Hz…), altrimenti un numero fisso
    "smooth_motion": True,            # animazioni fluide extra: respiro, rimbalzi, schiacciamenti, inclinazioni
    "walk_speed": 1.6,
    "gravity": 0.9,
    "follow_mouse": False,
    "follow_radius": 0,               # 0 = ti segue ovunque; altrimenti solo entro N px
    "media_reactions": True,          # balla con la musica, popcorn coi video
    "media_vibe_secs": [15, 40],      # quanto balla / mangia pop corn di fila…
    "media_free_secs": [25, 70],      # …e quanto poi fa altro prima di ricominciare
    "hide_fullscreen": False,         # True = si nasconde quando un'app è a schermo intero
    "craziness": 0.8,                 # 0 = tranquillo, 1 = fuori di testa (salti, arrampicate, corse)
    "voice": False,                   # legge le risposte ad alta voce (voci di Windows)
    "hotkey": True,                   # Ctrl+Alt+B apre/chiude la chat
    "hey_homie": False,               # comandi vocali offline: «hey Homie, …» (Ctrl+Alt+H = ascolta subito)
    "hey_lang": "en",                 # lingua del riconoscimento vocale: "en" o "it"
    "mic_device": "",                 # vuoto = microfono predefinito; altrimenti parte del nome (vedi /mic)
    "glass": True,                    # chat e menu in vetro smerigliato (sfocatura di Windows)
    "glass_opacity": 0.3,
    "glass_blur": False,              # True = prova la sfocatura di Windows (su alcuni PC viene nera)
    "glass_frost": True,              # vetro smerigliato: sfoca quello che c'è dietro chat e pannello            # 0 = vetro molto trasparente · 1 = quasi pieno (cursore «Glass» nel pannello)
    "sounds": True,                   # effetti sonori (thwip, whoosh, boing, crunch…)
    "cursor_chaos": True,             # ogni tanto insegue il cursore o ci si siede sopra
    "study_focus_min": 25,            # Pomodoro: minuti di studio
    "study_break_min": 5,             # Pomodoro: minuti di pausa
    "training_every_min": 60,         # ogni quanto propone un mini allenamento (0 = mai)
    "training_on_break": True,        # allenamento anche nelle pause del Pomodoro
    "ai": {
        "provider": "auto",           # "auto"|"gemini"|"anthropic"|"claude-code"|"ollama"|"none"
        "gemini_api_key": "",         # vuoto = usa GEMINI_API_KEY / GOOGLE_API_KEY
        "gemini_model": "gemini-flash-latest",
        "anthropic_api_key": "",      # vuoto = usa la variabile d'ambiente ANTHROPIC_API_KEY
        "anthropic_model": "claude-haiku-4-5",
        "claude_code_model": "haiku",
        "ollama_url": "http://localhost:11434",
        "ollama_model": "gemma3:4b",
        "spontaneous_minutes": 20,    # ogni quanto parla da solo (0 = mai)
        "see_active_window": False,   # True = l'AI vede il titolo della finestra attiva
        "media_ai_comments": False,   # True = commenta con l'AI brani/video (manda titolo e artista)
        "max_history": 16,
    },
}


def _merge(base: dict, over: dict) -> dict:
    out = json.loads(json.dumps(base))
    for k, v in over.items():
        out[k] = _merge(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


def save_config(cfg: dict) -> None:
    try:
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError as e:
        log(f"Impossibile salvare config.json: {e}")


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        cfg = _merge(DEFAULT_CONFIG, {})
        save_config(cfg)
        return cfg
    try:
        user = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception as e:
        log(f"config.json non valido ({e}): uso i valori di default")
        return _merge(DEFAULT_CONFIG, {})
    cfg = _merge(DEFAULT_CONFIG, user)
    if cfg != user:  # aggiunge le chiavi nuove senza toccare quelle dell'utente
        save_config(cfg)
    return cfg


def log(msg: str) -> None:
    try:
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(f"[{dt.datetime.now():%Y-%m-%d %H:%M:%S}] {msg}\n")
    except OSError:
        pass
    print(msg, file=sys.stderr)


# ═══════════════════════════════ TEMA ═══════════════════════════════
BG = QColor(22, 19, 30)
CARD = QColor(30, 26, 40)
LINE = QColor(52, 45, 70)
TEXT = QColor(244, 238, 230)
MUTED = QColor(150, 140, 170)
CORAL = QColor(255, 140, 100)
PINK = QColor(255, 95, 160)
VIOLET = QColor(150, 110, 255)
MINT = QColor(110, 240, 190)
AMBER = QColor(255, 200, 80)
FONT_STACK = '"Segoe UI Variable Text", "Segoe UI", "Inter", "Noto Sans", sans-serif'


def ui_font(pt: float, weight=QFont.Weight.Normal, mono=False) -> QFont:
    f = QFont()
    f.setFamilies(["Cascadia Mono", "Consolas", "DejaVu Sans Mono", "monospace"] if mono else
                  ["Segoe UI Variable Text", "Segoe UI", "Inter", "Noto Sans", "sans-serif"])
    f.setPointSizeF(pt)
    f.setWeight(weight)
    return f


def _glass_enabled() -> bool:
    if os.environ.get("BIT_GLASS") in ("0", "1"):
        return os.environ["BIT_GLASS"] == "1"
    if sys.platform != "win32":
        return False
    try:
        return bool(json.loads(CONFIG_PATH.read_text(encoding="utf-8")).get("glass", True))
    except Exception:
        return True


GLASS = _glass_enabled()
_GA = 150 if GLASS else 238          # opacità dei pannelli: col vetro si vede lo sfondo sfocato dietro


def _initial_opacity() -> float:
    try:
        return float(json.loads(CONFIG_PATH.read_text(encoding="utf-8")).get("glass_opacity", 0.3))
    except Exception:
        return 0.3


GLASS_OPACITY = [max(0.0, min(1.0, _initial_opacity()))]   # 0 = vetro trasparente · 1 = quasi pieno


def tint_alphas() -> tuple[int, int, int]:
    """Opacità (alto, basso, menu) della tinta dei pannelli in base al cursore «Glass»."""
    o = GLASS_OPACITY[0]
    if not GLASS:
        return 238, 242, 240
    return int(18 + o * 222), int(30 + o * 212), int(50 + o * 190)


GLASS_LAST: list = []                 # diagnostica: [sfocatura ok, ritaglio ok, finestra]


def _cfg_flag(key: str, default):
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8")).get(key, default)
    except Exception:
        return default


GLASS_BLUR = bool(_cfg_flag("glass_blur", False))   # sfocatura di Windows: su molti PC con Win11 la disegna NERA


def apply_glass(w: QWidget, radius: float) -> bool:
    """(Sperimentale) sfocatura di Windows dietro la finestra. Spenta di default: il vetro è trasparente vero."""
    if not GLASS or not GLASS_BLUR or sys.platform != "win32":
        return False
    try:
        import ctypes
        import ctypes.wintypes as wt

        class ACCENT(ctypes.Structure):
            _fields_ = [("AccentState", ctypes.c_int), ("AccentFlags", ctypes.c_int),
                        ("GradientColor", ctypes.c_uint), ("AnimationId", ctypes.c_int)]

        class WCAD(ctypes.Structure):
            _fields_ = [("Attribute", ctypes.c_int), ("Data", ctypes.c_void_p), ("SizeOfData", ctypes.c_size_t)]
        u, gdi = ctypes.windll.user32, ctypes.windll.gdi32
        hwnd = wt.HWND(int(w.winId()))
        acc = ACCENT(3, 0, 0, 0)                                  # ACCENT_ENABLE_BLURBEHIND
        data = WCAD(19, ctypes.cast(ctypes.pointer(acc), ctypes.c_void_p), ctypes.sizeof(acc))  # WCA_ACCENT_POLICY
        f = u.SetWindowCompositionAttribute
        f.argtypes, f.restype = [wt.HWND, ctypes.POINTER(WCAD)], wt.BOOL
        ok_blur = f(hwnd, ctypes.byref(data))
        dpr = w.devicePixelRatioF() or 1.0
        W, H, r = round(w.width() * dpr), round(w.height() * dpr), max(2, round(radius * 2 * dpr))
        gdi.CreateRoundRectRgn.argtypes = [ctypes.c_int] * 6
        gdi.CreateRoundRectRgn.restype = wt.HRGN
        u.SetWindowRgn.argtypes = [wt.HWND, wt.HRGN, wt.BOOL]
        ok_rgn = u.SetWindowRgn(hwnd, gdi.CreateRoundRectRgn(0, 0, W + 1, H + 1, r, r), True)
        GLASS_LAST[:] = [bool(ok_blur), bool(ok_rgn), type(w).__name__]
        return True
    except Exception as e:
        log(f"Effetto vetro non disponibile: {e!r}")
        return False


class _GlassFilter(QObject):
    """Applica il vetro ai menu quando compaiono (prima non hanno ancora la finestra nativa)."""
    def eventFilter(self, obj, e):
        if e.type() in (e.Type.Show, e.Type.Resize) and isinstance(obj, QWidget):
            apply_glass(obj, 10)
        return False


_glass_filter: _GlassFilter | None = None

MENU_QSS = f"""
QMenu {{ background: rgba(40,45,68,%M%); border: 1px solid rgba(255,255,255,66);
         border-radius: 10px; padding: 6px; color: #f6f4fb; font-family: {FONT_STACK}; font-size: 9.5pt; }}
QMenu::item {{ padding: 7px 30px 7px 12px; border-radius: 7px; background: transparent; }}
QMenu::item:selected {{ background: rgba(255,255,255,40); color: #ffffff; }}
QMenu::item:disabled {{ color: rgba(255,255,255,90); }}
QMenu::separator {{ height: 1px; background: rgba(255,255,255,26); margin: 4px 8px; }}
QMenu::indicator {{ width: 0px; }}
QMenu::right-arrow {{ width: 8px; height: 8px; }}
"""


def style_menu(m: QMenu) -> QMenu:
    global _glass_filter
    m.setWindowFlags(m.windowFlags() | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
    m.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    m.setStyleSheet(MENU_QSS.replace("%M%", str(tint_alphas()[2])))
    if GLASS:
        if _glass_filter is None:
            _glass_filter = _GlassFilter()
        m.installEventFilter(_glass_filter)
    return m


def accent_gradient(x0, y0, x1, y1) -> QLinearGradient:
    g = QLinearGradient(x0, y0, x1, y1)
    g.setColorAt(0, CORAL)
    g.setColorAt(0.55, PINK)
    g.setColorAt(1, VIOLET)
    return g


# ═══════════════════════════════ BATTUTE OFFLINE ═══════════════════════════════
LINES = {
    "greet": ["Yo, I'm back. Miss me? 😎", "{name} online. Cookies: zero. Aura: infinite.", "The legend has returned 🫡", "Wassup, NPC 🫡",
              "Main character just spawned ✨"],
    "click": ["Bruh what 😄", "Boop received 👀", "Yo?", "You rang, boss?", "Again? Ok I see you 😏", "Beep 🤖",
              "Stop poking me, weirdo 👀", "Deadass, what do you want", "Again? Sus."],
    "pet": ["Ok fine, that's bussin", "Lowkey needed that", "Don't stop, I'm healing", "W human, ngl",
            "Mmm... 10/10 head pats 😌", "This is the life fr"],
    "drag": ["Put me down, I have a reputation!", "WHEEE", "Where are we going??", "Uber but sketchy",
             "Put me down, damn!", "Where tf are we going?"],
    "thrown": ["Ow! ...ok that was fun", "Again! Again!", "Bro really yeeted me 💀", "Stuck the landing. Kinda.",
               "Ow, wtf!", "That landing? Mid."],
    "land": ["Nailed it 😎", "Parkour 🔥", "Ten out of ten, no notes", "Who's gonna stop me, fr"],
    "wake": ["Bruh, I was having the best dream 😩", "Five more minutes, pleaseee", "I'm up, I'm up... barely",
             "Bruh, I was sleeping. Red flag 🚩", "Who woke me up? Catching hands."],
    "sleep": ["Power nap, don't touch me", "Gn, I'm cooked", "Low battery, peace out 💤"],
    "hungry": ["I'm starving, feed me", "Cookie. Now.", "My stomach's making noises, ngl", "Snack time or I riot"],
    "eat": ["Bussin! 😋", "Damn that slaps", "More. Now."],
    "full": ["I'm stuffed, chill", "Nah I'm good, I'll explode"],
    "idle": ["Bored outta my mind 🥱", "Nice desktop, very main character", "You working or just vibing?",
             "Stretch break? Your spine says thx", "Drink some water, bro 💧", "I could do a backflip rn. Just saying.",
             "Vibing. Don't mind me 😌", "Lo-fi beats to procrastinate to 🎧", "Proud of you btw. No reason.",
             "Touch grass maybe?", "Nice desktop... kinda mid tho", "Neon rims on. I'm basically a sports car 🏎️",
             "Do my rims look shiny to you? Be honest ✨"],
    "zoom": ["ZOOMIES 💨", "Can't stop won't stop", "Gotta go fast", "Sugar rush, ain't no way I'm stopping"],
    "flip": ["Watch this 🤸", "Olympics, call me 🥇", "Did you see that?? DID YOU SEE THAT", "Backflip, bitch 🤸"],
    "climb": ["Parkour time", "Spider-{name} 🕷️", "Floor is lava, fr"],
    "fly": ["Up up and away 🚀", "Jetpack go brrr", "Airborne and fabulous ✈️", "Gravity? Never heard of her",
            "Bye NPCs, I'm airborne ✈️", "New jetpack, who dis? 🚀", "Plasma thrusters go brrr 💙"],
    "teleport": ["*teleports behind you* hi 👋", "Blink and you'll miss me ⚡", "Poof 💨", "Instant transmission, no cap",
                 "Nothing personnel, kid ⚡"],
    "blast": ["Pew pew 💥", "Vaporized 🔫⚡", "Plasma cannon go brrr ⚡", "Get zapped, NPC ⚡", "Bzzzt. Gone. 💀",
              "Locked on target 🎯⚡"],
    "web": ["Thwip! 🕸️", "Your friendly neighborhood {name}", "Web go brrr 🕸️", "Swinging thru, move"],
    "music": ["Ayy, it's a vibe 🕺", "This slaps, no cap 🔥", "Lowkey a banger 🎧", "Turn that shit up ✨",
              "Dance floor's mine now 💃"],
    "music_song": ["{artist}? Ok you got taste 🎧", "«{title}» is a W, no cap 🔥", "{artist} on blast, let's go 💃",
                   "Ok I'm dancing to «{title}» whether you like it or not 🕺"],
    "video": ["Popcorn's ready 🍿", "Shh, it's starting 🍿", "Getting comfy 🍿", "No spoilers or I bite 🍿"],
    "video_site": {"YouTube": ["Just one video, sure bro 🍿", "Ooh what are we watching? 🍿",
                               "YouTube again? Skill issue on studying 💀🍿"],
                   "Twitch": ["Chat, are we live? 💀🍿", "Spamming emotes rn 🍿", "Ok streamer, entertain me 🍿"],
                   "Netflix": ["Netflix and popcorn, it's giving cozy 🍿", "One more episode... yeah right 🍿"]},
    "media_end": ["It's over? Damn, I was locked in", "Show's over 👏", "Vibe check ended."],
    "rps_win": ["W for me! GG tho 😎", "Too easy... jk you almost had me", "Undefeated aura ✨",
                "L for you, W for me 💀", "Ratio. I won 😤"],
    "rps_lose": ["Ok you won, pure luck tho 😒", "Nah, rematch rn 😭", "Fine, you're a W this time"],
    "rps_draw": ["Draw. Same brain cell 🤝", "We're synced, that's creepy 👀"],
    "remind_set": ["Bet, I'll remind you to «{text}» in {when} ⏰", "Locked in: «{text}» in {when} ⏰"],
    "remind_now": ["⏰ Yo! «{text}»", "⏰ Bro, it's time: «{text}»", "⏰ Don't say I didn't warn you: «{text}»"],
    # ── study mode (Pomodoro) ──
    "study_start": ["Locked in. {m} minutes, no YouTube 🤓📚", "Study mode ON. I'm watching you 👀📚",
                    "Glasses on. Grind time, no cap 🤓", "{m} min focus. Phone face down, bro 📵"],
    "study_roast": ["{site}?? Skill issue on studying 💀", "Bro opened {site} mid-grind. Catching hands 😤",
                    "{site} again? The syllabus is crying rn 😭", "Close {site}, weirdo. We're LOCKED IN 📚",
                    "Ain't no way you're on {site} rn 💀", "Wassup NPC, {site} won't pass the exam for you 🫡",
                    "Caught you on {site} 👀 Back to work, chief", "Respectfully: get off {site} 📵"],
    "study_roast_more": ["Still on {site}? I'm telling your teacher 😤", "{site} round 2. Skill issue fr 💀",
                         "Bro is speedrunning failing 💀 close {site}"],
    "study_click": ["Shh, I'm locked in 🤓", "Not now, studying 📚", "Focus, bro. Me AND you 👀",
                    "{left} left. Stay locked in 🔒"],
    "study_break": ["BREAK TIME 🕺 {m} min, touch grass", "Pomodoro cleared! W 🏆 Stretch your legs",
                    "You survived {n} round(s)! Break, let's go 💃", "Ding ding! Water, stretch, vibe 💧"],
    "study_back": ["Break's over, back to the grind 📚", "Round {n}. Lock back in 🔒",
                   "Ok vacation's over, books out 🤓"],
    "study_stop": ["Study mode off. {n} pomodoro(s), {d} distraction(s). {grade}",
                   "GG. {n} round(s) done, {d} slip(s). {grade}"],
    # ── fetch & cookie rain ──
    "fetch_ready": ["Throw it! THROW IT 🎾", "Ball?? BALL?! 🎾", "I'm ready, send it 😤"],
    "fetch_got": ["Got it 😎", "Mine 🎾", "Too easy", "Fetch champion, no cap 🏆"],
    "fetch_air": ["Caught it MID-AIR 😤", "Did you see that catch?? 🔥", "Goalkeeper mode 🧤"],
    "fetch_back": ["Again! Again! 🎾", "Here. Throw it farther this time", "Delivered 📦 Again?"],
    "fetch_bored": ["Ok I'm keeping the ball now", "You stopped playing? L 😒"],
    "rain_start": ["COOKIE RAIN 🍪🌧️", "It's raining cookies, ain't no way 🍪", "Free food incoming 🍪"],
    "rain_end_good": ["{n}/{t} cookies. I'm HIM 🍪😎", "{n}/{t}. Cookie god, no cap 🏆"],
    "rain_end_mid": ["{n}/{t} cookies. Decent, ngl 🍪", "{n}/{t}. Lowkey full now"],
    "rain_end_bad": ["{n}/{t}... the cookies were lagging, not me 😤", "{n}/{t}. Skill issue (the cookies')"],
    # ── cursor chaos ──
    "chase": ["What's that thing?? 🐭", "Mouse spotted 👀", "Stay still, I'm gonna get you", "Hunting mode 🐈"],
    "chase_got": ["Got it 🐭", "Gotcha, little arrow 😼", "Caught you, weirdo 🐭"],
    "chase_fail": ["Too fast. I let you win 😤", "Ok you're quick, I'm tired", "Next time, cursor 😒"],
    "ride": ["Free Uber 🛹", "Weee, take me places 🛹", "This cursor is mine now 😌", "Driver, faster 💨"],
    "ride_off": ["Thanks for the ride 🫡", "Ok I'm out ✌️", "5 stars, would ride again ⭐"],
    # ── training ──
    "train_intro": ["Training time 🥊 Copy me, no excuses", "Get up. We train now 💪 Copy me",
                    "Stand up, weirdo. Workout time 🥊", "Quick session, you vs me. Copy me 👊"],
    "train_outro": ["Your turn. I saw that weak jab 💀", "W session 💪 Did you actually copy me?",
                    "Done! Same time tomorrow, champ 🏆", "Good work. Now drink some water 💧"],
    "chat_offline": ["Brain's offline: open ⚙ and plug me into something 🧠",
                     "I'd answer but my brain's on airplane mode. Hook me up in ⚙.",
                     "I'd answer but I'm an NPC rn. Hook me up in ⚙.",
                     "Beep boop, offline 💀"],
}

SPONTANEOUS = ("(Evento: l'utente non ti scrive da un po'. Di' spontaneamente qualcosa di breve: "
               "un commento sul momento della giornata, sul tuo stato o su cosa sta facendo l'utente, "
               "una curiosità o un incoraggiamento.)")
ACTIONS = ("happy", "jump", "dance", "sleep", "eat", "walk", "flip", "zoom", "fly", "teleport", "swing", "box", "stretch",
           "blast")
QUIZ_PROMPT = ("(Evento: l'utente vuole un quiz. Fai UNA domanda divertente a risposta multipla A/B/C "
               "di cultura generale, scienza o ingegneria, e aspetta la sua risposta. Quando risponde, "
               "dì se ha indovinato, sfottilo con affetto se ha sbagliato, e proponi la prossima.)")
REMIND_RE = re.compile(r"\b(?:ricordami|ricordamelo|avvisami|reminder|remind me)\b(?P<pre>.*?)\b(?:tra|fra|in)\s+"
                       r"(?P<n>\d+(?:[.,]\d+)?|un|una|an|a|mezz[ao]?)\s*['’]?\s*(?P<u>secondi|secondo|seconds|second|"
                       r"secs|sec|s|minuti|minuto|minutes|minute|mins|min|m|ore|ora|hours|hour|hrs|h)\b\s*"
                       r"(?:di|che|a|to|of)?\s*(?P<post>.*)$", re.I)
LOOK_RE = re.compile(r"what am i (doing|writing|working on|looking at)|what('s| is) on my screen|"
                     r"(read|look at|check) (this|my screen|what i'?m writing)|cosa sto (facendo|scrivendo)|"
                     r"(leggi|guarda) (questo|qui|lo schermo|cosa (sto|scrivo))|che ne pensi di (questo|quello che scrivo)",
                     re.I)
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


# ═══════════════════════════════ SPRITE ═══════════════════════════════
STATES = ["idle", "walk", "sleep", "drag", "fall", "happy", "eat", "talk", "think", "dance", "popcorn", "fly",
          "study", "box", "stretch"]
FALLBACK = {"walk": "idle", "sleep": "idle", "drag": "fall", "fall": "idle",
            "happy": "idle", "eat": "happy", "talk": "happy", "think": "talk",
            "dance": "happy", "popcorn": "eat", "fly": "fall",
            "study": "idle", "box": "happy", "stretch": "happy"}
IMG_EXT = (".png", ".gif", ".webp")


def _natkey(p: Path):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.name)]


def _read_images(path: Path) -> list[QImage]:
    reader = QImageReader(str(path))
    imgs = []
    while reader.canRead():
        img = reader.read()
        if img.isNull():
            break
        imgs.append(img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied))
    return imgs


def load_state_images(folder: Path, state: str, sheet_frames: dict) -> list[QImage]:
    """Cerca: sprites/<state>/*.png  |  sprites/<state>.gif  |  sprites/<state>.png (anche strip)."""
    sub = folder / state
    if sub.is_dir():
        imgs = []
        for f in sorted((p for p in sub.iterdir() if p.suffix.lower() in IMG_EXT), key=_natkey):
            imgs += _read_images(f)
        return imgs
    for ext in IMG_EXT:
        p = folder / f"{state}{ext}"
        if p.exists():
            imgs = _read_images(p)
            if len(imgs) == 1:  # strip orizzontale?
                img = imgs[0]
                n = int(sheet_frames.get(state, 0)) or (
                    img.width() // img.height() if img.width() % img.height() == 0 else 1)
                if n > 1:
                    w = img.width() // n
                    imgs = [img.copy(i * w, 0, w, img.height()) for i in range(n)]
            return imgs
    return []


def placeholder_images(state: str) -> list[QImage]:
    """Segnaposto minimo se manca la cartella sprites/ (rigenerala con tools/gen_sprites.py)."""
    img = QImage(24, 24, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setPen(QPen(QColor(43, 25, 46), 1))
    p.setBrush(QColor(255, 158, 107))
    p.drawRoundedRect(QRect(3, 6, 17, 16), 6, 6)
    p.fillRect(6, 10, 11, 6, QColor(36, 28, 52))
    if state != "sleep":
        p.fillRect(8, 12, 2, 2, QColor(255, 244, 224))
        p.fillRect(13, 12, 2, 2, QColor(255, 244, 224))
    p.end()
    return [img]


NEON_COLORS = [("Cyan", "#40f0ff"), ("Pink", "#ff4fd8"), ("Green", "#7dff6b"), ("Violet", "#a77bff"),
               ("Gold", "#ffd23f"), ("Red", "#ff4d4d"), ("Off", None)]
NEON_MARK = (64, 240, 255)                     # colore-segnaposto del bordo neon negli sprite (tools/gen_sprites.py)
NEON_RGB = (64 << 16) | (240 << 8) | 255
GLOW_RGB = {(120 << 16) | (228 << 8) | 255, (176 << 16) | (110 << 8) | 255}   # plasma del jetpack


def scale2x(img: QImage) -> QImage:
    """Scale2x (EPX): raddoppia la pixel art arrotondando le diagonali invece di fare scalini."""
    from array import array
    img = img.convertToFormat(QImage.Format.Format_ARGB32)
    w, h = img.width(), img.height()
    bpl = img.bytesPerLine()
    raw = bytes(img.constBits().asstring(img.sizeInBytes()))
    src = array("I")
    for y in range(h):
        src.frombytes(raw[y * bpl:y * bpl + w * 4])
    out = array("I", bytes(4 * w * h * 4))
    W2 = w * 2
    for y in range(h):
        row, up, dn = y * w, max(y - 1, 0) * w, min(y + 1, h - 1) * w
        o0, o1 = (2 * y) * W2, (2 * y + 1) * W2
        for x in range(w):
            P = src[row + x]
            A, D = src[up + x], src[dn + x]
            C, B = src[row + max(x - 1, 0)], src[row + min(x + 1, w - 1)]
            e0 = e1 = e2 = e3 = P
            if C == A and C != D and A != B:
                e0 = A
            if A == B and A != C and B != D:
                e1 = B
            if D == C and D != B and C != A:
                e2 = C
            if B == D and B != A and D != C:
                e3 = D
            out[o0 + 2 * x], out[o0 + 2 * x + 1], out[o1 + 2 * x], out[o1 + 2 * x + 1] = e0, e1, e2, e3
    data = out.tobytes()
    res = QImage(data, W2, h * 2, W2 * 4, QImage.Format.Format_ARGB32)
    return res.copy()                                # copia: i dati Python non devono sparire sotto a Qt


class SpriteSet:
    def __init__(self, cfg: dict):
        folder = APP_DIR / cfg["sprites_dir"]
        raw = {s: load_state_images(folder, s, cfg.get("sheet_frames") or {}) if folder.is_dir() else []
               for s in STATES}
        self.placeholder = not raw["idle"]
        if self.placeholder:
            raw = {s: placeholder_images(s) for s in STATES}
        for s in STATES:  # stati mancanti → ripiego (es. think → talk → happy → idle)
            src = s
            for _ in STATES:
                if raw[src]:
                    break
                src = FALLBACK.get(src, "idle")
            raw[s] = raw[src] or raw["idle"]

        max_h = max(i.height() for imgs in raw.values() for i in imgs)
        app = QGuiApplication.instance()
        self.dpr = dpr = (QGuiApplication.primaryScreen().devicePixelRatio() if app else 1.0) or 1.0
        sc = cfg["scale"]
        # dimensione finale in pixel FISICI (così su schermi 4K / scalati resta nitido)
        target = (max_h * float(sc) if isinstance(sc, (int, float)) and sc > 0 else float(cfg["target_height"])) * dpr
        k = target / max_h                                   # pixel fisici per ogni pixel dell'arte
        hd = bool(cfg.get("hd_sprites", True)) and max_h <= 64 and not self.placeholder
        self.hd = hd
        base_left = cfg["sprites_face"] == "left"
        self.right: dict[str, list[QPixmap]] = {}
        self.left: dict[str, list[QPixmap]] = {}
        fast, smooth = Qt.TransformationMode.FastTransformation, Qt.TransformationMode.SmoothTransformation
        ign = Qt.AspectRatioMode.IgnoreAspectRatio

        def build(img: QImage) -> QImage:
            w, h = img.width(), img.height()
            if hd:                                           # «4K»: Scale4x arrotonda le diagonali, poi ridimensiono
                big = scale2x(scale2x(img))
                m = max(1, math.ceil(k / 4))
                big = big.scaled(w * 4 * m, h * 4 * m, ign, fast)
                return big.scaled(max(1, round(w * k)), max(1, round(h * k)), ign, smooth)
            if cfg["smooth_scaling"] or k < 1:
                return img.scaled(max(1, round(w * k)), max(1, round(h * k)), ign, smooth)
            n = max(1, round(k))                             # pixel art nitida: ogni pixel = n×n pixel fisici
            return img.scaled(w * n, h * n, ign, fast)

        neon_on = bool(cfg.get("neon", True))
        neon = QColor(str(cfg.get("neon_color") or "#40f0ff"))
        if not neon.isValid():
            neon = QColor(NEON_MARK)

        def glow(img: QImage, final: QImage, idx: int) -> QImage:
            """Fa brillare il neon del telaio e il plasma del jetpack (alone morbido dietro lo sprite)."""
            src = img.convertToFormat(QImage.Format.Format_ARGB32)
            mask = QImage(src.size(), QImage.Format.Format_ARGB32)
            mask.fill(Qt.GlobalColor.transparent)
            found = False
            for y in range(src.height()):
                for x in range(src.width()):
                    c = src.pixel(x, y)
                    rgb = c & 0xFFFFFF
                    if rgb == NEON_RGB:
                        mask.setPixel(x, y, 0xFF000000 | (neon.rgb() & 0xFFFFFF))
                        found = True
                    elif rgb in GLOW_RGB and (c >> 24) == 0xFF:
                        mask.setPixel(x, y, c)
                        found = True
            if not found:
                return final
            g = mask.scaled(final.width(), final.height(), ign, smooth)
            out = QImage(final.size(), QImage.Format.Format_ARGB32_Premultiplied)
            out.fill(Qt.GlobalColor.transparent)
            p = QPainter(out)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            r = max(1.5, k * 0.75)
            op = 0.10 + 0.03 * (idx % 3)
            for ang in range(0, 360, 30):
                for rr in (r * 0.6, r * 1.25):
                    p.setOpacity(op)
                    p.drawImage(QPointF(math.cos(math.radians(ang)) * rr, math.sin(math.radians(ang)) * rr), g)
            p.setOpacity(1.0)
            p.drawImage(0, 0, final)
            p.end()
            return out

        def recolor(img: QImage) -> QImage:
            """Il bordo neon prende il colore scelto in config (o sparisce se il neon è spento)."""
            if neon_on and neon.rgb() & 0xFFFFFF == NEON_RGB:
                return img
            out = img.convertToFormat(QImage.Format.Format_ARGB32)
            body = QColor(255, 158, 107).rgba()
            col = (0xFF000000 | (neon.rgb() & 0xFFFFFF)) if neon_on else body
            for y in range(out.height()):
                for x in range(out.width()):
                    if out.pixel(x, y) & 0xFFFFFF == NEON_RGB:
                        out.setPixel(x, y, col)
            return out

        def pix(img: QImage) -> QPixmap:
            pm = QPixmap.fromImage(img)
            pm.setDevicePixelRatio(dpr)
            return pm
        for s, imgs in raw.items():
            done = []
            for idx, i in enumerate(imgs):
                art = recolor(i)
                f = build(art)
                done.append(glow(i, f, idx) if neon_on else f)
            pms = [pix(i) for i in done]
            flipped = [pix(i.mirrored(True, False)) for i in done]
            self.right[s], self.left[s] = (flipped, pms) if base_left else (pms, flipped)
        self.w = math.ceil(max(pm.width() for v in self.right.values() for pm in v) / dpr)
        self.h = math.ceil(max(pm.height() for v in self.right.values() for pm in v) / dpr)
        img = self.right["idle"][0].toImage()          # righe vuote sotto i piedi: poggia davvero
        foot = 0
        for y in range(img.height() - 1, -1, -1):
            if any(img.pixelColor(x, y).alpha() > 40 for x in range(img.width())):
                break
            foot += 1
        self.foot = foot / dpr

    @staticmethod
    def _factor(cfg, max_h) -> float:
        s = cfg["scale"]
        if isinstance(s, (int, float)) and s > 0:
            return float(s)
        f = cfg["target_height"] / max_h
        return float(max(1, round(f))) if f >= 1 else f

    def get(self, state: str, i: int, facing_right: bool) -> QPixmap:
        lst = (self.right if facing_right else self.left)[state]
        return lst[i % len(lst)]

    def icon(self) -> QPixmap:
        return self.right["idle"][0]


# ═══════════════════════════════ FUMETTO ═══════════════════════════════
class Bubble(QWidget):
    PAD, TAIL, MAXW = 12, 9, 240

    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool |
                         Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.doc = QTextDocument()
        self.doc.setDocumentMargin(0)
        self.stats: dict | None = None
        self.shown = self.total = 0
        self.tail_x = 0.0
        self.hold_ms = 3000
        self.hide_timer = QTimer(self, singleShot=True, timeout=self.hide)
        self.type_timer = QTimer(self, timeout=self._type)

    def say(self, text: str, secs: float | None = None, instant: bool = False):
        self.stats = None
        self.doc.setDefaultFont(ui_font(10.5))
        self.doc.setPlainText(text)
        self.doc.setTextWidth(self.MAXW)
        w = min(self.MAXW, math.ceil(self.doc.idealWidth()) + 1)
        self.doc.setTextWidth(w)
        h = math.ceil(self.doc.size().height())
        self.total = self.doc.characterCount() - 1
        self.shown = 0
        self._fmt(0, self.total, transparent=True)
        self.resize(w + 2 * self.PAD, h + 2 * self.PAD + self.TAIL)
        self.hold_ms = int((secs or min(12.0, max(3.0, 2 + len(text) / 14))) * 1000)
        self.hide_timer.stop()
        if instant:                                   # aggiornamenti dal vivo (es. trascrizione): niente macchina da scrivere
            self.type_timer.stop()
            self._fmt(0, self.total, transparent=False)
            self.shown = self.total
            self.hide_timer.start(self.hold_ms)
        else:
            self.type_timer.start(16)
        self._pop()

    def show_stats(self, stats: dict, secs: float = 6):
        self.stats = dict(stats)
        self.type_timer.stop()
        self.resize(214, 3 * 22 + 2 * self.PAD + self.TAIL)
        self.hide_timer.start(int(secs * 1000))
        self._pop()

    def _pop(self):
        self.show()
        self.raise_()
        self.update()

    def _fmt(self, a: int, b: int, transparent: bool):
        if b <= a:
            return
        c = QTextCursor(self.doc)
        c.setPosition(a)
        c.setPosition(b, QTextCursor.MoveMode.KeepAnchor)
        f = QTextCharFormat()
        f.setForeground(QColor(0, 0, 0, 0) if transparent else TEXT)
        c.mergeCharFormat(f)

    def _type(self):
        new = min(self.total, self.shown + 2)
        self._fmt(self.shown, new, transparent=False)
        self.shown = new
        self.update()
        if self.shown >= self.total:
            self.type_timer.stop()
            self.hide_timer.start(self.hold_ms)

    def place(self, anchor_x: float, top_y: float, scr: QRect):
        x = int(anchor_x - self.width() / 2)
        x = max(scr.left(), min(x, scr.left() + scr.width() - self.width()))
        y = max(scr.top(), int(top_y - self.height()))
        self.tail_x = anchor_x - x
        self.move(x, y)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height() - self.TAIL
        path = QPainterPath()
        path.addRoundedRect(QRectF(1.5, 1.5, w - 3, h - 3), 16, 16)
        tx = max(18.0, min(self.tail_x, w - 18.0))
        tail = QPainterPath()
        tail.moveTo(tx - 7, h - 3)
        tail.lineTo(tx, h + self.TAIL - 2)
        tail.lineTo(tx + 7, h - 3)
        tail.closeSubpath()
        shape = path.united(tail)
        glass = QLinearGradient(0, 0, 0, h)                       # vetro scuro, bordo chiaro
        glass.setColorAt(0, QColor(70, 78, 112, 226))
        glass.setColorAt(1, QColor(30, 33, 52, 234))
        p.setBrush(QBrush(glass))
        p.setPen(QPen(QColor(255, 255, 255, 95), 1.2))
        p.drawPath(shape)
        shine = QLinearGradient(0, 0, w, 0)                       # riflesso sul bordo alto
        shine.setColorAt(0, QColor(255, 255, 255, 0))
        shine.setColorAt(0.5, QColor(255, 255, 255, 110))
        shine.setColorAt(1, QColor(255, 255, 255, 0))
        p.setPen(QPen(QBrush(shine), 1.0))
        p.drawLine(QPointF(14, 2.6), QPointF(w - 14, 2.6))
        if self.stats is None:
            p.translate(self.PAD, self.PAD)
            self.doc.drawContents(p)
            return
        rows = [("Sazietà", self.stats["fullness"], AMBER, CORAL),
                ("Energia", self.stats["energy"], MINT, QColor(80, 190, 255)),
                ("Umore", self.stats["happiness"], PINK, VIOLET)]
        p.setFont(ui_font(9, QFont.Weight.DemiBold))
        for i, (name, v, c1, c2) in enumerate(rows):
            y = self.PAD + i * 22
            p.setPen(MUTED)
            p.drawText(QRectF(self.PAD, y, 60, 16), Qt.AlignmentFlag.AlignVCenter, name)
            bx, bw = self.PAD + 62, w - 2 * self.PAD - 62 - 30
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(LINE)
            p.drawRoundedRect(QRectF(bx, y + 5, bw, 6), 3, 3)
            g = QLinearGradient(bx, 0, bx + bw, 0)
            g.setColorAt(0, c1)
            g.setColorAt(1, c2)
            p.setBrush(QBrush(g))
            p.drawRoundedRect(QRectF(bx, y + 5, max(6.0, bw * v / 100), 6), 3, 3)
            p.setPen(TEXT)
            p.drawText(QRectF(bx + bw + 4, y, 28, 16),
                       Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, f"{v:.0f}")


# ═══════════════════════════════ CHAT ═══════════════════════════════
GL = "rgba(255,255,255,{})".format          # sfumature di bianco per il vetro
CHAT_QSS = f"""
* {{ font-family: {FONT_STACK}; color: #f6f4fb; }}
#card {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(30,32,44,%T%), stop:1 rgba(10,11,16,%B%));
         border: 1px solid {GL(70)}; border-radius: 26px; }}
#name {{ font-size: 13pt; font-weight: 700; }}
#status {{ font-size: 8.5pt; color: {GL(150)}; }}
#hudtile {{ background: rgba(14,16,24,90); border: 1px solid {GL(55)}; border-radius: 18px; }}
#sep {{ background: transparent; }}
QScrollArea, #msgs, #settings_page {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 4px 2px; }}
QScrollBar::handle:vertical {{ background: {GL(60)}; border-radius: 3px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; height: 0; }}
#pet_msg {{ background: rgba(14,16,24,150); border: 1px solid {GL(55)}; border-radius: 18px;
            border-top-left-radius: 6px; padding: 9px 13px; font-size: 10pt; }}
#me_msg {{ background: rgba(255,255,255,236); border: none; border-radius: 18px; border-bottom-right-radius: 6px;
           padding: 9px 13px; font-size: 10pt; color: #1c1a26; }}
#sys_msg {{ color: {GL(190)}; font-size: 8.5pt; background: rgba(14,16,24,120); border-radius: 11px; padding: 5px 11px; }}
#typing {{ background: rgba(14,16,24,150); border: 1px solid {GL(55)}; border-radius: 18px; border-top-left-radius: 6px;
           padding: 6px 13px; color: #ffffff; font-size: 11pt; }}
#input {{ background: {GL(26)}; border: 1px solid {GL(55)}; border-radius: 21px; padding: 9px 17px;
          font-size: 10pt; min-height: 22px; selection-background-color: #ff7448; }}
#input:focus {{ border-color: {GL(120)}; background: {GL(34)}; }}
#input:disabled {{ color: {GL(110)}; }}
#h2 {{ font-size: 12.5pt; font-weight: 700; }}
#label {{ color: {GL(150)}; font-size: 8.5pt; font-weight: 600; padding-top: 4px; }}
#hint {{ color: {GL(160)}; font-size: 8.5pt; }}
#field, QComboBox {{ background: {GL(26)}; border: 1px solid {GL(55)}; border-radius: 13px; padding: 8px 12px;
                     font-size: 10pt; }}
#field:focus, QComboBox:focus {{ border-color: {GL(120)}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: #262a3e; border: 1px solid #4a4f6a; selection-background-color: #3a4060;
                               outline: none; padding: 4px; }}
QCheckBox {{ font-size: 9.5pt; spacing: 10px; padding: 3px 0; }}
QCheckBox::indicator {{ width: 36px; height: 22px; image: url(%SW_OFF%); }}
QCheckBox::indicator:checked {{ image: url(%SW_ON%); }}
#ghost {{ background: {GL(26)}; border: 1px solid {GL(55)}; border-radius: 13px; padding: 8px 13px; font-size: 9.5pt; }}
#ghost:hover {{ background: {GL(40)}; }}
#primary {{ border: none; border-radius: 19px; padding: 11px; font-size: 10.5pt; font-weight: 700; color: #1c1a26;
            background: rgba(255,255,255,238); }}
#primary:hover {{ background: #ffffff; }}
#primary:disabled {{ background: {GL(40)}; color: {GL(130)}; }}
#result {{ font-size: 9.5pt; padding: 9px 11px; border-radius: 13px; background: {GL(20)}; }}
"""


def switch_images() -> tuple[str, str]:
    """Interruttori in stile iOS per le checkbox (PNG generati una volta, anche @2x per gli schermi HiDPI)."""
    folder = Path(tempfile.gettempdir()) / "homie_ui"
    folder.mkdir(exist_ok=True)
    out = []
    for on in (False, True):
        base = folder / f"switch_{'on' if on else 'off'}"
        for scale, suffix in ((1, ""), (2, "@2x")):
            img = QImage(36 * scale, 22 * scale, QImage.Format.Format_ARGB32_Premultiplied)
            img.fill(Qt.GlobalColor.transparent)
            p = QPainter(img)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.scale(scale, scale)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 116, 72) if on else QColor(255, 255, 255, 70))
            p.drawRoundedRect(QRectF(1, 2, 34, 18), 9, 9)
            p.setBrush(QColor(255, 255, 255))
            p.drawEllipse(QRectF(17 if on else 3, 4, 14, 14))
            p.end()
            img.save(str(base) + suffix + ".png")
        out.append(str(base) + ".png")
    return out[1].replace("\\", "/"), out[0].replace("\\", "/")


class StatBar(QWidget):
    def __init__(self, icon: str, c1: QColor, c2: QColor):
        super().__init__()
        self.icon, self.c1, self.c2, self.value = icon, c1, c2, 0.0
        self.setFixedHeight(18)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_value(self, v: float):
        if abs(v - self.value) > 0.05:
            self.value = v
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint_icon(p, self.icon, QRectF(1, 2, 14, 14), QColor(255, 255, 255, 220))
        x, w = 22.0, self.width() - 24.0
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 50))
        p.drawRoundedRect(QRectF(x, 6.5, w, 6), 3, 3)
        g = QLinearGradient(x, 0, x + w, 0)
        g.setColorAt(0, self.c1)
        g.setColorAt(1, self.c2)
        p.setBrush(QBrush(g))
        p.drawRoundedRect(QRectF(x, 6.5, max(6.0, w * self.value / 100), 6), 3, 3)


class Avatar(QWidget):
    def __init__(self, pm: QPixmap):
        super().__init__()
        self.pm = pm
        self.dot = MUTED
        self.setFixedSize(44, 44)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QBrush(accent_gradient(0, 0, 44, 44)), 2))
        p.setBrush(QColor(255, 255, 255, 22))
        p.drawEllipse(QRectF(2, 2, 38, 38))
        dpr = self.devicePixelRatioF() or 1.0
        s = round(30 * dpr)
        pm = self.pm.scaled(s, s, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        pm.setDevicePixelRatio(dpr)
        p.drawPixmap(QPointF(21 - pm.width() / dpr / 2, 23 - pm.height() / dpr / 2), pm)
        p.setPen(QPen(QColor(20, 17, 28), 2.5))
        p.setBrush(self.dot)
        p.drawEllipse(QRectF(31, 31, 10, 10))


# ═══════════════════════════════ GLASS UI (stile Centro di Controllo) ═══════════════════════════════
ACCENT = QColor(255, 116, 72)          # icona "accesa" dentro i cerchi bianchi
INK_DARK = QColor(28, 26, 38)


def paint_icon(p: QPainter, name: str, r: QRectF, color: QColor):
    """Icone vettoriali monocromatiche (disegnate a mano su una griglia 24×24): nitide a qualsiasi DPI."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = min(r.width(), r.height()) / 24.0
    p.translate(r.center().x() - 12 * s, r.center().y() - 12 * s)
    p.scale(s, s)
    pen = QPen(color, 1.9)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    P = QPointF
    fill = QBrush(color)

    def path(*pts, close=False):
        pp = QPainterPath(P(*pts[0]))
        for q in pts[1:]:
            pp.lineTo(P(*q))
        if close:
            pp.closeSubpath()
        p.drawPath(pp)
    n = name
    if n == "chat":
        pp = QPainterPath()
        pp.addRoundedRect(QRectF(3, 4, 18, 13), 5, 5)
        p.drawPath(pp)
        path((8, 17), (7, 21), (12, 17))
    elif n == "mic":
        p.drawRoundedRect(QRectF(9, 3, 6, 11), 3, 3)
        p.drawArc(QRectF(5.5, 6, 13, 12), 200 * 16, 140 * 16)
        path((12, 18), (12, 21))
        path((9, 21), (15, 21))
    elif n in ("sound", "mute", "bell"):
        if n == "bell":
            pp = QPainterPath(P(6, 17))
            pp.lineTo(P(6, 11))
            pp.cubicTo(P(6, 5), P(18, 5), P(18, 11))
            pp.lineTo(P(18, 17))
            pp.closeSubpath()
            p.drawPath(pp)
            path((4.5, 17), (19.5, 17))
            p.drawArc(QRectF(10, 17.5, 4, 3.5), 180 * 16, 180 * 16)
        else:
            path((4, 10), (7, 10), (12, 5.5), (12, 18.5), (7, 14), (4, 14), close=True)
            if n == "sound":
                p.drawArc(QRectF(11, 8, 6, 8), -60 * 16, 120 * 16)
                p.drawArc(QRectF(11, 5, 10, 14), -60 * 16, 120 * 16)
            else:
                path((15, 9), (20, 15))
                path((20, 9), (15, 15))
    elif n in ("follow", "chase", "ride"):
        path((6, 4), (6, 18), (10, 14.5), (13, 20), (15.5, 19), (12.5, 13.5), (17.5, 13), close=True)
        if n == "chase":
            path((15, 5), (20, 5))
            path((17, 8.5), (21, 8.5))
        if n == "ride":
            p.drawRoundedRect(QRectF(13, 3, 8, 5), 2, 2)
    elif n == "study":
        pp = QPainterPath(P(12, 7))
        pp.cubicTo(P(9, 5), P(5, 5), P(3, 6))
        pp.lineTo(P(3, 18))
        pp.cubicTo(P(5, 17), P(9, 17), P(12, 19))
        pp.cubicTo(P(15, 17), P(19, 17), P(21, 18))
        pp.lineTo(P(21, 6))
        pp.cubicTo(P(19, 5), P(15, 5), P(12, 7))
        p.drawPath(pp)
        path((12, 7), (12, 19))
    elif n == "gear":
        for i in range(8):
            a = math.radians(i * 45)
            p.drawLine(P(12 + math.cos(a) * 7, 12 + math.sin(a) * 7), P(12 + math.cos(a) * 9.5, 12 + math.sin(a) * 9.5))
        p.drawEllipse(P(12, 12), 6.5, 6.5)
        p.drawEllipse(P(12, 12), 2.6, 2.6)
    elif n == "moon":
        pp = QPainterPath()
        pp.addEllipse(P(12, 12), 8, 8)
        cut = QPainterPath()
        cut.addEllipse(P(16, 8.5), 7, 7)
        p.setBrush(fill)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(pp.subtracted(cut))
    elif n == "cookie":
        p.drawEllipse(P(12, 12), 8.5, 8.5)
        p.setBrush(fill)
        p.setPen(Qt.PenStyle.NoPen)
        for cx_, cy_ in ((9, 9), (14.5, 10), (10.5, 14.5), (15, 15)):
            p.drawEllipse(P(cx_, cy_), 1.3, 1.3)
    elif n in ("eye", "hide"):
        pp = QPainterPath(P(2.5, 12))
        pp.cubicTo(P(6, 5.5), P(18, 5.5), P(21.5, 12))
        pp.cubicTo(P(18, 18.5), P(6, 18.5), P(2.5, 12))
        p.drawPath(pp)
        p.drawEllipse(P(12, 12), 3, 3)
        if n == "hide":
            path((4, 20), (20, 4))
    elif n == "dumbbell":
        path((7, 12), (17, 12))
        p.drawRoundedRect(QRectF(4, 7.5, 3, 9), 1, 1)
        p.drawRoundedRect(QRectF(17, 7.5, 3, 9), 1, 1)
        path((2.5, 10), (2.5, 14))
        path((21.5, 10), (21.5, 14))
    elif n == "rocket":
        pp = QPainterPath(P(12, 2.5))
        pp.cubicTo(P(16.5, 6), P(16.5, 12), P(15, 16.5))
        pp.lineTo(P(9, 16.5))
        pp.cubicTo(P(7.5, 12), P(7.5, 6), P(12, 2.5))
        p.drawPath(pp)
        p.drawEllipse(P(12, 9.5), 1.8, 1.8)
        path((9, 13), (6, 16), (8, 18))
        path((15, 13), (18, 16), (16, 18))
        path((11, 19), (11, 21.5))
        path((13, 19), (13, 21.5))
    elif n == "bolt":
        p.setBrush(fill)
        path((13.5, 2.5), (5.5, 13.5), (11.5, 13.5), (10.5, 21.5), (18.5, 10.5), (12.5, 10.5), close=True)
    elif n == "web":
        for i in range(6):
            a = math.radians(i * 60 + 30)
            p.drawLine(P(12, 12), P(12 + math.cos(a) * 9.5, 12 + math.sin(a) * 9.5))
        for rr in (3.5, 6.5, 9.5):
            pts = [P(12 + math.cos(math.radians(i * 60 + 30)) * rr, 12 + math.sin(math.radians(i * 60 + 30)) * rr)
                   for i in range(7)]
            pp = QPainterPath(pts[0])
            for q in pts[1:]:
                pp.lineTo(q)
            p.drawPath(pp)
    elif n == "climb":
        path((5, 13), (12, 6), (19, 13))
        path((5, 19), (12, 12), (19, 19))
    elif n == "flip":
        p.drawArc(QRectF(4, 4, 16, 16), 60 * 16, 290 * 16)
        path((17.5, 3), (16.5, 7.5), (21, 7.5))
    elif n == "zoom":
        path((3, 8), (11, 8))
        path((5, 12), (15, 12))
        path((3, 16), (11, 16))
        path((14, 6), (21, 12), (14, 18))
    elif n == "music":
        p.drawEllipse(P(7.5, 17.5), 2.8, 2.3)
        p.drawEllipse(P(17, 15.5), 2.8, 2.3)
        path((10.3, 17.5), (10.3, 5), (19.8, 3), (19.8, 15.5))
        path((10.3, 9), (19.8, 7))
    elif n == "glove":
        p.drawRoundedRect(QRectF(5, 4, 13, 12), 5, 5)
        path((5.5, 11), (9, 11), (9, 7.5))
        p.drawRoundedRect(QRectF(7, 16, 9, 5), 1.5, 1.5)
    elif n == "target":
        for rr in (9, 5.5, 2):
            p.drawEllipse(P(12, 12), rr, rr)
    elif n == "snow":
        for i in range(3):
            a = math.radians(i * 60 + 90)
            dx, dy = math.cos(a) * 9, math.sin(a) * 9
            p.drawLine(P(12 - dx, 12 - dy), P(12 + dx, 12 + dy))
            for sgn in (1, -1):
                bx_, by_ = 12 + sgn * dx * 0.62, 12 + sgn * dy * 0.62
                for t in (-1, 1):
                    b = a + t * math.radians(45) + (0 if sgn > 0 else math.pi)
                    p.drawLine(P(bx_, by_), P(bx_ + math.cos(b) * 2.6, by_ + math.sin(b) * 2.6))
    elif n == "draw":
        p.drawEllipse(P(12, 13.5), 7.5, 7.5)
        path((12, 13.5), (12, 9))
        path((10, 3), (14, 3))
        path((12, 3), (12, 6))
        path((18.5, 6.5), (20, 5))
    elif n == "rain":
        pp = QPainterPath(P(6.5, 13))
        pp.cubicTo(P(2.5, 13), P(2.5, 7), P(7, 7.5))
        pp.cubicTo(P(8, 3), P(15, 3), P(16, 7))
        pp.cubicTo(P(21, 6.5), P(21.5, 13), P(17, 13))
        pp.closeSubpath()
        p.drawPath(pp)
        p.setBrush(fill)
        p.setPen(Qt.PenStyle.NoPen)
        for cx_, cy_ in ((8, 17), (12, 19.5), (16, 17)):
            p.drawEllipse(P(cx_, cy_), 1.6, 1.6)
    elif n == "ball":
        p.drawEllipse(P(12, 12), 8.5, 8.5)
        p.drawArc(QRectF(1, 7, 14, 14), 300 * 16, 130 * 16)
        p.drawArc(QRectF(9, 3, 14, 14), 120 * 16, 130 * 16)
    elif n == "rps":
        p.drawEllipse(P(7, 17), 3, 3)
        p.drawEllipse(P(17, 17), 3, 3)
        path((9, 15), (18, 4))
        path((15, 15), (6, 4))
    elif n == "home":
        path((3.5, 11.5), (12, 4), (20.5, 11.5))
        path((6, 10), (6, 20), (18, 20), (18, 10))
        path((10, 20), (10, 14), (14, 14), (14, 20))
    elif n == "power":
        p.drawArc(QRectF(4, 5, 16, 16), 120 * 16, 300 * 16)
        path((12, 3), (12, 12))
    elif n == "sparkle":
        p.setBrush(fill)
        pp = QPainterPath(P(12, 2.5))
        pp.quadTo(P(13, 11), P(21.5, 12))
        pp.quadTo(P(13, 13), P(12, 21.5))
        pp.quadTo(P(11, 13), P(2.5, 12))
        pp.quadTo(P(11, 11), P(12, 2.5))
        p.drawPath(pp)
    elif n == "send":
        path((12, 19), (12, 5))
        path((6, 11), (12, 5), (18, 11))
    elif n == "close":
        path((6, 6), (18, 18))
        path((18, 6), (6, 18))
    elif n == "quiz":
        p.drawArc(QRectF(7, 3, 10, 9), 160 * 16, -250 * 16)
        path((12, 12), (12, 15))
        p.setBrush(fill)
        p.drawEllipse(P(12, 19.5), 0.9, 0.9)
    elif n == "stats":
        path((5, 20), (5, 13))
        path((10, 20), (10, 8))
        path((15, 20), (15, 11))
        path((20, 20), (20, 4))
    elif n == "game":
        pp = QPainterPath()
        pp.addRoundedRect(QRectF(2.5, 7, 19, 11), 5.5, 5.5)
        p.drawPath(pp)
        path((6.5, 12.5), (10.5, 12.5))
        path((8.5, 10.5), (8.5, 14.5))
        p.setBrush(fill)
        p.drawEllipse(P(15.5, 11.5), 1, 1)
        p.drawEllipse(P(18, 14), 1, 1)
    elif n == "heart":
        pp = QPainterPath(P(12, 20))
        pp.cubicTo(P(2, 13), P(4, 3.5), P(12, 8))
        pp.cubicTo(P(20, 3.5), P(22, 13), P(12, 20))
        p.setBrush(fill)
        p.drawPath(pp)
    elif n == "plasma":
        p.drawRoundedRect(QRectF(2.5, 9, 11, 6), 1.5, 1.5)
        path((6, 15), (5, 19), (9, 19), (9, 15))
        p.setBrush(fill)
        p.drawEllipse(P(17.5, 12), 3, 3)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for ang in (-40, 0, 40):
            a = math.radians(ang)
            p.drawLine(P(17.5 + math.cos(a) * 4.8, 12 + math.sin(a) * 4.8), P(17.5 + math.cos(a) * 7, 12 + math.sin(a) * 7))
    elif n == "calm":
        p.drawEllipse(P(12, 12), 3.5, 3.5)
    p.restore()


def stext(p: QPainter, rect, flags, text: str):
    """Testo con ombra leggera: resta leggibile anche sul vetro trasparente sopra uno sfondo chiaro."""
    c = p.pen().color()
    if c.lightness() > 140:
        p.setPen(QColor(0, 0, 0, int(160 * c.alphaF())))
        p.drawText(QRectF(rect).translated(0, 1.2), flags, text)
        p.setPen(QColor(0, 0, 0, int(70 * c.alphaF())))
        p.drawText(QRectF(rect).translated(0.8, 0.4), flags, text)
        p.setPen(c)
    p.drawText(QRectF(rect), flags, text)


def glass_fill(p: QPainter, r: QRectF, radius: float, level: int = 34, border: int = 64, active: bool = False):
    """Una «lastra di vetro»: riempimento chiaro trasparente, riflesso in alto e bordo luminoso."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(r, radius, radius)
    if active:
        p.fillPath(path, QColor(255, 255, 255, 238))
    else:
        p.fillPath(path, QColor(255, 255, 255, level))
        shine = QLinearGradient(r.topLeft(), r.bottomLeft())
        shine.setColorAt(0, QColor(255, 255, 255, 34))
        shine.setColorAt(0.5, QColor(255, 255, 255, 0))
        p.fillPath(path, QBrush(shine))
    edge = QLinearGradient(r.topLeft(), r.bottomRight())
    edge.setColorAt(0, QColor(255, 255, 255, border + 40))
    edge.setColorAt(0.5, QColor(255, 255, 255, max(10, border - 30)))
    edge.setColorAt(1, QColor(255, 255, 255, border))
    p.setPen(QPen(QBrush(edge), 1.0))
    p.drawPath(path)
    p.restore()


class GlassButton(QWidget):
    """Bottone di vetro: «circle» (solo icona), «tile» (icona tonda + titolo + sottotitolo) o «pill»."""
    clicked = pyqtSignal()
    toggled = pyqtSignal(bool)

    def __init__(self, icon: str = "", title: str = "", subtitle="", kind: str = "circle", active=None,
                 tip: str = "", parent=None, checkable: bool = False, size: tuple | None = None):
        super().__init__(parent)
        self.icon, self.title, self.subtitle, self.kind = icon, title, subtitle, kind
        self.active = active
        self.checkable, self.checked = checkable, False
        self.hover = self.down = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)
        if tip or title:
            self.setToolTip(tip or title)
        if size:
            self.setFixedSize(*size)

    # compatibilità col vecchio QPushButton
    def setText(self, t: str):
        self.title = t
        self.update()

    def setChecked(self, on: bool):
        if on != self.checked:
            self.checked = on
            self.update()
            self.toggled.emit(on)

    def isChecked(self) -> bool:
        return self.checked

    def is_active(self) -> bool:
        a = self.active
        if self.checkable:
            return self.checked
        return bool(a()) if callable(a) else bool(a)

    def _txt(self, v) -> str:
        return str(v() if callable(v) else v or "")

    def enterEvent(self, e):
        self.hover = True
        self.update()

    def leaveEvent(self, e):
        self.hover = self.down = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.isEnabled():
            self.down = True
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.down:
            self.down = False
            self.update()
            if self.rect().contains(e.position().toPoint()):
                if self.checkable:
                    self.setChecked(not self.checked)
                self.clicked.emit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.4)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        act = self.is_active()
        h = r.height()
        radius = h / 2 if self.kind in ("circle", "pill") else min(20.0, h * 0.36)
        lvl = 30 + (16 if self.hover else 0) + (26 if self.down else 0)
        glass_fill(p, r, radius, lvl, 60, act)
        fg = INK_DARK if act else QColor(255, 255, 255)
        ic = ACCENT if act else QColor(255, 255, 255)
        title, sub = self._txt(self.title), self._txt(self.subtitle)
        if self.kind == "circle":
            s = h * 0.46
            paint_icon(p, self.icon, QRectF(r.center().x() - s / 2, r.center().y() - s / 2, s, s), ic)
            return
        if self.kind == "pill":
            s = h * 0.5
            x = r.left() + h * 0.38
            if self.icon:
                paint_icon(p, self.icon, QRectF(x, r.center().y() - s / 2, s, s), ic)
                x += s + 7
            p.setPen(fg)
            p.setFont(ui_font(9.5, QFont.Weight.DemiBold))
            stext(p, QRectF(x, r.top(), r.right() - x - 8, h), Qt.AlignmentFlag.AlignVCenter, title)
            return
        d = min(h - 20, 30.0)                                  # tile: icona in un cerchio + testi
        cr = QRectF(r.left() + 10, r.center().y() - d / 2, d, d)
        if act:
            p.setBrush(QColor(ACCENT.red(), ACCENT.green(), ACCENT.blue(), 40))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(cr)
        else:
            glass_fill(p, cr, d / 2, 36, 50)
        paint_icon(p, self.icon, cr.adjusted(d * 0.24, d * 0.24, -d * 0.24, -d * 0.24), ic)
        x = cr.right() + 9
        w = r.right() - x - 6
        p.setPen(fg)
        tf = ui_font(9.5, QFont.Weight.DemiBold)
        p.setFont(tf)
        title = QFontMetrics(tf).elidedText(title, Qt.TextElideMode.ElideRight, int(w))
        if sub:
            stext(p, QRectF(x, r.top() + h / 2 - 17, w, 17), Qt.AlignmentFlag.AlignBottom, title)
            c = QColor(fg)
            c.setAlpha(150)
            p.setPen(c)
            p.setFont(ui_font(8.3))
            stext(p, QRectF(x, r.top() + h / 2, w, 16), Qt.AlignmentFlag.AlignTop,
                       QFontMetrics(ui_font(8.3)).elidedText(sub, Qt.TextElideMode.ElideRight, int(w)))
        else:
            stext(p, QRectF(x, r.top(), w, h), Qt.AlignmentFlag.AlignVCenter, title)


class GlassSlider(QWidget):
    """Tessera con cursore orizzontale (come «Display» nel Centro di Controllo)."""
    changed = pyqtSignal(float)

    def __init__(self, title: str, value: float, left_icon: str = "calm", right_icon: str = "bolt", parent=None):
        super().__init__(parent)
        self.title, self.value = title, max(0.0, min(1.0, value))
        self.li, self.ri = left_icon, right_icon
        self.drag = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _track(self) -> QRectF:
        r = QRectF(self.rect())
        m = 34 if r.width() >= 200 else 14                    # versione stretta: niente icone ai lati
        return QRectF(r.left() + m, r.bottom() - 22, r.width() - 2 * m, 8)

    def _set_from(self, x: float):
        t = self._track()
        self.value = max(0.0, min(1.0, (x - t.left()) / t.width()))
        self.update()
        self.changed.emit(self.value)

    def mousePressEvent(self, e):
        self.drag = True
        self._set_from(e.position().x())

    def mouseMoveEvent(self, e):
        if self.drag:
            self._set_from(e.position().x())

    def mouseReleaseEvent(self, e):
        self.drag = False

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        glass_fill(p, r, min(20.0, r.height() * 0.36), 30, 60)
        p.setPen(QColor(255, 255, 255))
        p.setFont(ui_font(9.5, QFont.Weight.DemiBold))
        stext(p, QRectF(r.left() + 14, r.top() + 8, r.width() - 28, 18), Qt.AlignmentFlag.AlignVCenter, self.title)
        t = self._track()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 60))
        p.drawRoundedRect(t, 4, 4)
        p.setBrush(QColor(255, 255, 255, 240))
        p.drawRoundedRect(QRectF(t.left(), t.top(), max(8.0, t.width() * self.value), t.height()), 4, 4)
        if r.width() >= 200:
            paint_icon(p, self.li, QRectF(r.left() + 11, t.center().y() - 7, 14, 14), QColor(255, 255, 255, 220))
            paint_icon(p, self.ri, QRectF(r.right() - 25, t.center().y() - 7, 14, 14), QColor(255, 255, 255, 220))
        else:
            p.setPen(QColor(255, 255, 255, 150))
            p.setFont(ui_font(8.3))
            stext(p, QRectF(r.left() + 14, r.top() + 8, r.width() - 28, 18),
                       Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, f"{int(self.value * 100)}%")


class NeonTile(QWidget):
    """Tessera per scegliere il colore del neon del telaio."""

    def __init__(self, pet: "Pet", parent=None):
        super().__init__(parent)
        self.pet = pet
        self.setMouseTracking(True)
        self.hot = -1

    def _dots(self) -> list[tuple[QRectF, str | None]]:
        r = QRectF(self.rect())
        n = len(NEON_COLORS)
        d = 22.0
        gap = (r.width() - 28 - n * d) / max(1, n - 1)
        return [(QRectF(r.left() + 14 + i * (d + gap), r.bottom() - d - 12, d, d), c)
                for i, (_, c) in enumerate(NEON_COLORS)]

    def mouseMoveEvent(self, e):
        hot = next((i for i, (rr, _) in enumerate(self._dots()) if rr.adjusted(-4, -4, 4, 4).contains(e.position())), -1)
        if hot != self.hot:
            self.hot = hot
            self.setCursor(Qt.CursorShape.PointingHandCursor if hot >= 0 else Qt.CursorShape.ArrowCursor)
            self.setToolTip(NEON_COLORS[hot][0] if hot >= 0 else "")
            self.update()

    def leaveEvent(self, e):
        self.hot = -1
        self.update()

    def mouseReleaseEvent(self, e):
        for rr, c in self._dots():
            if rr.adjusted(-4, -4, 4, 4).contains(e.position()):
                self.pet.set_neon(c)
                self.update()
                return

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        glass_fill(p, r, min(20.0, r.height() * 0.3), 30, 60)
        paint_icon(p, "sparkle", QRectF(r.left() + 13, r.top() + 10, 15, 15), QColor(255, 255, 255))
        p.setPen(QColor(255, 255, 255))
        p.setFont(ui_font(9.5, QFont.Weight.DemiBold))
        stext(p, QRectF(r.left() + 34, r.top() + 8, 200, 19), Qt.AlignmentFlag.AlignVCenter, "Neon rims")
        cfg = self.pet.cfg
        cur = cfg.get("neon_color") if cfg.get("neon", True) else None
        for i, (rr, c) in enumerate(self._dots()):
            sel = (c or None) == (cur or None) or (c and cur and c.lower() == str(cur).lower())
            if c:
                g = QRadialGradient(rr.center(), rr.width() * 0.9)
                col = QColor(c)
                g.setColorAt(0, col)
                g.setColorAt(0.55, col)
                col2 = QColor(col)
                col2.setAlpha(0)
                g.setColorAt(1, col2)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(g))
                p.drawEllipse(rr.adjusted(-5, -5, 5, 5) if (sel or i == self.hot) else rr.adjusted(-2, -2, 2, 2))
                p.setBrush(col)
                p.drawEllipse(rr.adjusted(3, 3, -3, -3))
            else:
                p.setPen(QPen(QColor(255, 255, 255, 170), 1.4))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(rr.adjusted(3, 3, -3, -3))
                p.drawLine(QPointF(rr.left() + 6, rr.bottom() - 6), QPointF(rr.right() - 6, rr.top() + 6))
            if sel:
                p.setPen(QPen(QColor(255, 255, 255, 235), 1.6))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(rr.adjusted(-1, -1, 1, 1))


class Frost:
    """Vetro smerigliato «fatto in casa»: legge lo schermo dietro la finestra e lo sfoca (Windows lo disegna nero)."""

    def __init__(self, w: QWidget, live: bool):
        self.w = w
        self.img: QImage | None = None
        self.excluded = False
        self.on = bool(_cfg_flag("glass_frost", True)) and GLASS
        if self.on and live and sys.platform == "win32":
            QTimer.singleShot(0, self._exclude)
            self.timer = QTimer(w, timeout=self.refresh)
            self.timer.start(140)

    def _exclude(self):
        """Esclude la finestra dalle catture dello schermo: così posso leggere cosa c'è DIETRO di lei."""
        try:
            import ctypes
            import ctypes.wintypes as wt
            u = ctypes.windll.user32
            u.SetWindowDisplayAffinity.argtypes = [wt.HWND, wt.DWORD]
            self.excluded = bool(u.SetWindowDisplayAffinity(wt.HWND(int(self.w.winId())), 0x11))
        except Exception as e:
            log(f"Frost: {e!r}")

    def capture(self, rect: QRect | None = None):
        if not self.on:
            return
        try:
            g = rect or self.w.frameGeometry()
            scr = QGuiApplication.screenAt(g.center()) or QGuiApplication.primaryScreen()
            sg = scr.geometry()
            pm = scr.grabWindow(0, g.x() - sg.x(), g.y() - sg.y(), g.width(), g.height())
            if pm.isNull():
                return
            img = pm.toImage()
            w, h = img.width(), img.height()
            sm = Qt.TransformationMode.SmoothTransformation
            ign = Qt.AspectRatioMode.IgnoreAspectRatio
            small = img.scaled(max(2, w // 18), max(2, h // 18), ign, sm)     # sfocatura: rimpicciolisco…
            mid = small.scaled(max(2, w // 5), max(2, h // 5), ign, sm)        # …e ingrandisco a passi
            self.img = mid.scaled(w, h, ign, sm)
        except Exception as e:
            log(f"Frost capture: {e!r}")

    def refresh(self):
        if self.w.isVisible() and self.excluded:
            self.capture()
            self.w.update()

    def paint(self, p: QPainter, path: QPainterPath):
        if self.img is not None:
            p.save()
            p.setClipPath(path)
            p.drawImage(QRectF(self.w.rect()), self.img)
            p.restore()


class ControlPanel(QWidget):
    """Il menu di Homie in stile Centro di Controllo: tessere e bottoni tondi di vetro."""
    U, G, PAD = 60, 10, 14

    def __init__(self, pet: "Pet"):
        super().__init__(None, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.pet = pet
        U, G, P = self.U, self.G, self.PAD
        col_w = 4 * U + 3 * G
        self.lx, self.rx = P, P + col_w + 18
        W = self.rx + col_w + P
        self.items: list[QWidget] = []
        pt = pet

        def add(w, x, y, ww, hh, fn=None, close=True):
            w.setParent(self)
            w.setGeometry(int(x), int(y), int(ww), int(hh))
            if fn is not None and hasattr(w, "clicked"):
                w.clicked.connect(lambda f=fn, c=close: self._run(f, c))
            self.items.append(w)
            return w

        def circ(col, row_y, i, icon, tip, fn, active=None, close=True):
            x0 = self.lx if col == 0 else self.rx
            return add(GlassButton(icon, tip=tip, kind="circle", active=active), x0 + i * (U + G), row_y, U, U, fn, close)

        def tile(col, row_y, i, icon, title, sub, fn, active=None, close=True):
            x0 = self.lx if col == 0 else self.rx
            return add(GlassButton(icon, title, sub, kind="tile", active=active), x0 + i * (U + G), row_y, 2 * U + G, U,
                       fn, close)
        y1, y2 = 36, 36 + U + G
        name = pt.cfg["name"]
        # ── colonna sinistra: interruttori ──
        tile(0, y1, 0, "chat", "Chat", lambda: pt.brain.describe() if pt.brain.provider else "offline", pt.open_chat)
        circ(0, y1, 2, "mic", f"Hey {name} (voice commands)", lambda: pt.set_hey(not pt.cfg.get("hey_homie")),
             lambda: bool(pt.cfg.get("hey_homie")), close=False)
        circ(0, y1, 3, "bell", "Sound effects", lambda: pt.set_sounds(not pt.sfx.enabled), lambda: pt.sfx.enabled,
             close=False)
        tile(0, y2, 0, "study", "Study",
             lambda: (("Break · " if pt.study["phase"] == "break" else "Focus · ") +
                      fmt_clock(pt.study["end"] - time.time())) if pt.study else "Pomodoro 25/5",
             pt.toggle_study, lambda: bool(pt.study), close=False)
        circ(0, y2, 2, "sound", "Read replies aloud", lambda: pt.set_voice(not pt.cfg.get("voice", False)),
             lambda: bool(pt.cfg.get("voice")), close=False)
        circ(0, y2, 3, "follow", "Follow my mouse", lambda: pt.set_follow(not pt.follow), lambda: pt.follow, close=False)
        y3 = y2 + U + G
        sl = add(GlassSlider("Craziness", float(pt.cfg.get("craziness", 0.8))), self.lx, y3, 2 * U + G, U)
        sl.changed.connect(pt.set_craziness)
        op = add(GlassSlider("Opacity", GLASS_OPACITY[0], "sparkle", "sparkle"), self.lx + 2 * (U + G), y3, 2 * U + G, U)
        op.changed.connect(pt.set_glass_opacity)
        y4 = y3 + U + G
        y5 = 338
        add(NeonTile(pt), self.lx, y4, col_w, y5 - G - y4)
        circ(0, y5, 0, "cookie", "Feed", pt.feed)
        circ(0, y5, 1, "moon", "Sleep / wake up",
             lambda: pt.wake(grumpy=False) if pt.state == "sleep" else pt.go_sleep(), lambda: pt.state == "sleep")
        circ(0, y5, 2, "eye", "What am I doing?", pt.look_at_screen)
        circ(0, y5, 3, "dumbbell", "Training", pt.start_training)
        # ── colonna destra: trick e giochi ──
        for i, (ic, tip, fn) in enumerate((("rocket", "Fly", pt.fly), ("bolt", "Teleport", pt.teleport),
                                           ("web", "Web swing", pt.web_swing), ("climb", "Climb", pt.start_climb))):
            circ(1, y1, i, ic, tip, fn)
        for i, (ic, tip, fn) in enumerate((("flip", "Backflip", pt.backflip), ("plasma", "Plasma cannon", pt.fire_plasma),
                                           ("music", "Dance", pt.dance), ("glove", "Shadowbox", pt.shadowbox))):
            circ(1, y2, i, ic, tip, fn)
        g1, g2 = 198, 198 + U + G
        best = pt.best
        tile(1, g1, 0, "target", "Catch me", lambda: f"best {best['whack']}" if "whack" in best else "30 s",
             pt.start_whack)
        tile(1, g1, 2, "snow", "Snowballs", lambda: f"best {best['snow']} hits" if "snow" in best else "45 s",
             pt.start_snowball)
        tile(1, g2, 0, "draw", "Quick draw", lambda: f"best {best['draw_ms']} ms" if "draw_ms" in best else "3 rounds",
             pt.start_quickdraw)
        tile(1, g2, 2, "rain", "Cookie rain", "10 cookies", pt.cookie_rain)
        circ(1, y5, 0, "ball", "Throw ball (click again to put it away)",
             lambda: pt.put_ball_away() if pt.ball else pt.throw_ball(), lambda: pt.ball is not None)
        circ(1, y5, 1, "chase", "Chase my cursor", pt.chase_cursor)
        circ(1, y5, 2, "ride", "Ride my cursor", pt.ride_cursor)
        circ(1, y5, 3, "rps", "Rock paper scissors", pt.start_rps)
        # ── barra in basso ──
        by = y5 + U + 14
        bw = (W - 2 * P - 3 * G) / 4
        for i, (ic, t, fn) in enumerate((("gear", "Settings", pt.open_settings),
                                         ("hide", "Hide" if pt.isVisible() else "Show", pt.toggle_visible),
                                         ("home", "Bring back", pt.bring_back), ("power", "Quit", pt.quit_app))):
            add(GlassButton(ic, t, kind="pill"), P + i * (bw + G), by, bw, 38, fn)
        self.setFixedSize(int(W), int(by + 38 + P))
        self.refresh = QTimer(self, timeout=self._tick)
        self.refresh.start(500)
        self.frost = Frost(self, live=False)

    def _tick(self):
        for w in self.items:
            w.update()

    def _run(self, fn, close: bool):
        if close:
            self.close()
            QTimer.singleShot(0, fn)
        else:
            fn()
            QTimer.singleShot(60, self._tick)

    def popup_at(self, pos: QPoint):
        scr = (QGuiApplication.screenAt(pos) or QGuiApplication.primaryScreen()).availableGeometry()
        x = min(max(scr.left() + 6, pos.x() - self.width() // 2), scr.right() - self.width() - 6)
        y = pos.y() - self.height() - 12
        if y < scr.top() + 6:
            y = min(pos.y() + 12, scr.bottom() - self.height() - 6)
        self.move(int(x), int(y))
        self.frost.capture(QRect(int(x), int(y), self.width(), self.height()))   # prima di comparire: leggo lo sfondo
        self.show()
        self.activateWindow()

    def showEvent(self, e):
        super().showEvent(e)
        apply_glass(self, 26)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.close()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, 26, 26)
        self.frost.paint(p, path)
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        ta, tb, _ = tint_alphas()
        g.setColorAt(0, QColor(30, 32, 44, ta))
        g.setColorAt(1, QColor(10, 11, 16, tb))
        p.fillPath(path, QBrush(g))
        p.setPen(QPen(QColor(255, 255, 255, 70), 1.0))
        p.drawPath(path)
        p.setPen(QColor(255, 255, 255, 175))
        p.setFont(ui_font(9, QFont.Weight.DemiBold))
        pt = self.pet
        status = "studying 📚" if pt.study else ("sleeping 💤" if pt.state == "sleep" else "vibing")
        stext(p, QRectF(self.lx + 4, 12, 260, 18), Qt.AlignmentFlag.AlignVCenter, f"{pt.cfg['name']} · {status}")
        stext(p, QRectF(self.rx + 4, 12, 200, 18), Qt.AlignmentFlag.AlignVCenter, "Tricks")
        stext(p, QRectF(self.rx + 4, 176, 200, 18), Qt.AlignmentFlag.AlignVCenter, "Games")


class ChatWindow(QWidget):
    sent = pyqtSignal(str)
    action = pyqtSignal(str)
    settings_saved = pyqtSignal(dict)

    def __init__(self, pet: "Pet"):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool |
                         Qt.WindowType.WindowStaysOnTopHint)
        self.pet = pet
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle(f"Chat con {pet.cfg['name']}")
        try:
            self.sw = switch_images()
        except Exception:
            self.sw = ("", "")
        self.apply_style()
        self.resize(400, 640)
        self._drag_from: QPoint | None = None

        outer = QVBoxLayout(self)
        card = QFrame(objectName="card")
        if GLASS:                      # vetro: la finestra è la card stessa (sfocata e ritagliata)
            outer.setContentsMargins(0, 0, 0, 0)
            self.resize(372, 612)
        else:
            outer.setContentsMargins(16, 16, 16, 16)
            card.setGraphicsEffect(QGraphicsDropShadowEffect(blurRadius=32, offset=QPointF(0, 8),
                                                             color=QColor(0, 0, 0, 150)))
        outer.addWidget(card)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 14)
        lay.setSpacing(10)

        # header
        self.header = QWidget()
        hl = QHBoxLayout(self.header)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(10)
        self.avatar = Avatar(pet.sprites.icon())
        names = QVBoxLayout()
        names.setSpacing(0)
        self.name_lbl = QLabel(pet.cfg["name"], objectName="name")
        self.status_lbl = QLabel("avvio…", objectName="status")
        names.addWidget(self.name_lbl)
        names.addWidget(self.status_lbl)
        self.gear = GlassButton("gear", tip="Cervello / impostazioni", kind="circle", checkable=True, size=(34, 34))
        close = GlassButton("close", tip="Chiudi", kind="circle", size=(34, 34))
        hl.addWidget(self.avatar)
        hl.addLayout(names, 1)
        hl.addWidget(self.gear)
        hl.addWidget(close)
        self.header.installEventFilter(self)
        lay.addWidget(self.header)

        # HUD
        hudtile = QFrame(objectName="hudtile")
        hud = QHBoxLayout(hudtile)
        hud.setContentsMargins(14, 9, 14, 9)
        hud.setSpacing(14)
        self.bars = {"fullness": StatBar("cookie", AMBER, CORAL), "energy": StatBar("bolt", MINT, QColor(80, 190, 255)),
                     "happiness": StatBar("heart", PINK, VIOLET)}
        for b in self.bars.values():
            hud.addWidget(b)
        lay.addWidget(hudtile)
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setObjectName("sep")
        lay.addWidget(sep)

        self.stack = QStackedWidget()
        lay.addWidget(self.stack, 1)
        self.stack.addWidget(self._build_chat())
        settings_scroll = QScrollArea(widgetResizable=True)
        settings_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        settings_scroll.setWidget(self._build_settings())
        settings_scroll.viewport().setAutoFillBackground(False)
        self.stack.addWidget(settings_scroll)

        self.gear.toggled.connect(self.toggle_settings)
        close.clicked.connect(self.hide)
        self.frost = Frost(self, live=True)
        self.dots_timer = QTimer(self, timeout=self._animate_dots)
        self.dots_i = 0
        self.hud_timer = QTimer(self, timeout=self.refresh_hud)
        self.hud_timer.start(1000)
        self.refresh_hud()

    # ── pagina chat ──
    def _build_chat(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)
        self.scroll = QScrollArea(widgetResizable=True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.msgs = QWidget(objectName="msgs")
        self.msg_lay = QVBoxLayout(self.msgs)
        self.msg_lay.setContentsMargins(0, 4, 6, 4)
        self.msg_lay.setSpacing(8)
        self.msg_lay.addStretch(1)
        self.scroll.setWidget(self.msgs)
        sb = self.scroll.verticalScrollBar()
        sb.rangeChanged.connect(lambda _mn, mx: sb.setValue(mx))
        v.addWidget(self.scroll, 1)

        self.typing_row = QWidget()
        tr = QHBoxLayout(self.typing_row)
        tr.setContentsMargins(0, 0, 0, 0)
        self.typing = QLabel("● ○ ○", objectName="typing")
        tr.addWidget(self.typing)
        tr.addStretch(1)
        self.typing_row.hide()
        v.addWidget(self.typing_row)

        chips = QHBoxLayout()
        chips.setSpacing(8)
        self.chip_btns = {}
        pet = self.pet
        for icon, act, tip, kind in (("cookie", "feed", "Dai un biscotto", "circle"),
                                     ("study", "study", "Study mode (Pomodoro)", "pill"),
                                     ("game", "rps", "Sasso, carta, forbici", "circle"), ("quiz", "quiz", "Quiz", "circle"),
                                     ("stats", "stats", "Come stai?", "circle"), ("mute", "voice", "Voce on/off", "circle")):
            active = {"study": lambda: bool(pet.study), "voice": lambda: bool(pet.cfg.get("voice"))}.get(act)
            b = GlassButton(icon, "Study" if kind == "pill" else "", tip=tip, kind=kind, active=active,
                            size=(96, 38) if kind == "pill" else (38, 38))
            b.clicked.connect(lambda a=act: self.action.emit(a))
            chips.addWidget(b)
            self.chip_btns[act] = b
        chips.addStretch(1)
        v.addLayout(chips)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.input = QLineEdit(objectName="input", placeholderText=f"Scrivi a {self.pet.cfg['name']}…")
        self.send_btn = GlassButton("send", tip="Invia", kind="circle", active=True, size=(42, 42))
        row.addWidget(self.input, 1)
        row.addWidget(self.send_btn)
        v.addLayout(row)
        self.input.returnPressed.connect(self._send)
        self.send_btn.clicked.connect(self._send)
        return page

    # ── pagina impostazioni ──
    def _build_settings(self) -> QWidget:
        page = QWidget(objectName="settings_page")
        v = QVBoxLayout(page)
        v.setContentsMargins(2, 2, 2, 2)
        v.setSpacing(8)
        v.addWidget(QLabel("🧠  Cervello", objectName="h2"))
        hint = QLabel(f"Scegli da dove {self.pet.cfg['name']} prende i pensieri. «Automatico» prova nell'ordine: "
                      "Gemini → Claude → Claude Code → Ollama.", objectName="hint", wordWrap=True)
        v.addWidget(hint)

        def label(t):
            lb = QLabel(t.upper(), objectName="label")
            v.addWidget(lb)
            return lb

        label("Collegamento")
        self.provider = QComboBox()
        for text, key in (("Automatico", "auto"), ("Google Gemini", "gemini"),
                          ("Claude · chiave API", "anthropic"), ("Claude Code · abbonamento", "claude-code"),
                          ("Ollama · locale, gratis", "ollama"), ("Offline", "none")):
            self.provider.addItem(text, key)
        v.addWidget(self.provider)

        self.gkey_lbl = label("Chiave Google Gemini")
        grow = QHBoxLayout()
        self.gkey = QLineEdit(objectName="field", placeholderText="AIza…  (incollala qui)")
        self.gkey.setEchoMode(QLineEdit.EchoMode.Password)
        get_gkey = QPushButton("Crea chiave ↗", objectName="ghost")
        get_gkey.setCursor(Qt.CursorShape.PointingHandCursor)
        get_gkey.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://aistudio.google.com/apikey")))
        grow.addWidget(self.gkey, 1)
        grow.addWidget(get_gkey)
        v.addLayout(grow)
        self.gmodel_lbl = label("Modello Gemini")
        self.gmodel = QComboBox(editable=True)
        v.addWidget(self.gmodel)
        self.gkey_row = [self.gkey_lbl, self.gkey, get_gkey]

        self.key_lbl = label("Chiave API Anthropic")
        krow = QHBoxLayout()
        self.key = QLineEdit(objectName="field", placeholderText="sk-ant-…  (incollala qui)")
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        get_key = QPushButton("Crea chiave ↗", objectName="ghost")
        get_key.setCursor(Qt.CursorShape.PointingHandCursor)
        get_key.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://console.anthropic.com/settings/keys")))
        krow.addWidget(self.key, 1)
        krow.addWidget(get_key)
        v.addLayout(krow)

        self.model_lbl = label("Modello")
        self.model = QComboBox(editable=True)
        self.model.addItems(["claude-haiku-4-5", "claude-sonnet-5-5"])
        v.addWidget(self.model)

        self.ollama_lbl = label("Modello Ollama")
        self.ollama = QComboBox(editable=True)
        v.addWidget(self.ollama)
        self.key_row = [self.key_lbl, self.key, get_key]
        self.provider.currentIndexChanged.connect(self._update_fields)

        self.spont = QCheckBox("Parla da solo ogni tanto")
        self.see_win = QCheckBox("Vede la finestra che stai usando",
                                 toolTip="Manda all'AI il titolo della finestra in primo piano")
        v.addWidget(self.spont)
        v.addWidget(self.see_win)
        label("Vibe")
        self.media_cb = QCheckBox("Balla con la musica, pop corn coi video")
        self.media_ai_cb = QCheckBox("Commenti AI su brani e video",
                                     toolTip="Manda all'AI titolo e artista di quello che ascolti o guardi")
        self.fs_cb = QCheckBox("Sparisce a schermo intero")
        self.voice_cb = QCheckBox("Legge le risposte ad alta voce")
        self.hey_cb = QCheckBox("«Hey Homie»: comandi vocali (offline)",
                                toolTip="Ascolta il microfono in locale con Vosk. Ctrl+Alt+H = ascolta subito")
        for cb in (self.media_cb, self.media_ai_cb, self.fs_cb, self.voice_cb, self.hey_cb):
            v.addWidget(cb)
        label("Fun")
        self.sfx_cb = QCheckBox("Sound effects")
        self.chaos_cb = QCheckBox("Cursor chaos", toolTip="Ogni tanto insegue il mouse o ci si siede sopra")
        self.train_cb = QCheckBox("Training break every hour", toolTip="Un mini allenamento da copiare")
        self.trainbrk_cb = QCheckBox("Training in Pomodoro breaks")
        for cb in (self.sfx_cb, self.chaos_cb, self.train_cb, self.trainbrk_cb):
            v.addWidget(cb)
        label("Look")
        self.op_slider = GlassSlider("Glass opacity", GLASS_OPACITY[0], "sparkle", "sparkle")
        self.op_slider.setFixedHeight(58)
        self.op_slider.changed.connect(lambda val: self.pet.set_glass_opacity(val))
        v.addWidget(self.op_slider)
        v.addStretch(1)
        self.result = QLabel("", objectName="result", wordWrap=True)
        self.result.hide()
        v.addWidget(self.result)
        self.save_btn = QPushButton("Salva e collega", objectName="primary")
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.clicked.connect(self._save_settings)
        v.addWidget(self.save_btn)
        return page

    def load_settings(self):
        ai = self.pet.cfg["ai"]
        i = self.provider.findData(ai["provider"])
        self.provider.setCurrentIndex(max(0, i))
        self.gkey.setText(ai.get("gemini_api_key", ""))
        self.gmodel.clear()
        key = gemini_key(ai)
        if key:
            try:
                self.gmodel.addItems(gemini_list_models(key))
            except Exception:
                pass
        if self.gmodel.count() == 0:
            self.gmodel.addItems(["gemini-flash-latest", "gemini-flash-lite-latest"])
        self.gmodel.setCurrentText(ai["gemini_model"])
        self.key.setText(ai.get("anthropic_api_key", ""))
        self.model.setCurrentText(ai["anthropic_model"])
        self.ollama.clear()
        try:
            d = http_json(ai["ollama_url"].rstrip("/") + "/api/tags", timeout=1)
            self.ollama.addItems([m["name"] for m in d.get("models", []) if "embed" not in m["name"]])
        except Exception:
            pass
        cur = self.pet.brain.ollama_model if self.pet.brain.provider == "ollama" else ai["ollama_model"]
        self.ollama.setCurrentText(cur)
        self.spont.setChecked(bool(ai["spontaneous_minutes"]))
        self.see_win.setChecked(bool(ai["see_active_window"]))
        cfg = self.pet.cfg
        self.media_cb.setChecked(bool(cfg.get("media_reactions", True)))
        self.media_ai_cb.setChecked(bool(ai.get("media_ai_comments", False)))
        self.fs_cb.setChecked(bool(cfg.get("hide_fullscreen", True)))
        self.voice_cb.setChecked(bool(cfg.get("voice", False)))
        self.hey_cb.setChecked(bool(cfg.get("hey_homie", False)))
        self.hey_cb.setText(f"«Hey {cfg['name']}»: comandi vocali (offline)")
        self.sfx_cb.setChecked(bool(cfg.get("sounds", True)))
        self.chaos_cb.setChecked(bool(cfg.get("cursor_chaos", True)))
        self.train_cb.setChecked(bool(cfg.get("training_every_min", 60)))
        self.trainbrk_cb.setChecked(bool(cfg.get("training_on_break", True)))
        self._update_fields()

    def _update_fields(self):
        p = self.provider.currentData()
        for w in self.gkey_row + [self.gmodel_lbl, self.gmodel]:
            w.setVisible(p in ("auto", "gemini"))
        for w in self.key_row + [self.model_lbl, self.model]:
            w.setVisible(p in ("auto", "anthropic"))
        for w in (self.ollama_lbl, self.ollama):
            w.setVisible(p in ("auto", "ollama"))

    def _save_settings(self):
        ai = self.pet.cfg["ai"]
        self.settings_saved.emit({
            "provider": self.provider.currentData(),
            "gemini_api_key": self.gkey.text().strip(),
            "gemini_model": self.gmodel.currentText().strip() or "gemini-flash-latest",
            "anthropic_api_key": self.key.text().strip(),
            "anthropic_model": self.model.currentText().strip() or "claude-haiku-4-5",
            "ollama_model": self.ollama.currentText().strip() or "gemma3:4b",
            "spontaneous_minutes": (ai["spontaneous_minutes"] or 20) if self.spont.isChecked() else 0,
            "see_active_window": self.see_win.isChecked(),
            "media_ai_comments": self.media_ai_cb.isChecked(),
            "_media_reactions": self.media_cb.isChecked(),
            "_hide_fullscreen": self.fs_cb.isChecked(),
            "_voice": self.voice_cb.isChecked(),
            "_hey_homie": self.hey_cb.isChecked(),
            "_sounds": self.sfx_cb.isChecked(),
            "_cursor_chaos": self.chaos_cb.isChecked(),
            "_training_every_min": (self.pet.cfg.get("training_every_min") or 60) if self.train_cb.isChecked() else 0,
            "_training_on_break": self.trainbrk_cb.isChecked(),
        })

    def show_result(self, ok: bool | None, text: str):
        color = {True: "#6ef0be", False: "#ff7a8a", None: "#ffc850"}[ok]
        self.result.setStyleSheet(f"color:{color};")
        self.result.setText(text)
        self.result.show()
        self.save_btn.setEnabled(ok is not None)

    def toggle_settings(self, on: bool):
        if on:
            self.load_settings()
            self.result.hide()
        self.stack.setCurrentIndex(1 if on else 0)

    # ── messaggi ──
    def _send(self):
        t = self.input.text().strip()
        if t:
            self.input.clear()
            self.sent.emit(t)

    def add(self, text: str, kind: str):
        row = QWidget(self.msgs)
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        lbl = QLabel(text, row, objectName={"me": "me_msg", "pet": "pet_msg", "sys": "sys_msg"}[kind])
        lbl.setWordWrap(True)
        lbl.setTextFormat(Qt.TextFormat.PlainText)
        lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        maxw = 270 if kind != "sys" else 320
        lbl.ensurePolished()  # applica lo stylesheet per misurare col font vero
        fm = lbl.fontMetrics()
        need = max(fm.horizontalAdvance(line) for line in text.split("\n")) + (30 if kind == "sys" else 36)
        lbl.setMinimumWidth(min(need, maxw))
        lbl.setMaximumWidth(maxw)
        lbl.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Minimum)
        if kind == "me":
            self.last_me = lbl
            h.addStretch(1)
            h.addWidget(lbl)
        elif kind == "pet":
            h.addWidget(lbl)
            h.addStretch(1)
        else:
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            h.addStretch(1)
            h.addWidget(lbl)
            h.addStretch(1)
        self.msg_lay.addWidget(row)
        if self.msg_lay.count() > 120:  # tiene leggera la cronologia visibile
            old = self.msg_lay.takeAt(1).widget()
            if old:
                old.deleteLater()

    def add_rps_row(self):
        row = QWidget(self.msgs)
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        lbl = QLabel("Scegli:", row, objectName="sys_msg")
        h.addWidget(lbl)
        btns = []
        for emo, key in (("✊", "sasso"), ("✋", "carta"), ("✌️", "forbici")):
            b = QPushButton(emo, row, objectName="chip")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            btns.append(b)
            h.addWidget(b)

            def pick(_=False, k=key):
                for x in btns:
                    x.setEnabled(False)
                self.action.emit(f"rps:{k}")
            b.clicked.connect(pick)
        h.addStretch(1)
        self.msg_lay.addWidget(row)

    def set_busy(self, busy: bool):
        self.input.setEnabled(not busy)
        self.send_btn.setEnabled(not busy)
        self.typing_row.setVisible(busy)
        if busy:
            self.dots_timer.start(280)
        else:
            self.dots_timer.stop()
            if self.isVisible():
                self.input.setFocus()
        self.refresh_status()

    def _animate_dots(self):
        self.dots_i = (self.dots_i + 1) % 3
        self.typing.setText("  ".join("●" if i == self.dots_i else "○" for i in range(3)))

    def refresh_status(self):
        b = self.pet.brain
        if b.detecting:
            dot, txt = AMBER, "cerco un cervello…"
        elif b.busy:
            dot, txt = AMBER, "sta pensando…"
        elif b.provider:
            dot, txt = MINT, f"online · {b.describe()}"
        else:
            dot, txt = MUTED, "offline · apri ⚙ per collegarmi"
        self.avatar.dot = dot
        self.avatar.update()
        self.status_lbl.setText(txt)

    def refresh_hud(self):
        for k, bar in self.bars.items():
            bar.set_value(self.pet.stats[k])

    def refresh_identity(self):
        self.name_lbl.setText(self.pet.cfg["name"])
        self.input.setPlaceholderText(f"Scrivi a {self.pet.cfg['name']}…")
        self.avatar.pm = self.pet.sprites.icon()
        self.avatar.update()

    # ── trascina la finestra dall'header ──
    def eventFilter(self, obj, e):
        if obj is self.header:
            t = e.type()
            if t == e.Type.MouseButtonPress and e.button() == Qt.MouseButton.LeftButton:
                self._drag_from = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
                return True
            if t == e.Type.MouseMove and self._drag_from is not None:
                self.move(e.globalPosition().toPoint() - self._drag_from)
                return True
            if t == e.Type.MouseButtonRelease:
                self._drag_from = None
                if not self.frost.excluded:          # niente lettura dal vivo: lo sfondo vecchio non va più bene
                    self.frost.img = None
                    self.update()
                return True
        return super().eventFilter(obj, e)

    def apply_style(self):
        ta, tb, _ = tint_alphas()
        self.setStyleSheet(CHAT_QSS.replace("%SW_ON%", self.sw[0]).replace("%SW_OFF%", self.sw[1])
                           .replace("%T%", str(ta)).replace("%B%", str(tb)))

    def showEvent(self, e):
        super().showEvent(e)
        apply_glass(self, 26)

    def paintEvent(self, e):
        if getattr(self, "frost", None) is not None and self.frost.img is not None:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            path = QPainterPath()
            m = 0 if GLASS else 16
            path.addRoundedRect(QRectF(self.rect()).adjusted(m + 0.5, m + 0.5, -m - 0.5, -m - 0.5), 26, 26)
            self.frost.paint(p, path)
        super().paintEvent(e)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.isVisible():
            apply_glass(self, 26)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(e)


# ═══════════════════════════════ CERVELLO AI ═══════════════════════════════
def active_window_title() -> str:
    if sys.platform != "win32":
        return ""
    try:
        import ctypes
        u = ctypes.windll.user32
        h = u.GetForegroundWindow()
        n = u.GetWindowTextLengthW(h)
        buf = ctypes.create_unicode_buffer(n + 1)
        u.GetWindowTextW(h, buf, n + 1)
        return buf.value
    except Exception:
        return ""


# ── rilevamento media (musica → balla, video → popcorn): vedi media_watch.py ──
class AmbientWatcher(QObject):
    """Controlla ogni pochi secondi cosa suona/guardi e se sei a schermo intero (tutto in locale)."""
    changed = pyqtSignal(object)    # media_watch.MediaState

    def __init__(self, interval: float = 2.5):
        super().__init__()
        self.enabled = True
        self._busy = False
        self.last: media_watch.MediaState | None = None
        self.timer = QTimer(self, timeout=self._tick)
        self.timer.start(int(interval * 1000))

    def _tick(self):
        if self._busy:
            return
        self._busy = True
        threading.Thread(target=self._work, daemon=True).start()

    def _work(self):
        try:
            st = media_watch.poll()
            if not self.enabled:
                st = media_watch.MediaState(fullscreen=st.fullscreen, fg_exe=st.fg_exe, fg_title=st.fg_title)
        except Exception:
            st = media_watch.MediaState()
        if self.last is None or st.key() != self.last.key() or st.fullscreen != self.last.fullscreen:
            self.last = st
            self.changed.emit(st)
        self._busy = False


class WebOverlay(QWidget):
    """Finestra trasparente, non cliccabile, a tutto schermo: ci disegno solo il filo della ragnatela."""
    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool |
                         Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setGeometry(QGuiApplication.primaryScreen().geometry())
        self.a = self.b = QPointF()

    def set_line(self, a, b):
        o = self.geometry().topLeft()
        self.a = QPointF(a[0] - o.x(), a[1] - o.y())
        self.b = QPointF(b[0] - o.x(), b[1] - o.y())
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(245, 245, 255, 235), 1.8))
        p.drawLine(self.a, self.b)
        p.setPen(QPen(QColor(245, 245, 255, 180), 1.2))
        for ang in range(0, 360, 45):                  # piccola "macchia" di ragnatela sull'appiglio
            rad = math.radians(ang)
            p.drawLine(self.a, self.a + QPointF(math.cos(rad) * 9, math.sin(rad) * 6))


class FxOverlay(QWidget):
    """Effetti a tutto schermo, non cliccabili: il raggio del cannone al plasma e le esplosioni."""

    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool |
                         Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setGeometry(QGuiApplication.primaryScreen().geometry())
        self.beams: list[dict] = []
        self.sparks: list[list] = []
        self.color = QColor(120, 228, 255)
        self.last = time.monotonic()
        self.timer = QTimer(self, timeout=self._tick)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)

    def blast(self, a, b, color: QColor | None = None):
        o = self.geometry().topLeft()
        self.color = QColor(color) if color else QColor(120, 228, 255)
        A, B = QPointF(a[0] - o.x(), a[1] - o.y()), QPointF(b[0] - o.x(), b[1] - o.y())
        self.beams.append({"a": A, "b": B, "t": 0.0, "dur": 0.42})
        for _ in range(26):
            ang = random.uniform(0, math.tau)
            v = random.uniform(2.5, 9)
            self.sparks.append([B.x(), B.y(), math.cos(ang) * v, math.sin(ang) * v, random.uniform(0.35, 0.8)])
        self.last = time.monotonic()
        if not self.timer.isActive():
            self.timer.start(8)
        self.show()
        self.raise_()

    def _tick(self):
        now = time.monotonic()
        dt_ = min(0.05, now - self.last)
        self.last = now
        for bm in self.beams:
            bm["t"] += dt_
        self.beams = [bm for bm in self.beams if bm["t"] < bm["dur"] + 0.35]
        for sp in self.sparks:
            sp[0] += sp[2] * dt_ * 60
            sp[1] += sp[3] * dt_ * 60
            sp[3] += 0.25 * dt_ * 60
            sp[2] *= 0.96
            sp[4] -= dt_
        self.sparks = [sp for sp in self.sparks if sp[4] > 0]
        if not self.beams and not self.sparks:
            self.timer.stop()
            self.hide()
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = self.color
        for bm in self.beams:
            t, dur = bm["t"], bm["dur"]
            a, b = bm["a"], bm["b"]
            if t < dur:                                         # raggio: alone, corpo, nucleo bianco
                k = 1.0 - (t / dur) ** 2
                wob = 1 + 0.15 * math.sin(t * 90)
                for w, al in ((16, 50), (8, 140), (3.2, 255)):
                    col = QColor(255, 255, 255) if w < 4 else QColor(c)
                    col.setAlpha(int(al * k))
                    pen = QPen(col, w * wob)
                    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                    p.setPen(pen)
                    p.drawLine(a, b)
                p.setPen(Qt.PenStyle.NoPen)
                g = QRadialGradient(a, 16)
                cc = QColor(c)
                cc.setAlpha(int(220 * k))
                g.setColorAt(0, QColor(255, 255, 255, int(255 * k)))
                g.setColorAt(0.4, cc)
                g.setColorAt(1, QColor(c.red(), c.green(), c.blue(), 0))
                p.setBrush(QBrush(g))
                p.drawEllipse(a, 16, 16)
            u = min(1.0, t / (dur + 0.35))                      # esplosione all'impatto
            r = 10 + 46 * u
            g = QRadialGradient(b, r)
            g.setColorAt(0, QColor(255, 255, 255, int(230 * (1 - u))))
            g.setColorAt(0.35, QColor(c.red(), c.green(), c.blue(), int(200 * (1 - u))))
            g.setColorAt(1, QColor(c.red(), c.green(), c.blue(), 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawEllipse(b, r, r)
            ring = QColor(c)
            ring.setAlpha(int(200 * (1 - u)))
            p.setPen(QPen(ring, 2.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(b, r * 1.25, r * 1.25)
        p.setPen(Qt.PenStyle.NoPen)
        for x, y, _, _, life in self.sparks:
            col = QColor(c) if random.random() < 0.6 else QColor(255, 255, 255)
            col.setAlpha(int(255 * min(1.0, life * 2)))
            p.setBrush(col)
            p.drawEllipse(QPointF(x, y), 2.2, 2.2)


class PlatformWatcher(QObject):
    """Ogni mezzo secondo legge i bordi superiori delle finestre (sola lettura) per farci salire Bit."""
    changed = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self._busy = False
        self.timer = QTimer(self, timeout=self._tick)
        if sys.platform == "win32":
            self.timer.start(500)

    def _tick(self):
        if self._busy:
            return
        self._busy = True
        threading.Thread(target=self._work, daemon=True).start()

    def _work(self):
        try:
            self.changed.emit(media_watch.window_layout())
        except Exception:
            pass
        self._busy = False


def find_claude_cli() -> str | None:
    exe = shutil.which("claude")
    if exe:
        return exe
    home = Path.home()
    for c in (home / ".local/bin/claude.exe", home / ".local/bin/claude",
              Path(os.environ.get("APPDATA", home)) / "npm/claude.cmd",
              home / ".claude/local/claude.exe", home / ".claude/local/claude"):
        if c.exists():
            return str(c)
    return None


def find_ollama() -> Path | None:
    exe = shutil.which("ollama")
    if exe:
        return Path(exe)
    c = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "Programs/Ollama/ollama.exe"
    return c if c.exists() else None


def http_json(url: str, body: dict | None = None, timeout: float = 5):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


GEMINI_BASE = os.environ.get("BIT_GEMINI_BASE", "https://generativelanguage.googleapis.com/v1beta")
GEMINI_FALLBACKS = ["gemini-flash-latest", "gemini-flash-lite-latest", "gemini-3.5-flash-lite"]


def gemini_key(ai: dict) -> str:
    return (ai.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY")
            or os.environ.get("GOOGLE_API_KEY", "")).strip()


def gemini_request(path: str, key: str, body: dict | None = None, timeout: float = 60) -> dict:
    """Chiamata REST a Gemini con la chiave nell'header (non finisce negli URL)."""
    req = urllib.request.Request(f"{GEMINI_BASE}/{path}",
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def gemini_list_models(key: str) -> list[str]:
    """Modelli Gemini che supportano generateContent, i flash per primi."""
    d = gemini_request("models?pageSize=200", key, timeout=5)
    out = []
    for m in d.get("models", []):
        if "generateContent" not in m.get("supportedGenerationMethods", []):
            continue
        name = m["name"].split("/")[-1]
        if name.startswith("gemini") and not any(x in name for x in ("embedding", "image", "tts", "live",
                                                                       "transcribe", "translate", "omni")):
            out.append(name)
    out.sort(key=lambda n: (0 if "flash" in n else 1, "lite" not in n, n))
    return out


def parse_reply(raw: str) -> tuple[str, str]:
    """'[dance] Evviva!' → ('Evviva!', 'dance'). Rimuove anche blocchi <think> dei modelli locali."""
    out = re.sub(r"<think>.*?</think>", "", raw, flags=re.S).strip()
    m = re.match(r"^\s*\[(\w+)\]\s*", out)
    action = m.group(1).lower() if m and m.group(1).lower() in ACTIONS else ""
    if m:
        out = out[m.end():]
    out = re.sub(r"\[(?:%s)\]" % "|".join(ACTIONS), "", out, flags=re.I)
    return re.sub(r"\s{2,}", " ", out).strip(), action


def friendly_error(e: Exception) -> str:
    s = str(e)
    name = type(e).__name__
    if "AuthenticationError" in name or "invalid x-api-key" in s:
        return "Chiave API non valida."
    if "credit balance" in s.lower():
        return "Credito API esaurito: ricarica su console.anthropic.com."
    if "PermissionDenied" in name:
        return "La chiave non ha accesso a questo modello."
    if "NotFound" in name and "model" in s:
        return "Modello non trovato: controlla il nome."
    if "Connection" in name or "urlopen" in s or "timed out" in s.lower():
        return "Niente connessione (o il servizio non risponde)."
    return s[:220]


class Brain(QObject):
    ready = pyqtSignal(str)          # provider trovato ("" = nessuno)
    replied = pyqtSignal(str, str)   # testo, azione
    failed = pyqtSignal(str)
    tested = pyqtSignal(bool, str)
    progress = pyqtSignal(str)       # messaggi di avanzamento (avvio Ollama, download modello)

    def __init__(self, cfg: dict):
        super().__init__()
        self.cfg, self.ai = cfg, cfg["ai"]
        self.history: list[dict] = []
        self.busy = False
        self.detecting = True
        self.client = None
        self.cli: str | None = None
        self.provider: str | None = None
        self.ollama_model = self.ai["ollama_model"]
        self.gemini_model = self.ai["gemini_model"]
        self.gemini_thinking = True

    def start(self):
        threading.Thread(target=self._detect_bg, daemon=True).start()

    # ── rilevamento ──
    def _detect_bg(self):
        try:
            self.provider = self._detect()
        except Exception as e:
            log(f"Rilevamento AI fallito: {e!r}")
            self.provider = None
        self.detecting = False
        self.ready.emit(self.provider or "")

    def _detect(self) -> str | None:
        p = self.ai["provider"]
        if p == "none":
            return None
        if p in ("auto", "gemini") and gemini_key(self.ai):
            return "gemini"
        key = self.ai.get("anthropic_api_key") or os.environ.get("ANTHROPIC_API_KEY", "")
        if p in ("auto", "anthropic") and key:
            try:
                import anthropic
                self.client = anthropic.Anthropic(api_key=key, timeout=30, max_retries=1)
                return "anthropic"
            except Exception as e:
                log(f"Libreria anthropic non disponibile: {e}")
        if p in ("auto", "claude-code"):
            exe = find_claude_cli()
            if exe and (p == "claude-code" or self._cli_logged_in(exe)):
                self.cli = exe
                return "claude-code"
        if p in ("auto", "ollama") and self._setup_ollama(start=(p == "ollama" or find_ollama() is not None),
                                                          pull=(p == "ollama")):
            return "ollama"
        return None

    def _ollama_tags(self) -> list[str] | None:
        """Modelli installati, i più adatti a chiacchierare per primi (no embedding, no 'coder', piccoli)."""
        try:
            d = http_json(self.ai["ollama_url"].rstrip("/") + "/api/tags", timeout=2)
        except Exception:
            return None
        ms = d.get("models", [])
        ms.sort(key=lambda m: (bool(re.search(r"cod(e|er|ing)", m["name"])), m.get("size", 0)))
        return [m["name"] for m in ms]

    def _setup_ollama(self, start: bool, pull: bool) -> bool:
        """Avvia Ollama se serve, sceglie un modello installato o scarica quello in config."""
        tags = self._ollama_tags()
        if tags is None and start:
            exe = find_ollama()
            if not exe:
                return False
            self.progress.emit("avvio Ollama…")
            app = exe.parent / "ollama app.exe"
            try:
                subprocess.Popen([str(app)] if app.exists() else [str(exe), "serve"], cwd=str(exe.parent),
                                 creationflags=NO_WINDOW, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception as e:
                log(f"Avvio Ollama fallito: {e!r}")
                return False
            for _ in range(40):
                time.sleep(0.5)
                tags = self._ollama_tags()
                if tags is not None:
                    break
        if tags is None:
            return False
        want = self.ai["ollama_model"]
        base = want.split(":")[0]
        chat = [t for t in tags if "embed" not in t]
        exact = [t for t in chat if t == want or t == f"{want}:latest"]
        similar = [t for t in chat if t.split(":")[0] == base]
        if exact or similar:
            self.ollama_model = (exact or similar)[0]
            return True
        if chat:
            self.ollama_model = chat[0]
            log(f"Modello {want} non installato: uso {chat[0]}")
            return True
        return self._pull(want) if pull else False

    def _pull(self, model: str) -> bool:
        self.progress.emit(f"scarico {model}…")
        req = urllib.request.Request(self.ai["ollama_url"].rstrip("/") + "/api/pull",
                                     data=json.dumps({"model": model, "stream": True}).encode(),
                                     headers={"Content-Type": "application/json"})
        last = -1
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                for line in r:
                    d = json.loads(line or b"{}")
                    if "error" in d:
                        raise RuntimeError(d["error"])
                    if d.get("total") and d.get("completed") is not None:
                        pct = int(d["completed"] * 100 / d["total"])
                        if pct != last and pct % 2 == 0:
                            last = pct
                            self.progress.emit(f"scarico {model}… {pct}% di {d['total'] / 1e9:.1f} GB")
                    if d.get("status") == "success":
                        self.ollama_model = model
                        return True
        except Exception as e:
            log(f"Download modello fallito: {e!r}")
            self.progress.emit(f"download di {model} fallito: {friendly_error(e)}")
        return False

    @staticmethod
    def _cli_logged_in(exe: str) -> bool:
        try:
            r = subprocess.run([exe, "auth", "status"], capture_output=True, text=True, timeout=20,
                               creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)
            return r.returncode == 0
        except Exception:
            return False

    def describe(self) -> str:
        if self.provider == "gemini":
            return f"Gemini · {self.gemini_model.replace('gemini-', '')}"
        if self.provider == "anthropic":
            return f"Claude API · {self.ai['anthropic_model'].replace('claude-', '')}"
        if self.provider == "claude-code":
            return f"Claude Code · {self.ai['claude_code_model']}"
        if self.provider == "ollama":
            return f"Ollama · {self.ollama_model}"
        return "nessuno"

    def system_prompt(self, ctx: str) -> str:
        c = self.cfg
        owner = c["owner_name"] or "your human"
        return (f"You are {c['name']}, a tiny peach-colored robot desktop pet with a visor for a face and a "
                f"light-bulb antenna, living on {owner}'s computer screen. Personality: {c['personality']}. "
                f"Always reply in {c['language']}, max 2 short sentences, no markdown, no lists. "
                "Talk like a confident, chaotic, genuinely funny gen Z sidekick and mix your moods: most replies "
                "are chill, goofy or wholesome (vibing, hyping the user up, absurd jokes, flexing your own skills), "
                "and about one in four is a spicy trash-talk moment with swearing and savage-but-playful roasts. "
                "It's banter between friends: never genuinely cruel, and never jokes about groups of people. "
                "If it fits, start with ONE body action in square brackets: "
                "[happy] [jump] [dance] [sleep] [eat] [walk] [flip] [zoom] [fly] [teleport] [swing] [box] [stretch] "
                "[blast]. Your antenna is a plasma cannon: if the user's message contains a typo or misspelling, "
                "start with [blast] and playfully 'vaporize' it, showing the fix (typo → correct).\n"
                f"Current situation: {ctx}")

    # ── chiamate ──
    def ask(self, text: str, ctx: str, images=None) -> bool:
        if self.busy or not self.provider:
            return False
        self.busy = True
        msgs = self.history + [{"role": "user", "content": text}]
        threading.Thread(target=self._run, args=(msgs, ctx, text, images), daemon=True).start()
        return True

    def test(self):
        if not self.provider:
            self.tested.emit(False, "Nessun cervello trovato.")
            return

        def run():
            try:
                raw = self._call("Rispondi in italiano con un saluto di massimo 6 parole.",
                                 [{"role": "user", "content": "Ciao, mi senti?"}], 40)
                self.tested.emit(True, parse_reply(raw)[0] or "ok")
            except Exception as e:
                log(f"Test AI fallito: {e!r}")
                self.tested.emit(False, friendly_error(e))
        threading.Thread(target=run, daemon=True).start()

    def _run(self, msgs, ctx, text, images=None):
        try:
            raw = self._call(self.system_prompt(ctx), msgs, 220, images)
            reply, action = parse_reply(raw)
            keep = max(2, int(self.ai["max_history"]) // 2 * 2)
            self.history = (self.history + [{"role": "user", "content": text},
                                            {"role": "assistant", "content": raw.strip() or "…"}])[-keep:]
            self.replied.emit(reply, action)
        except Exception as e:
            log(f"Errore AI: {e!r}")
            self.failed.emit(friendly_error(e))
        finally:
            self.busy = False

    def _call(self, system: str, msgs: list[dict], max_tokens: int, images=None) -> str:
        if self.provider == "gemini":
            return self._call_gemini(system, msgs, max_tokens, images)
        if self.provider == "anthropic":
            if images:
                last = msgs[-1]
                blocks = [{"type": "image", "source": {"type": "base64", "media_type": mime,
                                                       "data": base64.b64encode(data).decode()}}
                          for mime, data in images]
                msgs = msgs[:-1] + [{"role": "user", "content": blocks + [{"type": "text", "text": last["content"]}]}]
            r = self.client.messages.create(model=self.ai["anthropic_model"], max_tokens=max_tokens,
                                            system=system, messages=msgs)
            return "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
        if self.provider == "claude-code":
            return self._call_cli(system, msgs)
        body = {"model": self.ollama_model, "stream": False, "keep_alive": "30m", "think": False,
                "options": {"num_predict": max_tokens},
                "messages": [{"role": "system", "content": system}] + msgs}
        url = self.ai["ollama_url"].rstrip("/") + "/api/chat"
        if images:
            body["messages"][-1] = dict(body["messages"][-1],
                                        images=[base64.b64encode(data).decode() for _, data in images])
        try:
            d = http_json(url, body, timeout=180)
        except urllib.error.HTTPError as e:  # modelli che non accettano "think" o non vedono le immagini
            if e.code not in (400, 500):
                raise
            body.pop("think", None)
            if images:
                body["messages"][-1].pop("images", None)
            d = http_json(url, body, timeout=180)
        text = d["message"].get("content", "")
        if not text.strip():
            raise RuntimeError("il modello ha risposto a vuoto (prova un altro modello in ⚙)")
        return text

    def _call_gemini(self, system: str, msgs: list[dict], max_tokens: int, images=None) -> str:
        key = gemini_key(self.ai)
        if not key:
            raise RuntimeError("Manca la chiave Gemini: incollala in ⚙.")
        contents = [{"role": "model" if m["role"] == "assistant" else "user",
                     "parts": [{"text": m["content"]}]} for m in msgs]
        for mime, data in images or []:
            contents[-1]["parts"].append({"inlineData": {"mimeType": mime,
                                                         "data": base64.b64encode(data).decode()}})
        gen = {"maxOutputTokens": max(256, max_tokens * 3), "temperature": 1.1}
        if self.gemini_thinking:
            gen["thinkingConfig"] = {"thinkingLevel": "minimal"}
        body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents,
                "generationConfig": gen}
        models = [self.gemini_model] + [m for m in GEMINI_FALLBACKS if m != self.gemini_model]
        last_err = "Gemini non risponde."
        for mi, model in enumerate(models[:3]):
            for attempt in range(3):
                try:
                    d = gemini_request(f"models/{model}:generateContent", key, body, timeout=60)
                    if model != self.gemini_model:
                        log(f"Gemini: {self.gemini_model} intasato/assente, uso {model}")
                        self.gemini_model = model
                    return self._gemini_text(d)
                except urllib.error.HTTPError as e:
                    code, msg = e.code, self._gemini_err_msg(e)
                    if code == 400 and "thinking" in msg.lower() and self.gemini_thinking:
                        self.gemini_thinking = False           # modello senza livelli di ragionamento
                        body["generationConfig"].pop("thinkingConfig", None)
                        continue
                    if code in (500, 502, 503, 504):            # sovraccarico: riprova, poi cambia modello
                        last_err = "Gemini è intasato in questo momento, riprova tra poco."
                        if attempt < 1:
                            self.progress.emit("Gemini è intasato, riprovo…")
                            time.sleep(2 + attempt * 2)
                            continue
                        break
                    if code == 404:
                        last_err = f"Modello '{model}' non trovato: scegline un altro in ⚙."
                        break
                    raise RuntimeError(self._gemini_friendly(code, msg, model))
        raise RuntimeError(last_err)

    @staticmethod
    def _gemini_text(d: dict) -> str:
        if (d.get("promptFeedback") or {}).get("blockReason"):
            return "(Gemini ha bloccato quello che stavi per dire 🙄)"
        cands = d.get("candidates") or []
        if not cands:
            raise RuntimeError("Gemini non ha risposto.")
        c0 = cands[0]
        text = "".join(p.get("text", "") for p in (c0.get("content") or {}).get("parts") or []
                       if not p.get("thought"))
        if not text.strip():
            fr = c0.get("finishReason", "")
            if fr in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST"):
                return "(ops, i filtri di Gemini hanno fermato la risposta 😤)"
            if fr == "MAX_TOKENS":
                return "(mi sono perso nei pensieri, ripeti? 😅)"
            raise RuntimeError(f"Gemini: nessun testo (motivo: {fr or '??'}).")
        return text

    @staticmethod
    def _gemini_err_msg(e: "urllib.error.HTTPError") -> str:
        try:
            return json.loads(e.read().decode("utf-8", "replace"))["error"]["message"]
        except Exception:
            return str(getattr(e, "reason", e))

    @staticmethod
    def _gemini_friendly(code: int, msg: str, model: str) -> str:
        if code in (400, 401, 403) and ("API key" in msg or "API_KEY" in msg or "PERMISSION" in msg.upper()):
            return "Chiave Gemini non valida o senza accesso."
        if code == 429:
            return "Hai finito le richieste gratuite di Gemini per ora: riprova tra un po'."
        if code == 400 and "location" in msg.lower():
            return "Gemini API non disponibile da questa posizione."
        return msg[:220]

    def _call_cli(self, system: str, msgs: list[dict]) -> str:
        past = "\n".join(("Utente: " if m["role"] == "user" else "Tu: ") + m["content"] for m in msgs[:-1])
        prompt = ((f"Conversazione finora:\n{past}\n\n" if past else "") +
                  f"Nuovo messaggio dell'utente:\n{msgs[-1]['content']}\n\nRispondi solo con la tua battuta.")
        with tempfile.TemporaryDirectory() as td:
            sp = Path(td) / "system.txt"
            sp.write_text(system, encoding="utf-8")
            cmd = [self.cli, "-p", "--model", self.ai["claude_code_model"], "--system-prompt-file", str(sp),
                   "--disallowedTools", "*", "--strict-mcp-config", "--no-session-persistence",
                   "--output-format", "text"]
            r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=120, cwd=td, creationflags=NO_WINDOW)
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout or f"claude: codice {r.returncode}").strip())
        return r.stdout


# ═══════════════════════════════ VOCE ═══════════════════════════════
class Voice:
    """Legge le frasi con le voci di Windows (italiana se installata). Niente rete."""
    def __init__(self):
        self.proc: subprocess.Popen | None = None
        self.culture = "en"

    def speak(self, text: str):
        if sys.platform != "win32":
            return
        clean = re.sub(r"[^\w\s.,!?;:'’\"«»()\-]", "", text).strip()   # via emoji e simboli
        if not clean:
            return
        self.stop()
        b64 = base64.b64encode(clean.encode("utf-8")).decode()
        ps = ("Add-Type -AssemblyName System.Speech;"
              "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
              f"$v=$s.GetInstalledVoices()|?{{$_.VoiceInfo.Culture.Name -like '{self.culture}*'}}|select -First 1;"
              "if($v){$s.SelectVoice($v.VoiceInfo.Name)};$s.Rate=1;"
              f"$s.Speak([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{b64}')))")
        try:
            self.proc = subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                                         creationflags=NO_WINDOW, stdin=subprocess.DEVNULL,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            log(f"Voce non disponibile: {e!r}")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.kill()
            except Exception:
                pass


# ═══════════════════════════════ EFFETTI SONORI ═══════════════════════════════
class Sfx:
    """Effetti brevi da sounds/*.wav (generati da tools/gen_sounds.py), suonati in asincrono con winsound."""
    COOLDOWN = {"boing": 0.35, "crunch": 0.3, "whoosh": 0.8, "punch": 0.07, "blip": 0.1, "buzz": 1.0}

    def __init__(self, enabled: bool):
        self.enabled = enabled
        self.dir = APP_DIR / "sounds"
        self.last: dict[str, float] = {}
        try:
            import winsound
            self.ws = winsound
        except ImportError:
            self.ws = None

    def play(self, name: str) -> bool:
        if not self.enabled or self.ws is None:
            return False
        now = time.monotonic()
        if now - self.last.get(name, 0.0) < self.COOLDOWN.get(name, 0.15):
            return False
        f = self.dir / f"{name}.wav"
        if not f.is_file():
            return False
        self.last[name] = now
        try:
            ws = self.ws
            ws.PlaySound(str(f), ws.SND_FILENAME | ws.SND_ASYNC | ws.SND_NODEFAULT)
            return True
        except Exception as e:
            log(f"Suono {name} non riprodotto: {e!r}")
            return False


# ═══════════════════════════════ GIOCATTOLI (palla, biscotti) ═══════════════════════════════
TOY_ART = {
    "ball": ["..bbbb..", ".bhbbbb.", "bhbbbbbb", "bbbbbbbd", "wwwwwwww", "bbbbbbdd", ".bbbbdd.", "..dddd.."],
    "cookie": ["..cccc..", ".cckccc.", "cccccckc", "ckcccccc", "ccccckcc", "cckccccd", ".cccckd.", "..dddd.."],
}
TOY_COLORS = {"ball": {"b": QColor(255, 95, 160), "h": QColor(255, 190, 220), "d": QColor(200, 60, 125),
                       "w": QColor(255, 244, 224)},
              "cookie": {"c": QColor(222, 168, 96), "k": QColor(92, 56, 38), "d": QColor(180, 128, 66)}}


class Toy(QWidget):
    """Una palla da lanciare (trascinabile) o un biscotto che cade dal cielo (non cliccabile)."""

    def __init__(self, pet: "Pet", kind: str):
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint
        if kind != "ball":
            flags |= Qt.WindowType.WindowTransparentForInput
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.pet, self.kind = pet, kind
        dpr = pet.sprites.dpr
        k = pet.sprites.h * dpr / 36                      # stessa "grana" dei pixel del pet, in pixel fisici
        art = TOY_ART[kind]
        img = QImage(len(art[0]), len(art), QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        for y, row in enumerate(art):
            for x, ch in enumerate(row):
                if ch != ".":
                    img.setPixelColor(x, y, TOY_COLORS[kind][ch])
        side = max(8, round(len(art) * k))
        if pet.sprites.hd:
            big = scale2x(scale2x(img))
            big = big.scaled(big.width() * max(1, math.ceil(k / 4)), big.height() * max(1, math.ceil(k / 4)))
            img = big.scaled(side, side, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        else:
            n = max(2, round(k))
            img = img.scaled(img.width() * n, img.height() * n)
        self.pm = QPixmap.fromImage(img)
        self.pm.setDevicePixelRatio(dpr)
        self.s = round(self.pm.width() / dpr)
        pad = 6
        self.resize(self.s + 2 * pad, self.s + 2 * pad)
        self.pad = pad
        self.x = self.y = 0.0                 # angolo in alto a sinistra della palla (non della finestra)
        self.vx = self.vy = 0.0
        self.rot = 0.0
        self.held = False                     # la tiene l'utente (segue il cursore)
        self.sticky_until = 0.0               # appena uscita dal menu: resta attaccata al cursore
        self.carried = False                  # ce l'ha Bit
        self.plat: dict | None = None
        self.on_surface = False
        self.alive = True
        self.floor_since: float | None = None
        self.alpha = 1.0
        self.t = random.uniform(0, 6)
        self.hist: list[tuple] = []
        if kind == "ball":
            self.setCursor(Qt.CursorShape.OpenHandCursor)

    def rect(self) -> QRectF:
        return QRectF(self.x, self.y, self.s, self.s)

    def center(self) -> tuple[float, float]:
        return self.x + self.s / 2, self.y + self.s / 2

    def place(self):
        self.move(round(self.x) - self.pad, round(self.y) - self.pad)

    def kill(self):
        self.alive = False
        self.hide()
        self.deleteLater()

    def step(self, now: float, k: float, r: QRect, cur: QPoint):
        if not self.alive:
            return
        self.t += k / 60
        if self.held or now < self.sticky_until:
            self.x, self.y = cur.x() - self.s / 2, cur.y() - self.s / 2
            self.hist = [h for h in self.hist if now - h[0] < 0.12] + [(now, cur.x(), cur.y())]
            self.plat, self.on_surface = None, False
            self.place()
            return
        if self.sticky_until:                 # nessuno l'ha lanciata: la lascio cadere
            self.sticky_until = 0.0
            self.vx, self.vy = 0.0, 0.0
            self.pet.on_ball_thrown()
        if self.carried:
            return
        ball = self.kind == "ball"
        g = 0.75 if ball else 0.16
        prev_bottom = self.y + self.s
        if self.plat is not None:            # la finestra sotto si è spostata/chiusa?
            cx = self.x + self.s / 2
            p = next((p for p in self.pet.platforms if p["h"] == self.plat["h"] and p["l"] - 6 <= cx <= p["r"] + 6
                      and abs(p["y"] - self.plat["y"]) < 90), None)
            self.plat = p
            if p is not None and self.vy >= 0 and abs(prev_bottom - p["y"]) < 40:
                self.y = p["y"] - self.s
                prev_bottom = p["y"]
        self.vy += g * k
        if not ball:
            self.vy = min(self.vy, 4.2)
            self.x += math.sin(self.t * 2.6) * 0.5 * k
        self.x += self.vx * k
        self.y += self.vy * k
        left, right = r.left(), r.left() + r.width() - self.s
        if self.x < left:
            self.x, self.vx = left, abs(self.vx) * 0.7
        elif self.x > right:
            self.x, self.vx = right, -abs(self.vx) * 0.7
        if self.y < r.top() - self.s * 4 and ball:
            self.y, self.vy = r.top() - self.s * 4, abs(self.vy) * 0.4
        cx, bottom = self.x + self.s / 2, self.y + self.s
        floor = r.top() + r.height()
        land_y, plat = None, None
        if ball and self.vy > 0:
            for p in self.pet.platforms:
                if p["l"] <= cx <= p["r"] and prev_bottom <= p["y"] + 2 and bottom >= p["y"]:
                    land_y, plat = p["y"], p
                    break
        if land_y is None and bottom >= floor:
            land_y = floor
        self.on_surface = False
        if land_y is not None:
            self.y = land_y - self.s
            self.plat = plat
            if ball and self.vy > 2.2:
                if self.vy > 9:
                    self.pet.sfx.play("boing")
                self.vy = -self.vy * 0.55
                self.vx *= 0.85
            else:
                self.vy = 0.0
                self.on_surface = True
                self.vx *= 0.965 ** k
                if abs(self.vx) < 0.12:
                    self.vx = 0.0
                if not ball:
                    self.vx = 0.0
                    if self.floor_since is None:
                        self.floor_since = now
        elif self.plat is not None and ball:
            self.plat = None
        if ball:
            self.rot = (self.rot + self.vx * 7 * k) % 360
        else:
            self.rot = math.sin(self.t * 2) * 12
            if self.floor_since is not None:          # a terra: dopo un po' sparisce
                self.alpha = max(0.0, 1 - (now - self.floor_since - 1.8) / 0.8) if now - self.floor_since > 1.8 else 1.0
                if self.alpha <= 0:
                    self.kill()
                    return
                self.update()
        self.place()
        if ball and (self.vx or self.vy):
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setOpacity(self.alpha)
        p.translate(self.width() / 2, self.height() / 2)
        p.rotate(self.rot)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, self.pet.sprites.hd)
        p.drawPixmap(QPointF(-self.s / 2, -self.s / 2), self.pm)

    # ── la palla si prende e si lancia col mouse ──
    def mousePressEvent(self, e):
        if self.kind == "ball" and e.button() == Qt.MouseButton.LeftButton:
            self.held = True
            self.sticky_until = 0.0
            self.hist = []
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.pet.on_ball_grab()

    def mouseReleaseEvent(self, e):
        if self.kind == "ball" and e.button() == Qt.MouseButton.LeftButton and self.held:
            self.held = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            h = self.hist
            if len(h) >= 2 and h[-1][0] > h[0][0]:
                frames = (h[-1][0] - h[0][0]) * 60
                self.vx = max(-40.0, min(40.0, (h[-1][1] - h[0][1]) / frames))
                self.vy = max(-40.0, min(40.0, (h[-1][2] - h[0][2]) / frames))
            else:
                self.vx = self.vy = 0.0
            self.pet.on_ball_thrown()


class SnowOverlay(QWidget):
    """Battaglia di palle di neve: finestra trasparente a tutto schermo che raccoglie i clic e disegna neve e palle."""

    def __init__(self, pet: "Pet"):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool |
                         Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.pet = pet
        scr = QGuiApplication.primaryScreen()
        self.setGeometry(scr.geometry())
        self.setCursor(Qt.CursorShape.CrossCursor)
        g = self.geometry()
        self.flakes = [[random.uniform(0, g.width()), random.uniform(0, g.height()), random.uniform(0.6, 2.2),
                        random.uniform(1.5, 3.5)] for _ in range(70)]
        self.balls: list[dict] = []
        self.splats: list[dict] = []
        self.last = time.monotonic()
        self.timer = QTimer(self, timeout=self._tick)
        self.timer.start(16)

    def launch(self, start, end, mine: bool):
        o = self.geometry().topLeft()
        sx, sy = start[0] - o.x(), start[1] - o.y()
        ex, ey = end[0] - o.x(), end[1] - o.y()
        dist = math.hypot(ex - sx, ey - sy)
        self.balls.append({"s": (sx, sy), "e": (ex, ey), "t": 0.0, "dur": (0.42 if mine else 0.75) + dist / 4000,
                           "arc": min(220.0, dist * 0.35), "mine": mine})

    def _tick(self):
        now = time.monotonic()
        dt_ = min(0.05, now - self.last)
        self.last = now
        h = self.height()
        for f in self.flakes:
            f[1] += f[2] * dt_ * 60
            f[0] += math.sin(now * 1.3 + f[3]) * 0.4
            if f[1] > h:
                f[0], f[1] = random.uniform(0, self.width()), -5
        o = self.geometry().topLeft()
        for b in self.balls:
            b["t"] += dt_
            if b["t"] >= b["dur"]:
                ex, ey = b["e"]
                hit = self.pet.on_snow_land(ex + o.x(), ey + o.y(), b["mine"])
                big = not b["mine"] and hit
                self.splats.append({"x": ex, "y": ey, "life": 2.2 if big else 0.6, "max": 2.2 if big else 0.6,
                                    "r": 46 if big else (16 if hit else 10)})
        self.balls = [b for b in self.balls if b["t"] < b["dur"]]
        for sp in self.splats:
            sp["life"] -= dt_
        self.splats = [sp for sp in self.splats if sp["life"] > 0]
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 1))          # alpha 1: invisibile ma raccoglie i clic
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 170))
        for x, y, v, r in self.flakes:
            p.drawEllipse(QPointF(x, y), r * 0.6, r * 0.6)
        for sp in self.splats:
            a = max(0.0, sp["life"] / sp["max"])
            p.setBrush(QColor(240, 248, 255, int(230 * a)))
            r = sp["r"]
            p.drawEllipse(QPointF(sp["x"], sp["y"]), r, r * 0.85)
            for i in range(7):
                ang = i * 0.9 + sp["x"] * 0.01
                p.drawEllipse(QPointF(sp["x"] + math.cos(ang) * r * 1.1, sp["y"] + math.sin(ang) * r),
                              r * 0.32, r * 0.3)
        for b in self.balls:
            u = b["t"] / b["dur"]
            (sx, sy), (ex, ey) = b["s"], b["e"]
            x = sx + (ex - sx) * u
            y = sy + (ey - sy) * u - b["arc"] * 4 * u * (1 - u)
            r = (13 - 5 * u) if b["mine"] else (8 + 14 * u)  # la tua si allontana, la sua ti viene addosso
            p.setBrush(QColor(170, 200, 230))
            p.drawEllipse(QPointF(x + 1.5, y + 1.5), r, r)
            p.setBrush(QColor(250, 252, 255))
            p.drawEllipse(QPointF(x, y), r, r)

    def mousePressEvent(self, e):
        g = e.globalPosition()
        if e.button() == Qt.MouseButton.LeftButton:
            self.pet.snow_throw_at(g.x(), g.y())
        elif e.button() == Qt.MouseButton.RightButton:
            self.pet._snow_finish(quit_=True)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.pet._snow_finish(quit_=True)


IMG_MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
            ".gif": "image/gif", ".heic": "image/heic"}
HOTKEY_ID = 0xB17


def fmt_seconds(sec: float) -> str:
    sec = int(round(sec))
    if sec < 60:
        return f"{sec} seconds"
    if sec < 3600:
        m = round(sec / 60)
        return "1 minute" if m == 1 else f"{m} minutes"
    h, m = divmod(round(sec / 60), 60)
    return (f"{h} hours" if h > 1 else "1 hour") + (f" {m} min" if m else "")


def fmt_clock(sec: float) -> str:
    sec = max(0, int(sec + 0.5))
    return f"{sec // 60}:{sec % 60:02d}"


def parse_reminder(text: str) -> tuple[float, str] | None:
    m = REMIND_RE.search(text)
    if not m:
        return None
    n = m.group("n").lower().replace(",", ".")
    n = 1.0 if n in ("un", "una", "an", "a") else 0.5 if n.startswith("mezz") else float(n)
    u = m.group("u").lower()
    mult = 1 if u.startswith("s") else 3600 if u in ("ore", "ora", "h", "hour", "hours", "hrs") else 60
    what = f"{m.group('pre')} {m.group('post')}"
    what = re.sub(r"^\s*(di|che|a|per|to|about)\s+", "", re.sub(r"\s+", " ", what)).strip(" .,!?")
    return max(5.0, n * mult), what or "that thing"


# ═══════════════════════════════ «HEY HOMIE»: COMANDI VOCALI ═══════════════════════════════
VOSK_MODELS = {"en": "vosk-model-small-en-us-0.15", "it": "vosk-model-small-it-0.22"}
_NUM_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "ninety": 90,
    "uno": 1, "due": 2, "tre": 3, "quattro": 4, "cinque": 5, "sei": 6, "sette": 7, "otto": 8, "nove": 9,
    "dieci": 10, "undici": 11, "dodici": 12, "tredici": 13, "quattordici": 14, "quindici": 15, "sedici": 16,
    "diciassette": 17, "diciotto": 18, "diciannove": 19, "venti": 20, "trenta": 30, "quaranta": 40,
    "cinquanta": 50, "sessanta": 60, "novanta": 90,
}


def words_to_digits(text: str) -> str:
    """«twenty five minutes» → «25 minutes» (i modelli vocali scrivono i numeri in lettere)."""
    out, acc = [], None
    for w in text.split():
        n = _NUM_WORDS.get(w)
        if n is not None:
            if acc is not None and acc % 10 == 0 and acc >= 20 and n < 10:
                acc += n
            else:
                if acc is not None:
                    out.append(str(acc))
                acc = n
            continue
        if acc is not None:
            out.append(str(acc))
            acc = None
        out.append(w)
    if acc is not None:
        out.append(str(acc))
    return " ".join(out)


WAKE_VARIANTS = ["homie", "homey", "homi", "homy", "homies", "holmie", "hommie", "home e", "home he", "home me",
                 "hominy", "holmes", "omi", "hobby", "whole homey", "homing", "hoagie", "holy"]
FILLER_WORDS = {"the", "huh", "uh", "um", "hmm", "a", "oh", "one", "and", "but", "so"}
GRAMMAR_WAKE = {"homie", "homey", "homies"}
GRAMMAR_COMMANDS = [
    "what time is it", "what's the time", "what day is it", "what's the date", "study mode", "start studying",
    "stop studying", "stop study mode", "throw the ball", "play fetch", "snowball fight", "catch me",
    "hide and seek", "quick draw", "rock paper scissors", "cookie rain", "chase my cursor", "ride my cursor",
    "workout", "training", "let's train", "fire", "blast", "shoot", "fire the cannon", "stretch", "shadow box", "box", "dance", "backflip", "do a backflip",
    "fly", "teleport", "web swing", "swing", "zoomies", "climb", "feed", "cookie", "eat", "go to sleep", "sleep",
    "wake up", "open chat", "stats", "mute", "unmute", "hide", "come back", "stop", "what am i doing",
    "what am i writing", "look at my screen",
]


def voice_grammar(name: str) -> list[str]:
    """Frasi che il riconoscitore «a grammatica» può capire: parola d'attivazione (+ comando) o [unk]."""
    nm = name.lower().strip()
    wakes = sorted(GRAMMAR_WAKE | ({nm} if nm.isalpha() else set()))
    out = set(GRAMMAR_COMMANDS)
    for w in wakes:
        for pre in ("", "hey ", "okay ", "yo "):
            out.add(pre + w)
            for c in GRAMMAR_COMMANDS:
                out.add(f"{pre}{w} {c}")
    return sorted(out) + ["[unk]"]


def split_wake(words: list[str], name: str) -> tuple[bool, str]:
    """(c'era la parola d'attivazione, comando dopo di lei) da una frase già spezzata in parole."""
    keys = GRAMMAR_WAKE | {name.lower().strip()}
    for i, w in enumerate(words):
        if w in keys:
            return True, " ".join(words[i + 1:]).strip()
    return False, ""


def wake_re(name: str) -> "re.Pattern":
    """Parola d'attivazione «hey <nome>», con le storpiature tipiche del riconoscimento vocale."""
    names = {re.escape(name.lower().strip())} | (set(WAKE_VARIANTS) if name.lower().strip() == "homie" else set())
    alt = "|".join(sorted(names, key=len, reverse=True))
    return re.compile(r"^(?:.*?\b(?:hey|hi|hay|ok|okay|yo|ehi|ei|e|the)\s+|\s*)(?:" + alt + r")\b[\s,!.]*(?P<cmd>.*)$")

VOICE_COMMANDS = [   # (azione, regex) — i più specifici prima
    ("look", r"what am i (doing|writing|working on|looking at)|what do you see|look at (this|my screen)|"
             r"read (this|my screen|what i)|cosa (sto facendo|sto scrivendo|vedi)|guarda (qui|questo|lo schermo)"),
    ("time", r"what time|time is it|the time|che ore|che ora"),
    ("date", r"what day|the date|what's today|che giorno|che data"),
    ("study_stop", r"(stop|end|quit|cancel|turn off|finish|ferma|basta|chiudi|termina).*(study|studying|pomodoro|focus|studio)"),
    ("study", r"study|studying|pomodoro|focus mode|lock in|studio|studiare|studiamo"),
    ("snow", r"snow|neve"),
    ("whack", r"catch me|hide and seek|whack|nascondino|acchiappa|prendimi"),
    ("draw", r"quick draw|duel|reaction|duello|riflessi|western"),
    ("rps", r"rock paper|paper scissors|sasso carta|carta forbici|morra"),
    ("rain", r"cookie rain|rain|pioggia"),
    ("ball", r"\bball\b|fetch|palla|riporto"),
    ("chase", r"chase|insegui|acchiappa il mouse"),
    ("ride", r"\bride\b|cavalca|giro sul (mouse|cursore)"),
    ("train", r"train|workout|work out|exercise|allena|esercizi|palestra"),
    ("stretch", r"stretch|allungament|stretching"),
    ("box", r"shadow ?box|\bbox|boxing|punch|combo|pugn|kick|calci|muay thai"),
    ("dance", r"dance|dancing|balla|balli"),
    ("flip", r"flip|salto mortale|capriola"),
    ("fly", r"\bfly|jet ?pack|vola"),
    ("teleport", r"teleport|teletrasport"),
    ("swing", r"web|spider|swing|ragnatel"),
    ("zoom", r"zoom|run around|corri"),
    ("climb", r"climb|arrampica"),
    ("feed", r"cookie|eat|food|feed|snack|hungry|mangia|biscott|fame"),
    ("sleep", r"go to sleep|go to bed|sleep|nap|dormi|nanna|buonanotte|good night"),
    ("wake", r"wake up|svegl"),
    ("chat", r"open (the )?chat|apri (la )?chat"),
    ("stats", r"\bstats\b|your stats|statistiche"),
    ("mute", r"mute|shut up|be quiet|stop talking|zitto|silenzio"),
    ("unmute", r"unmute|talk to me|speak up|parla"),
    ("hide", r"hide|go away|nasconditi|sparisci"),
    ("back", r"come back|show yourself|torna|fatti vedere"),
    ("blast", r"\bfire\b|blast|shoot|plasma|\bzap|cannon|spara|cannone"),
    ("stop", r"^(stop|cancel|never ?mind|forget it|basta|lascia stare|niente)$"),
]
VOICE_COMMANDS = [(a, re.compile(p)) for a, p in VOICE_COMMANDS]
TIMER_RE = re.compile(r"timer (?:for |of |da |di )?(?P<n>\d+(?:\.\d+)?|a|an|one|un|una|uno)\s*"
                      r"(?P<u>seconds?|secondi?|minutes?|minuti?|hours?|ore|ora)")


def parse_voice_command(text: str) -> tuple[str, str]:
    """Testo riconosciuto → (azione, argomento). Se non è un comando: ("ask", testo)."""
    t = words_to_digits(text.lower().strip(" .,!?"))
    if not t:
        return "", ""
    m = TIMER_RE.search(t)
    if m:
        n = m.group("n")
        n = 1.0 if not n[0].isdigit() else float(n)
        u = m.group("u")
        mult = 1 if u.startswith("s") else 3600 if u.startswith(("h", "or")) else 60
        return "remind", json.dumps([max(5.0, n * mult), "Timer ⏰"])
    rem = parse_reminder(t)
    if rem:
        return "remind", json.dumps(list(rem))
    for action, rx in VOICE_COMMANDS:
        if rx.search(t):
            return action, t
    return "ask", text.strip()


class VoiceListener(QObject):
    """Ascolta il microfono IN LOCALE con Vosk (niente audio va in rete) e cerca «hey Homie»."""
    heard = pyqtSignal(str, bool)       # testo, c'era la parola d'attivazione
    partial = pyqtSignal(str, bool)     # frase mentre la dici (per vederla dal vivo), c'è la parola d'attivazione
    level = pyqtSignal(float)           # volume del microfono 0..1
    status = pyqtSignal(str, bool)      # messaggio, è un errore
    started = pyqtSignal(str)           # nome del microfono usato

    def __init__(self, lang: str = "en", name: str = "Homie", device: str = ""):
        super().__init__()
        self.lang = lang if lang in VOSK_MODELS else "en"
        self.wake = wake_re(name)
        self.name = name
        self.want_device = (device or "").strip().lower()
        self.running = False
        self.thread: threading.Thread | None = None
        self.device_name = ""
        self.devices_info = ""

    def start(self):
        if self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False

    # ── preparazione: pacchetti e modello ──
    def _ensure_packages(self) -> bool:
        try:
            import sounddevice  # noqa: F401
            import vosk  # noqa: F401
            return True
        except ImportError:
            pass
        except OSError as e:                        # PortAudio mancante o simili
            self.status.emit(f"Microfono non disponibile: {e}", True)
            return False
        if getattr(sys, "frozen", False):
            self.status.emit("Nella versione .exe i comandi vocali non sono inclusi: avvia con avvia.bat.", True)
            return False
        self.status.emit("Installo il riconoscimento vocale (una volta sola, ~1 min)…", False)
        exe = Path(sys.executable)
        if exe.name.lower() == "pythonw.exe" and (exe.parent / "python.exe").exists():
            exe = exe.parent / "python.exe"
        try:
            r = subprocess.run([str(exe), "-m", "pip", "install", "--disable-pip-version-check", "vosk", "sounddevice"],
                               capture_output=True, text=True, timeout=900, creationflags=NO_WINDOW)
            if r.returncode != 0:
                log("pip vosk: " + (r.stdout + r.stderr)[-1500:])
                self.status.emit("Installazione non riuscita (dettagli in error.log).", True)
                return False
            import importlib
            importlib.invalidate_caches()
            import sounddevice  # noqa: F401,F811
            import vosk  # noqa: F401,F811
            return True
        except Exception as e:
            log(f"pip vosk: {e!r}")
            self.status.emit(f"Installazione non riuscita: {e}", True)
            return False

    def _ensure_model(self) -> Path | None:
        name = VOSK_MODELS[self.lang]
        folder = APP_DIR / "models"
        path = folder / name
        if (path / "am").exists() or (path / "conf").exists():
            return path
        folder.mkdir(exist_ok=True)
        url = f"https://alphacephei.com/vosk/models/{name}.zip"
        zpath = folder / f"{name}.zip"
        self.status.emit("Scarico il modello vocale (~45 MB, una volta sola)…", False)
        try:
            with urllib.request.urlopen(url, timeout=60) as resp, open(zpath, "wb") as f:
                total = int(resp.headers.get("Content-Length") or 0)
                done, last = 0, 0
                while True:
                    chunk = resp.read(1 << 16)
                    if not chunk:
                        break
                    f.write(chunk)
                    done += len(chunk)
                    if total and done * 100 // total >= last + 25:
                        last = done * 100 // total
                        self.status.emit(f"Modello vocale: {last}%", False)
            import zipfile
            with zipfile.ZipFile(zpath) as z:
                z.extractall(folder)
            zpath.unlink(missing_ok=True)
            return path if path.exists() else None
        except Exception as e:
            log(f"Download modello vocale: {e!r}")
            self.status.emit("Non riesco a scaricare il modello vocale: controlla la connessione.", True)
            try:
                zpath.unlink(missing_ok=True)
            except Exception:
                pass
            return None

    @staticmethod
    def vlog(msg: str):
        try:
            with (APP_DIR / "voice.log").open("a", encoding="utf-8") as f:
                f.write(f"[{dt.datetime.now():%H:%M:%S}] {msg}\n")
        except OSError:
            pass

    @staticmethod
    def _peak(data: bytes) -> int:
        from array import array
        a = array("h")
        a.frombytes(data[: len(data) // 2 * 2])
        return max((abs(v) for v in a), default=0)

    def _candidates(self, sd) -> list[tuple[int, str, int]]:
        """Microfoni da provare, in ordine: quello scelto in config, quello predefinito, poi gli altri."""
        devs, apis = sd.query_devices(), sd.query_hostapis()
        try:
            default_in = sd.default.device[0]
        except Exception:
            default_in = -1
        lines, out = [], []
        for i, d in enumerate(devs):
            if d["max_input_channels"] < 1:
                continue
            api = apis[d["hostapi"]]["name"]
            lines.append(f"  [{i}] {d['name']} · {api} · {int(d['default_samplerate'])} Hz"
                         + ("  (predefinito)" if i == default_in else ""))
            if "WDM-KS" in api:                               # driver di basso livello: rischia di bloccarsi
                continue
            score = (0 if self.want_device and self.want_device in d["name"].lower() else 1,
                     0 if i == default_in else 1, 0 if "MME" in api else 1 if "WASAPI" in api else 2)
            out.append((score, i, f"{d['name']} ({api})", int(d["default_samplerate"] or 16000)))
        self.devices_info = "\n".join(lines)
        self.vlog("Microfoni trovati:\n" + self.devices_info)
        return [(i, name, rate) for _, i, name, rate in sorted(out)]

    def _open_working(self, sd):
        """Apre il primo microfono che manda audio vero (non silenzio assoluto)."""
        silent = []
        for i, name, rate in self._candidates(sd)[:8]:
            for r in dict.fromkeys((rate, 16000, 48000, 44100)):
                try:
                    st = sd.RawInputStream(device=i, samplerate=r, blocksize=0, dtype="int16", channels=1)
                    st.start()
                    data, _ = st.read(int(r * 0.7))
                    st.stop()
                    st.close()
                    peak = self._peak(bytes(data))
                    self.vlog(f"Prova {name} @ {r} Hz → picco {peak}")
                    if peak > 0:
                        return i, name, r
                    silent.append(name)
                    break
                except Exception as e:
                    self.vlog(f"Prova {name} @ {r} Hz → errore {e!r}")
        return None, ", ".join(dict.fromkeys(silent)), 0

    def _run(self):
        try:
            if not self._ensure_packages():
                self.running = False
                return
            path = self._ensure_model()
            if not path:
                self.running = False
                return
            import queue

            import sounddevice as sd
            import vosk
            vosk.SetLogLevel(-1)
            model = vosk.Model(str(path))
            dev, name, rate = self._open_working(sd)
            if dev is None:
                self.status.emit(("I microfoni mandano solo silenzio" + (f" ({name})" if name else "") +
                                  ": controlla che non sia mutato e Impostazioni → Privacy → Microfono → "
                                  "«Consenti alle app desktop». Dettagli in voice.log.") if name else
                                 "Non trovo nessun microfono che funzioni (dettagli in voice.log).", True)
                self.running = False
                return
            self.device_name = name
            self.vlog(f"Uso {name} @ {rate} Hz")
            rec = vosk.KaldiRecognizer(model, rate)              # testo libero (domande all'AI, timer…)
            grec = None                                          # grammatica: «hey Homie» + comandi, molto più preciso
            if self.lang == "en":
                try:
                    grec = vosk.KaldiRecognizer(model, rate, json.dumps(voice_grammar(self.name)))
                except Exception as e:
                    self.vlog(f"Grammatica non disponibile: {e!r}")
            q: "queue.Queue[bytes]" = queue.Queue(maxsize=80)

            def cb(indata, frames, t, st):
                try:
                    q.put_nowait(bytes(indata))
                except queue.Full:
                    pass
            stream = sd.RawInputStream(device=dev, samplerate=rate, blocksize=int(rate * 0.2), dtype="int16",
                                       channels=1, callback=cb)
            last_partial, last_level, peaks = "", 0.0, []
            mute_free_until = 0.0
            bare_wake_t = 0.0                                    # «hey Homie» senza comando riconosciuto
            with stream:
                self.started.emit(name)
                while self.running:
                    try:
                        data = q.get(timeout=0.5)
                    except queue.Empty:
                        continue
                    pk = self._peak(data)
                    peaks.append(pk)
                    now = time.monotonic()
                    if now - last_level > 0.2:
                        last_level = now
                        self.level.emit(min(1.0, (max(peaks) / 6000) ** 0.5))
                        peaks = []
                    if grec is not None:
                        if grec.AcceptWaveform(data):
                            g = json.loads(grec.Result()).get("text", "").replace("[unk]", " ").split()
                            if g:
                                self.vlog(f"Grammatica: «{' '.join(g)}»")
                            woke, cmd = split_wake(g, self.name)
                            if woke:
                                if parse_voice_command(cmd)[0] not in ("ask", ""):
                                    mute_free_until = time.monotonic() + 1.2   # comando capito: salto il doppione
                                    self.heard.emit(cmd, True)
                                else:                                          # il resto lo legge il riconoscitore libero
                                    bare_wake_t = time.monotonic()
                                    self.heard.emit("", True)
                            elif g and parse_voice_command(" ".join(g))[0] not in ("ask", "", "stop"):
                                # comando senza «hey Homie» (es. detto subito dopo): vale solo se Homie sta ascoltando
                                mute_free_until = time.monotonic() + 1.2
                                self.heard.emit(" ".join(g), False)
                        else:
                            gp = json.loads(grec.PartialResult()).get("partial", "").replace("[unk]", " ").split()
                            if split_wake(gp, self.name)[0]:
                                self.partial.emit("", True)
                    if rec.AcceptWaveform(data):
                        text = json.loads(rec.Result()).get("text", "").strip()
                        last_partial = ""
                        if text:
                            self.vlog(f"Sentito: «{text}»")
                        if not text or text in FILLER_WORDS:
                            continue
                        if time.monotonic() < mute_free_until:
                            continue
                        if time.monotonic() - bare_wake_t < 1.5 and len(text.split()) <= 3 and not self.wake.match(text):
                            continue                                # era solo «hey Homie» storpiato
                        m = self.wake.match(text)
                        if grec is not None and m and not m.group("cmd").strip():
                            continue                                # solo «hey Homie»: ci ha già pensato la grammatica
                        self.heard.emit(m.group("cmd").strip() if m else text, bool(m))
                    else:
                        p = json.loads(rec.PartialResult()).get("partial", "").strip()
                        if p and p != last_partial:
                            last_partial = p
                            self.partial.emit(p, bool(self.wake.match(p)))
        except Exception as e:
            log("Comandi vocali: " + traceback.format_exc())
            self.vlog("ERRORE: " + traceback.format_exc())
            self.status.emit(f"Comandi vocali in errore: {e}", True)
        self.running = False


# ═══════════════════════════════ SALVATAGGIO ═══════════════════════════════
def load_save() -> tuple[dict, float]:
    stats = {"fullness": 80.0, "energy": 80.0, "happiness": 80.0}
    away = 0.0
    try:
        d = json.loads(SAVE_PATH.read_text(encoding="utf-8"))
        for k in stats:
            if k in d.get("stats", {}):
                stats[k] = float(d["stats"][k])
        away = max(0.0, (time.time() - float(d.get("saved_at", time.time()))) / 60)
        a = min(away, 24 * 60)  # mentre eri via: un po' di fame, tanto riposo
        stats["fullness"] -= a * 0.05
        stats["energy"] += a * 0.5
        stats["happiness"] -= a * 0.02
    except Exception:
        pass
    return {k: max(0.0, min(100.0, v)) for k, v in stats.items()}, away


def load_extra() -> dict:
    try:
        d = json.loads(SAVE_PATH.read_text(encoding="utf-8"))
        return {"reminders": [r for r in d.get("reminders", []) if "due" in r and "text" in r],
                "rps": list(d.get("rps", [0, 0]))[:2], "best": dict(d.get("best", {}))}
    except Exception:
        return {}


def fmt_minutes(m: float) -> str:
    if m < 60:
        return f"{int(m)} minuti"
    if m < 1440:
        return f"{int(m // 60)} ore"
    return f"{int(m // 1440)} giorni"


# ═══════════════════════════════ IL PET ═══════════════════════════════
class Pet(QWidget):
    TOP = 40  # spazio sopra lo sprite per cuori, zzz e note
    TURN = 0.14  # durata della giravolta quando cambia direzione (s)

    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                         Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)

        self.cfg = load_config()
        self.sprites = SpriteSet(self.cfg)
        self.resize(max(self.sprites.w, self.sprites.h) + 8, self.sprites.h + self.TOP)
        self.stats, self.away_min = load_save()
        self.greeted = False
        self.queued: list[str] = []

        self.state, self.frame, self.frame_acc = "fall", 0, 0.0
        self.state_t, self.state_dur = 0.0, 0.0
        self.facing_right = True
        self.vx, self.vy = random.uniform(-2, 2), 0.0
        r = QGuiApplication.primaryScreen().availableGeometry()
        self.px = float(r.left() + random.randint(r.width() // 5, r.width() * 4 // 5) - self.width() // 2)
        self.py = float(r.top())
        self.target_x: float | None = None
        self.next_decision = 0.0
        self.dance_until = self.last_flip = 0.0
        self.particles: list[dict] = []
        self.ground: dict | None = None       # None = barra delle applicazioni, altrimenti il bordo di una finestra
        self.platforms: list[dict] = []
        self.climb: str | None = None         # "left" / "right" mentre si arrampica sui bordi dello schermo
        self.climb_to = 0.0
        self.pending_climb: dict | None = None
        self.angle = self.spin = 0.0
        self.zoom_until = 0.0
        self.walls: list[dict] = []
        self.flying: dict | None = None
        self.tp: dict | None = None
        self.web: dict | None = None
        self.web_next = 0.0                  # catena di ragnatele: prossimo lancio in aria
        self.web_left = 0
        self.scale = 1.0
        self.web_overlay = WebOverlay()
        self.fx = FxOverlay()
        self.last_blast = 0.0
        self.anim = (1.0, 1.0, 0.0, 0.0)            # (scala x, scala y, spostamento y, inclinazione) a ogni frame
        self.sq = 1.0
        self.sq_v = 0.0
        self.bob = self.tilt = 0.0
        self.walk_phase = 0.0
        self.turn_t = 0.0
        self._face_shown = True
        self._face_from = True
        self.fps_count, self.fps_t, self.fps_now = 0, time.monotonic(), 0.0
        self._k = 1.0

        self.dragging = False
        self.press_global: QPoint | None = None
        self.drag_off = QPoint()
        self.drag_hist: list[tuple] = []
        self.hover_x: float | None = None
        self.hover_dir, self.hover_flips = 0, []
        self.follow = bool(self.cfg["follow_mouse"])

        self.ambient = ""              # "" | "music" | "video"
        self.amb_on, self.amb_until = False, 0.0
        self.in_ambient = False
        self.last_snack = self.last_media_quip = 0.0
        self.next_watch_quip = time.monotonic() + 300
        self.media = media_watch.MediaState()
        self.hidden_fs = False
        self.watcher = AmbientWatcher()
        self.watcher.enabled = bool(self.cfg.get("media_reactions", True))
        self.watcher.changed.connect(self.on_media)
        self.plat_watcher = PlatformWatcher()
        self.plat_watcher.changed.connect(self.on_platforms)
        self.voice = Voice()
        extra = load_extra()
        self.reminders: list[dict] = extra.get("reminders", [])
        self.rps = extra.get("rps", [0, 0])            # [tu, Bit]
        self.sfx = Sfx(bool(self.cfg.get("sounds", True)))
        self.activity: str | None = None     # "fetch" | "rain" | "chase" | "ride" | "train"
        self.act: dict = {}
        self.ball: Toy | None = None
        self.cookies: list[Toy] = []
        self.timeline: list[list] = []       # [scadenza, funzione, etichetta]
        self.hold_frame = False              # pose dell'allenamento: niente animazione automatica
        self.study: dict | None = None       # Pomodoro
        self.last_training = time.monotonic()
        self.last_fg: tuple[str, str] = ("", "")       # ultima finestra usata (non il pet)
        self.best: dict = extra.get("best", {})          # record dei minigiochi
        self.snow: "SnowOverlay | None" = None
        self.hide_rect: QRectF | None = None             # parte nascosta "dietro" una finestra (acchiappa-Homie)
        self.win_rects: list[tuple] = []
        self.listener: VoiceListener | None = None
        self.listen_until = 0.0                          # dopo «hey Homie» da solo: aspetto il comando
        self.speak_next = False                          # la prossima risposta va letta ad alta voce
        self.voice.culture = "it" if self.cfg.get("language", "").lower().startswith("ital") else "en"
        self.fg_changed_at = time.monotonic()
        self.last_look = time.monotonic()
        self.last_look_title = ""

        self.bubble = Bubble()
        self.menu: QMenu | None = None
        self.brain: Brain | None = None
        self.chat = ChatWindow(self)
        self.chat.sent.connect(self.on_user_message)
        self.chat.action.connect(self.on_chip)
        self.chat.settings_saved.connect(self.apply_settings)
        self._new_brain()

        self.click_timer = QTimer(self, singleShot=True, timeout=self.on_single_click)
        self.last_tick = time.monotonic()
        self.next_spont = self.last_tick + self._spont_interval()
        self.timer = QTimer(self, timeout=self.tick)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)   # niente scatti da 15,6 ms di Windows
        self.timer.start(self._frame_interval())
        self.minute_timer = QTimer(self, timeout=self.on_minute)
        self.minute_timer.start(60_000)
        self.remind_timer = QTimer(self, timeout=self.check_reminders)
        self.remind_timer.start(1000)
        self.top_timer = QTimer(self, timeout=self._ensure_topmost)
        self.top_timer.start(1000)
        self.study_timer = QTimer(self, timeout=self.study_tick)
        self.study_timer.start(1000)

        self._setup_tray()
        self.move(round(self.px), round(self.py))
        self.show()
        self._hotkey_down = False
        self.hotkey_timer = QTimer(self, timeout=self._poll_hotkey)
        self.hotkey_timer.start(60)
        self._refresh_voice_chip()
        if self.cfg.get("hey_homie"):
            QTimer.singleShot(3000, self._start_listener)

    # ─────────────── utilità ───────────────
    def _new_brain(self, test_after: bool = False):
        if self.brain:
            for sig in (self.brain.ready, self.brain.replied, self.brain.failed, self.brain.tested,
                        self.brain.progress):
                try:
                    sig.disconnect()
                except TypeError:
                    pass
        self.brain = Brain(self.cfg)
        self.brain.replied.connect(self.on_ai_reply)
        self.brain.failed.connect(self.on_ai_error)
        self.brain.tested.connect(self.on_ai_tested)
        self.brain.progress.connect(self.on_brain_progress)
        self.brain.ready.connect(lambda prov: self.on_brain_ready(prov, test_after))
        self.brain.start()
        self.chat.refresh_status()

    def _frame_interval(self) -> int:
        fps = float(self.cfg.get("fps") or 0)
        if fps <= 0:
            try:
                fps = QGuiApplication.primaryScreen().refreshRate() or 60.0
            except Exception:
                fps = 60.0
        fps = max(30.0, min(240.0, fps))
        return max(4, int(round(1000 / fps)))

    def _anim_step(self, now: float, dt_: float, k: float):
        """Movimento «secondario» a ogni frame: respiro, passo che molleggia, schiacciamento all'atterraggio,
        inclinazione in corsa e giravolta morbida quando cambia direzione. Rende tutto molto più fluido."""
        if not self.cfg.get("smooth_motion", True):
            self.anim = (1.0, 1.0, 0.0, 0.0)
            self._face_shown = self.facing_right
            return
        if self.facing_right != self._face_shown:
            if self.turn_t <= 0 and self.state not in ("dance", "drag", "fall", "fly"):
                self.turn_t = self.TURN
                self._face_from = self._face_shown
            self._face_shown = self.facing_right
        if self.turn_t > 0:
            self.turn_t = max(0.0, self.turn_t - dt_)
        st = self.state
        target = 1.0
        if st == "fall" and not self.spin and not self.dragging:
            target = 1.0 + min(0.16, abs(self.vy) * 0.010)          # si allunga in caduta/salto
        kk = min(k, 3.0)
        self.sq_v += ((target - self.sq) * 0.30 - self.sq_v * 0.32) * kk
        self.sq = max(0.6, min(1.4, self.sq + self.sq_v * kk))
        breathe = 0.0
        if st in ("idle", "think", "study", "talk", "popcorn"):
            breathe = 0.022 * math.sin(now * 2.4)
        elif st == "sleep":
            breathe = 0.035 * math.sin(now * 1.2)
        walking = st == "walk" and not self.climb
        zoom = now < self.zoom_until
        if walking:
            self.walk_phase += dt_ * (16.0 if zoom else 9.0)
        bob_t = -abs(math.sin(self.walk_phase)) * (3.0 if zoom else 2.2) if walking else 0.0
        tilt_t = (math.sin(self.walk_phase) * 3.0 if walking and not zoom else 0.0)
        if walking and zoom:
            tilt_t = 8.0 if self.facing_right else -8.0              # si sporge in avanti quando sfreccia
        if st == "dance":
            tilt_t = math.sin(now * 7.0) * 6.0
            bob_t = -abs(math.sin(now * 7.0)) * 3.0
        elif self.ambient == "music" and st in ("idle", "think", "talk", "study"):
            bob_t += -abs(math.sin(now * 4.4)) * 1.6               # anche quando fa altro, va a tempo
        a = min(1.0, 0.25 * kk)
        self.bob += (bob_t - self.bob) * a
        self.tilt += (tilt_t - self.tilt) * a
        sy = self.sq + breathe
        sx = 1.0 / max(0.5, sy) ** 0.5                                # conserva il "volume"
        self.anim = (sx, sy, self.bob, self.tilt)

    def _squash(self, amount: float):
        """Schiacciamento elastico (amount > 0 = schiaccia, < 0 = allunga)."""
        self.sq = max(0.62, min(1.3, 1.0 - amount))
        self.sq_v = 0.0

    def _spont_interval(self) -> float:
        m = self.cfg["ai"]["spontaneous_minutes"]
        return math.inf if not m or m <= 0 else m * 60 * random.uniform(0.7, 1.3)

    def _screen(self) -> QRect:
        c = QPoint(round(self.px + self.width() / 2), round(self.py + self.height() / 2))
        s = QGuiApplication.screenAt(c) or QGuiApplication.primaryScreen()
        return s.availableGeometry()

    def _floor(self, r: QRect) -> float:
        return r.top() + r.height() - self.height() + self.sprites.foot + int(self.cfg["floor_offset"])

    def _bounds(self, r: QRect) -> tuple[float, float]:
        return r.left(), r.left() + r.width() - self.width()

    def _pm(self) -> QPixmap:
        return self.sprites.get(self.state, self.frame, self.facing_right)

    def set_state(self, s: str, dur: float = 0.0):
        if s != self.state:
            self.state, self.frame, self.frame_acc = s, 0, 0.0
        self.state_t, self.state_dur = 0.0, dur

    def say(self, text: str, secs: float | None = None, instant: bool = False):
        text = text.replace("{name}", self.cfg["name"])
        self.bubble.say(text, secs, instant)
        self._place_bubble()

    def say_line(self, key: str, chance: float = 1.0):
        if random.random() < chance:
            self.say(random.choice(LINES[key]))

    def _place_bubble(self):
        top = self.py + self.height() - self._pm().deviceIndependentSize().height() + 2
        self.bubble.place(self.px + self.width() / 2, top, self._screen())

    def spawn(self, ch: str, n: int = 1, color=PINK, size: int = 12, bottom: bool = False):
        y0 = self.height() - 4 if bottom else self.height() - self._pm().deviceIndependentSize().height() + 12
        for _ in range(n):
            self.particles.append(dict(ch=ch, color=QColor(color), size=size,
                                       x=self.width() / 2 + random.uniform(-self.width() / 4, self.width() / 4) - 6,
                                       y=y0 + random.uniform(-4, 6), vx=random.uniform(-0.3, 0.3),
                                       vy=random.uniform(-0.9, -0.5), life=1.4, max=1.4))

    def context(self) -> str:
        now = dt.datetime.now()
        s = self.stats
        c = (f"{WEEKDAYS[now.weekday()]} {now:%H:%M}; your stats: fullness {s['fullness']:.0f}/100, "
             f"energy {s['energy']:.0f}/100, happiness {s['happiness']:.0f}/100")
        if self.cfg["ai"]["see_active_window"]:
            t = active_window_title()
            if t and not t.startswith("Chat con"):
                c += f'; the user has the window "{t[:120]}" in front'
        return c

    # ─────────────── ciclo principale (~60 fps) ───────────────
    def tick(self):
        now = time.monotonic()
        dt_ = min(now - self.last_tick, 0.1)
        self.last_tick = now
        k = dt_ * 60
        self._k = k                       # per gli eventi casuali "a frame": stessa frequenza a 60 o 144 FPS
        r = self._screen()
        floor = self._floor(r)
        left, right = self._bounds(r)
        self.state_t += dt_
        cur = QCursor.pos()
        foot = self.sprites.foot

        if self.dragging:
            self.px, self.py = cur.x() - self.drag_off.x(), cur.y() - self.drag_off.y()
            self.drag_hist = [h for h in self.drag_hist if now - h[0] < 0.12] + [(now, cur.x(), cur.y())]
        elif self.activity == "whack":
            self._whack_step(now, dt_)
        elif self.activity == "ride":
            self._ride_step(now, k, cur)
        elif self.tp:
            self._tp_step(dt_)
        elif self.web:
            self._web_step(k, r)
        elif self.flying:
            self._fly_step(now, k, r)
        elif self.climb:
            self._climb_step(k, r)
        elif self.state == "fall":
            if self.web_left > 0 and now >= self.web_next:
                self.web_left -= 1
                self.web_next = 0.0
                if self.web_swing(chain=self.web_left, from_air=True):
                    return
            prev_feet = self.py + self.height() - foot
            self.vy += self.cfg["gravity"] * k
            self.px += self.vx * k
            self.py += self.vy * k
            if self.spin:
                self.angle = (self.angle + self.spin * k) % 360
            if self.px < left:
                self.px, self.vx = left, abs(self.vx) * 0.6
            elif self.px > right:
                self.px, self.vx = right, -abs(self.vx) * 0.6
            if self.py < r.top() - self.TOP:
                self.py, self.vy = r.top() - self.TOP, abs(self.vy) * 0.5
            if abs(self.vx) > 0.5:
                self.facing_right = self.vx > 0
            feet = self.py + self.height() - foot
            cx = self.px + self.width() / 2
            plat = None
            if self.vy > 0:
                for pl in self.platforms:
                    if pl["l"] <= cx <= pl["r"] and prev_feet <= pl["y"] + 2 and feet >= pl["y"]:
                        plat = pl
                        break
            if plat:
                self.py = plat["y"] - self.height() + foot
                if self.vy > 6:
                    self.sfx.play("boing")
                self._land(now, plat)
            elif self.py >= floor:
                self.py = floor
                if self.vy > 9:
                    self.sfx.play("boing")
                if self.vy > 7 and not self.spin:
                    self._squash(min(0.32, self.vy * 0.02))
                    if self.vy > 22:
                        self.say_line("thrown", 0.6)
                        self.spawn("✦", 3, AMBER)
                    self.vy, self.vx = -self.vy * 0.45, self.vx * 0.7
                else:
                    self._land(now, None)
        elif self.ground is not None:
            g = self._find_ground()
            if g is None:                      # la finestra si è chiusa/spostata: giù!
                self._start_fall()
            else:
                self.ground = g
                self.py = g["y"] - self.height() + foot
                half = self.width() / 2
                self._ground_behaviour(now, dt_, k, cur, max(left, g["l"] - half - 25), min(right, g["r"] - half + 25))
                cx = self.px + half
                if not self.dragging and self.state != "fall" and not (g["l"] - 4 <= cx <= g["r"] + 4):
                    self._start_fall()            # è uscito dal bordo
        elif self.py < floor - 2:  # il pavimento è sparito (es. barra spostata): cade
            self._start_fall()
        else:
            self.py = floor
            self._ground_behaviour(now, dt_, k, cur, left, right)

        self._activities_tick(now, k, r, cur)
        self._anim_step(now, dt_, k)
        self.fps_count += 1
        if now - self.fps_t >= 1.0:
            self.fps_now = self.fps_count / (now - self.fps_t)
            self.fps_count, self.fps_t = 0, now

        # animazione
        frames = self.sprites.right[self.state]
        ms = max(30, self.cfg["frame_ms"].get(self.state, 150))
        if self.state == "walk" and (now < self.zoom_until or self.climb):
            ms = max(30, ms // (3 if now < self.zoom_until else 1))
        if self.hold_frame and self.state in ("box", "stretch"):
            self.frame_acc = 0.0
            self.frame %= len(frames)
        else:
            self.frame_acc += dt_ * 1000
            while self.frame_acc >= ms:
                self.frame_acc -= ms
                self.frame = (self.frame + 1) % len(frames)

        for p in self.particles:
            p["x"] += p["vx"] * k
            p["y"] += p["vy"] * k
            p["life"] -= dt_
        self.particles = [p for p in self.particles if p["life"] > 0]

        if now >= self.next_spont:
            self.next_spont = now + self._spont_interval()
            if self.brain.provider and self.state != "sleep" and not self.dragging and self.isVisible():
                self.brain.ask(SPONTANEOUS, self.context())

        self.move(round(self.px), round(self.py))
        if self.bubble.isVisible():
            self._place_bubble()
        self.update()

    # ── movimenti pazzi ──
    def _start_fall(self, vx: float = 0.0, vy: float = 0.0):
        if vy < -6 and self.state not in ("fall", "drag"):
            self._squash(0.14)                       # carica il salto: prima si abbassa…
        self.ground = None
        self.climb = None
        self.flying = None
        self.vx, self.vy = vx, vy
        self.set_state("fall")

    def _land(self, now: float, plat: dict | None):
        if self.vy > 3:
            self._squash(min(0.3, self.vy * 0.022))
        self.vx = self.vy = 0.0
        if self.spin:
            self.spin = 0.0
            self.angle = 0.0
            self.say_line("land", 0.35)
        self.ground = plat
        self.set_state("think" if self.brain.busy else "idle", 60 if self.brain.busy else 0)
        self.next_decision = now + random.uniform(0.8, 2.5)

    def _find_ground(self) -> dict | None:
        cx = self.px + self.width() / 2
        g = self.ground
        best = None
        for pl in self.platforms:
            if pl["h"] == g["h"] and pl["l"] - 30 <= cx <= pl["r"] + 30 and abs(pl["y"] - g["y"]) < 90:
                if best is None or abs(pl["y"] - g["y"]) < abs(best["y"] - g["y"]):
                    best = pl
        return best

    def on_platforms(self, raw):
        plats_raw, rects_raw = raw if isinstance(raw, tuple) else (raw, [])
        scr = QGuiApplication.primaryScreen()
        dpr = scr.devicePixelRatio() or 1.0
        geo = scr.geometry()
        floor_y = self._floor(scr.availableGeometry()) + self.height() - self.sprites.foot
        out = []
        for h, l, r_, y in plats_raw:
            L, R_, Y = l / dpr, r_ / dpr, y / dpr
            if Y - self.sprites.h < geo.top() - self.TOP or Y > floor_y - 40:   # niente spazio o troppo in basso
                continue
            L, R_ = max(L, geo.left()), min(R_, geo.right())
            if R_ - L >= 70:
                out.append({"h": h, "l": L, "r": R_, "y": Y})
        self.platforms = out
        walls = []
        for h, l, t, r_, b in rects_raw:                  # lati delle finestre che arrivano fin quasi alla barra
            L, T, R_, B = l / dpr, t / dpr, r_ / dpr, b / dpr
            if B < floor_y - 160 or B - T < 220 or T < geo.top() + 120:
                continue
            if L > geo.left() + 60:
                walls.append({"x": L, "side": "right", "top": T, "h": h})   # Bit a sinistra della finestra
            if R_ < geo.right() - 60:
                walls.append({"x": R_, "side": "left", "top": T, "h": h})   # Bit a destra della finestra
        self.walls = walls
        self.win_rects = [(l / dpr, t / dpr, r_ / dpr, b / dpr) for h, l, t, r_, b in rects_raw
                          if (r_ - l) / dpr > 220 and (b - t) / dpr > 160]

    def jump_to_platform(self, pl: dict, spin: bool = False, tx: float | None = None) -> bool:
        g = self.cfg["gravity"]
        cx = self.px + self.width() / 2
        feet = self.py + self.height() - self.sprites.foot
        if tx is None:
            tx = random.uniform(pl["l"] + 25, max(pl["l"] + 26, pl["r"] - 25))
        else:
            tx = max(pl["l"] + 15, min(max(pl["l"] + 16, pl["r"] - 15), tx))
        up = feet - pl["y"]                           # >0 se la finestra è più in alto
        apex = max(up, 0) + 60
        vy0 = -math.sqrt(2 * g * apex)
        if vy0 < -36:                                 # troppo in alto anche per Bit
            return False
        t = -vy0 / g + math.sqrt(max(0.0, 2 * (apex - up) / g))
        vx = (tx - cx) / max(t, 1)
        if abs(vx) > 32:
            return False
        self.target_x = None
        self.py -= 2
        self.spin = (random.choice((-1, 1)) * 360 / t) if spin else 0.0
        self._start_fall(vx, vy0)
        return True

    def backflip(self):
        if self.dragging or self.state in ("fall", "drag"):
            return
        self.target_x = None
        self.py -= 2
        self.spin = (-12 if self.facing_right else 12)
        self._start_fall(random.uniform(-2, 2), -14)
        self.sfx.play("whoosh")
        self.say_line("flip", 0.4)

    def zoomies(self):
        if self.state in ("fall", "drag", "sleep") or self.climb:
            return
        self.zoom_until = time.monotonic() + random.uniform(2.0, 3.5)
        self._pick_zoom_target()
        self.set_state("walk")
        self.sfx.play("whoosh")
        self.say_line("zoom", 0.5)

    def _pick_zoom_target(self):
        r = self._screen()
        if self.ground:
            lo, hi = self.ground["l"] - self.width() / 2 + 5, self.ground["r"] - self.width() / 2 - 5
        else:
            lo, hi = self._bounds(r)
        self.target_x = hi if self.px < (lo + hi) / 2 else lo

    def start_climb(self, wall: dict | None = None):
        if self.ground is not None or self.state in ("fall", "drag", "sleep") or self.climb or self.flying:
            if self.ground is not None and self.state not in ("fall", "drag", "sleep"):
                self.target_x = None          # sulle finestre: prima scende, poi ci riprova
            return
        r = self._screen()
        left, right = self._bounds(r)
        if wall is None and self.walls and random.random() < 0.65:
            wall = min(self.walls, key=lambda w: abs(w["x"] - (self.px + self.width() / 2)))
        if wall is None:
            side = "left" if self.px - left < right - self.px else "right"
            wall = {"x": r.left() if side == "left" else r.left() + r.width(), "side": side, "top": None, "h": None}
        W, w = self.width(), self.sprites.w
        tx = wall["x"] - (W - w) / 2 if wall["side"] == "left" else wall["x"] - (W + w) / 2
        self.pending_climb = wall
        self.target_x = max(left, min(right, tx))
        self.set_state("walk")

    def _begin_climb(self, wall: dict):
        r = self._screen()
        self.pending_climb = None
        self.climb = dict(wall)
        self.angle = 90.0 if wall["side"] == "left" else -90.0
        self.facing_right = wall["side"] == "right"
        self.climb_to = r.top() + random.uniform(0.12, 0.55) * r.height()
        self.set_state("walk")
        self.say_line("climb", 0.4)

    def _climb_step(self, k: float, r: QRect):
        W, h, w, foot = self.width(), self.sprites.h, self.sprites.w, self.sprites.foot
        c = self.climb
        if c["side"] == "left":
            self.px = c["x"] - W / 2 + h / 2 - foot
        else:
            self.px = c["x"] - W / 2 - h / 2 + foot
        self.py -= 2.4 * k
        center_y = self.py + self.height() - h / 2
        if c["top"] is not None:                       # lato di una finestra: in cima ci sale sopra
            if center_y <= c["top"] + w / 2:
                cx = c["x"] + (-40 if c["side"] == "left" else 40)
                plat = next((p for p in self.platforms if p["h"] == c["h"] and p["l"] <= cx <= p["r"]), None)
                self.climb = None
                self.angle = 0.0
                if plat:
                    self.px = cx - W / 2
                    self.py = plat["y"] - self.height() + foot
                    self._land(time.monotonic(), plat)
                    self.say_line("land", 0.4)
                else:
                    self.spin = 10.0 if c["side"] == "left" else -10.0
                    self._start_fall((5 if c["side"] == "left" else -5), -7)
            return
        if self.py <= self.climb_to:                   # bordo dello schermo: salto giù con capriola
            side = c["side"]
            self.climb = None
            self.spin = 10.0 if side == "left" else -10.0
            self._start_fall((6 if side == "left" else -6) * random.uniform(0.7, 1.3), -7)

    # ── volo ──
    def fly(self, target: tuple | None = None):
        if self.dragging or self.state == "sleep" or self.climb or self.web or self.tp:
            return
        r = self._screen()
        left, right = self._bounds(r)
        plat = random.choice(self.platforms) if self.platforms and random.random() < 0.6 else None
        if target:
            tx, ty, plat = target
        elif plat:
            tx, ty = random.uniform(plat["l"] + 25, max(plat["l"] + 26, plat["r"] - 25)), plat["y"]
        else:
            tx = random.uniform(left + self.width() / 2, right + self.width() / 2)
            ty = r.top() + random.uniform(0.2, 0.6) * r.height()
        self.target_x = None
        self.ground = None
        self.flying = {"tx": tx, "ty": ty, "plat": plat, "until": time.monotonic() + 9, "t": 0.0, "home": not plat}
        self.vx, self.vy = 0.0, -4.0
        self.angle = self.spin = 0.0
        self.set_state("fly")
        self.sfx.play("whoosh")
        self.say_line("fly", 0.45)

    def _fly_step(self, now: float, k: float, r: QRect):
        f = self.flying
        f["t"] += k / 60
        cx = self.px + self.width() / 2
        feet = self.py + self.height() - self.sprites.foot
        dx, dy = f["tx"] - cx, f["ty"] - feet
        dist = math.hypot(dx, dy)
        speed = min(7.0, 1.5 + dist / 25)
        dvx, dvy = (dx / dist * speed, dy / dist * speed) if dist > 1 else (0.0, 0.0)
        self.vx += (dvx - self.vx) * min(1.0, 0.07 * k)
        self.vy += (dvy - self.vy) * min(1.0, 0.07 * k)
        self.px += self.vx * k
        self.py += (self.vy + math.sin(f["t"] * 7) * 0.7) * k
        left, right = self._bounds(r)
        self.px = max(left, min(right, self.px))
        self.py = max(r.top() - self.TOP, self.py)
        if abs(self.vx) > 0.6:
            self.facing_right = self.vx > 0
        self.angle = max(-15.0, min(15.0, self.vx * 2.5))       # si inclina nella direzione del volo
        if random.random() < 0.45 * self._k:
            self.spawn(random.choice(("·", "•", "✦")), 1, random.choice((QColor(120, 228, 255), QColor(176, 110, 255),
                                                                       QColor(255, 255, 255))), 9, bottom=True)
            self.particles[-1]["vy"] = random.uniform(0.6, 1.2)          # la scia scende
        if dist < 14 or now > f["until"]:
            self.angle = 0.0
            if f["plat"]:
                plat = next((p for p in self.platforms if p["h"] == f["plat"]["h"]
                             and p["l"] <= self.px + self.width() / 2 <= p["r"]), None)
                self.flying = None
                if plat:
                    self.py = plat["y"] - self.height() + self.sprites.foot
                    self._land(now, plat)
                else:
                    self._start_fall()
            elif f["home"]:                                   # dopo il giro in aria torna giù planando
                f.update(tx=random.uniform(left, right) + self.width() / 2,
                         ty=self._floor(r) + self.height() - self.sprites.foot, home=False, until=now + 8)
            else:
                self.flying = None
                self.py = self._floor(r)
                self._land(now, None)

    # ── teletrasporto ──
    def teleport(self):
        if self.dragging or self.state == "sleep" or self.tp:
            return
        r = self._screen()
        left, right = self._bounds(r)
        plat = random.choice(self.platforms) if self.platforms and random.random() < 0.6 else None
        if plat:
            dx = random.uniform(plat["l"] + 20, max(plat["l"] + 21, plat["r"] - 20)) - self.width() / 2
            dy = plat["y"] - self.height() + self.sprites.foot
        else:
            dx, dy = random.uniform(left, right), self._floor(r)
        self.climb = self.flying = self.web = None
        self.web_overlay.hide()
        self.angle = self.spin = 0.0
        self.tp = {"phase": "out", "t": 0.0, "dest": (dx, dy, plat)}
        self.spawn("✦", 4, VIOLET, 12)
        self.sfx.play("pop")
        self.say_line("teleport", 0.5)

    def _tp_step(self, dt_: float):
        tp = self.tp
        tp["t"] += dt_
        dur = 0.32
        if tp["phase"] == "out":
            self.scale = max(0.0, 1 - tp["t"] / dur)
            if tp["t"] >= dur:
                self.px, self.py, plat = tp["dest"]
                self.ground = plat
                tp.update(phase="in", t=0.0)
                self.spawn("✦", 5, VIOLET, 13)
                self.bubble.hide()
        else:
            self.scale = min(1.0, tp["t"] / dur)
            if tp["t"] >= dur:
                self.scale = 1.0
                plat = tp["dest"][2]
                self.tp = None
                self.vx = self.vy = 0.0
                self._land(time.monotonic(), plat)
                self.set_state("happy", 0.8)

    # ── ragnatele alla Spider-Man ──
    def web_swing(self, chain: int | None = None, from_air: bool = False) -> bool:
        if self.dragging or self.state == "sleep" or self.climb or self.flying or self.tp or self.web:
            return False
        r = self._screen()
        W, h = self.width(), self.sprites.h
        cx, cy = self.px + W / 2, self.py + self.height() - h / 2
        mid = r.left() + r.width() / 2
        d = (1 if self.vx > 0 else -1) if from_air and abs(self.vx) > 1 else (1 if cx < mid else -1)
        cands = [p for p in self.platforms if p["y"] < cy - 160 and
                 p["l"] - 20 <= cx + d * 260 <= p["r"] + 20]
        if cands and random.random() < 0.7:
            p = random.choice(cands)
            ax = max(p["l"] + 5, min(p["r"] - 5, cx + d * random.uniform(160, 340)))
            ay = p["y"]
        else:
            ax = max(r.left() + 30, min(r.left() + r.width() - 30, cx + d * random.uniform(180, 380)))
            ay = r.top() + 2
        floor_cy = self._floor(r) + self.height() - h / 2 - 12
        L = min(math.hypot(ax - cx, ay - cy), floor_cy - ay)  # la corda non deve farlo strisciare per terra
        if L < 140:
            return False
        th = math.atan2(cx - ax, cy - ay)                 # angolo dalla verticale
        om = (self.vx * math.cos(th) - self.vy * math.sin(th)) / L if from_air else d * 0.014
        rel = max(0.25, min(0.6, 0.8 * abs(th)))
        self.web = {"ax": ax, "ay": ay, "L": L, "th": th, "om": om, "d": d, "t": 0.0, "rel": rel}
        self.web_left = (random.randint(1, 3) if chain is None else chain)
        self.ground = None
        self.target_x = None
        self.spin = 0.0
        self.set_state("drag")
        self.web_overlay.show()
        self.web_overlay.raise_()
        self.sfx.play("thwip")
        if not from_air:
            self.say_line("web", 0.5)
        return True

    def _web_step(self, k: float, r: QRect):
        w = self.web
        g = self.cfg["gravity"]
        w["t"] += k / 60
        w["om"] += -(g / w["L"]) * math.sin(w["th"]) * k
        w["om"] *= 0.999
        w["th"] += w["om"] * k
        W, h = self.width(), self.sprites.h
        cx = w["ax"] + w["L"] * math.sin(w["th"])
        cy = w["ay"] + w["L"] * math.cos(w["th"])
        self.px, self.py = cx - W / 2, cy - self.height() + h / 2
        self.angle = -math.degrees(w["th"])
        self.facing_right = w["om"] > 0
        hand = (cx - math.sin(w["th"]) * (h / 2 - 8), cy - math.cos(w["th"]) * (h / 2 - 8))
        self.web_overlay.set_line((w["ax"], w["ay"]), hand)
        left, right = self._bounds(r)
        going = w["om"] * w["d"] > 0
        if (going and w["th"] * w["d"] > w["rel"]) or w["t"] > 4 or not (left - 40 <= self.px <= right + 40):
            vx = w["L"] * w["om"] * math.cos(w["th"])
            vy = -w["L"] * w["om"] * math.sin(w["th"])
            self.web = None
            self.web_overlay.hide()
            self.angle = 0.0
            self.spin = 9.0 * (1 if vx > 0 else -1)
            self.web_next = time.monotonic() + 0.3
            self._start_fall(max(-22.0, min(22.0, vx)), max(-22.0, min(10.0, vy)))

    def _ensure_topmost(self):
        """Alcune app (schermo intero, Claude, giochi) si mettono sopra a tutto: Bit si rimette davanti."""
        if sys.platform != "win32" or self.dragging:
            return
        try:
            import ctypes
            import ctypes.wintypes as wt
            u = ctypes.windll.user32
            u.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                       ctypes.c_int, wt.UINT]
            for w in [self, self.bubble, self.web_overlay, self.fx] + ([self.ball] if self.ball else []) + self.cookies:
                if w.isVisible():
                    u.SetWindowPos(int(w.winId()), wt.HWND(-1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
        except Exception:
            pass

    def _ground_behaviour(self, now, dt_, k, cur, left, right):
        cx = self.px + self.width() / 2
        timed_done = self.state in ("happy", "eat", "talk") and (
            not self.state_dur or self.state_t >= self.state_dur) and now >= self.dance_until
        if self.activity and self._activity_ground(now, dt_, k, cur, left, right):
            return
        focus = bool(self.study and self.study["phase"] == "focus")
        if focus and (self.state in ("idle", "walk", "dance", "popcorn", "study") or timed_done):
            if self.state != "study":
                self.set_state("study")
            self.target_x = None
            if abs(cur.x() - cx) > 20 and random.random() < dt_ * 0.3:
                self.facing_right = cur.x() > cx
            if random.random() < dt_ * 0.15:
                self.spawn(random.choice(("✎", "💡", "?")), 1, MINT, 10)
            return
        if self.state == "study" and not focus:
            self.set_state("idle")
        if (self.ambient and self._ambient_active(now) and not self.brain.busy
                and (self.state in ("idle", "walk", "dance", "popcorn") or timed_done)):
            self._ambient_behaviour(now)
            return
        if self.follow and self.state in ("idle", "walk"):
            rad = self.cfg["follow_radius"]
            near = rad <= 0 or math.hypot(cur.x() - cx, cur.y() - (self.py + self.height() / 2)) <= rad
            tx = max(left, min(right, cur.x() - self.width() / 2))
            if near and abs(tx - self.px) > 25:
                self.target_x = tx
                if self.state != "walk":
                    self.set_state("walk")

        if self.state == "walk":
            if self.target_x is None:
                self.set_state("idle")
                return
            dx = self.target_x - self.px
            zoom = now < self.zoom_until
            step = self.cfg["walk_speed"] * (4.5 if zoom else 1.8 if self.follow else 1.0) * k
            if zoom and random.random() < 0.25 * self._k:
                self.spawn("💨", 1, MUTED, 10)
            if abs(dx) <= step:
                self.px, self.target_x = self.target_x, None
                if self.pending_climb:
                    self._begin_climb(self.pending_climb)
                    return
                if zoom:
                    self._pick_zoom_target()
                    return
                self.set_state("idle")
                self.next_decision = now + random.uniform(1.5, 5)
            else:
                self.px += math.copysign(step, dx)
                self.facing_right = dx > 0
            self.px = max(left, min(right, self.px))
        elif self.state == "idle":
            if abs(cur.x() - cx) > 20:  # guarda verso il cursore
                self.facing_right = cur.x() > cx
            if now >= self.next_decision:
                self.decide(now)
        elif self.state == "sleep":
            if random.random() < dt_ * 0.8:
                self.spawn("z", 1, QColor(140, 160, 255), random.choice((9, 11, 13)))
        elif self.state == "think":
            if abs(cur.x() - cx) > 20:
                self.facing_right = cur.x() > cx
            if not self.brain.busy or self.state_t > 120:
                self.set_state("idle")
        else:  # happy / eat / talk: stati a tempo
            if self.state in ("happy", "dance") and now < self.dance_until and now - self.last_flip > 0.3:
                self.last_flip = now
                self.facing_right = not self.facing_right
                self.spawn(random.choice("♪♫"), 1, VIOLET)
            if self.state_dur and self.state_t >= self.state_dur:
                self.set_state("idle")
                self.next_decision = now + random.uniform(1, 4)

    def _amb_phase(self, on: bool):
        """Musica/video: alterna periodi in cui balla o mangia pop corn a periodi in cui fa quello che vuole."""
        now = time.monotonic()
        self.amb_on = on
        if on:
            lo, hi = self.cfg.get("media_vibe_secs", [15, 40])
        else:
            lo, hi = self.cfg.get("media_free_secs", [25, 70])
        self.amb_until = now + random.uniform(float(lo), float(hi))

    def _ambient_active(self, now: float) -> bool:
        if now >= getattr(self, "amb_until", 0.0):
            self._amb_phase(not getattr(self, "amb_on", False))
            if not self.amb_on and self.state in ("dance", "popcorn") and not self.dragging:
                self.set_state("idle")                         # pausa: torna a fare le sue cose
                self.next_decision = now + random.uniform(0.3, 1.5)
                self.in_ambient = False
        return self.amb_on

    def _ambient_behaviour(self, now: float):
        """Balla con la musica o sgranocchia pop corn coi video."""
        self.in_ambient = True
        self.target_x = None
        if self.ambient == "music":
            if self.state != "dance":
                self.set_state("dance")
            if now - self.last_flip > 1.1 + random.random() * 1.4:
                self.last_flip = now
                self.facing_right = not self.facing_right
            if random.random() < 0.03 * self._k:
                self.spawn(random.choice(("♪", "♫", "🎵")), 1, random.choice((VIOLET, PINK, MINT)))
            if random.random() < 0.0015 * self._k:   # ogni tanto un saltello a tempo
                self.vy = -8.0
                self.py -= 2
                self.set_state("fall")
        else:
            if self.state != "popcorn":
                self.set_state("popcorn")
            r = self._screen()
            self.facing_right = self.px + self.width() / 2 < r.left() + r.width() / 2  # guarda lo schermo
            if now - self.last_snack > 2.5 + random.random() * 2.5:
                self.last_snack = now
                self.spawn("🍿", 1, AMBER, 11)
                if random.random() < 0.35:
                    self.sfx.play("crunch")
                self.stats["fullness"] = min(100.0, self.stats["fullness"] + 0.4)
            if now >= self.next_watch_quip:
                self.next_watch_quip = now + random.uniform(240, 480)
                self.say(random.choice(LINES["video"]), 4)

    def on_media(self, st: "media_watch.MediaState"):
        prev, self.media = self.media, st
        if st.fg_exe and (st.fg_exe, st.fg_title) != self.last_fg:
            self.last_fg = (st.fg_exe, st.fg_title)
            self.fg_changed_at = time.monotonic()
        if self.cfg.get("hide_fullscreen", True):
            if st.fullscreen and self.isVisible() and not self.dragging:
                self.hidden_fs = True
                self.hide()
                self.bubble.hide()
            elif not st.fullscreen and self.hidden_fs:
                self.hidden_fs = False
                self.show()
        kind = st.kind or ""
        if self.study and self.study["phase"] == "focus":     # in studio niente battute su video/musica:
            self._check_distraction()                          # solo il controllo delle distrazioni
            self.ambient = kind
            return
        if kind == self.ambient and st.title == prev.title:
            return
        new_kind = kind != self.ambient
        self.ambient = kind
        if kind and new_kind:
            self._amb_phase(True)
        if not kind:
            if self.in_ambient:
                self.in_ambient = False
                if self.state in ("dance", "popcorn") and not self.dragging:
                    self.set_state("idle")
                    self.next_decision = time.monotonic() + random.uniform(0.5, 2)
                    self.say_line("media_end", 0.35)
            return
        if self.state == "sleep" and kind == "music":
            self.wake(grumpy=False)
            self.say("Chi ha messo la musica? Ok, mi sveglio 🎧")
            return
        now = time.monotonic()
        if now - self.last_media_quip < 40 or self.hidden_fs:
            return
        self.last_media_quip = now
        if self.cfg["ai"].get("media_ai_comments") and self.brain.provider and not self.brain.busy and st.title:
            if kind == "music":
                ev = f"l'utente ha messo «{st.title}»" + (f" di {st.artist}" if st.artist else "") + f" su {st.source}"
                self.brain.ask(f"(Evento: {ev}. Commentalo in una frase mentre balli.)", self.context())
            else:
                self.brain.ask(f"(Evento: l'utente sta guardando «{st.title}» su {st.source}. "
                               "Fai una battuta mentre mangi pop corn.)", self.context())
            return
        if kind == "music":
            if st.artist and st.title and random.random() < 0.6:
                self.say(random.choice(LINES["music_song"]).format(artist=st.artist, title=st.title), 4)
            else:
                self.say(random.choice(LINES["music"]), 3.5)
        else:
            site = LINES["video_site"].get(st.source)
            self.say(random.choice(site if site and random.random() < 0.7 else LINES["video"]), 4)

    def decide(self, now: float):
        self.next_decision = now + random.uniform(2.0, 6.0)
        s = self.stats
        hour = dt.datetime.now().hour
        night = hour >= 23 or hour < 7
        if s["energy"] < 15 or (night and random.random() < 0.15) or (s["energy"] < 60 and random.random() < 0.01):
            self.go_sleep()
            return
        if self.follow:
            return
        c = max(0.0, min(1.0, float(self.cfg.get("craziness", 0.8))))
        others = [p for p in self.platforms if not (self.ground and p["h"] == self.ground["h"])]
        moves = {"walk": 0.30, "hop": 0.04, "idle": 0.10,
                 "platform": 0.20 * c if others else 0.0,
                 "down": 0.08 * c if self.ground else 0.0,
                 "zoom": 0.06 * c, "flip": 0.05 * c,
                 "climb": 0.07 * c if self.ground is None else 0.0,
                 "fly": 0.08 * c, "teleport": 0.06 * c, "web": 0.10 * c,
                 "chase": 0.03 * c if self.cfg.get("cursor_chaos", True) else 0.0,
                 "ride": 0.02 * c if self.cfg.get("cursor_chaos", True) else 0.0,
                 "box": 0.14, "stretch": 0.02,
                 "blast": 0.025 * c if self.cfg.get("cursor_chaos", True) else 0.0}
        move = random.choices(list(moves), weights=list(moves.values()))[0]
        if move == "platform":
            for pl in random.sample(others, min(4, len(others))):
                if self.jump_to_platform(pl, spin=random.random() < 0.35 * c):
                    return
            move = "walk"
        if move == "down":
            self.target_x = (self.ground["l"] - self.width() / 2 - 40) if random.random() < 0.5 else \
                (self.ground["r"] - self.width() / 2 + 40)
            self.set_state("walk")
        elif move == "walk":
            if self.ground:
                lo, hi = self.ground["l"] - self.width() / 2 + 5, self.ground["r"] - self.width() / 2 - 5
                self.target_x = random.uniform(lo, max(lo + 1, hi))
            else:
                left, right = self._bounds(self._screen())
                self.target_x = max(left, min(right, self.px + random.uniform(60, 420) * random.choice((-1, 1))))
            self.set_state("walk")
        elif move == "hop":
            self.jump()
        elif move == "zoom":
            self.zoomies()
        elif move == "flip":
            self.backflip()
        elif move == "climb":
            self.start_climb()
        elif move == "fly":
            self.fly()
        elif move == "teleport":
            self.teleport()
        elif move == "web":
            if not self.web_swing():
                self.jump()
        elif move == "chase":
            self.chase_cursor()
        elif move == "ride":
            self.ride_cursor()
        elif move == "box":
            self.shadowbox()
        elif move == "blast":
            self.fire_plasma()
        elif move == "stretch":
            self.target_x = None
            self.set_state("stretch", 3.6)
        elif s["fullness"] < 30 and random.random() < 0.5:
            self.say_line("hungry")
            self.set_state("talk", 1.5)
        elif not self.brain.provider and random.random() < 0.15:
            self.say_line("idle")
            self.set_state("talk", 1.5)

    def on_minute(self):
        s = self.stats
        sleeping = self.state == "sleep"
        s["fullness"] -= 0.35
        s["energy"] += 4 if sleeping else -0.5
        s["happiness"] -= 0.25 + (0.6 if s["fullness"] < 25 else 0) + (0.3 if s["energy"] < 15 else 0)
        for key in s:
            s[key] = max(0.0, min(100.0, s[key]))
        hour = dt.datetime.now().hour
        if sleeping and s["energy"] >= 98 and 7 <= hour < 23:
            self.wake(grumpy=False)
            self.say("Che bella dormita!")
        elif not sleeping and s["fullness"] < 20 and random.random() < 0.3:
            self.say_line("hungry")
        every = self.cfg.get("training_every_min", 60) or 0
        if (every > 0 and not sleeping and not self.activity and not self.study and self.isVisible()
                and self.ambient != "video" and not self.media.fullscreen
                and time.monotonic() - self.last_training > every * 60):
            self.start_training(auto=True)
        self.save()

    # ─────────────── azioni ───────────────
    def on_brain_progress(self, msg: str):
        self.chat.status_lbl.setText(msg)
        if "%" not in msg:
            self.chat.add(msg[0].upper() + msg[1:], "sys")
            self.say(msg[0].upper() + msg[1:], 4)
        if self.chat.stack.currentIndex() == 1:
            self.chat.show_result(None, msg[0].upper() + msg[1:])

    def on_brain_ready(self, provider: str, test_after: bool):
        self.chat.refresh_status()
        self.chat.add(f"Cervello: {self.brain.describe()}" if provider else
                      "Nessun cervello collegato. Apri ⚙ per collegarmi a Claude.", "sys")
        if test_after:
            if provider:
                self.chat.show_result(None, f"Trovato {self.brain.describe()}. Provo a parlarci…")
                self.brain.test()
            else:
                self.chat.show_result(False, "Non trovo nessun cervello: incolla una chiave Gemini o Claude, "
                                             "accedi a Claude Code oppure avvia Ollama.")
        elif not self.greeted:
            self.greeted = True
            QTimer.singleShot(800, self.greet)

    def greet(self):
        if self.brain.provider:
            extra = f" dopo {fmt_minutes(self.away_min)} di assenza" if self.away_min > 5 else ""
            self.brain.ask(f"(Evento: l'utente ti ha appena avviato{extra}. Salutalo in modo breve.)",
                           self.context())
            self.chat.refresh_status()
        else:
            self.say_line("greet")

    def jump(self):
        if self.dragging:
            return
        if self.state == "sleep":
            self.wake(grumpy=False)
        self.py -= 2
        self._start_fall(random.uniform(-3, 3), -random.uniform(11, 15))

    def dance(self):
        if self.state == "sleep":
            self.wake(grumpy=False)
        self.target_x = None
        self.set_state("dance", 2.8)
        self.dance_until = time.monotonic() + 2.8

    def go_sleep(self, silent: bool = False):
        self.target_x = None
        self.set_state("sleep")
        if not silent:
            self.say_line("sleep")

    def wake(self, grumpy: bool = True):
        self.set_state("idle")
        self.next_decision = time.monotonic() + random.uniform(1, 3)
        if grumpy:
            self.say_line("wake")
            self.stats["happiness"] = max(0.0, self.stats["happiness"] - 2)

    def walk_random(self):
        left, right = self._bounds(self._screen())
        self.target_x = max(left, min(right, self.px + random.uniform(100, 400) * random.choice((-1, 1))))
        self.set_state("walk")

    def feed(self):
        if self.state == "sleep":
            self.wake(grumpy=False)
        if self.stats["fullness"] > 92:
            self.say_line("full")
            self.set_state("talk", 1.5)
            return
        self.stats["fullness"] = min(100.0, self.stats["fullness"] + 30)
        self.stats["happiness"] = min(100.0, self.stats["happiness"] + 4)
        self.target_x = None
        self.set_state("eat", 2.4)
        self.spawn("🍪", 1, AMBER, 14)
        self.sfx.play("crunch")
        self.say_line("eat")

    def do_action(self, a: str) -> bool:
        if self.dragging or not a:
            return False
        if a == "happy":
            self.set_state("happy", 2.0)
            self.spawn("♥", 3)
        elif a == "jump":
            self.jump()
        elif a == "dance":
            self.dance()
        elif a == "sleep":
            self.go_sleep(silent=True)
        elif a == "eat":
            self.set_state("eat", 2.0)
        elif a == "walk":
            self.walk_random()
        elif a == "flip":
            self.backflip()
        elif a == "zoom":
            self.zoomies()
        elif a == "fly":
            self.fly()
        elif a == "teleport":
            self.teleport()
        elif a == "swing":
            self.web_swing()
        elif a == "box":
            self.shadowbox()
        elif a == "blast":
            self.fire_plasma(at_chat=True)
        elif a == "stretch":
            self.target_x = None
            self.set_state("stretch", 3.0)
        else:
            return False
        return True

    def on_chip(self, a: str):
        if a.startswith("rps:"):
            self.play_rps(a[4:])
            return
        {"feed": self.feed, "dance": self.dance, "jump": self.jump, "sleep": self.go_sleep,
         "study": self.toggle_study, "train": lambda: self.start_training(),
         "stats": self.show_stats, "rps": self.start_rps, "quiz": self.start_quiz,
         "voice": lambda: self.set_voice(not self.cfg.get("voice", False))}[a]()

    # ── sasso, carta, forbici ──
    def start_rps(self):
        self.open_chat()
        self.chat.add(f"Sasso, carta, forbici 🎮  (tu {self.rps[0]} – {self.rps[1]} {self.cfg['name']})", "sys")
        self.chat.add_rps_row()

    def play_rps(self, me: str):
        emo = {"sasso": "✊", "carta": "✋", "forbici": "✌️"}
        bot = random.choice(list(emo))
        beats = {"sasso": "forbici", "carta": "sasso", "forbici": "carta"}
        if me == bot:
            res, key = "draw", "rps_draw"
        elif beats[me] == bot:
            res, key = "lose", "rps_lose"     # ha perso Bit
            self.rps[0] += 1
        else:
            res, key = "win", "rps_win"
            self.rps[1] += 1
        self.chat.add(f"Tu {emo[me]}  vs  {emo[bot]} {self.cfg['name']}   ·   {self.rps[0]} – {self.rps[1]}", "sys")
        line = random.choice(LINES[key])
        self.chat.add(line, "pet")
        self.say(line, 3)
        if res == "win":
            self.dance()
        elif res == "lose":
            self.set_state("talk", 1.5)
            self.spawn("💢", 1, CORAL, 13)
        else:
            self.set_state("happy", 1.0)
        self.save()
        QTimer.singleShot(400, self.chat.add_rps_row)

    def start_quiz(self):
        self.open_chat()
        if not self.brain.provider:
            self.chat.add("Per i quiz mi serve il cervello: collegami a Gemini da ⚙ 🧠", "sys")
            return
        if self.brain.ask(QUIZ_PROMPT, self.context()):
            self.chat.add("❓ Quiz!", "sys")
            self.chat.set_busy(True)
            self.set_state("think", 60)

    # ── promemoria ──
    def add_reminder(self, secs: float, what: str):
        self.reminders.append({"due": time.time() + secs, "text": what})
        self.save()
        line = random.choice(LINES["remind_set"]).format(text=what, when=fmt_seconds(secs))
        self.chat.add(line, "pet")
        self.say(line, 4)
        self.set_state("happy", 1.2)

    def check_reminders(self):
        now = time.time()
        due = [r for r in self.reminders if r["due"] <= now]
        if not due:
            return
        self.reminders = [r for r in self.reminders if r["due"] > now]
        for r in due:
            line = random.choice(LINES["remind_now"]).format(text=r["text"])
            if self.hidden_fs:
                self.hidden_fs = False
                self.show()
            if self.state == "sleep":
                self.wake(grumpy=False)
            self.chat.add(line, "pet")
            self.say(line, 10)
            self.jump()
            if self.tray:
                self.tray.showMessage(self.cfg["name"], line, QSystemTrayIcon.MessageIcon.Information, 8000)
            if self.cfg.get("voice"):
                self.voice.speak(line)
        self.save()

    # ── voce ──
    def set_voice(self, on: bool):
        self.cfg["voice"] = on
        save_config(self.cfg)
        self._refresh_voice_chip()
        if on:
            self.voice.speak("Ok bro, ora parlo")
            self.say("Voce on 🔊", 2)
        else:
            self.voice.stop()
            self.say("Muto 🔇", 2)

    def _refresh_voice_chip(self):
        b = self.chat.chip_btns.get("voice")
        if b:
            b.icon = "sound" if self.cfg.get("voice") else "mute"
            b.update()

    # ── scorciatoia Ctrl+Alt+B (controllo dei 3 tasti, niente hook di sistema) ──
    def _poll_hotkey(self):
        if sys.platform != "win32" or not self.cfg.get("hotkey", True):
            return
        try:
            import ctypes
            ks = ctypes.windll.user32.GetAsyncKeyState
            down = all(ks(vk) & 0x8000 for vk in (0x11, 0x12, 0x42))   # Ctrl, Alt, B
        except Exception:
            return
        if down and not self._hotkey_down:
            self.toggle_chat()
        self._hotkey_down = down
        try:
            h_down = all(ks(vk) & 0x8000 for vk in (0x11, 0x12, 0x48))  # Ctrl, Alt, H: ascolta subito
        except Exception:
            h_down = False
        if h_down and not getattr(self, "_hkey_h", False):
            self.push_to_talk()
        self._hkey_h = h_down

    def toggle_chat(self):
        if self.chat.isVisible() and self.chat.isActiveWindow():
            self.chat.hide()
        else:
            if self.hidden_fs:
                self.hidden_fs = False
                self.show()
            self.open_chat()

    def show_stats(self):
        self.bubble.show_stats(self.stats)
        self._place_bubble()

    def set_follow(self, on: bool):
        self.follow = on
        self.say("Ti seguo!" if on else "Ok, ti lascio in pace.")

    def set_media_reactions(self, on: bool):
        self.watcher.enabled = on
        self.cfg["media_reactions"] = on
        save_config(self.cfg)
        if not on:
            self.watcher.last = None
            self.on_media(media_watch.MediaState())
        self.say("Ora ballo con la tua musica 🎶" if on else "Ok, niente balletti.")

    def toggle_visible(self):
        if self.isVisible():
            self.hide()
            self.bubble.hide()
        else:
            self.show()

    def bring_back(self):
        r = QGuiApplication.primaryScreen().availableGeometry()
        self.px = float(r.left() + r.width() / 2 - self.width() / 2)
        self.py = float(r.top())
        self.dragging = False
        self.angle = self.spin = 0.0
        self.show()
        self._start_fall()

    def reload(self):
        self.cfg = load_config()
        self.sprites = SpriteSet(self.cfg)
        self.resize(max(self.sprites.w, self.sprites.h) + 8, self.sprites.h + self.TOP)
        self.follow = bool(self.cfg["follow_mouse"])
        self.watcher.enabled = bool(self.cfg.get("media_reactions", True))
        self.sfx.enabled = bool(self.cfg.get("sounds", True))
        self.chat.refresh_identity()
        self._new_brain()
        if self.tray:
            self.tray.setIcon(QIcon(self.sprites.icon()))
            self.tray.setToolTip(self.cfg["name"])
        self.say("Ricaricato!")

    def apply_settings(self, ai: dict):
        for k in [k for k in ai if k.startswith("_")]:
            self.cfg[k[1:]] = ai.pop(k)
        self.watcher.enabled = bool(self.cfg.get("media_reactions", True))
        self.sfx.enabled = bool(self.cfg.get("sounds", True))
        self._refresh_voice_chip()
        if self.cfg.get("hey_homie"):
            self._start_listener()
        elif self.listener:
            self.listener.stop()
            self.listener = None
        if not self.cfg.get("hide_fullscreen", True) and self.hidden_fs:
            self.hidden_fs = False
            self.show()
        self.cfg["ai"].update(ai)
        save_config(self.cfg)
        self.next_spont = time.monotonic() + self._spont_interval()
        self.chat.show_result(None, "Cerco il cervello…")
        self.queued.clear()
        self._new_brain(test_after=True)

    def save(self):
        try:
            SAVE_PATH.write_text(json.dumps({"stats": self.stats, "saved_at": time.time(),
                                             "reminders": self.reminders, "rps": self.rps,
                                             "best": self.best}), encoding="utf-8")
        except OSError as e:
            log(f"Salvataggio fallito: {e}")

    def quit_app(self):
        self.save()
        self.voice.stop()
        if self.listener:
            self.listener.stop()
        for t in ([self.ball] if self.ball else []) + self.cookies:
            t.hide()
        if self.tray:
            self.tray.hide()
        QApplication.quit()

    # ─────────────── attività: palla, biscotti, cursore, allenamento ───────────────
    def at(self, delay: float, fn, tag: str = "train"):
        self.timeline.append([time.monotonic() + delay, fn, tag])

    def _cancel(self, tag: str):
        self.timeline = [e for e in self.timeline if e[2] != tag]

    def _on_solid_ground(self) -> bool:
        return not (self.dragging or self.climb or self.flying or self.web or self.tp or
                    self.state in ("fall", "drag", "sleep") or self.activity == "ride")

    def _body_rect(self) -> QRectF:
        sw, sh = self.sprites.w, self.sprites.h
        feet = self.py + self.height() - self.sprites.foot
        cx = self.px + self.width() / 2
        return QRectF(cx - sw * 0.45, feet - sh * 0.95, sw * 0.9, sh * 0.95)

    def _end_activity(self, silent: bool = True):
        a = self.activity
        if a is None:
            return
        if a == "fetch" and self.ball and self.ball.carried:
            self.ball.carried = False
            self.ball.vx, self.ball.vy = 0.0, -3.0
        if a == "ride":
            self.angle = 0.0
        if a == "train":
            self._cancel("train")
            self.hold_frame = False
        if a == "rain":
            for c in self.cookies:
                c.kill()
            self.cookies = []
        if a == "whack":
            self.hide_rect = None
            self.scale = 1.0
            self.activity, self.act = None, {}
            self._reappear()
        if a == "snow" and self.snow:
            self.snow.close()
            self.snow.deleteLater()
            self.snow = None
        if a == "draw":
            self._cancel("draw")
            self.hold_frame = False
        self.activity, self.act = None, {}
        if self.state in ("box", "stretch"):
            self.set_state("idle")

    def _run_to(self, tx: float, now: float, k: float, left: float, right: float,
                mult: float = 4.5, stop: float = 6) -> bool:
        """Corre verso tx sulla superficie attuale. True = arrivato."""
        cx = self.px + self.width() / 2
        dx = tx - cx
        if abs(dx) <= stop:
            if self.state == "walk":
                self.set_state("idle")
            return True
        step = min(abs(dx), self.cfg["walk_speed"] * mult * k)
        old = self.px
        self.px = max(left, min(right, self.px + math.copysign(step, dx)))
        self.facing_right = dx > 0
        if abs(self.px - old) < 0.01 and step > 0.5:    # bloccato contro il bordo dello schermo
            if self.state == "walk":
                self.set_state("idle")
            return True
        if self.state != "walk":
            self.set_state("walk")
        if mult >= 3:
            self.zoom_until = max(self.zoom_until, now + 0.15)
            if random.random() < 0.12 * self._k:
                self.spawn("💨", 1, MUTED, 10, bottom=True)
        return False

    def _activity_ground(self, now, dt_, k, cur, left, right) -> bool:
        """Movimento a terra durante un'attività. True = ci ha pensato l'attività."""
        a = self.activity
        if a == "fetch":
            return self._act_fetch(now, k, cur, left, right)
        if a == "rain":
            return self._act_rain(now, k, left, right)
        if a == "chase":
            return self._act_chase(now, k, cur, left, right)
        if a == "train" or a == "draw":
            self.target_x = None
            return True
        if a == "snow":
            return self._act_snow(now, k, cur, left, right)
        return False

    def _activities_tick(self, now: float, k: float, r: QRect, cur: QPoint):
        """Ogni frame: timeline, fisica dei giocattoli, prese al volo."""
        if self.timeline:
            due = sorted((e for e in self.timeline if e[0] <= now), key=lambda e: e[0])
            if due:
                self.timeline = [e for e in self.timeline if e[0] > now]
                for e in due:
                    try:
                        e[1]()
                    except Exception:
                        log("Timeline: " + traceback.format_exc())
        b = self.ball
        if b is not None:
            if b.carried:
                side = 1 if self.facing_right else -1
                feet = self.py + self.height() - self.sprites.foot
                b.x = self.px + self.width() / 2 + side * self.sprites.w * 0.4 - b.s / 2
                b.y = feet - self.sprites.h * 0.5 - b.s / 2
                b.place()
            else:
                b.step(now, k, r, cur)
            if (self.activity == "fetch" and self.act.get("phase") == "chase" and not b.held and not b.carried
                    and now >= self.act.get("grace", 0.0)
                    and not self.dragging and self.scale > 0.5 and self._body_rect().intersects(b.rect())):
                self._grab_ball(now, midair=not b.on_surface and abs(b.vy) > 2.5)
        if self.activity == "rain":
            self._rain_tick(now, k, r, cur)
        elif self.activity == "chase":
            if self._body_rect().contains(QPointF(cur)):
                self._end_activity()
                self.say_line("chase_got", 0.9)
                self.spawn("✦", 3, AMBER)
                self.sfx.play("blip")
                self.stats["happiness"] = min(100.0, self.stats["happiness"] + 3)
                if self._on_solid_ground():
                    self.set_state("happy", 1.5)

    # ── palla ──
    def throw_ball(self):
        if self.ball is None:
            self.ball = Toy(self, "ball")
        b = self.ball
        if self.activity and self.activity != "fetch":
            self._end_activity()
        b.carried = False
        b.held = False
        b.sticky_until = time.monotonic() + 10
        cur = QCursor.pos()
        b.x, b.y = cur.x() - b.s / 2, cur.y() - b.s / 2
        b.place()
        b.show()
        b.raise_()
        self.on_ball_grab()
        self.say(random.choice(LINES["fetch_ready"]) + "  (click, drag & throw)", 3.5)

    def put_ball_away(self):
        if self.activity == "fetch":
            self._end_activity()
        if self.ball:
            self.ball.kill()
            self.ball = None

    def on_ball_grab(self):
        if self.activity == "fetch" and self.act.get("phase") == "return":
            self.say(random.choice(["Hey! That's mine 😤", "Yoink?? Rude."]), 2)
        if self.state == "sleep":
            self.wake(grumpy=False)
        if self.activity not in (None, "fetch") or self.dragging:
            return
        if self.ball and self.ball.carried:
            self.ball.carried = False
        self.sfx.play("blip")
        self.activity, self.act = "fetch", {"phase": "wait", "t": time.monotonic()}
        self.target_x = None

    def on_ball_thrown(self):
        if self.activity == "fetch":
            self.act = {"phase": "chase", "t": time.monotonic()}

    def _grab_ball(self, now: float, midair: bool):
        b = self.ball
        b.carried, b.held = True, False
        b.vx = b.vy = 0.0
        b.plat = None
        self.act = {"phase": "return", "t": now}
        self.sfx.play("blip")
        self.spawn("✦", 2, AMBER)
        self.say_line("fetch_air" if midair else "fetch_got", 0.9 if midair else 0.5)
        self.stats["happiness"] = min(100.0, self.stats["happiness"] + 3)

    def _drop_ball(self, now: float):
        b = self.ball
        if b:
            b.carried = False
            b.vx, b.vy = (1.5 if self.facing_right else -1.5), -6.0
        self.activity, self.act = None, {}
        self.say_line("fetch_back", 0.8)
        self.sfx.play("pop")
        self.set_state("happy", 1.2)
        self.next_decision = now + random.uniform(2, 4)
        self.stats["energy"] = max(0.0, self.stats["energy"] - 1)

    def _act_fetch(self, now, k, cur, left, right) -> bool:
        a, b = self.act, self.ball
        if b is None:
            self._end_activity()
            return False
        cx = self.px + self.width() / 2
        bx = b.x + b.s / 2
        ph = a.get("phase")
        if ph == "wait":
            self.target_x = None
            if self.state != "happy":
                self.set_state("happy")
            self.facing_right = bx > cx
            if random.random() < 0.02 * self._k:
                self.spawn("!", 1, AMBER, 12)
            if now - a["t"] > 30:                       # nessuno lancia: si annoia
                self._end_activity()
                self.say_line("fetch_bored")
            return True
        if ph == "chase":
            if now - a["t"] > 25:
                self._end_activity()
                self.say_line("fetch_bored")
                self.set_state("talk", 1.5)
                return True
            mine = self.ground["h"] if self.ground else None
            theirs = b.plat["h"] if b.plat else None
            if b.on_surface and theirs is not None and theirs != mine and abs(bx - cx) < 260 \
                    and now >= a.get("next_jump", 0.0):
                a["next_jump"] = now + 1.5                  # la palla è su un'altra finestra: salto o jetpack
                if not self.jump_to_platform(b.plat, tx=bx):
                    self.fly(target=(bx, b.plat["y"], b.plat))
                return True
            self._run_to(bx, now, k, left, right, 4.5, stop=3)
            return True
        if ph == "return":
            if now - a["t"] > 14 or self._run_to(cur.x(), now, k, left, right, 3.2, stop=36):
                self._drop_ball(now)
            return True
        return False

    # ── pioggia di biscotti ──
    def cookie_rain(self, n: int = 10):
        if self.activity == "rain":
            return
        self._end_activity()
        if self.state == "sleep":
            self.wake(grumpy=False)
        now = time.monotonic()
        self.activity = "rain"
        self.act = {"total": n, "spawned": 0, "caught": 0, "next": now + 0.6, "every": 6.0 / n}
        self.target_x = None
        self.say_line("rain_start")
        self.sfx.play("ding")

    def _rain_tick(self, now: float, k: float, r: QRect, cur: QPoint):
        a = self.act
        if a["spawned"] < a["total"] and now >= a["next"]:
            a["spawned"] += 1
            a["next"] = now + a["every"] * random.uniform(0.6, 1.4)
            c = Toy(self, "cookie")
            near = self.px + self.width() / 2 + random.uniform(-650, 650)
            c.x = max(r.left() + 10, min(r.left() + r.width() - c.s - 10, near))
            c.y = r.top() - c.s - 4
            c.vy = random.uniform(0.6, 1.6)
            c.place()
            c.show()
            self.cookies.append(c)
        body = self._body_rect()
        for c in self.cookies:
            c.step(now, k, r, cur)
            if c.alive and body.intersects(c.rect()):
                c.kill()
                a["caught"] += 1
                self.sfx.play("crunch")
                self.spawn("🍪", 1, AMBER, 12)
                self.stats["fullness"] = min(100.0, self.stats["fullness"] + 2.5)
        self.cookies = [c for c in self.cookies if c.alive]
        if a["spawned"] >= a["total"] and not self.cookies:
            n, t = a["caught"], a["total"]
            key = "rain_end_good" if n >= t * 0.7 else "rain_end_mid" if n >= t * 0.35 else "rain_end_bad"
            self.activity, self.act = None, {}
            self.say(random.choice(LINES[key]).format(n=n, t=t), 4)
            self.stats["happiness"] = min(100.0, self.stats["happiness"] + n)
            if self._on_solid_ground():
                self.target_x = None
                self.set_state("eat" if n else "talk", 1.8)
            self.next_decision = now + 2.5

    def _act_rain(self, now, k, left, right) -> bool:
        alive = [c for c in self.cookies if c.alive]
        if not alive:
            if self.state == "walk":
                self.set_state("idle")
            return True
        cx = self.px + self.width() / 2
        top = self.py + self.height() - self.sprites.foot - self.sprites.h
        speed = self.cfg["walk_speed"] * 4.5
        best, score = None, math.inf
        for c in alive:
            ccx = c.x + c.s / 2
            frames = max(0.0, top - (c.y + c.s)) / max(c.vy, 0.5)   # quando arriva all'altezza della testa
            reach = abs(ccx - cx) / speed
            sc = frames if reach <= frames + 30 else 10000 + abs(ccx - cx)
            if sc < score:
                best, score = c, sc
        bcx = best.x + best.s / 2
        above = top - (best.y + best.s)
        if abs(bcx - cx) < 24 and 15 < above < 130 and best.vy > 0 and random.random() < 0.05 * self._k:
            self.py -= 2
            self._start_fall(0.0, -9.5)                 # saltello per prenderlo prima
            return True
        self._run_to(bcx, now, k, left, right, 4.5, stop=3)
        return True

    # ── caos col cursore ──
    def chase_cursor(self):
        if self.activity or not self._on_solid_ground() and self.state != "sleep":
            return
        if self.state == "sleep":
            self.wake(grumpy=False)
        self.activity, self.act = "chase", {"t": time.monotonic(), "pounce": 0.0}
        self.say_line("chase", 0.8)

    def _act_chase(self, now, k, cur, left, right) -> bool:
        a = self.act
        if now - a["t"] > 9:
            self._end_activity()
            self.say_line("chase_fail")
            self.set_state("talk", 1.5)
            return True
        cx = self.px + self.width() / 2
        feet = self.py + self.height() - self.sprites.foot
        top = feet - self.sprites.h
        dx = cur.x() - cx
        if abs(dx) < 90 and top - 300 < cur.y() < top + 10 and now - a["pounce"] > 1.3:
            a["pounce"] = now                              # balzo da gatto
            g = self.cfg["gravity"]
            up = max(30.0, feet - cur.y() + 10)
            vy0 = -min(27.0, math.sqrt(2 * g * up))
            t = -vy0 / g
            self.py -= 2
            self._start_fall(max(-14.0, min(14.0, dx / max(t, 1))), vy0)
            self.sfx.play("whoosh")
            return True
        if abs(dx) < 40:                                   # si acquatta e aspetta
            self.facing_right = dx > 0
            if self.state != "idle":
                self.set_state("idle")
            return True
        self._run_to(cur.x(), now, k, left, right, 3.6, stop=2)
        return True

    def ride_cursor(self):
        if self.activity or self.dragging or self.climb or self.flying or self.web or self.tp:
            return
        if self.state == "sleep":
            self.wake(grumpy=False)
        self.activity, self.act = "ride", {"until": time.monotonic() + random.uniform(5, 8)}
        self.ground = None
        self.target_x = None
        self.angle = self.spin = 0.0
        self.spawn("✦", 3, VIOLET)
        self.sfx.play("pop")
        self.set_state("happy")
        self.say_line("ride", 0.8)

    def _ride_step(self, now: float, k: float, cur: QPoint):
        """Seduto sulla punta del cursore: la finestra resta sempre SOPRA il puntatore, così i clic passano."""
        tx = cur.x() - self.width() / 2
        dx = tx - self.px
        self.px += dx * min(1.0, 0.35 * k)
        self.py = cur.y() - self.height() - 1
        self.angle = max(-18.0, min(18.0, -dx * 0.5))
        if abs(dx) > 3:
            self.facing_right = dx > 0
        if self.state not in ("happy", "idle"):
            self.set_state("idle")
        elif self.state == "happy" and self.state_t > 1.2:
            self.set_state("idle")
        if now > self.act["until"]:
            self.activity, self.act = None, {}
            self.angle = 0.0
            self.say_line("ride_off", 0.6)
            self.spin = random.choice((-10.0, 10.0))
            self._start_fall(random.uniform(-4, 4), -9)

    # ── allenamento ──
    DRILLS = {"boxing": ("box", "Jab, cross, uppercut ×3 🥊"), "muay": ("box", "Muay Thai: jab, cross, roundhouse ×2 🦵"),
              "teeps": ("box", "Teeps ×4, push kicks 🦶"), "flurry": ("box", "Speed flurry, 3 seconds 💨"),
              "stretch": ("stretch", "Reach for the sky and hold it 🧘"), "squats": ("stretch", "Squats ×5, all the way down")}

    def pose(self, state: str, frame: int, snd: str | None = None, nudge: float = 0.0):
        if self.activity != "train" or not self._on_solid_ground():
            return
        self.target_x = None
        self.set_state(state)
        self.frame = frame
        self.hold_frame = True
        if snd:
            self.sfx.play(snd)
        if nudge:
            self.px += nudge * (1 if self.facing_right else -1)

    def start_training(self, auto: bool = False, drills: list | None = None, _tries: int = 0):
        if self.activity == "train":
            return
        if self.state == "sleep":
            if auto:
                return
            self.wake(grumpy=False)
        if not self._on_solid_ground() or self.activity == "ride":
            if _tries < 6:
                QTimer.singleShot(1000, lambda: self.start_training(auto, drills, _tries + 1))
            return
        self._end_activity()
        now = time.monotonic()
        self.last_training = now
        self.activity, self.act = "train", {"t": now}
        self.target_x = None
        if auto and self.tray and (self.hidden_fs or not self.isVisible() or random.random() < 0.5):
            self.tray.showMessage(self.cfg["name"], "Training time 🥊 Stand up and copy me!",
                                  QSystemTrayIcon.MessageIcon.Information, 6000)
        self.say(random.choice(LINES["train_intro"]), 3)
        self.sfx.play("ding")
        self.pose("stretch", 0)
        picks = drills or random.sample(list(self.DRILLS), 2)
        t = 2.8
        for i, d in enumerate(picks, 1):
            t = self._plan_drill(d, t, i, len(picks)) + 0.8
        self.at(t, self._finish_training)

    def _plan_drill(self, d: str, t: float, i: int, n: int) -> float:
        state, name = self.DRILLS[d]
        self.at(t, lambda: (self.say(f"Drill {i}/{n}: {name}. Copy me!", 3), self.pose(state, 0)))
        t += 2.0

        def seq(steps, reps=1):
            nonlocal t
            for _ in range(reps):
                for st_, fr, dur, snd, nudge in steps:
                    self.at(t, lambda st_=st_, fr=fr, snd=snd, nudge=nudge: self.pose(st_, fr, snd, nudge))
                    t += dur
        if d == "boxing":
            seq([("box", 1, .32, "punch", 0), ("box", 0, .18, None, 0), ("box", 3, .34, "punch", 0),
                 ("box", 4, .18, None, 0), ("box", 5, .42, "punch", 0), ("box", 0, .6, None, 0)], 3)
        elif d == "muay":
            for _ in range(2):
                seq([("box", 1, .32, "punch", 0), ("box", 0, .18, None, 0), ("box", 3, .34, "punch", 0),
                     ("box", 0, .3, None, 0)])
                self.at(t, self._roundhouse)
                t += 1.25
                seq([("box", 0, .5, None, 0)])
        elif d == "teeps":
            seq([("box", 1, .35, "punch", 10), ("box", 0, .55, None, -10)], 4)
        elif d == "flurry":
            seq([("box", 1, .15, "punch", 0), ("box", 3, .15, "punch", 0)], 9)
            seq([("box", 0, .5, None, 0)])
        elif d == "stretch":
            for hold in (2.4, 2.4):
                seq([("stretch", 1, 0.0, "blip", 0)])
                for j in range(3):
                    self.at(t + 0.5 + j * 0.65, lambda j=j: self.spawn(str(3 - j), 1, MINT, 13))
                t += hold
                seq([("stretch", 0, .8, None, 0)])
        elif d == "squats":
            for j in range(5):
                seq([("stretch", 3, 0.0, "blip", 0)])
                self.at(t + 0.05, lambda j=j: self.spawn(str(j + 1), 1, AMBER, 13))
                t += .65
                seq([("stretch", 0, .6, None, 0)])
        return t

    def _roundhouse(self):
        if self.activity != "train" or not self._on_solid_ground():
            return
        self.sfx.play("whoosh")
        self.py -= 2
        self.spin = 20.0 if self.facing_right else -20.0      # 360° in un saltello
        self._start_fall(0.0, -8.0)

    def _finish_training(self, mini: bool = False):
        if self.activity != "train":
            return
        self.hold_frame = False
        self.activity, self.act = None, {}
        if self._on_solid_ground():
            self.set_state("happy", 1.6)
        self.next_decision = time.monotonic() + random.uniform(2, 4)
        if mini:
            return
        self.say(random.choice(LINES["train_outro"]), 4.5)
        self.sfx.play("ding")
        self.spawn("💪", 2, CORAL, 13)
        self.stats["energy"] = max(0.0, self.stats["energy"] - 4)
        self.stats["happiness"] = min(100.0, self.stats["happiness"] + 5)

    SB_MOVES = {   # colpo → [(stato, frame, durata, suono, spostamento)]
        "jab": [("box", 1, .24, "punch", 0), ("box", 0, .14, None, 0)],
        "cross": [("box", 3, .28, "punch", 0), ("box", 4, .14, None, 0)],
        "upper": [("box", 5, .34, "punch", 0), ("box", 0, .16, None, 0)],
        "hook": [("box", 3, .22, "punch", -4), ("box", 0, .14, None, 4)],
        "teep": [("box", 1, .3, "punch", 10), ("box", 0, .3, None, -10)],
        "duck": [("stretch", 3, .3, None, 0), ("box", 0, .16, None, 0)],
    }
    SB_COMBOS = [["jab", "cross"], ["jab", "jab", "cross"], ["jab", "cross", "hook"], ["jab", "cross", "upper"],
                 ["duck", "upper", "hook"], ["jab", "teep"], ["cross", "hook", "cross"], ["jab", "cross", "kick"],
                 ["jab", "jab", "cross", "hook", "upper"], ["teep", "jab", "cross", "kick"], ["duck", "cross", "kick"]]

    def shadowbox(self):
        """Combo casuale di shadowboxing (anche come azione dell'AI)."""
        if self.activity or not self._on_solid_ground():
            return
        self.activity, self.act = "train", {"t": time.monotonic(), "mini": True}
        self.target_x = None
        if random.random() < 0.4:
            self.say(random.choice(["Catching hands 🥊", "Who wants the smoke? 🥊", "Float like a butterfly, sting like {name} 🐝",
                                    "Shadowboxing my opps 👊", "1-2, easy work 🥊", "Hands up, chin down 🥊",
                                    "Ain't nobody touching me 😤"]), 2.2)
        t = 0.0
        self.at(t, lambda: self.pose("box", 0))
        t += 0.3
        for _ in range(random.choice((1, 1, 2))):
            for mv in random.choice(self.SB_COMBOS):
                if mv == "kick":
                    self.at(t, self._roundhouse)
                    t += 1.2
                    continue
                for st_, fr, dur, snd, nudge in self.SB_MOVES[mv]:
                    self.at(t, lambda st_=st_, fr=fr, snd=snd, nudge=nudge: self.pose(st_, fr, snd, nudge))
                    t += dur
            self.at(t, lambda: self.pose("box", 0))
            t += random.uniform(0.4, 0.8)
        self.at(t, lambda: self._finish_training(mini=True))

    # ─────────────── study mode (Pomodoro) ───────────────
    def toggle_study(self):
        self.stop_study() if self.study else self.start_study()

    def start_study(self):
        m = max(1, int(self.cfg.get("study_focus_min", 25) or 25))
        if self.activity in ("chase", "ride", "train"):
            self._end_activity()
        if self.state == "sleep":
            self.wake(grumpy=False)
        self.study = {"phase": "focus", "end": time.time() + m * 60, "round": 1, "done": 0, "dist": 0,
                      "last_roast": 0.0, "cur": ""}
        self.target_x = None
        self.say(random.choice(LINES["study_start"]).format(m=m), 4)
        self.sfx.play("ding")
        if self._on_solid_ground() and not self.activity:
            self.set_state("study")
        self._refresh_study_chip()
        QTimer.singleShot(1500, self._check_distraction)

    def stop_study(self):
        st = self.study
        if not st:
            return
        self.study = None
        d, n = st["dist"], st["done"]
        grade = "Locked in fr 🏆" if d == 0 else "Not bad 😌" if d <= 2 else "Skill issue on studying 💀"
        line = random.choice(LINES["study_stop"]).format(n=n, d=d, grade=grade)
        self.say(line, 5)
        self.chat.add(line, "pet")
        if self.state == "study":
            self.set_state("happy", 1.5)
        self._refresh_study_chip()
        self.update()

    def _refresh_study_chip(self):
        b = self.chat.chip_btns.get("study")
        if b:
            st = self.study
            b.setText(("☕ " if st["phase"] == "break" else "") + fmt_clock(st["end"] - time.time()) if st else "Study")

    def study_tick(self):
        st = self.study
        if not st:
            return
        now = time.time()
        if st["phase"] == "focus":
            self._check_distraction()
            if now >= st["end"]:
                st["done"] += 1
                brk = max(1, int(self.cfg.get("study_break_min", 5) or 5))
                st.update(phase="break", end=now + brk * 60)
                line = random.choice(LINES["study_break"]).format(m=brk, n=st["done"])
                self._study_alert(line, "Pomodoro done ✅")
                if self._on_solid_ground():
                    self.set_state("dance", 6)
                    self.dance_until = time.monotonic() + 6
                self.stats["happiness"] = min(100.0, self.stats["happiness"] + 8)
                if self.cfg.get("training_on_break", True):
                    QTimer.singleShot(9000, lambda: self.start_training(auto=True)
                                      if self.study and self.study["phase"] == "break" else None)
        elif now >= st["end"]:
            m = max(1, int(self.cfg.get("study_focus_min", 25) or 25))
            st["round"] += 1
            st.update(phase="focus", end=now + m * 60, cur="")
            if self.activity == "train":
                self._end_activity()
            self._study_alert(random.choice(LINES["study_back"]).format(n=st["round"]), "Break's over 📚")
            if self._on_solid_ground():
                self.jump()
        self._refresh_study_chip()
        self.update()

    def _study_alert(self, line: str, title: str):
        self.sfx.play("ding")
        if self.hidden_fs:
            self.hidden_fs = False
            self.show()
        self.say(line, 6)
        self.chat.add(line, "pet")
        if self.tray:
            self.tray.showMessage(title, line, QSystemTrayIcon.MessageIcon.Information, 6000)
        if self.cfg.get("voice"):
            self.voice.speak(line)

    def _check_distraction(self):
        st = self.study
        if not st or st["phase"] != "focus":
            return
        site = media_watch.distraction(self.media)
        if not site:
            st["cur"] = ""
            return
        now = time.monotonic()
        new = site != st["cur"]
        if now - st["last_roast"] < (8 if new else 40):
            return
        st["cur"], st["last_roast"] = site, now
        if new:
            st["dist"] += 1
        line = random.choice(LINES["study_roast" if new else "study_roast_more"]).format(site=site)
        self.say(line, 4.5)
        self.sfx.play("buzz")
        self.spawn("💢", 1, CORAL, 14)
        self.stats["happiness"] = max(0.0, self.stats["happiness"] - 1)
        if (self.hidden_fs or not self.isVisible()) and self.tray:
            self.tray.showMessage(self.cfg["name"], line, QSystemTrayIcon.MessageIcon.Warning, 5000)
        if self.cfg.get("voice"):
            self.voice.speak(line)
        if self._on_solid_ground() and not self.activity:
            self.jump()

    # ─────────────── minigiochi ───────────────
    def _game_ok(self) -> bool:
        if self.activity in ("whack", "snow", "draw"):
            return False
        self._end_activity()
        if self.state == "sleep":
            self.wake(grumpy=False)
        self.climb = self.flying = self.web = self.tp = None
        self.web_overlay.hide()
        self.angle = self.spin = 0.0
        self.scale = 1.0
        self.target_x = None
        return True

    def _record(self, game: str, value: float, higher_better: bool = True) -> bool:
        old = self.best.get(game)
        if old is None or (value > old if higher_better else value < old):
            self.best[game] = value
            self.save()
            return True
        return False

    def _reappear(self):
        """Fine gioco: ricompare in basso al centro e atterra."""
        r = self._screen()
        self.hide_rect = None
        self.angle = self.spin = 0.0
        self.scale = 1.0
        self.px = r.left() + r.width() / 2 - self.width() / 2
        self.py = self._floor(r)
        self.ground = None
        self.spawn("✦", 4, VIOLET, 12)
        self._land(time.monotonic(), None)

    # ── acchiappa-Homie: sbuca da dietro le finestre ──
    def start_whack(self):
        if not self._game_ok():
            return
        now = time.monotonic()
        self.activity = "whack"
        self.act = {"end": now + 30, "phase": "intro", "t": now, "hits": 0, "peeks": 0, "spot": None,
                    "next": now + 2.2, "u": 0.0}
        self.say("Catch me if you can 😜 Click me when I pop out!", 2.4)
        self.set_state("happy")
        self.sfx.play("ding")

    def _whack_spots(self) -> list[dict]:
        """Posti da cui sbucare: lati e bordo alto delle finestre, barra delle applicazioni, bordi dello schermo."""
        r = self._screen()
        W, H, foot = self.width(), self.height(), self.sprites.foot
        sw, sh = self.sprites.w, self.sprites.h
        floor_line = r.top() + r.height()
        spots = []

        def add(hidden, peek, clip, face):
            spots.append({"hidden": hidden, "peek": peek, "clip": clip, "face": face})
        for wr in self.win_rects:
            L, T, R_, B = wr
            y_feet = random.uniform(T + sh + 10, max(T + sh + 11, min(B, floor_line) - 10))
            py = y_feet - H + foot
            clip = QRectF(L, T, R_ - L, B - T)
            if L - sw > r.left():
                add((L + sw * 0.7 - W / 2, py), (L - sw * 0.12 - W / 2, py), clip, False)
            if R_ + sw < r.left() + r.width():
                add((R_ - sw * 0.7 - W / 2, py), (R_ + sw * 0.12 - W / 2, py), clip, True)
            if T - sh * 0.6 > r.top():
                cx = random.uniform(L + sw, max(L + sw + 1, R_ - sw))
                add((cx - W / 2, T + sh * 1.1 - H + foot), (cx - W / 2, T + sh * 0.3 - H + foot), clip, random.random() < .5)
        clip_floor = QRectF(r.left() - 50, floor_line, r.width() + 100, 2000)
        for _ in range(2):                                    # da dietro la barra delle applicazioni
            cx = random.uniform(r.left() + sw, r.left() + r.width() - sw)
            add((cx - W / 2, floor_line + sh * 1.1 - H + foot), (cx - W / 2, floor_line + sh * 0.3 - H + foot),
                clip_floor, random.random() < .5)
        y = random.uniform(r.top() + sh, floor_line - sh)     # dai bordi dello schermo
        add((r.left() - W, y), (r.left() - W / 2 + sw * 0.15, y), None, True)
        add((r.left() + r.width(), y), (r.left() + r.width() - W / 2 - sw * 0.15, y), None, False)
        return spots

    def _whack_step(self, now: float, dt_: float):
        a = self.act
        if a["phase"] == "intro":
            if now >= a["next"]:
                self.spawn("✦", 4, VIOLET, 12)
                self.sfx.play("pop")
                self.bubble.hide()
                a.update(phase="gap", next=now + 0.4)
                self.scale = 0.0
            return
        if now >= a["end"] and a["phase"] in ("gap", "in"):
            return self._whack_finish()
        spd = 1 / 0.16
        if a["phase"] == "gap":
            if now >= a["next"]:
                spots = self._whack_spots()
                a["spot"] = random.choice(spots)
                a["peeks"] += 1
                a.update(phase="out", u=0.0, hold=max(0.55, 1.35 - 0.04 * a["peeks"]))
                self.scale = 1.0
                self.facing_right = a["spot"]["face"]
                self.set_state(random.choice(("happy", "idle", "talk")))
                self.hide_rect = a["spot"]["clip"]
            else:
                return
        sp = a["spot"]
        if a["phase"] == "out":
            a["u"] = min(1.0, a["u"] + dt_ * spd)
            if a["u"] >= 1.0:
                a.update(phase="hold", until=now + a["hold"])
        elif a["phase"] == "hold":
            if now >= a["until"]:
                a["phase"] = "in"
                if random.random() < 0.25:
                    self.spawn(random.choice(("😜", "💨")), 1, MINT, 12)
        elif a["phase"] == "in":
            a["u"] = max(0.0, a["u"] - dt_ * spd * (2.2 if a.get("hit") else 1))
            if a["u"] <= 0.0:
                a.update(phase="gap", next=now + random.uniform(0.25, 0.8), hit=False)
                self.scale = 0.0
        e = a["u"] * a["u"] * (3 - 2 * a["u"])                # smoothstep
        (hx, hy), (qx, qy) = sp["hidden"], sp["peek"]
        self.px, self.py = hx + (qx - hx) * e, hy + (qy - hy) * e

    def _whack_hit(self):
        a = self.act
        if a["phase"] not in ("out", "hold") or a.get("hit"):
            return
        a["hits"] += 1
        a.update(phase="in", hit=True)
        self.sfx.play("blip")
        self.spawn("✦", 3, AMBER, 13)
        self.spawn(random.choice(("💥", "😵", "+1")), 1, CORAL, 14)
        if random.random() < 0.3:
            self.say(random.choice(["Ow!", "Lucky 😤", "Ok ok you got me", "Bruh 💀"]), 1.0)

    def _whack_finish(self):
        a = self.act
        hits, peeks = a["hits"], max(1, a["peeks"])
        self.activity, self.act = None, {}
        self._reappear()
        rec = self._record("whack", hits)
        pct = hits / peeks
        verdict = ("Aim bot?? Respect 🏆" if pct >= 0.7 else "Not bad, not bad 😏" if pct >= 0.4
                   else "Skill issue 💀 rematch?")
        self.say(f"{hits}/{peeks} caught. {verdict}" + ("  New record! 🏆" if rec else ""), 5)
        self.chat.add(f"🎯 Catch me: {hits}/{peeks}" + (" · record!" if rec else f" · best {self.best.get('whack', hits)}"),
                      "sys")
        self.sfx.play("ding")

    # ── battaglia di palle di neve ──
    def start_snowball(self):
        if not self._game_ok():
            return
        now = time.monotonic()
        self.activity = "snow"
        self.act = {"end": now + 45, "me": 0, "you": 0, "next_throw": now + 3.0, "goal": None,
                    "stun": 0.0, "next_move": now + 0.5}
        self.snow = SnowOverlay(self)
        self.snow.show()
        self.snow.raise_()
        self.snow.activateWindow()
        self.say("SNOWBALL FIGHT ❄️ Click to throw! (Esc to quit)", 3)
        self.sfx.play("ding")

    def snow_throw_at(self, x: float, y: float):
        """L'utente lancia: la palla parte dal basso dello schermo e arriva dove hai cliccato."""
        if self.activity != "snow" or not self.snow:
            return
        r = self._screen()
        start = (r.left() + r.width() / 2 + random.uniform(-80, 80), r.top() + r.height() + 30)
        self.snow.launch(start, (x, y), mine=True)
        self.sfx.play("whoosh")

    def on_snow_land(self, x: float, y: float, mine: bool):
        a = self.act
        if self.activity != "snow":
            return
        if mine:
            body = self._body_rect().adjusted(-10, -10, 10, 10)
            if body.contains(QPointF(x, y)):
                a["me"] += 1
                a["stun"] = time.monotonic() + 0.7
                self.sfx.play("punch")
                self.spawn("❄", 4, QColor(220, 240, 255), 13)
                self.target_x = None
                if self._on_solid_ground():
                    self.set_state("drag", 0.7)
                if random.random() < 0.35:
                    self.say(random.choice(["Ack! Cold!! 🥶", "Lucky shot 😤", "Oh it's ON now", "My visor!! ❄️"]), 1.4)
                return True
            return False
        cur = QCursor.pos()
        if math.hypot(cur.x() - x, cur.y() - y) > 70:         # hai spostato il mouse in tempo: schivata
            if random.random() < 0.4:
                self.say(random.choice(["Dodged?! 😤", "Stop moving!!", "Lucky…"]), 1.2)
            return False
        a["you"] += 1                                         # Homie ti ha preso
        self.sfx.play("pop")
        if random.random() < 0.5:
            self.say(random.choice(["Headshot ❄️😎", "Get snowed on 💀", "Too easy", "Right in the face lol"]), 1.4)
        return True

    def _act_snow(self, now, k, cur, left, right) -> bool:
        a = self.act
        if now >= a["end"]:
            self._snow_finish()
            return True
        if now < a["stun"]:
            return True
        if self.state == "drag":
            self.set_state("idle")
        if now >= a["next_throw"] and self.snow:              # contrattacco verso il cursore
            a["next_throw"] = now + random.uniform(1.8, 3.5)
            feet = self.py + self.height() - self.sprites.foot
            src = (self.px + self.width() / 2, feet - self.sprites.h * 0.6)
            self.facing_right = cur.x() > src[0]
            self.snow.launch(src, (cur.x() + random.uniform(-40, 40), cur.y() + random.uniform(-40, 40)), mine=False)
            self.sfx.play("whoosh")
            self.set_state("box")
            self.frame = 3
            self.hold_frame = True
            QTimer.singleShot(250, lambda: setattr(self, "hold_frame", False))
            return True
        if now >= a["next_move"]:                              # schiva
            a["next_move"] = now + random.uniform(0.6, 1.6)
            roll = random.random()
            if roll < 0.15:
                self.jump()
                return True
            if roll < 0.22:
                self.teleport()
                return True
            a["goal"] = random.uniform(left, right) + self.width() / 2
        if a["goal"] is not None and self._run_to(a["goal"], now, k, left, right, 3.6, stop=4):
            a["goal"] = None
        return True

    def _snow_finish(self, quit_: bool = False):
        a = self.act
        me, you = a.get("me", 0), a.get("you", 0)
        self.activity, self.act = None, {}
        if self.snow:
            self.snow.close()
            self.snow.deleteLater()
            self.snow = None
        self.hold_frame = False
        if self.state in ("drag", "box"):
            self.set_state("idle")
        if quit_:
            self.say("Rage quit? 💀 ok ok", 2.5)
            return
        rec = self._record("snow", me)
        if me > you:
            line = f"You {me} – {you} me. Fine, you win this one 🥶"
        elif me < you:
            line = f"Me {you} – {me} you. Snow king 👑❄️"
        else:
            line = f"{me} – {you}. Draw. Rematch?"
        self.say(line + ("  New record! 🏆" if rec else ""), 5)
        self.chat.add(f"❄️ Snowball fight: you {me} · {self.cfg['name']} {you}", "sys")
        self.sfx.play("ding")

    # ── duello western: clicca appena dice DRAW ──
    def start_quickdraw(self):
        if not self._game_ok() or not self._on_solid_ground():
            return
        self.activity = "draw"
        self.act = {"round": 0, "times": [], "go": None, "false": 0}
        self.say("Quick draw 🤠 When I say DRAW, click me as fast as you can. 3 rounds.", 3.5)
        self.set_state("idle")
        self.at(3.8, self._draw_round, "draw")

    def _draw_round(self):
        a = self.act
        if self.activity != "draw":
            return
        a["round"] += 1
        a["go"] = None
        self.say("Ready…", 1.2)
        self.set_state("box")
        self.frame, self.hold_frame = 0, True
        self.at(random.uniform(1.8, 4.5), self._draw_go, "draw")

    def _draw_go(self):
        if self.activity != "draw":
            return
        self.act["go"] = time.monotonic()
        self.say("DRAW! 🔫", 1.5)
        self.sfx.play("ding")
        self.frame = 1
        self.at(2.0, lambda: self._draw_result(None), "draw")   # troppo lento

    def _draw_click(self):
        a = self.act
        if self.activity != "draw" or "go" not in a:
            return
        if a["go"] is None:                                   # partito prima del via
            self._cancel("draw")
            a["false"] += 1
            self.say("Too early! False start 😤", 1.8)
            self.sfx.play("buzz")
            self.at(2.0, self._draw_round, "draw")
            a["round"] -= 1
            return
        self._draw_result(time.monotonic() - a["go"])

    def _draw_result(self, dt_: float | None):
        a = self.act
        if self.activity != "draw" or a["go"] is None:
            return
        self._cancel("draw")
        a["go"] = None
        if dt_ is None:
            self.say("Too slow, I got you 🤠💥", 1.8)
            a["times"].append(2.0)
        else:
            ms = int(dt_ * 1000)
            a["times"].append(dt_)
            self.say(f"{ms} ms! " + ("Insane 😳" if ms < 300 else "Clean 👌" if ms < 450 else "Kinda slow 🐢"), 1.8)
            self.spawn("💥", 1, AMBER, 14)
            self.sfx.play("punch")
        if a["round"] >= 3:
            self.at(2.0, self._draw_finish, "draw")
        else:
            self.at(2.0, self._draw_round, "draw")

    def _draw_finish(self):
        a = self.act
        best = min(a["times"]) if a["times"] else 2.0
        self.activity, self.act = None, {}
        self.hold_frame = False
        self.set_state("happy", 1.5)
        rec = best < 2.0 and self._record("draw_ms", int(best * 1000), higher_better=False)
        self.say(f"Best: {int(best * 1000)} ms" + ("  New record! 🏆" if rec else "") +
                 (f"  ({a['false']} false start{'s' if a['false'] != 1 else ''} 💀)" if a["false"] else ""), 4.5)
        self.chat.add(f"🤠 Quick draw: best {int(best * 1000)} ms · record {self.best.get('draw_ms', '—')} ms", "sys")

    # ─────────────── «cosa sto facendo?»: guarda la finestra che usi ───────────────
    SENSITIVE_RE = re.compile(r"password|passwort|keepass|bitwarden|1password|lastpass|dashlane|\bbank|banca|bunq|"
                              r"rabobank|abn ?amro|paypal|wallet|portafoglio|\blog ?in\b|sign in|accedi|inprivate|"
                              r"incognito|private browsing|digid|revolut|credit card|carta di credito", re.I)

    def _grab_foreground(self) -> bytes | None:
        """Screenshot (JPEG) dell'ultima finestra usata, o di tutto lo schermo se non la trovo."""
        try:
            scr = QGuiApplication.primaryScreen()
            dpr = scr.devicePixelRatio() or 1.0
            rect = media_watch.last_foreground_rect()
            if rect:
                l, t, r, b = (v / dpr for v in rect)
                c = QPoint(round((l + r) / 2), round((t + b) / 2))
                scr = QGuiApplication.screenAt(c) or scr
                g = scr.geometry()
                l, t = max(l, g.left()), max(t, g.top())
                r, b = min(r, g.left() + g.width()), min(b, g.top() + g.height())
                pm = scr.grabWindow(0, round(l - g.left()), round(t - g.top()), round(r - l), round(b - t))
            else:
                pm = scr.grabWindow(0)
            if pm.isNull():
                return None
            img = pm.toImage()
            if img.width() > 1280:
                img = img.scaledToWidth(1280, Qt.TransformationMode.SmoothTransformation)
            ba = QByteArray()
            buf = QBuffer(ba)
            buf.open(QIODevice.OpenModeFlag.WriteOnly)
            img.save(buf, "JPEG", 72)
            buf.close()
            return bytes(ba)
        except Exception as e:
            log(f"Screenshot fallito: {e!r}")
            return None

    def look_at_screen(self, auto: bool = False, question: str = ""):
        """Legge la finestra che stai usando e la commenta (testo che scrivi compreso)."""
        if not self.brain.provider:
            if not auto:
                self.say("Plug my brain in first (⚙) and I'll judge your screen 🧠", 3.5)
            return
        if self.brain.busy:
            if not auto:
                self.say("Hold up, still thinking 🤔", 2)
            return
        exe, title = self.last_fg if self.last_fg[0] else (self.media.fg_exe, self.media.fg_title)
        if self.SENSITIVE_RE.search(f"{exe} {title}"):
            if not auto:
                self.say("Nah, that looks private. Not looking 🙈", 3)
            return
        if auto and title == self.last_look_title:
            self.last_look = time.monotonic()           # stessa finestra dell'ultima volta: salto un giro
            return
        img = self._grab_foreground()
        vision = img is not None and self.brain.provider in ("gemini", "anthropic", "ollama")
        app = exe.replace(".exe", "") or "?"
        what = (f"(Evento: ecco uno screenshot della finestra che l'utente sta usando: {app} – «{title[:120]}». "
                if vision else f"(Evento: l'utente ha davanti la finestra {app} – «{title[:120]}». ")
        if question:
            what += f"L'utente ti chiede: «{question}». Rispondi guardando lo schermo, "
        else:
            what += ("Leggi cosa sta scrivendo o facendo e commentalo citando UN dettaglio preciso che vedi "
                     "(una frase, un nome, un numero, il codice…). ")
        what += ("Se studia o lavora: incoraggialo o dagli un consiglio utile e concreto; se perde tempo: "
                 "sfottilo con affetto. Max 2 frasi. Non ripetere dati personali, password o numeri sensibili.)")
        if self.study and self.study["phase"] == "focus":
            what = what[:-1] + " È in modalità studio.)"
        if self.brain.ask(what, self.context(), images=[("image/jpeg", img)] if vision else None):
            self.last_look = time.monotonic()
            self.last_look_title = title
            if not auto:
                self.chat.add(f"👀 {app}: {title[:60]}", "sys")
            if self._on_solid_ground() and not self.activity and self.state in ("idle", "walk", "talk", "happy"):
                self.target_x = None
                self.set_state("think", 60)

    # ─────────────── «hey Homie» ───────────────
    def set_hey(self, on: bool):
        self.cfg["hey_homie"] = on
        save_config(self.cfg)
        if on:
            self._start_listener()
        else:
            if self.listener:
                self.listener.stop()
                self.listener = None
            self.say("Mic off 🔇", 2)

    def _start_listener(self):
        if self.listener and self.listener.running:
            return
        self.listener = VoiceListener(self.cfg.get("hey_lang", "en"), self.cfg["name"], self.cfg.get("mic_device", ""))
        self.listener.heard.connect(self.on_voice_heard)
        self.listener.partial.connect(self.on_voice_partial)
        self.listener.level.connect(self.on_voice_level)
        self.listener.status.connect(self.on_voice_status)
        self.listener.started.connect(self.on_voice_started)
        self.listener.start()

    def on_voice_started(self, mic: str):
        line = f"I'm listening 👂 Say «Hey {self.cfg['name']}» (or Ctrl+Alt+H)"
        self.say(line, 3.5)
        self.chat.add(f"🎙️ «Hey {self.cfg['name']}» attivo · microfono: {mic} · l'audio resta in locale", "sys")

    BARS = "▁▂▃▄▅▆▇█"

    def _listening(self) -> bool:
        return time.monotonic() < self.listen_until

    def _show_listen(self, text: str = ""):
        lv = getattr(self, "mic_level", 0.0)
        meter = "".join(self.BARS[min(7, int(lv * 8 * (0.6 + 0.4 * ((i * 7) % 5) / 4)))] for i in range(6))
        self.say(f"🎙️ {text}…" if text else f"👂 {meter}", 2.5, instant=True)

    def on_voice_level(self, v: float):
        self.mic_level = v
        if self._listening():
            if v > 0.02:
                self.heard_sound = True
            if not getattr(self, "live_text", ""):
                self._show_listen()

    def on_voice_partial(self, text: str, woke: bool):
        now = time.monotonic()
        if woke and not self._listening():
            self.listen_until = now + 8
            self.heard_sound = True
            self.live_text = ""
            self.sfx.play("blip")
            if not text:
                self._show_listen()
                self.spawn("👂", 1, MINT, 13)
                return
        if self._listening():
            self.listen_until = max(self.listen_until, now + 4)
            m = self.listener.wake.match(text) if self.listener else None
            shown = (m.group("cmd") if m else text).strip()
            self.live_text = shown
            self._show_listen(shown)

    def _listen_timeout_check(self):
        """Dopo Ctrl+Alt+H: se in 7 secondi il microfono non ha sentito niente, lo dico."""
        if self.listen_until and not self._listening() and not getattr(self, "heard_sound", False):
            self.say("I heard nothing 🤷 Check your mic (voice.log has details) or type /mic", 4)
        self.listen_until = 0.0

    def on_voice_status(self, msg: str, error: bool):
        self.say(msg, 5 if error else 3)
        self.chat.add(("⚠️ " if error else "🎙️ ") + msg, "sys")

    def push_to_talk(self):
        if not (self.listener and self.listener.running):
            self.say(f"Turn on «Hey {self.cfg['name']}» first (right-click menu) 🎙️", 3)
            return
        self.listen_until = time.monotonic() + 7
        self.heard_sound = False
        self.live_text = ""
        self._show_listen()
        self.sfx.play("blip")
        QTimer.singleShot(7300, self._listen_timeout_check)

    def on_voice_heard(self, text: str, woke: bool):
        now = time.monotonic()
        if not woke and now > self.listen_until:
            return                                       # parlavi d'altro: non mi riguarda
        self.live_text = ""
        if woke and not text:
            self.listen_until = now + 7
            if self.hidden_fs or not self.isVisible():
                self.hidden_fs = False
                self.show()
            self.say(random.choice(["Yeah? 👂", "Wassup? 👀", "Talk to me 👂"]), 2.5)
            self.spawn("👂", 1, MINT, 13)
            self.sfx.play("blip")
            return
        self.listen_until = 0.0
        self.chat.add(f"🎙️ {text}", "me")
        self.do_voice(text)

    def do_voice(self, text: str):
        action, arg = parse_voice_command(text)
        if not action:
            return
        if self.state == "sleep" and action not in ("sleep", "wake"):
            self.wake(grumpy=False)
        now = dt.datetime.now()
        simple = {"snow": self.start_snowball, "whack": self.start_whack, "draw": self.start_quickdraw,
                  "rps": self.start_rps, "rain": self.cookie_rain, "chase": self.chase_cursor,
                  "ride": self.ride_cursor, "train": self.start_training, "box": self.shadowbox,
                  "dance": self.dance, "flip": self.backflip, "fly": self.fly, "teleport": self.teleport,
                  "swing": self.web_swing, "zoom": self.zoomies, "climb": self.start_climb, "feed": self.feed,
                  "sleep": self.go_sleep, "wake": lambda: self.wake(grumpy=False), "chat": self.open_chat,
                  "stats": self.show_stats, "mute": lambda: self.set_voice(False),
                  "unmute": lambda: self.set_voice(True), "hide": self.toggle_visible, "back": self.bring_back,
                  "study_stop": self.stop_study, "ball": self.voice_ball, "blast": self.fire_plasma}
        if action in simple:
            simple[action]()
        elif action == "stretch":
            self.target_x = None
            self.set_state("stretch", 3.2)
        elif action in ("time", "date"):
            line = (f"It's {now:%H:%M} ⏰" if action == "time" else
                    f"It's {WEEKDAYS[now.weekday()]}, {now.day} {now:%B} 📅")
            self.say(line, 4)
            self.chat.add(line, "pet")
            self.voice.speak(line)
        elif action == "remind":
            secs, what = json.loads(arg)
            self.add_reminder(float(secs), what)
        elif action == "look":
            self.speak_next = True
            self.look_at_screen(question=text)
        elif action == "study":
            if self.study:
                self.say(f"Already locked in 🔒 {fmt_clock(self.study['end'] - time.time())} left", 3)
            else:
                self.start_study()
        elif action == "stop":
            self._end_activity()
            self.say("Aight 👍", 1.5)
        else:                                            # domanda libera → cervello AI, risposta a voce
            if not self.brain.provider:
                self.say(random.choice(LINES["chat_offline"]), 3)
                return
            if self.brain.ask(f"(Evento: l'utente ti ha parlato a voce: «{text}». Rispondi breve, va letto ad alta voce.)",
                              self.context()):
                self.speak_next = True
                self.chat.set_busy(True)
                if self._on_solid_ground() and not self.activity:
                    self.target_x = None
                    self.set_state("think", 60)
            else:
                self.queued.append(text)

    def voice_ball(self):
        """«Hey Homie, throw the ball»: la lancia lui e va a riprendersela."""
        if self.activity and self.activity != "fetch":
            self._end_activity()
        if self.ball is None:
            self.ball = Toy(self, "ball")
        b = self.ball
        b.carried = b.held = False
        b.sticky_until = 0.0
        feet = self.py + self.height() - self.sprites.foot
        b.x = self.px + self.width() / 2 - b.s / 2
        b.y = feet - self.sprites.h - b.s
        b.vx, b.vy = random.choice((-1, 1)) * random.uniform(7, 15), -random.uniform(10, 16)
        b.place()
        b.show()
        self.activity, self.act = "fetch", {"phase": "chase", "t": time.monotonic(), "grace": time.monotonic() + 0.8}
        self.say(random.choice(["Fetch time 🎾", "Yeet 🎾", "Watch this throw 💪"]), 2)
        self.sfx.play("whoosh")

    def set_neon(self, color: str | None):
        self.cfg["neon"] = color is not None
        if color:
            self.cfg["neon_color"] = color
        save_config(self.cfg)
        self.sprites = SpriteSet(self.cfg)
        self.resize(max(self.sprites.w, self.sprites.h) + 8, self.sprites.h + self.TOP)
        self.chat.refresh_identity()
        if self.tray:
            self.tray.setIcon(QIcon(self.sprites.icon()))
        self.spawn("✦", 4, QColor(color) if color else MUTED, 12)
        self.say(random.choice(["Fresh rims, who dis ✨", "Ooh I look expensive now 💅", "Drip check: passed 💧"])
                 if color else "Rims off. Stealth mode 🥷", 2.5)

    def open_panel(self, pos: QPoint | None = None):
        """Menu in stile Centro di Controllo (tasto destro su Homie)."""
        if getattr(self, "panel", None) is not None:
            try:
                self.panel.close()
            except RuntimeError:
                pass
        self.panel = ControlPanel(self)
        self.panel.destroyed.connect(lambda *_: setattr(self, "panel", None))
        if pos is None:
            pos = QPoint(round(self.px + self.width() / 2), round(self.py + self.height() - self.sprites.h))
        self.panel.popup_at(pos)

    def set_glass_opacity(self, v: float):
        GLASS_OPACITY[0] = max(0.0, min(1.0, v))
        self.cfg["glass_opacity"] = round(GLASS_OPACITY[0], 2)
        if not hasattr(self, "_glass_restyle"):              # ristilare la chat è pesante: al massimo ~12 volte/s
            self._glass_restyle = QTimer(self, singleShot=True, timeout=self._apply_glass_style)
        if not self._glass_restyle.isActive():
            self._glass_restyle.start(80)
        if getattr(self, "panel", None) is not None:
            self.panel.update()
        if not hasattr(self, "_glass_save"):
            self._glass_save = QTimer(self, singleShot=True, timeout=lambda: save_config(self.cfg))
        self._glass_save.start(600)

    def _apply_glass_style(self):
        self.chat.apply_style()
        if self.tray:
            self.tray_menu.setStyleSheet(MENU_QSS.replace("%M%", str(tint_alphas()[2])))
        if getattr(self.chat, "op_slider", None) is not None:
            self.chat.op_slider.value = GLASS_OPACITY[0]
            self.chat.op_slider.update()

    def set_craziness(self, v: float):
        self.cfg["craziness"] = round(v, 2)
        if not hasattr(self, "_crazy_save"):
            self._crazy_save = QTimer(self, singleShot=True, timeout=lambda: save_config(self.cfg))
        self._crazy_save.start(600)

    # ── cannone al plasma sull'antenna ──
    def _muzzle(self) -> tuple[float, float]:
        """Bocca del cannone (in coordinate dello schermo), dal disegno degli sprite (32×36)."""
        pm = self._pm()
        sz = pm.deviceIndependentSize()
        pw, ph = sz.width(), sz.height()
        mx = 23.0 if self.facing_right else 9.0
        return (self.px + (self.width() - pw) / 2 + mx * pw / 32, self.py + self.height() - ph + 10.5 * ph / 36)

    def fire_plasma(self, target: tuple | None = None, at_chat: bool = False):
        """Spara col cannone al plasma: al cursore, oppure al messaggio con l'errore di battitura in chat."""
        now = time.monotonic()
        if now - self.last_blast < 0.7 or self.dragging or self.tp or self.scale < 0.5:
            return
        if self.state == "sleep":
            self.wake(grumpy=False)
        self.last_blast = now
        if target is None:
            lbl = getattr(self.chat, "last_me", None)
            if at_chat and self.chat.isVisible() and lbl is not None:
                try:
                    g = lbl.mapToGlobal(QPoint(lbl.width() // 2, lbl.height() // 2))
                    target = (g.x(), g.y())
                except RuntimeError:
                    target = None
            if target is None:
                c = QCursor.pos()
                target = (c.x(), c.y())
        self.facing_right = target[0] > self.px + self.width() / 2
        self._face_shown = self.facing_right
        self.turn_t = 0.0
        if self._on_solid_ground() and not self.activity:
            self.target_x = None
            self.set_state("talk", 0.9)
        m = self._muzzle()
        for _ in range(5):                                  # carica…
            self.particles.append(dict(ch=random.choice(("·", "•", "✦")), color=QColor(120, 228, 255), size=9,
                                       x=m[0] - self.px - 4 + random.uniform(-10, 10),
                                       y=m[1] - self.py + random.uniform(-10, 10),
                                       vx=random.uniform(-0.2, 0.2), vy=random.uniform(-0.2, 0.2), life=0.3, max=0.3))
        QTimer.singleShot(180, lambda: self._fire(target, at_chat))

    def _fire(self, target, at_chat: bool):
        m = self._muzzle()
        col = QColor(str(self.cfg.get("neon_color") or "#40f0ff")) if self.cfg.get("neon", True) else QColor(120, 228, 255)
        self.fx.blast(m, target, col)
        self.sfx.play("zap")
        if self._on_solid_ground():                         # rinculo
            self.px -= 5 if self.facing_right else -5
            self._squash(0.12)
        if not at_chat:
            self.say_line("blast", 0.5)

    def set_sounds(self, on: bool):
        self.cfg["sounds"] = on
        save_config(self.cfg)
        self.sfx.enabled = on
        self.sfx.play("blip")
        self.say("Sounds on 🔊" if on else "Sounds off 🔇", 2)

    # ─────────────── menu e tray ───────────────
    def _fill_menu(self, m: QMenu):
        m.clear()

        def add(text, fn):
            m.addAction(text).triggered.connect(lambda _=False: fn())

        def toggle(text, on, fn):
            m.addAction(f"{text}\t{'on' if on else 'off'}").triggered.connect(lambda _=False: fn())

        def sub(title, items):
            sm = style_menu(m.addMenu(title))
            for label, fn in items:
                sm.addAction(label).triggered.connect(lambda _=False, f=fn: f())

        add("Control panel ✦", self.open_panel)
        add("Chat", self.open_chat)
        add("Feed", self.feed)
        add("Wake up" if self.state == "sleep" else "Sleep",
            (lambda: self.wake(grumpy=False)) if self.state == "sleep" else self.go_sleep)
        sub("Games", [("Catch me (whack-a-{0})".format(self.cfg["name"]), self.start_whack),
                      ("Snowball fight", self.start_snowball), ("Quick draw", self.start_quickdraw),
                      ("Cookie rain", self.cookie_rain), ("Rock paper scissors", self.start_rps)])
        sub("Play", [("Throw ball", self.throw_ball)] + ([("Put ball away", self.put_ball_away)] if self.ball else [])
            + [("Chase my cursor", self.chase_cursor), ("Ride my cursor", self.ride_cursor)])
        sub("Tricks", [("Fly", self.fly), ("Teleport", self.teleport), ("Web swing", self.web_swing),
                       ("Climb", self.start_climb), ("Backflip", self.backflip), ("Zoomies", self.zoomies),
                       ("Dance", self.dance), ("Shadowbox", self.shadowbox), ("Plasma cannon", self.fire_plasma)])
        m.addSeparator()
        st = self.study
        add(f"Study mode\t{'☕ ' if st and st['phase'] == 'break' else ''}{fmt_clock(st['end'] - time.time())}"
            if st else "Study mode\toff", self.toggle_study)
        add("Training", self.start_training)
        add("What am I doing? 👀", self.look_at_screen)
        m.addSeparator()
        toggle("Follow mouse", self.follow, lambda: self.set_follow(not self.follow))
        toggle("Voice", self.cfg.get("voice", False), lambda: self.set_voice(not self.cfg.get("voice", False)))
        toggle("Sounds", self.sfx.enabled, lambda: self.set_sounds(not self.sfx.enabled))
        sub("Neon", [(n, (lambda c=c: self.set_neon(c))) for n, c in NEON_COLORS])
        toggle(f"Hey {self.cfg['name']}", bool(self.cfg.get("hey_homie")),
               lambda: self.set_hey(not self.cfg.get("hey_homie")))
        add("Settings", self.open_settings)
        m.addSeparator()
        if self.tray:
            add("Hide" if self.isVisible() else "Show", self.toggle_visible)
        add("Bring back", self.bring_back)
        add("Quit", self.quit_app)

    def _setup_tray(self):
        self.tray = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(QIcon(self.sprites.icon()), self)
        self.tray.setToolTip(self.cfg["name"])
        self.tray_menu = style_menu(QMenu())
        self.tray_menu.aboutToShow.connect(lambda: self._fill_menu(self.tray_menu))
        self._fill_menu(self.tray_menu)
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(
            lambda reason: self.open_chat() if reason == QSystemTrayIcon.ActivationReason.DoubleClick else None)
        self.tray.show()

    # ─────────────── chat / AI ───────────────
    def open_chat(self):
        c = self.chat
        if not c.isVisible():
            r = self._screen()
            x = self.px + self.width() + 4
            if x + c.width() > r.left() + r.width():
                x = self.px - c.width() - 4
            c.move(int(max(r.left(), x)), int(max(r.top(), r.top() + r.height() - c.height())))
            c.frost.capture(QRect(c.pos(), c.size()))
        c.refresh_status()
        c.show()
        c.raise_()
        c.activateWindow()
        c.input.setFocus()

    def open_settings(self):
        self.open_chat()
        self.chat.gear.setChecked(True)

    def on_user_message(self, text: str):
        self.chat.add(text, "me")
        if self.state == "sleep":
            self.wake(grumpy=False)
        if text.startswith("/"):
            self.slash(text)
            return
        rem = parse_reminder(text)
        if rem:
            self.add_reminder(*rem)
            return
        if LOOK_RE.search(text) and self.brain.provider and not self.brain.busy:
            self.look_at_screen(question=text)
            self.chat.set_busy(self.brain.busy)
            return
        if not self.brain.provider:
            reply = random.choice(LINES["chat_offline"])
            QTimer.singleShot(500, lambda: self.on_ai_reply(reply, "happy"))
        elif self.brain.ask(text, self.context()):
            self.chat.set_busy(True)
            self.target_x = None
            if self.state in ("idle", "walk", "happy", "eat", "talk"):
                self.set_state("think", 60)
        else:  # sta già pensando (saluto o frase spontanea): lo manda appena finisce
            self.queued.append(text)
            self.chat.set_busy(True)

    def slash(self, text: str):
        cmd = text.split()[0].lower()
        if cmd == "/media":
            self.chat.add(media_watch.status_text(), "sys")
        elif cmd in ("/promemoria", "/reminder"):
            if not self.reminders:
                self.chat.add("Nessun promemoria attivo.", "sys")
            for r in sorted(self.reminders, key=lambda r: r["due"]):
                self.chat.add(f"⏰ in {fmt_seconds(r['due'] - time.time())}: {r['text']}", "sys")
        elif cmd == "/fps":
            self.chat.add(f"🎞️ {self.fps_now:.0f} FPS (timer ogni {self.timer.interval()} ms · "
                          f"monitor {QGuiApplication.primaryScreen().refreshRate():.0f} Hz)", "sys")
        elif cmd == "/mic":
            li = self.listener
            if not li or not li.running:
                self.chat.add("«Hey Homie» è spento: attivalo dal menu (tasto destro).", "sys")
            else:
                self.chat.add(f"🎙️ In uso: {li.device_name} · volume ora {int(getattr(self, 'mic_level', 0) * 100)}%\n"
                              f"{li.devices_info}\nPer sceglierne un altro: \"mic_device\": \"parte del nome\" in config.json",
                              "sys")
        elif cmd in ("/look", "/guarda"):
            self.look_at_screen(question=text[len(cmd):].strip())
        elif cmd == "/cancella":
            self.reminders.clear()
            self.save()
            self.chat.add("Promemoria cancellati.", "sys")
        else:
            self.chat.add("Comandi: /media · /promemoria · /cancella · /look [domanda] · /mic\n"
                          "Promemoria: «ricordami tra 20 minuti di…» · Scorciatoia: Ctrl+Alt+B", "sys")

    def _flush_queue(self):
        if self.queued and self.brain.provider and not self.brain.busy:
            text = self.queued.pop(0)
            if self.brain.ask(text, self.context()):
                self.chat.set_busy(True)
                if self.state in ("idle", "walk", "happy", "eat", "talk"):
                    self.set_state("think", 60)

    def on_ai_reply(self, text: str, action: str):
        text = text or "…"
        self.chat.set_busy(False)
        self.chat.add(text, "pet")
        self.say(text)
        if self.cfg.get("voice") or self.speak_next:
            self.voice.speak(text)
        self.speak_next = False
        self.stats["happiness"] = min(100.0, self.stats["happiness"] + 1)
        if not self.do_action(action) and self.state in ("idle", "walk", "talk", "happy", "think", "dance", "popcorn"):
            self.target_x = None
            self.set_state("talk", min(4.0, 1 + len(text) / 25))
        QTimer.singleShot(0, self._flush_queue)

    def on_ai_error(self, msg: str):
        self.chat.set_busy(False)
        self.chat.add(f"Errore: {msg}", "sys")
        if self.state in ("talk", "think"):
            self.set_state("idle")
        self.say("Ehm… ho avuto un cortocircuito.")
        QTimer.singleShot(0, self._flush_queue)

    def on_ai_tested(self, ok: bool, msg: str):
        if ok:
            self.chat.show_result(True, f"✓ Collegato a {self.brain.describe()}\n{self.cfg['name']}: «{msg}»")
            self.say(msg)
            self.do_action("happy")
        else:
            self.chat.show_result(False, f"✕ {msg}")
        self.chat.refresh_status()

    # ─────────────── mouse ───────────────
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.activity in ("whack", "snow", "draw"):
            if self.activity == "whack":
                self._whack_hit()
            elif self.activity == "snow":
                g = e.globalPosition()
                self.snow_throw_at(g.x(), g.y())
            else:
                self._draw_click()
            return
        if e.button() == Qt.MouseButton.LeftButton:
            self.press_global = e.globalPosition().toPoint()
            self.drag_off = self.press_global - QPoint(round(self.px), round(self.py))
        elif e.button() == Qt.MouseButton.RightButton:
            self.open_panel(e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        if self.press_global is not None and e.buttons() & Qt.MouseButton.LeftButton:
            if not self.dragging and (e.globalPosition().toPoint() - self.press_global).manhattanLength() > 6:
                self.start_drag()
        elif e.buttons() == Qt.MouseButton.NoButton:
            self._petting(e.position().x())

    def start_drag(self):
        was_sleeping = self.state == "sleep"
        if self.activity != "rain":
            self._end_activity()
        self.dragging, self.drag_hist, self.target_x, self.dance_until = True, [], None, 0.0
        self.climb = self.pending_climb = None
        self.ground = None
        self.angle = self.spin = 0.0
        self.zoom_until = 0.0
        self.flying = self.web = self.tp = None
        self.web_left = 0
        self.scale = 1.0
        self.web_overlay.hide()
        self.set_state("drag")
        self.setCursor(Qt.CursorShape.ClosedHandCursor)
        if was_sleeping:
            self.say_line("wake")
        else:
            self.say_line("drag", 0.35)

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if self.dragging:
            self.dragging = False
            self.unsetCursor()
            h = self.drag_hist
            if len(h) >= 2 and h[-1][0] > h[0][0]:
                frames = (h[-1][0] - h[0][0]) * 60
                self.vx = max(-45.0, min(45.0, (h[-1][1] - h[0][1]) / frames))
                self.vy = max(-45.0, min(45.0, (h[-1][2] - h[0][2]) / frames))
            else:
                self.vx = self.vy = 0.0
            self.set_state("fall")
        elif self.press_global is not None:
            self.click_timer.start(QApplication.doubleClickInterval())
        self.press_global = None

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.click_timer.stop()
            self.open_chat()

    def on_single_click(self):
        if self.state == "sleep":
            self.wake()
            return
        if self.state in ("fall", "drag", "think"):
            return
        if self.state == "popcorn":
            self.say(random.choice(["Shh, I'm watching 🍿", "Want popcorn? No 🍿", "No spoilers, bro"]), 2.5)
            return
        if self.study and self.study["phase"] == "focus" and self.state == "study":
            left = fmt_clock(self.study["end"] - time.time())
            self.say(random.choice(LINES["study_click"]).format(left=left), 2.5)
            return
        if self.activity in ("train", "ride"):
            return
        self.stats["happiness"] = min(100.0, self.stats["happiness"] + 3)
        self.target_x = None
        self.set_state("happy", 1.2)
        self.spawn("♥", 2)
        self.say_line("click", 0.5)

    def _petting(self, x: float):
        """Carezze: muovi il mouse avanti e indietro sopra il pet."""
        now = time.monotonic()
        if self.hover_x is None:
            self.hover_x = x
            return
        if abs(x - self.hover_x) < 3:
            return
        d = 1 if x > self.hover_x else -1
        self.hover_x = x
        if d != self.hover_dir:
            self.hover_dir = d
            self.hover_flips.append(now)
        self.hover_flips = [t for t in self.hover_flips if now - t < 1.5]
        if len(self.hover_flips) >= 6:
            self.hover_flips.clear()
            self.on_petted()

    def on_petted(self):
        self.stats["happiness"] = min(100.0, self.stats["happiness"] + 6)
        self.spawn("♥", 4)
        if self.state in ("idle", "walk", "talk", "happy"):
            self.target_x = None
            self.set_state("happy", 1.8)
            self.say_line("pet", 0.6)

    def leaveEvent(self, _):
        self.hover_x = None

    # ─────────────── trascina file/testo sul pet ───────────────
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasText():
            e.acceptProposedAction()

    def dropEvent(self, e):
        md = e.mimeData()
        is_file = md.hasUrls()
        what = (", ".join(Path(u.toLocalFile() or u.toString()).name for u in md.urls()[:3]) if is_file
                else md.text().strip()[:200])
        e.acceptProposedAction()
        if self.state == "sleep":
            self.wake(grumpy=False)
        self.stats["fullness"] = min(100.0, self.stats["fullness"] + 8)
        self.target_x = None
        self.set_state("eat", 2.4)
        self.spawn("✦", 2, AMBER)
        self.sfx.play("crunch")
        imgs = []
        if is_file and self.brain.provider == "gemini":
            for u in md.urls():
                f = Path(u.toLocalFile())
                if f.suffix.lower() in IMG_MIME and f.is_file() and f.stat().st_size <= 7_000_000:
                    imgs.append((IMG_MIME[f.suffix.lower()], f.read_bytes()))
                    break
        if imgs and not self.brain.busy:
            self.chat.add(f"🖼️ {what}", "sys")
            if self.brain.ask(f"(Evento: l'utente ti ha trascinato addosso l'immagine \"{what}\". Guardala "
                              "e commentala in modo sfacciato, una o due frasi.)", self.context(), images=imgs):
                self.set_state("think", 60)
                self.chat.set_busy(True)
            return
        if self.brain.provider and not self.brain.busy:
            kind = "il file" if is_file else "il testo"
            self.brain.ask(f"(Evento: l'utente ti ha trascinato addosso {kind} \"{what}\" e tu l'hai "
                           "mangiato per finta. Commenta in modo buffo.)", self.context())
        else:
            self.say(f"Gnam! «{what[:30]}» sapeva di bit.")

    # ─────────────── disegno ───────────────
    def paintEvent(self, _):
        p = QPainter(self)
        if self.hide_rect is not None:                   # "dietro" una finestra: non disegno la parte coperta
            local = self.hide_rect.translated(-self.x(), -self.y()).toAlignedRect()
            p.setClipRegion(QRegion(self.rect()).subtracted(QRegion(local)))
        pm = self._pm()
        sz = pm.deviceIndependentSize()
        pw, ph = sz.width(), sz.height()
        sx, sy, dy, tilt = self.anim
        if self.angle or self.scale != 1.0:
            if self.scale <= 0.02:
                return
            p.save()
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            p.translate(self.width() / 2, self.height() - ph / 2)
            p.rotate(self.angle)
            p.scale(self.scale * sx, self.scale * sy)
            p.setOpacity(max(0.2, self.scale))
            p.drawPixmap(QPointF(-pw / 2, -ph / 2), pm)
            p.restore()
        else:
            turn = 1.0
            if self.turn_t > 0:                       # giravolta: si "stringe" e riappare girato
                prog = 1 - self.turn_t / self.TURN
                turn = max(0.12, abs(1 - 2 * prog))
                if prog < 0.5:
                    pm = self.sprites.get(self.state, self.frame, self._face_from)
            if abs(sx - 1) < 0.002 and abs(sy - 1) < 0.002 and abs(dy) < 0.05 and abs(tilt) < 0.05 and turn == 1.0:
                p.drawPixmap(QPointF(round((self.width() - pw) / 2), self.height() - ph), pm)
            else:
                p.save()
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
                p.translate(self.width() / 2, self.height() + dy)   # perno ai piedi: atterra "schiacciandosi"
                p.rotate(tilt)
                p.scale(sx * turn, sy)
                p.drawPixmap(QPointF(-pw / 2, -ph), pm)
                p.restore()
        if self.study and self.scale > 0.5:
            self._paint_timer(p, ph)
        if self.particles:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
            for q in self.particles:
                c = QColor(q["color"])
                c.setAlphaF(max(0.0, min(1.0, q["life"] / q["max"])))
                f = ui_font(q["size"], QFont.Weight.Bold)
                f.setFamilies(["Segoe UI Emoji", "Segoe UI Symbol", "Noto Color Emoji", "DejaVu Sans"])
                p.setFont(f)
                p.setPen(c)
                p.drawText(QPointF(q["x"], q["y"]), q["ch"])


    def _paint_timer(self, p: QPainter, ph: float):
        """Pillola col conto alla rovescia del Pomodoro, sopra la testa."""
        st = self.study
        txt = fmt_clock(st["end"] - time.time())
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        f = ui_font(8.5, QFont.Weight.Bold, mono=True)
        p.setFont(f)
        fm = QFontMetrics(f)
        w, h = fm.horizontalAdvance(txt) + 22, fm.height() + 4
        x = (self.width() - w) / 2
        y = max(1.0, self.height() - ph - h - 4)
        rect = QRectF(x, y, w, h)
        p.setPen(QPen(QColor(255, 255, 255, 70), 1.0))
        p.setBrush(QColor(30, 26, 42, 215))
        p.drawRoundedRect(rect, h / 2, h / 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(MINT if st["phase"] == "focus" else AMBER)
        p.drawEllipse(QPointF(x + 9, y + h / 2), 3, 3)
        p.setPen(TEXT)
        p.drawText(QRectF(x + 14, y, w - 16, h), Qt.AlignmentFlag.AlignCenter, txt)
        p.restore()


# ═══════════════════════════════ AVVIO ═══════════════════════════════
def _excepthook(etype, value, tb):
    log("".join(traceback.format_exception(etype, value, tb)))


def main():
    sys.excepthook = _excepthook  # un errore non chiude il pet: finisce in error.log
    if sys.platform == "win32":
        try:  # icona giusta nella barra e niente gruppo "python"
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("desktoppet.bit")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName("Desktop Pet")
    app.setQuitOnLastWindowClosed(False)
    pet = Pet()
    app.aboutToQuit.connect(pet.save)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
