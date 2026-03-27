from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QTextEdit, QPushButton, QHBoxLayout
)
from PySide6.QtCore import Qt, Signal

from utils.i18n import tr


class LogWindow(QWidget):
    closed = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("window_title_log"))
        self.resize(500, 300)
        self.setWindowFlags(Qt.Window)

        layout = QVBoxLayout()
        self.setLayout(layout)

        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setStyleSheet("""
            QTextEdit {
                font-family: Consolas, Courier, monospace;
                font-size: 10pt;
            }
        """)
        layout.addWidget(self.text_edit)

        button_layout = QHBoxLayout()
        clear_btn = QPushButton(f"\U0001F5D1 {tr('btn_clear_log')}")
        clear_btn.clicked.connect(self.clear_log)
        button_layout.addWidget(clear_btn)
        button_layout.addStretch()
        layout.addLayout(button_layout)

    def append_log(self, message: str):
        self.text_edit.append(message)
        self.text_edit.verticalScrollBar().setValue(
            self.text_edit.verticalScrollBar().maximum()
        )

    def clear_log(self):
        self.text_edit.clear()

    def closeEvent(self, event):
        self.closed.emit()
        event.accept()
