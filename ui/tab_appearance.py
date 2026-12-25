import os
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from database import DatabaseManager
from .styles import APP_STYLESHEET


class AppearanceTab(QWidget):
    """تبويب الهوية والمظهر فقط (الشعار، الأيقونة، واسم النسخة النشطة)."""

    branding_updated = pyqtSignal(str, str)

    def __init__(self, db_manager: DatabaseManager, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.db_manager = db_manager
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setStyleSheet(APP_STYLESHEET)
        self._build_ui()
        self.refresh_meta_ui()

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(12)

        grp_meta = QGroupBox("النسخة النشطة لقاعدة البيانات")
        meta_grid = QGridLayout(grp_meta)
        self.txt_db_label = QLineEdit()
        self.btn_save_db_label = QPushButton("حفظ اسم النسخة")
        self.btn_save_db_label.setStyleSheet(
            "background-color: #0F294A; color: #FFFFFF; font-weight: bold; padding: 6px 14px; border-radius: 4px;"
        )
        self.lbl_meta_path = QLabel("المسار: —")
        self.lbl_meta_backup = QLabel("آخر نسخ احتياطي: —")
        self.lbl_meta_restore = QLabel("آخر استعادة: —")

        meta_grid.addWidget(QLabel("اسم النسخة النشطة:"), 0, 0)
        meta_grid.addWidget(self.txt_db_label, 0, 1)
        meta_grid.addWidget(self.btn_save_db_label, 0, 2)
        meta_grid.addWidget(self.lbl_meta_path, 1, 0, 1, 3)
        meta_grid.addWidget(self.lbl_meta_backup, 2, 0, 1, 3)
        meta_grid.addWidget(self.lbl_meta_restore, 3, 0, 1, 3)
        lay.addWidget(grp_meta)

        grp_brand = QGroupBox("الهوية البصرية (الشعار والأيقونة)")
        brand_grid = QGridLayout(grp_brand)
        self.lbl_logo_preview = QLabel("لا يوجد شعار")
        self.lbl_logo_preview.setFixedSize(120, 68)
        self.lbl_logo_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_logo_preview.setStyleSheet(
            "border: 1.5px solid #475569; border-radius: 4px; background-color: #F8FAFC;"
        )

        self.txt_logo_path = QLineEdit()
        self.txt_logo_path.setReadOnly(True)
        self.btn_pick_logo = QPushButton("اختيار شعار")
        self.btn_clear_logo = QPushButton("إزالة الشعار")

        self.txt_icon_path = QLineEdit()
        self.txt_icon_path.setReadOnly(True)
        self.btn_pick_icon = QPushButton("اختيار أيقونة")
        self.btn_clear_icon = QPushButton("إزالة الأيقونة")

        brand_grid.addWidget(self.lbl_logo_preview, 0, 0, 2, 1)
        brand_grid.addWidget(QLabel("شعار المطحنة:"), 0, 1)
        brand_grid.addWidget(self.txt_logo_path, 0, 2)
        brand_grid.addWidget(self.btn_pick_logo, 0, 3)
        brand_grid.addWidget(self.btn_clear_logo, 0, 4)
        brand_grid.addWidget(QLabel("أيقونة البرنامج:"), 1, 1)
        brand_grid.addWidget(self.txt_icon_path, 1, 2)
        brand_grid.addWidget(self.btn_pick_icon, 1, 3)
        brand_grid.addWidget(self.btn_clear_icon, 1, 4)
        lay.addWidget(grp_brand)

        note = QLabel(
            "ملاحظة: الإعدادات التشغيلية، الأسعار، التكاليف، الأصناف، والنسخ الاحتياطي موجودة في قسم (الإدارة والنسخ والأصناف)."
        )
        note.setStyleSheet(
            "background-color: #EFF6FF; border: 1.5px solid #1E3A8A; "
            "border-radius: 5px; padding: 10px; color: #0F294A;"
        )
        lay.addWidget(note)
        lay.addStretch()

        self.btn_save_db_label.clicked.connect(self._on_save_db_label)
        self.btn_pick_logo.clicked.connect(self._on_pick_logo)
        self.btn_clear_logo.clicked.connect(self._on_clear_logo)
        self.btn_pick_icon.clicked.connect(self._on_pick_icon)
        self.btn_clear_icon.clicked.connect(self._on_clear_icon)

    def refresh_meta_ui(self) -> None:
        meta = self.db_manager.get_app_meta() or {}
        logo_path = str(meta.get("logo_path") or "")
        icon_path = str(meta.get("icon_path") or "")

        self.txt_db_label.setText(str(meta.get("active_db_label") or ""))
        self.lbl_meta_path.setText(f"المسار النشط: {meta.get('active_db_path') or self.db_manager.db_path}")
        self.lbl_meta_backup.setText(f"آخر نسخ احتياطي: {meta.get('last_backup_at') or '—'}")
        self.lbl_meta_restore.setText(f"آخر استعادة: {meta.get('last_restored_at') or '—'}")
        self.txt_logo_path.setText(logo_path)
        self.txt_icon_path.setText(icon_path)

        if logo_path and os.path.exists(logo_path):
            pix = QPixmap(logo_path)
            if not pix.isNull():
                self.lbl_logo_preview.setPixmap(
                    pix.scaled(108, 58, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                )
                return
        self.lbl_logo_preview.setPixmap(QPixmap())
        self.lbl_logo_preview.setText("لا يوجد شعار")

    def _emit_branding(self) -> None:
        meta = self.db_manager.get_app_meta() or {}
        self.branding_updated.emit(str(meta.get("logo_path") or ""), str(meta.get("icon_path") or ""))

    def _on_save_db_label(self) -> None:
        self.db_manager.set_active_db_label(self.txt_db_label.text().strip())
        self.refresh_meta_ui()
        self._emit_branding()
        QMessageBox.information(self, "تم الحفظ", "تم تحديث اسم النسخة النشطة.")

    def _on_pick_logo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "اختيار شعار المطحنة", "", "Images (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        if path:
            self.db_manager.set_branding_paths(logo_path=path)
            self.refresh_meta_ui()
            self._emit_branding()

    def _on_clear_logo(self) -> None:
        self.db_manager.set_branding_paths(logo_path="")
        self.refresh_meta_ui()
        self._emit_branding()

    def _on_pick_icon(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "اختيار أيقونة التطبيق", "", "Icons (*.ico *.png *.jpg *.jpeg)")
        if path:
            self.db_manager.set_branding_paths(icon_path=path)
            self.refresh_meta_ui()
            self._emit_branding()

    def _on_clear_icon(self) -> None:
        self.db_manager.set_branding_paths(icon_path="")
        self.refresh_meta_ui()
        self._emit_branding()
