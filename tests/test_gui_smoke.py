import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PySide6.QtWidgets import QApplication

from baymaxxing.gui.main_window import MainWindow
from baymaxxing.gui.screens import SCREENS

app = QApplication.instance() or QApplication([])


def test_window_opens_on_dashboard():
    w = MainWindow()
    assert w.current_key() == "dashboard"


def test_every_screen_is_reachable():
    w = MainWindow()
    for spec in SCREENS:
        w.navigate_to(spec.key)
        assert w.current_key() == spec.key
    assert w.stack.count() == len(SCREENS)
