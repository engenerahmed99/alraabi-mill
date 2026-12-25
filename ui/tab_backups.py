import os
from typing import Any, Dict, Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from database import DatabaseManager
from .styles import APP_STYLESHEET


class BackupPreviewDialog(QDialog):
    """معاينة نسخة احتياطية في وضع القراءة فقط."""

    def __init__(self, preview_data: Dict[str, Any], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("معاينة النسخة الاحتياطية")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.resize(800, 500)
        self._build_ui(preview_data)

    def _build_ui(self, data: Dict[str, Any]) -> None:
        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        lbl_path = QLabel(f"المسار: {data.get('file_path', '')}")
        lbl_path.setStyleSheet("font-weight: 800; color: #0F294A;")
        lay.addWidget(lbl_path)

        lbl_sum = QLabel(
            f"عدد الفترات: {data.get('periods_count', 0)}  |  "
            f"القمح: {float(data.get('raw_wheat_tons', 0.0)):,.2f} طن  |  "
            f"الدقيق: {float(data.get('tons_flour_total', 0.0)):,.2f} طن  |  "
            f"المخرجات: {float(data.get('total_output_tons', 0.0)):,.2f} طن"
        )
        lbl_sum.setStyleSheet(
            "background-color: #DBEAFE; border: 1.5px solid #0F294A; "
            "border-radius: 5px; padding: 8px; font-weight: 800; color: #0F172A;"
        )
        lay.addWidget(lbl_sum)

        grp_p = QGroupBox("آخر الفترات")
        vp = QVBoxLayout(grp_p)
        tbl_p = QTableWidget(0, 5)
        tbl_p.setAlternatingRowColors(True)
        tbl_p.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        tbl_p.setHorizontalHeaderLabels(["التاريخ", "اسم الفترة", "القمح (طن)", "الدقيق (طن)", "المخرجات (طن)"])
        periods = data.get("periods_preview") or []
        tbl_p.setRowCount(len(periods))
        for r_i, r in enumerate(periods):
            vals = [
                str(r.get("entry_date", "")),
                str(r.get("period_name", "")),
                f"{float(r.get('raw_wheat_tons', 0.0)):.2f}",
                f"{float(r.get('tons_flour_total', 0.0)):.2f}",
                f"{float(r.get('total_output_tons', 0.0)):.2f}",
            ]
            for c_i, t in enumerate(vals):
                it = QTableWidgetItem(t)
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                tbl_p.setItem(r_i, c_i, it)
        tbl_p.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        vp.addWidget(tbl_p)
        lay.addWidget(grp_p)

        btn_close = QPushButton("إغلاق")
        btn_close.setStyleSheet(
            "background-color: #0F294A; color: #FFFFFF; font-weight: bold; padding: 8px 20px; border-radius: 5px;"
        )
        btn_close.clicked.connect(self.accept)
        lay.addWidget(btn_close, alignment=Qt.AlignmentFlag.AlignLeft)


class BackupsTab(QWidget):
    """إدارة نسخ مبسّطة بإدارة مخاطر: حفظ مرجعي، تصدير خارجي، معاينة، استعادة آمنة، ومنع تكرار داخلي."""

    data_restored = pyqtSignal()

    TYPE_LABELS = {
        "manual": "مرجعية",
        "pre_restore": "أمان",
        "daily": "يومية",
    }

    def __init__(self, db_manager: DatabaseManager, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.db_manager = db_manager
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setStyleSheet(APP_STYLESHEET)
        self._build_ui()
        self.refresh_backups()
    def _on_deduplicate_now(self) -> None:
       res = self.db_manager.deduplicate_all_internal_backups()
       self.refresh_backups()
       QMessageBox.information(
        self,
        "حذف النسخ المكررة",
        f"تم حذف {res['removed_count']} نسخة مكررة وتوفير {res['freed_kb']} KB.",
    )


    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(8)

        top = QHBoxLayout()
        self.txt_name = QLineEdit()
        self.txt_name.setPlaceholderText("اسم النسخة المرجعية (اختياري)...")

        btn_save_default = QPushButton("حفظ نسخة مرجعية")
        btn_save_default.setStyleSheet(
            "background-color: #15803D; color: #FFFFFF; font-weight: bold; padding: 8px 16px; border-radius: 5px;"
        )
        btn_save_default.clicked.connect(self._on_save_default)

        btn_save_folder = QPushButton("تصدير إلى مجلد خارجي...")
        btn_save_folder.clicked.connect(self._on_save_to_folder)

        self.cmb_filter = QComboBox()
        self.cmb_filter.addItems(["الكل", "مرجعية (manual)", "أمان (pre_restore)", "يومية (daily)"])
        self.cmb_filter.currentIndexChanged.connect(lambda _i: self.refresh_backups())

        top.addWidget(self.txt_name, stretch=1)
        top.addWidget(btn_save_default)
        top.addWidget(btn_save_folder)
        top.addWidget(self.cmb_filter)
        lay.addLayout(top)

        self.tbl_backups = QTableWidget(0, 5)
        self.tbl_backups.setAlternatingRowColors(True)
        self.tbl_backups.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl_backups.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_backups.setHorizontalHeaderLabels(["التاريخ", "النوع", "النسخة", "المسار", "الحالة"])
        self.tbl_backups.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_backups.horizontalHeader().setStretchLastSection(True)
        self.tbl_backups.cellDoubleClicked.connect(lambda _r, _c: self._on_preview())
        lay.addWidget(self.tbl_backups, stretch=1)

        actions = QHBoxLayout()
        btn_preview = QPushButton("معاينة")
        btn_preview.setStyleSheet(
            "background-color: #1E3A8A; color: #FFFFFF; font-weight: bold; padding: 8px 14px; border-radius: 5px;"
        )
        btn_restore = QPushButton("استعادة إلى الأصلية")
        btn_restore.setStyleSheet(
            "background-color: #B45309; color: #FFFFFF; font-weight: bold; padding: 8px 14px; border-radius: 5px;"
        )
        btn_restore_ext = QPushButton("استعادة من ملف...")
        btn_prune = QPushButton("تنظيف التكرار والتلقائيات")
        btn_delete_row = QPushButton("حذف النسخة والملف")
        btn_refresh = QPushButton("تحديث")
        btn_dedup = QPushButton("حذف المكرر الآن")
        btn_dedup.setStyleSheet(
       "background-color: #991B1B; color: #FFFFFF; font-weight: bold; padding: 8px 14px; border-radius: 5px;"
       )
        btn_dedup.clicked.connect(self._on_deduplicate_now)
        actions.addWidget(btn_dedup)

        btn_preview.clicked.connect(self._on_preview)
        btn_restore.clicked.connect(self._on_restore_selected)
        btn_restore_ext.clicked.connect(self._on_restore_external)
        btn_prune.clicked.connect(self._on_prune_auto)
        btn_delete_row.clicked.connect(self._on_delete_row)
        btn_refresh.clicked.connect(self.refresh_backups)

        actions.addWidget(btn_preview)
        actions.addWidget(btn_restore)
        actions.addWidget(btn_restore_ext)
        actions.addWidget(btn_prune)
        actions.addWidget(btn_delete_row)
        actions.addStretch()
        actions.addWidget(btn_refresh)
        lay.addLayout(actions)

    def refresh_backups(self) -> None:
        mapping = {1: "manual", 2: "pre_restore", 3: "daily"}
        stype = mapping.get(self.cmb_filter.currentIndex(), "") if hasattr(self, "cmb_filter") else ""
        rows = self.db_manager.list_backups(source_type=stype)

        self.tbl_backups.setRowCount(len(rows))
        for r_i, b in enumerate(rows):
            exists = bool(b.get("exists"))
            path_txt = str(b.get("file_path") or "")
            raw_type = str(b.get("source_type") or "manual").lower()
            type_label = self.TYPE_LABELS.get(raw_type, raw_type)

            vals = [
                str(b.get("created_at", "")),
                type_label,
                str(b.get("name", "")),
                path_txt,
                "موجودة" if exists else "غير موجودة",
            ]
            for c_i, t in enumerate(vals):
                it = QTableWidgetItem(t)
                it.setData(Qt.ItemDataRole.UserRole, b)
                it.setToolTip(path_txt)
                it.setTextAlignment(Qt.AlignmentFlag.AlignRight if c_i == 3 else Qt.AlignmentFlag.AlignCenter)
                if not exists and c_i == 4:
                    it.setForeground(QColor("#B91C1C"))
                self.tbl_backups.setItem(r_i, c_i, it)

    def _selected(self) -> Optional[Dict[str, Any]]:
        row = self.tbl_backups.currentRow()
        if row < 0:
            return None
        it = self.tbl_backups.item(row, 0)
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def _on_save_default(self) -> None:
        try:
            name = self.txt_name.text().strip()
            res = self.db_manager.create_backup(source_type="manual", name=name, deduplicate=True)
            self.txt_name.clear()
            self.refresh_backups()
            if res.get("status") == "duplicate":
                QMessageBox.information(
                    self,
                    "نسخة مطابقة",
                    f"البيانات مطابقة لنسخة سابقة داخل البرنامج؛ لم تُضف نسخة مكررة.\nالمسار الحالي: {res['file_path']}",
                )
            else:
                QMessageBox.information(self, "تم الحفظ", f"تم حفظ النسخة المرجعية في:\n{res['file_path']}")
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", str(exc))

    def _on_save_to_folder(self) -> None:
        default_name = f"alraabi_backup_{os.path.basename(self.db_manager.db_path)}"
        target, _ = QFileDialog.getSaveFileName(
            self, "تصدير نسخة احتياطية إلى ملف خارجي", default_name, "SQLite Database (*.db)"
        )
        if not target:
            return
        try:
            name = self.txt_name.text().strip()
            res = self.db_manager.create_backup(
                source_type="manual",
                name=name,
                dest_path=target,
                deduplicate=True,
            )
            self.txt_name.clear()
            self.refresh_backups()
            if res.get("status") == "duplicate":
                QMessageBox.information(
                    self,
                    "نسخة مطابقة",
                    f"البيانات مطابقة لنسخة سابقة داخل البرنامج؛ لم تُضف نسخة مكررة.\nالمسار الحالي: {res['file_path']}",
                )
            else:
                QMessageBox.information(self, "تم التصدير", f"تم حفظ النسخة الخارجية في:\n{res['file_path']}")
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", str(exc))

    def _on_preview(self) -> None:
        b = self._selected()
        if not b:
            QMessageBox.warning(self, "تنبيه", "اختر نسخة أولاً.")
            return
        try:
            preview = self.db_manager.preview_backup(str(b.get("file_path") or ""))
            BackupPreviewDialog(preview, self).exec()
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", str(exc))

    def _on_restore_selected(self) -> None:
        b = self._selected()
        if not b:
            QMessageBox.warning(self, "تنبيه", "اختر نسخة للاستعادة.")
            return
        self._confirm_and_restore(str(b.get("file_path") or ""))

    def _on_restore_external(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "اختيار ملف قاعدة بيانات", "", "SQLite Database (*.db)")
        if path:
            self._confirm_and_restore(path)

    def _confirm_and_restore(self, src_path: str) -> None:
        if not src_path or not os.path.exists(src_path):
            QMessageBox.critical(self, "خطأ", "ملف النسخة غير موجود.")
            return
        ans = QMessageBox.question(
            self,
            "تأكيد الاستعادة",
            "سيتم استعادة هذه النسخة إلى القاعدة الأصلية (مع أخذ نسخة أمان مسبقة إذا تغيرت البيانات). هل تريد المتابعة؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        try:
            pre_path = self.db_manager.restore_database(src_path)
            self.refresh_backups()
            self.data_restored.emit()
            QMessageBox.information(self, "تمت الاستعادة", f"تمت الاستعادة إلى الأصلية.\nنسخة الأمان: {pre_path}")
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", str(exc))

    def _on_prune_auto(self) -> None:
        keep_pre = getattr(self.db_manager, "RETENTION_PRE_RESTORE", 3)
        keep_daily = getattr(self.db_manager, "RETENTION_DAILY", 7)
        res = self.db_manager.prune_automatic_backups(
            keep_pre_restore=keep_pre,
            keep_daily=keep_daily,
        )
        self.refresh_backups()
        QMessageBox.information(
            self,
            "تنظيف النسخ التلقائية",
            f"تمت إزالة {res['removed_count']} نسخة (مكررة أو قديمة) وحذف ملفاتها، وتوفير {res['freed_kb']} KB.",
        )

    def _on_delete_row(self) -> None:
        b = self._selected()
        if not b:
            return
        ans = QMessageBox.question(
            self,
            "تأكيد الحذف",
            "سيتم حذف هذه النسخة من الجدول وحذف ملفها وتوابعه من المجلد. هل تريد المتابعة؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.db_manager.delete_backup(int(b["id"]), delete_file=True)
            self.refresh_backups()
