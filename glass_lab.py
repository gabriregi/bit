# Prova 5 tecniche di vetro affiancate, salva glass_lab.png e glass_lab.txt, poi si chiude.
import ctypes, ctypes.wintypes as wt, json, os, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
from PyQt6.QtWidgets import QApplication, QWidget
from PyQt6.QtCore import Qt, QTimer, QRectF
from PyQt6.QtGui import QPainter, QColor, QPainterPath, QPen, QFont, QGuiApplication
app = QApplication(sys.argv)
u, dwm, gdi = ctypes.windll.user32, ctypes.windll.dwmapi, ctypes.windll.gdi32
res = {}

class ACCENT(ctypes.Structure):
    _fields_ = [("AccentState", ctypes.c_int), ("AccentFlags", ctypes.c_int), ("GradientColor", ctypes.c_uint), ("AnimationId", ctypes.c_int)]
class WCAD(ctypes.Structure):
    _fields_ = [("Attribute", ctypes.c_int), ("Data", ctypes.c_void_p), ("SizeOfData", ctypes.c_size_t)]
class MARGINS(ctypes.Structure):
    _fields_ = [("l", ctypes.c_int), ("r", ctypes.c_int), ("t", ctypes.c_int), ("b", ctypes.c_int)]
f = u.SetWindowCompositionAttribute
f.argtypes, f.restype = [wt.HWND, ctypes.POINTER(WCAD)], wt.BOOL

def accent(w, state, color=0, flags=0):
    acc = ACCENT(state, flags, color, 0)
    d = WCAD(19, ctypes.cast(ctypes.pointer(acc), ctypes.c_void_p), ctypes.sizeof(acc))
    return bool(f(wt.HWND(int(w.winId())), ctypes.byref(d)))

def region(w, r=26):
    gdi.CreateRoundRectRgn.restype = wt.HRGN
    gdi.CreateRoundRectRgn.argtypes = [ctypes.c_int] * 6
    u.SetWindowRgn.argtypes = [wt.HWND, wt.HRGN, wt.BOOL]
    return bool(u.SetWindowRgn(wt.HWND(int(w.winId())), gdi.CreateRoundRectRgn(0, 0, w.width() + 1, w.height() + 1, r * 2, r * 2), True))

def backdrop(w, kind):
    dwm.DwmExtendFrameIntoClientArea.argtypes = [wt.HWND, ctypes.c_void_p]
    dwm.DwmSetWindowAttribute.argtypes = [wt.HWND, wt.DWORD, ctypes.c_void_p, wt.DWORD]
    h = wt.HWND(int(w.winId()))
    m = MARGINS(-1, -1, -1, -1)
    a = dwm.DwmExtendFrameIntoClientArea(h, ctypes.byref(m))
    dark = ctypes.c_int(1)
    dwm.DwmSetWindowAttribute(h, 20, ctypes.byref(dark), 4)
    v = ctypes.c_int(kind)
    b = dwm.DwmSetWindowAttribute(h, 38, ctypes.byref(v), 4)
    c = ctypes.c_int(2)
    dwm.DwmSetWindowAttribute(h, 33, ctypes.byref(c), 4)
    return [a, b]

class Tile(QWidget):
    def __init__(self, name, tint, translucent=True, flags=None):
        super().__init__(None, flags or (Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint))
        if translucent:
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.name, self.tint = name, tint
        self.resize(300, 220)
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath(); path.addRoundedRect(r, 26, 26)
        if self.tint is not None:
            p.fillPath(path, self.tint)
        p.setPen(QPen(QColor(255, 255, 255, 90), 1)); p.drawPath(path)
        p.setPen(QColor(255, 255, 255)); f = QFont(); f.setPointSize(16); f.setBold(True); p.setFont(f)
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, self.name)

wins = []
def build():
    g = QGuiApplication.primaryScreen().availableGeometry()
    specs = [("A blur+rgn", QColor(20, 22, 30, 70)), ("B no blur", QColor(20, 22, 30, 70)),
             ("C acrylic", QColor(20, 22, 30, 30)), ("D blur no rgn", QColor(20, 22, 30, 70)),
             ("E mica/acr DWM", QColor(20, 22, 30, 40)), ("F acrylic clear", QColor(0, 0, 0, 1))]
    for i, (n, t) in enumerate(specs):
        w = Tile(n, t)
        w.move(g.left() + 1500 + (i % 3) * 330, g.top() + 700 + (i // 3) * 260)
        w.show(); wins.append(w)
    QTimer.singleShot(400, apply)

def apply():
    A, B, C, D, E, F = wins
    res["A"] = [accent(A, 3), region(A)]
    res["C"] = [accent(C, 4, 0x40201a14), region(C)]
    res["D"] = [accent(D, 3)]
    res["E"] = backdrop(E, 3)
    res["F"] = [accent(F, 4, 0x10101010), region(F)]
    QTimer.singleShot(1500, shot)

def shot():
    QGuiApplication.primaryScreen().grabWindow(0).save("glass_lab.png")
    open("glass_lab.txt", "w").write(json.dumps(res))
    QTimer.singleShot(4000, app.quit)
QTimer.singleShot(300, build)
app.exec()
