import os
from typing import Any, Dict, Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from auth_dialog import ChangePasswordDialog
from database import DatabaseManager


class BackupPreviewDialog(QDialog):
    """نافذة معاينة نسخة احتياطية بوضع القراءة فقط (لا تستعيد البيانات)."""

    def __init__(self, preview_data: Dict[str, Any], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("معاينة محتويات النسخة الاحتياطية (قراءة فقط)")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.resize(820, 560)
        self._build_ui(preview_data)

    def _build_ui(self, data: Dict[str, Any]) -> None:
        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        lbl_path = QLabel(f"الملف: {data.get('file_path', '')}")
        lbl_path.setStyleSheet("font-weight: bold; color: #0F294A;")
        lay.addWidget(lbl_path)

        lbl_sum = QLabel(
            f"عدد الفترات: {data.get('periods_count', 0)}  |  "
            f"إجمالي القمح: {float(data.get('raw_wheat_tons', 0.0)):,.2f} طن  |  "
            f"إجمالي الدقيق: {float(data.get('tons_flour_total', 0.0)):,.2f} طن  |  "
            f"إجمالي المخرجات: {float(data.get('total_output_tons', 0.0)):,.2f} طن"
        )
        lbl_sum.setStyleSheet(
            "background-color: #EFF6FF; border: 1px solid #1E3A8A; "
            "border-radius: 5px; padding: 8px; font-weight: bold; color: #0F172A;"
        )
        lay.addWidget(lbl_sum)

        grp_p = QGroupBox("آخر الفترات المسجلة في هذه النسخة")
        vp = QVBoxLayout(grp_p)
        tbl_p = QTableWidget(0, 6)
        tbl_p.setAlternatingRowColors(True)
        tbl_p.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        tbl_p.setHorizontalHeaderLabels([
            "التاريخ", "اسم الفترة", "نوع القمح", "القمح (طن)", "الدقيق (طن)", "المخرجات (طن)"
        ])
        periods = data.get("periods_preview") or []
        tbl_p.setRowCount(len(periods))
        for r_i, r in enumerate(periods):
            vals = [
                str(r.get("entry_date", "")),
                str(r.get("period_name", "")),
                str(r.get("wheat_name", "")),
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

        grp_r = QGroupBox("التقارير المصدرة المسجلة في النسخة")
        vr = QVBoxLayout(grp_r)
        tbl_r = QTableWidget(0, 4)
        tbl_r.setAlternatingRowColors(True)
        tbl_r.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        tbl_r.setHorizontalHeaderLabels(["عنوان التقرير", "النطاق", "عدد الفترات", "تاريخ التصدير"])
        reports = data.get("reports_preview") or []
        tbl_r.setRowCount(len(reports))
        for r_i, r in enumerate(reports):
            vals = [
                str(r.get("report_title", "")),
                str(r.get("date_range", "")),
                str(r.get("periods_count", 0)),
                str(r.get("exported_at", "")),
            ]
            for c_i, t in enumerate(vals):
                it = QTableWidgetItem(t)
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                tbl_r.setItem(r_i, c_i, it)
        tbl_r.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        vr.addWidget(tbl_r)
        lay.addWidget(grp_r)

        btn_close = QPushButton("إغلاق المعاينة")
        btn_close.setStyleSheet(
            "background-color: #0F294A; color: #FFFFFF; font-weight: bold; padding: 8px 20px; border-radius: 5px;"
        )
        btn_close.clicked.connect(self.accept)
        lay.addWidget(btn_close, alignment=Qt.AlignmentFlag.AlignLeft)


class ManagementPanel(QWidget):
    """شاشة الإدارة: أصناف الدقيق الديناميكية + إدارة النسخ الاحتياطي + الحسابات والأمان."""

    data_restored = pyqtSignal()
    grades_updated = pyqtSignal()

    def __init__(self, db_manager: DatabaseManager, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.db_manager = db_manager
        self._editing_grade_id: Optional[int] = None
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._build_ui()
        self.refresh_grades()
        self.refresh_backups()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        tabs = QTabWidget()
        tabs.addTab(self._build_grades_tab(), "إدارة أصناف الدقيق والأسعار")
        tabs.addTab(self._build_backups_tab(), "قاعدة البيانات وإدارة النسخ الاحتياطي")
        tabs.addTab(self._build_security_tab(), "الحسابات وكلمات المرور")
        root.addWidget(tabs)

    # ---------------- 1) Dynamic Flour Grades ----------------
    def _build_grades_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        grp = QGroupBox("إضافة / تعديل صنف دقيق")
        form = QFormLayout(grp)
        self.txt_g_code = QLineEdit()
        self.txt_g_code.setPlaceholderText("مثال: F82")
        self.txt_g_name = QLineEdit()
        self.txt_g_name.setPlaceholderText("مثال: دقيق 82% ممتاز")
        self.sp_g_ext = QDoubleSpinBox()
        self.sp_g_ext.setRange(0.0, 100.0)
        self.sp_g_ext.setSuffix(" %")
        self.sp_g_ext.setValue(80.0)
        self.sp_g_price_ton = QDoubleSpinBox()
        self.sp_g_price_ton.setRange(0.0, 100000.0)
        self.sp_g_price_ton.setDecimals(2)
        self.sp_g_price_ton.setValue(450.0)
        self.sp_g_bag = QDoubleSpinBox()
        self.sp_g_bag.setRange(1.0, 200.0)
        self.sp_g_bag.setValue(50.0)
        self.chk_g_active = QCheckBox("صنف نشط (يظهر في شاشة التسجيل)")
        self.chk_g_active.setChecked(True)

        form.addRow("رمز الصنف:", self.txt_g_code)
        form.addRow("اسم الصنف:", self.txt_g_name)
        form.addRow("نسبة الاستخراج:", self.sp_g_ext)
        form.addRow("السعر بالطن ($):", self.sp_g_price_ton)
        form.addRow("وزن الكيس (كجم):", self.sp_g_bag)
        form.addRow("", self.chk_g_active)

        btns = QHBoxLayout()
        btn_save = QPushButton("حفظ الصنف")
        btn_save.setStyleSheet("background-color: #0F294A; color: #FFFFFF; font-weight: bold; padding: 7px 16px; border-radius: 5px;")
        btn_clear = QPushButton("صنف جديد")
        btn_clear.setStyleSheet("background-color: #334155; color: #FFFFFF; font-weight: bold; padding: 7px 16px; border-radius: 5px;")
        btn_save.clicked.connect(self._on_save_grade)
        btn_clear.clicked.connect(self._clear_grade_form)
        btns.addWidget(btn_save)
        btns.addWidget(btn_clear)
        btns.addStretch()
        form.addRow(btns)
        lay.addWidget(grp)

        self.tbl_grades = QTableWidget(0, 6)
        self.tbl_grades.setAlternatingRowColors(True)
        self.tbl_grades.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl_grades.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_grades.setHorizontalHeaderLabels(["المعرف", "الرمز", "اسم الصنف", "الاستخراج %", "السعر/طن ($)", "وزن الكيس / الحالة"])
        self.tbl_grades.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_grades.cellDoubleClicked.connect(self._on_grade_double_click)
        lay.addWidget(self.tbl_grades)
        return w

    def refresh_grades(self) -> None:
        rows = self.db_manager.get_flour_grades(active_only=False)
        self.tbl_grades.setRowCount(len(rows))
        for r_i, g in enumerate(rows):
            status = "نشط" if g.get("is_active") else "موقوف"
            vals = [
                str(g["id"]),
                str(g["code"]),
                str(g["name"]),
                f"{float(g['extraction_pct']) * 100.0:.1f}%",
                f"{float(g['price_per_ton']):,.2f}",
                f"{float(g['bag_weight_kg']):.0f} كجم — {status}",
            ]
            for c_i, t in enumerate(vals):
                it = QTableWidgetItem(t)
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                it.setData(Qt.ItemDataRole.UserRole, g)
                self.tbl_grades.setItem(r_i, c_i, it)

    def _clear_grade_form(self) -> None:
        self._editing_grade_id = None
        self.txt_g_code.clear()
        self.txt_g_name.clear()
        self.sp_g_ext.setValue(80.0)
        self.sp_g_price_ton.setValue(450.0)
        self.sp_g_bag.setValue(50.0)
        self.chk_g_active.setChecked(True)

    def _on_grade_double_click(self, row: int, _col: int) -> None:
        item = self.tbl_grades.item(row, 0)
        if not item:
            return
        g = item.data(Qt.ItemDataRole.UserRole) or {}
        self._editing_grade_id = int(g["id"])
        self.txt_g_code.setText(str(g.get("code", "")))
        self.txt_g_name.setText(str(g.get("name", "")))
        self.sp_g_ext.setValue(float(g.get("extraction_pct", 0.76)) * 100.0)
        self.sp_g_price_ton.setValue(float(g.get("price_per_ton", 0.0)))
        self.sp_g_bag.setValue(float(g.get("bag_weight_kg", 50.0)))
        self.chk_g_active.setChecked(bool(g.get("is_active", 1)))

    def _on_save_grade(self) -> None:
        try:
            self.db_manager.upsert_flour_grade(
                {
                    "code": self.txt_g_code.text(),
                    "name": self.txt_g_name.text(),
                    "extraction_pct": self.sp_g_ext.value() / 100.0,
                    "price_per_ton": self.sp_g_price_ton.value(),
                    "bag_weight_kg": self.sp_g_bag.value(),
                    "is_active": 1 if self.chk_g_active.isChecked() else 0,
                },
                grade_id=self._editing_grade_id,
            )
            self._clear_grade_form()
            self.refresh_grades()
            self.grades_updated.emit()
            QMessageBox.information(self, "تم الحفظ", "تم حفظ صنف الدقيق بنجاح.")
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", f"تعذر حفظ الصنف:\n{exc}")

    # ---------------- 2) Backups Table & Read-Only Preview ----------------
    def _build_backups_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        top = QHBoxLayout()
        self.txt_bak_name = QLineEdit()
        self.txt_bak_name.setPlaceholderText("اسم النسخة (اختياري)...")
        self.txt_bak_notes = QLineEdit()
        self.txt_bak_notes.setPlaceholderText("ملاحظات إضافية عن النسخة...")
        btn_create = QPushButton("إنشاء نسخة احتياطية الآن")
        btn_create.setStyleSheet("background-color: #15803D; color: #FFFFFF; font-weight: bold; padding: 7px 14px; border-radius: 5px;")
        btn_create.clicked.connect(self._on_create_backup)
        top.addWidget(self.txt_bak_name)
        top.addWidget(self.txt_bak_notes)
        top.addWidget(btn_create)
        lay.addLayout(top)

        self.tbl_backups = QTableWidget(0, 6)
        self.tbl_backups.setAlternatingRowColors(True)
        self.tbl_backups.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl_backups.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_backups.setHorizontalHeaderLabels(["التاريخ", "اسم النسخة", "الفترات", "الحجم (KB)", "المسار", "ملاحظات / النوع"])
        self.tbl_backups.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_backups.horizontalHeader().setStretchLastSection(True)
        # النقر المزدوج = معاينة فقط وليست استعادة
        self.tbl_backups.cellDoubleClicked.connect(lambda _r, _c: self._on_preview_backup())
        lay.addWidget(self.tbl_backups)

        actions = QHBoxLayout()
        btn_preview = QPushButton("معاينة (قراءة فقط)")
        btn_preview.setStyleSheet("background-color: #1E3A8A; color: #FFFFFF; font-weight: bold; padding: 7px 14px; border-radius: 5px;")
        btn_restore = QPushButton("استعادة (مع أخذ نسخة أمان أولاً)")
        btn_restore.setStyleSheet("background-color: #B45309; color: #FFFFFF; font-weight: bold; padding: 7px 14px; border-radius: 5px;")
        btn_restore_ext = QPushButton("استعادة من ملف خارجي...")
        btn_delete = QPushButton("حذف من السجل")
        btn_delete.setStyleSheet("background-color: #B91C1C; color: #FFFFFF; font-weight: bold; padding: 7px 14px; border-radius: 5px;")
        btn_refresh = QPushButton("تحديث")

        btn_preview.clicked.connect(self._on_preview_backup)
        btn_restore.clicked.connect(self._on_restore_selected_backup)
        btn_restore_ext.clicked.connect(self._on_restore_external_backup)
        btn_delete.clicked.connect(self._on_delete_backup)
        btn_refresh.clicked.connect(self.refresh_backups)

        actions.addWidget(btn_preview)
        actions.addWidget(btn_restore)
        actions.addWidget(btn_restore_ext)
        actions.addWidget(btn_delete)
        actions.addStretch()
        actions.addWidget(btn_refresh)
        lay.addLayout(actions)
        return w

    def refresh_backups(self) -> None:
        rows = self.db_manager.list_backups()
        self.tbl_backups.setRowCount(len(rows))
        for r_i, b in enumerate(rows):
            exists = bool(b.get("exists"))
            path_txt = str(b.get("file_path") or "")
            note_txt = f"[{b.get('source_type', 'manual')}] {b.get('notes', '')}".strip()
            vals = [
                str(b.get("created_at", "")),
                str(b.get("name", "")),
                str(b.get("periods_count", 0)),
                f"{float(b.get('size_kb', 0.0)):,.1f}",
                path_txt if exists else f"[مفقود] {path_txt}",
                note_txt,
            ]
            for c_i, t in enumerate(vals):
                it = QTableWidgetItem(t)
                it.setData(Qt.ItemDataRole.UserRole, b)
                it.setTextAlignment(Qt.AlignmentFlag.AlignRight if c_i in (4, 5) else Qt.AlignmentFlag.AlignCenter)
                if not exists:
                    it.setForeground(QColor("#B91C1C"))
                self.tbl_backups.setItem(r_i, c_i, it)

    def _selected_backup(self) -> Optional[Dict[str, Any]]:
        row = self.tbl_backups.currentRow()
        if row < 0:
            return None
        it = self.tbl_backups.item(row, 0)
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def _on_create_backup(self) -> None:
        try:
            res = self.db_manager.create_managed_backup(
                name=self.txt_bak_name.text().strip(),
                notes=self.txt_bak_notes.text().strip(),
            )
            self.txt_bak_name.clear()
            self.txt_bak_notes.clear()
            self.refresh_backups()
            QMessageBox.information(self, "تم النسخ الاحتياطي", f"تم حفظ النسخة في:\n{res['file_path']}")
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", f"تعذر إنشاء النسخة:\n{exc}")

    def _on_preview_backup(self) -> None:
        b = self._selected_backup()
        if not b:
            QMessageBox.warning(self, "تنبيه", "يرجى تحديد نسخة من الجدول للمعاينة.")
            return
        try:
            preview = self.db_manager.preview_backup(str(b.get("file_path") or ""))
            BackupPreviewDialog(preview, self).exec()
        except Exception as exc:
            QMessageBox.critical(self, "خطأ في المعاينة", str(exc))

    def _on_restore_selected_backup(self) -> None:
        b = self._selected_backup()
        if not b:
            QMessageBox.warning(self, "تنبيه", "يرجى تحديد نسخة من الجدول للاستعادة.")
            return
        self._confirm_and_restore(str(b.get("file_path") or ""))

    def _on_restore_external_backup(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "اختيار ملف قاعدة بيانات", "", "SQLite Database (*.db)")
        if path:
            self._confirm_and_restore(path)

    def _confirm_and_restore(self, src_path: str) -> None:
        if not src_path or not os.path.exists(src_path):
            QMessageBox.critical(self, "خطأ", "ملف النسخة غير موجود.")
            return
        ans = QMessageBox.question(
            self,
            "تأكيد الاستعادة الآمنة",
            "سيقوم البرنامج أولاً بأخذ نسخة أمان تلقائية للبيانات الحالية داخل مجلد pre_restore ثم استعادة النسخة المختارة.\nهل تريد المتابعة؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        try:
            pre_path = self.db_manager.restore_database(src_path)
            self.refresh_backups()
            self.refresh_grades()
            self.data_restored.emit()
            QMessageBox.information(
                self,
                "تمت الاستعادة بنجاح",
                f"تمت الاستعادة وحُفظت نسخة أمان للبيانات السابقة في:\n{pre_path}",
            )
        except Exception as exc:
            QMessageBox.critical(self, "خطأ في الاستعادة", str(exc))

    def _on_delete_backup(self) -> None:
        b = self._selected_backup()
        if not b:
            return
        if QMessageBox.question(self, "تأكيد الحذف", "هل تريد حذف سجل هذه النسخة؟") == QMessageBox.StandardButton.Yes:
            self.db_manager.delete_backup(int(b["id"]), delete_file=False)
            self.refresh_backups()

    # ---------------- 3) Security ----------------
    def _build_security_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        btn_pw = QPushButton("تغيير كلمة المرور ورمز الاستعادة")
        btn_pw.setStyleSheet("background-color: #1E3A8A; color: #FFFFFF; font-weight: bold; padding: 10px 20px; border-radius: 5px;")
        btn_pw.clicked.connect(lambda: ChangePasswordDialog(self.db_manager, self).exec())
        lay.addWidget(btn_pw, alignment=Qt.AlignmentFlag.AlignRight)
        lay.addStretch()
        return w
