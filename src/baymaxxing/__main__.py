"""Entry point:  python -m baymaxxing   (run from the src/ folder)"""
import sys

from PySide6.QtWidgets import QApplication

from baymaxxing.gui.main_window import MainWindow
from baymaxxing.services.session import Session


def main() -> int:
    app = QApplication(sys.argv)
    session = Session()  # starts as guest (S2-03)
    window = MainWindow(session)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
