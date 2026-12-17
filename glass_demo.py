# Mostra chat + pannello per ~25 s, salva uno screenshot dello schermo in glass_demo.png e si chiude.
import os, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.getcwd())
import pet as P
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer, QPoint, Qt
from PyQt6.QtGui import QGuiApplication
app = QApplication(sys.argv)
P.Pet._start_listener = lambda self: None
pt = P.Pet()
pt.decide = lambda now: setattr(pt, "next_decision", now + 999)
def show():
    r = QGuiApplication.primaryScreen().availableGeometry()
    pt.chat.move(r.left() + 1880, r.top() + 380)
    pt.open_chat()
    pt.chat.add("yo whats good", "me"); pt.chat.add("Chillin, glass test 😎", "pet")
    panel = P.ControlPanel(pt)
    panel.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                         Qt.WindowType.NoDropShadowWindowHint)
    panel.move(r.left() + 1250, r.top() + 380)
    panel.frost.capture(P.QRect(panel.pos(), panel.size()))
    panel.show()
    pt._demo_panel = panel
def shot():
    scr = QGuiApplication.primaryScreen()
    scr.grabWindow(0).save("glass_demo.png")
    if pt.chat.frost.img is not None:
        pt.chat.frost.img.save("glass_frost_chat.png")
    import json
    with open("glass_demo.txt", "w") as f:
        f.write(json.dumps({"dpr": scr.devicePixelRatio(), "geo": str(scr.geometry()), "glass": P.GLASS,
                            "opacity": P.GLASS_OPACITY[0], "tint": P.tint_alphas(),
                            "win": sys.getwindowsversion().build, "last": P.GLASS_LAST, "excluded": pt.chat.frost.excluded, "frost_on": pt.chat.frost.on}))
QTimer.singleShot(2500, show)
QTimer.singleShot(5500, shot)
QTimer.singleShot(25000, app.quit)
app.exec()
