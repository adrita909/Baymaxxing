STYLESHEET = """
QMainWindow, QWidget { font-size: 15px; }
#header { background: #1f6f8b; }
#appTitle { color: white; font-size: 20px; font-weight: bold; }
#header QPushButton { background: white; color: #1f6f8b; border: none;
                      padding: 6px 14px; border-radius: 4px; margin-left: 8px; }
#sidebar { background: #f2f5f7; border: none; padding-top: 8px; outline: 0; }
#sidebar::item { padding: 10px 16px; }
#sidebar::item:selected { background: #d6eaf2; color: #124b5f; font-weight: bold; }
#screenTitle { font-size: 30px; font-weight: bold; color: #124b5f; }
#card { background: white; border: 1px solid #d0d7dc; border-radius: 6px; padding: 12px; }
#userLabel { color: white; margin-right: 8px; }
#messageLabel { color: #1e7a34; font-weight: bold; }
#messageLabel[error="true"] { color: #b3261e; }
QComboBox { padding: 8px; min-height: 30px; font-size: 15px;
            border: 1px solid #d0d7dc; border-radius: 4px; }
#card QPushButton { background: #1f6f8b; color: white; border: none;
                    padding: 10px 18px; min-height: 30px; font-size: 15px;
                    border-radius: 4px; }
#aqiLocation { font-size: 16px; font-weight: bold; }
#aqiValue { font-size: 64px; font-weight: bold; }
#aqiCategory { font-size: 18px; font-weight: bold; }
QSpinBox, QDateEdit, QLineEdit { padding: 8px; min-height: 30px;
            font-size: 15px; border: 1px solid #d0d7dc; border-radius: 4px; }
QListWidget { border: 1px solid #d0d7dc; border-radius: 6px; padding: 4px; }
QListWidget::item { padding: 6px 8px; }
QListWidget::item:selected { background: #d6eaf2; color: #124b5f; }
#card QPushButton#dangerButton, QPushButton#dangerButton { background: #b3261e; color: white; border: none;
                    padding: 8px 18px; border-radius: 4px; }

#adviceText, #generalText { background: white; border: 1px solid #d0d7dc;
                    border-radius: 6px; padding: 16px; font-size: 17px; }
"""
