from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QGroupBox, QPushButton, QVBoxLayout, QWidget

from auth_dialog import ChangePasswordDialog
from database import DatabaseManager
from .styles import APP_STYLESHEET


class SecurityTab(QWidget):
    """تبويب الحسابات وكلمات المرور."""

    def __init__(self, db_manager: DatabaseManager, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.db_manager = db_manager
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setStyleSheet(APP_STYLESHEET)
        self._build_ui()

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        grp = QGroupBox("الأمان وإدارة كلمات المرور")
        g_lay = QVBoxLayout(grp)
        btn = QPushButton("تغيير كلمة المرور ورمز الاستعادة")
        btn.setStyleSheet(
            "background-color: #1E3A8A; color: #FFFFFF; font-weight: bold; padding: 10px 22px; border-radius: 5px;"
        )
        btn.clicked.connect(lambda: ChangePasswordDialog(self.db_manager, self).exec())
        g_lay.addWidget(btn, alignment=Qt.AlignmentFlag.AlignRight)
        lay.addWidget(grp)
        lay.addStretch()
