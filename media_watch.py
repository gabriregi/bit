"""
Capisce (in sola lettura, tutto in locale) se stai ascoltando musica o guardando un video,
e se la finestra in primo piano è a schermo intero. Niente viene mandato in rete.

Fonti:
  1. sessioni multimediali di Windows (quelle dei tasti play/pausa) via pacchetto `winrt`, se installato;
  2. titoli delle finestre aperte (ripiego, e per capire il sito: YouTube, Twitch, Netflix…).
"""
from __future__ import annotations

import asyncio
import os
import re
import sys
from dataclasses import dataclass

IS_WIN = sys.platform == "win32"

MUSIC_APPS = ("spotify", "applemusic", "itunes", "zunemusic", "foobar", "deezer", "tidal",
              "amazonmusic", "musicbee", "aimp", "winamp", "soundcloud")
VIDEO_APPS = ("vlc", "mpc-hc", "mpc-be", "potplayer", "netflix", "disney", "primevideo", "zunevideo",
              "mpv", "kodi", "plex", "stremio", "jellyfin")
BROWSERS = ("chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "arc", "zen", "librewolf")
MUSIC_SITES = [("youtube music", "YouTube Music"), ("soundcloud", "SoundCloud"), ("spotify", "Spotify"),
               ("deezer", "Deezer"), ("apple music", "Apple Music"), ("bandcamp", "Bandcamp")]
VIDEO_SITES = [("twitch", "Twitch"), ("youtube", "YouTube"), ("netflix", "Netflix"), ("prime video", "Prime Video"),
               ("disney+", "Disney+"), ("crunchyroll", "Crunchyroll"), ("raiplay", "RaiPlay"),
               ("mediaset", "Mediaset Infinity"), ("dazn", "DAZN"), ("kick", "Kick"), ("vimeo", "Vimeo"),
               ("now tv", "NOW"), ("tiktok", "TikTok")]
SPOTIFY_IDLE = {"spotify", "spotify premium", "spotify free", ""}


@dataclass
class MediaState:
    kind: str | None = None      # "music" | "video" | None
    source: str = ""             # "Spotify", "YouTube", "Twitch", …
    title: str = ""
    artist: str = ""
    fullscreen: bool = False
    fg_exe: str = ""             # finestra in primo piano (per la modalità studio)
    fg_title: str = ""

    def key(self) -> tuple:
        return (self.kind, self.source, self.title, self.fg_exe, self.fg_title)


# siti/app che contano come "distrazione" durante lo studio
DISTRACTION_SITES = [("youtube", "YouTube"), ("twitch", "Twitch"), ("netflix", "Netflix"), ("tiktok", "TikTok"),
                     ("instagram", "Instagram"), ("reddit", "Reddit"), ("facebook", "Facebook"),
                     ("prime video", "Prime Video"), ("disney+", "Disney+"), ("crunchyroll", "Crunchyroll"),
                     ("kick", "Kick"), ("9gag", "9GAG"), ("twitter", "Twitter")]
DISTRACTION_EXES = {"steam.exe": "Steam", "steamwebhelper.exe": "Steam", "epicgameslauncher.exe": "Epic Games",
                    "riotclientux.exe": "Riot", "leagueclientux.exe": "League", "battle.net.exe": "Battle.net",
                    "tiktok.exe": "TikTok", "netflix.exe": "Netflix", "instagram.exe": "Instagram"}
BG_VIDEO_DISTRACTIONS = {"Twitch", "Netflix", "Prime Video", "Disney+", "TikTok", "Kick", "Crunchyroll"}


def distraction(st: MediaState) -> str:
    """Nome della distrazione in corso (finestra in primo piano o video in streaming), oppure ""."""
    exe, title = (st.fg_exe or "").lower(), st.fg_title or ""
    if exe in DISTRACTION_EXES:
        return DISTRACTION_EXES[exe]
    if exe and any(b in exe for b in BROWSERS):
        tl = title.lower()
        if "youtube music" not in tl:
            site = _site([title], DISTRACTION_SITES)
            if site:
                return site
            if re.search(r"(^|\s)/\s*x(\s*[-–]|$)", tl):        # "Home / X - Google Chrome"
                return "X"
    if st.kind == "video" and st.source in BG_VIDEO_DISTRACTIONS:
        return st.source
    return ""


# ───────────────────────── finestre (ctypes, sola lettura) ─────────────────────────
if IS_WIN:
    import ctypes
    import ctypes.wintypes as wt

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    dwmapi = ctypes.WinDLL("dwmapi")
    _EnumProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    class _MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]

    # prototipi espliciti: con i default di ctypes gli handle a 64 bit verrebbero troncati
    for _name, _res, _args in (
        ("EnumWindows", wt.BOOL, [_EnumProc, wt.LPARAM]),
        ("IsWindowVisible", wt.BOOL, [wt.HWND]),
        ("IsIconic", wt.BOOL, [wt.HWND]),
        ("IsZoomed", wt.BOOL, [wt.HWND]),
        ("GetWindowTextLengthW", ctypes.c_int, [wt.HWND]),
        ("GetWindowTextW", ctypes.c_int, [wt.HWND, wt.LPWSTR, ctypes.c_int]),
        ("GetClassNameW", ctypes.c_int, [wt.HWND, wt.LPWSTR, ctypes.c_int]),
        ("GetWindowThreadProcessId", wt.DWORD, [wt.HWND, ctypes.POINTER(wt.DWORD)]),
        ("GetForegroundWindow", wt.HWND, []),
        ("GetWindowRect", wt.BOOL, [wt.HWND, ctypes.POINTER(wt.RECT)]),
        ("MonitorFromWindow", wt.HMONITOR, [wt.HWND, wt.DWORD]),
        ("GetMonitorInfoW", wt.BOOL, [wt.HMONITOR, ctypes.POINTER(_MONITORINFO)]),
        ("GetWindowLongW", ctypes.c_long, [wt.HWND, ctypes.c_int]),
        ("IsWindow", wt.BOOL, [wt.HWND]),
    ):
        _f = getattr(user32, _name)
        _f.restype, _f.argtypes = _res, _args
    kernel32.OpenProcess.restype, kernel32.OpenProcess.argtypes = wt.HANDLE, [wt.DWORD, wt.BOOL, wt.DWORD]
    kernel32.CloseHandle.argtypes = [wt.HANDLE]
    kernel32.QueryFullProcessImageNameW.restype = wt.BOOL
    kernel32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
    dwmapi.DwmGetWindowAttribute.restype = ctypes.c_long
    dwmapi.DwmGetWindowAttribute.argtypes = [wt.HWND, wt.DWORD, ctypes.c_void_p, wt.DWORD]


def _exe_of(hwnd) -> str:
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value == os.getpid():
        return "__self__"
    h = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(520)
        n = wt.DWORD(520)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
            return os.path.basename(buf.value).lower()
        return ""
    finally:
        kernel32.CloseHandle(h)


def _title_of(hwnd) -> str:
    n = user32.GetWindowTextLengthW(hwnd)
    if n <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def visible_windows() -> list[tuple[str, str]]:
    """[(exe, titolo)] delle finestre visibili, escluse quelle del pet."""
    if not IS_WIN:
        return []
    out = []

    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            t = _title_of(hwnd)
            if t:
                exe = _exe_of(hwnd)
                if exe != "__self__":
                    out.append((exe, t))
        return True
    user32.EnumWindows(_EnumProc(cb), 0)
    return out


def foreground_is_fullscreen() -> bool:
    if not IS_WIN:
        return False
    hwnd = user32.GetForegroundWindow()
    if not hwnd or _exe_of(hwnd) in ("__self__", "explorer.exe"):
        return False
    cls = ctypes.create_unicode_buffer(64)
    user32.GetClassNameW(hwnd, cls, 64)
    if cls.value in ("Progman", "WorkerW", "Shell_TrayWnd"):
        return False
    r = wt.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(r)):
        return False
    mon = user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
    mi = _MONITORINFO()
    mi.cbSize = ctypes.sizeof(_MONITORINFO)
    if not user32.GetMonitorInfoW(mon, ctypes.byref(mi)):
        return False
    m = mi.rcMonitor
    return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom


_last_fg = 0      # ultima finestra in primo piano che NON è il pet (per «cosa sto facendo?»)


def foreground_info() -> tuple[str, str]:
    """(exe, titolo) della finestra in primo piano; ("", "") se è il pet stesso o non si legge."""
    global _last_fg
    if not IS_WIN:
        return "", ""
    try:
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return "", ""
        exe = _exe_of(hwnd)
        if exe == "__self__":
            return "", ""
        _last_fg = int(hwnd)
        return exe, _title_of(hwnd)[:200]
    except Exception:
        return "", ""


def last_foreground_rect():
    """(sinistra, sopra, destra, sotto) in pixel fisici dell'ultima finestra usata, o None."""
    if not IS_WIN or not _last_fg:
        return None
    try:
        h = wt.HWND(_last_fg)
        if not user32.IsWindow(h) or not user32.IsWindowVisible(h) or user32.IsIconic(h):
            return None
        r = _frame_rect(h)
        if not r or r.right - r.left < 50 or r.bottom - r.top < 50:
            return None
        return r.left, r.top, r.right, r.bottom
    except Exception:
        return None


def _frame_rect(hwnd):
    """Rettangolo visibile della finestra (senza i bordi invisibili di Windows 10/11)."""
    r = wt.RECT()
    if dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r)) != 0:  # EXTENDED_FRAME_BOUNDS
        if not user32.GetWindowRect(hwnd, ctypes.byref(r)):
            return None
    return r


def _cloaked(hwnd) -> bool:
    v = wt.DWORD()
    return dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(v), ctypes.sizeof(v)) == 0 and v.value != 0


def window_platforms(max_windows: int = 30) -> list[tuple[int, int, int, int]]:
    return window_layout(max_windows)[0]


def window_layout(max_windows: int = 30):
    """(piattaforme, rettangoli) delle finestre visibili, in coordinate fisiche di Windows.
    piattaforme = bordi superiori su cui Bit può salire: [(hwnd, sinistra, destra, y)], senza i pezzi coperti;
    rettangoli = [(hwnd, sinistra, sopra, destra, sotto)] delle finestre non ingrandite (per arrampicarsi)."""
    if not IS_WIN:
        return [], []
    wins = []

    def cb(hwnd, _):
        if len(wins) >= max_windows:
            return False
        if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd) or _cloaked(hwnd):
            return True
        if user32.GetWindowTextLengthW(hwnd) <= 0 or _exe_of(hwnd) == "__self__":
            return True
        if user32.GetWindowLongW(hwnd, -20) & 0x80:   # WS_EX_TOOLWINDOW
            return True
        cls = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, cls, 64)
        if cls.value in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
            return True
        r = _frame_rect(hwnd)
        if r and r.right - r.left > 150 and r.bottom - r.top > 80:
            wins.append((int(hwnd or 0), r.left, r.top, r.right, r.bottom, bool(user32.IsZoomed(hwnd))))
        return True
    user32.EnumWindows(_EnumProc(cb), 0)

    plats = []
    for i, (h, l, t, r_, b, zoomed) in enumerate(wins):     # EnumWindows va dall'alto al basso
        if zoomed:
            continue
        segs = [(l, r_)]
        for (_, l2, t2, r2, b2, _) in wins[:i]:              # tolgo le parti coperte
            if t2 <= t <= b2:
                segs = [p for a, c in segs for p in ((a, min(c, l2)), (max(a, r2), c)) if p[1] - p[0] > 0]
        plats += [(h, a, c, t) for a, c in segs if c - a >= 90]
    rects = [(h, l, t, r_, b) for (h, l, t, r_, b, z) in wins if not z]
    return plats, rects


# ───────────────────────── sessioni multimediali (winrt) ─────────────────────────
_winrt_ok = None
_MediaManager = None


def _load_winrt() -> bool:
    global _winrt_ok, _MediaManager
    if _winrt_ok is None:
        try:
            import winrt.windows.foundation  # noqa: F401  (rende "awaitable" le operazioni async)
            import winrt.windows.foundation.collections  # noqa: F401  (per iterare le sessioni)
            from winrt.windows.media.control import \
                GlobalSystemMediaTransportControlsSessionManager as M  # type: ignore
            _MediaManager = M
            _winrt_ok = True
        except Exception:
            _winrt_ok = False
    return _winrt_ok


async def _sessions_async() -> list[dict]:
    mgr = await _MediaManager.request_async()
    out = []
    for s in mgr.get_sessions():
        try:
            playing = int(s.get_playback_info().playback_status) == 4  # PLAYING
            props = await s.try_get_media_properties_async()
            out.append({"app": (s.source_app_user_model_id or "").lower(), "playing": playing,
                        "title": props.title or "", "artist": props.artist or ""})
        except Exception:
            continue
    return out


def media_sessions() -> list[dict] | None:
    """Sessioni di riproduzione attive, oppure None se winrt non è disponibile."""
    if not IS_WIN or not _load_winrt():
        return None
    try:
        return asyncio.run(_sessions_async())
    except Exception:
        return None


# ───────────────────────── classificazione ─────────────────────────
def _site(titles: list[str], sites) -> str:
    for t in titles:
        tl = t.lower()
        for key, name in sites:
            if re.search(r"(^|[\s\-–|·])" + re.escape(key) + r"($|[\s\-–|·])", tl) or tl.endswith(key):
                return name
    return ""


def _clean_video_title(t: str) -> str:
    t = re.sub(r"^\(\d+\)\s*", "", t)  # "(3) Titolo - YouTube"
    t = re.sub(r"\s*[-–|]\s*(YouTube|Twitch|Netflix|Prime Video|Disney\+).*$", "", t, flags=re.I)
    t = re.sub(r"\s*[-–]\s*(Google Chrome|Microsoft​? Edge|Mozilla Firefox|Brave|Opera).*$", "", t, flags=re.I)
    return t.strip()


def classify(sessions: list[dict] | None, windows: list[tuple[str, str]]) -> MediaState:
    browser_titles = [t for exe, t in windows if any(b in exe for b in BROWSERS)]
    if sessions is not None:
        for s in sessions:
            if not s["playing"]:
                continue
            app = s["app"]
            if any(m in app for m in MUSIC_APPS):
                return MediaState("music", "Spotify" if "spotify" in app else app.split("!")[0].split(".")[0],
                                  s["title"], s["artist"])
            if any(v in app for v in VIDEO_APPS):
                return MediaState("video", app.split("!")[0].split(".")[0].upper(), s["title"])
            if any(b in app for b in BROWSERS) or app == "":
                music = _site(browser_titles, MUSIC_SITES)
                if music:
                    return MediaState("music", music, s["title"], s["artist"])
                video = _site(browser_titles, VIDEO_SITES)
                return MediaState("video", video or "browser", s["title"] or (browser_titles[:1] or [""])[0])
            return MediaState("music" if s["artist"] else "video", app.split(".")[0], s["title"], s["artist"])
        return MediaState()
    # ripiego senza winrt: Spotify scrive "Artista - Brano" nel titolo quando suona
    for exe, t in windows:
        if exe == "spotify.exe" and t.strip().lower() not in SPOTIFY_IDLE:
            artist, _, title = t.partition(" - ")
            return MediaState("music", "Spotify", title or t, artist if title else "")
    if IS_WIN:
        fg = user32.GetForegroundWindow()
        if fg and any(b in _exe_of(fg) for b in BROWSERS):
            t = _title_of(fg)
            video = _site([t], VIDEO_SITES)
            if video:
                return MediaState("video", video, _clean_video_title(t))
    return MediaState()


def poll() -> MediaState:
    try:
        wins = visible_windows()
        st = classify(media_sessions(), wins)
        st.title = _clean_video_title(st.title) if st.kind == "video" else st.title
        st.fullscreen = foreground_is_fullscreen()
        st.fg_exe, st.fg_title = foreground_info()
        return st
    except Exception:
        return MediaState()


def status_text() -> str:
    """Per il comando /media in chat: cosa vede il rilevatore."""
    s = poll()
    src = "sessioni Windows" if _winrt_ok else "solo titoli finestre (winrt non installato)"
    what = {"music": "🎧 musica", "video": "🍿 video", None: "niente"}[s.kind]
    extra = f" · {s.source}: {s.artist + ' – ' if s.artist else ''}{s.title}" if s.kind else ""
    dist = distraction(s)
    return (f"Media: {what}{extra}\nFonte: {src}\nSchermo intero: {'sì' if s.fullscreen else 'no'}"
            f"\nDistrazione (study mode): {dist or 'nessuna'}")
