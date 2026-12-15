"""Entry point:  python -m baymaxxing   (run from the src/ folder)"""
import sys

from PySide6.QtWidgets import QApplication

from baymaxxing.gui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
