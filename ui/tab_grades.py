import re
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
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


class GradesTab(QWidget):
    """تبويب إدارة أصناف الدقيق والأسعار مع توليد الرمز تلقائياً."""

    grades_updated = pyqtSignal()

    def __init__(self, db_manager: DatabaseManager, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.db_manager = db_manager
        self._editing_grade_id: Optional[int] = None
        self._code_manual_override: bool = False
        self._syncing_code: bool = False
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setStyleSheet(APP_STYLESHEET)
        self._build_ui()
        self.refresh_grades()

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)

        grp = QGroupBox("إضافة / تعديل صنف دقيق (الرمز يتولد تلقائياً)")
        form = QFormLayout(grp)

        self.txt_g_name = QLineEdit()
        self.txt_g_name.setPlaceholderText("مثال: دقيق 82% ممتاز أو دقيق فاخر...")
        self.txt_g_name.textChanged.connect(self._on_name_changed)

        code_row = QHBoxLayout()
        self.txt_g_code = QLineEdit()
        self.txt_g_code.setPlaceholderText("يُولد تلقائياً (يمكن تعديله)")
        self.txt_g_code.textEdited.connect(self._on_code_edited)
        btn_regen = QPushButton("توليد رمز")
        btn_regen.setStyleSheet("background-color: #1E3A8A; color: #FFFFFF; font-weight: bold; padding: 6px 12px; border-radius: 4px;")
        btn_regen.clicked.connect(self._regenerate_code)
        code_row.addWidget(self.txt_g_code, stretch=1)
        code_row.addWidget(btn_regen)

        self.sp_g_ext = QDoubleSpinBox()
        self.sp_g_ext.setRange(0.0, 100.0)
        self.sp_g_ext.setSuffix(" %")
        self.sp_g_ext.setValue(80.0)
        self.sp_g_ext.valueChanged.connect(lambda _v: self._maybe_refresh_code())

        self.sp_g_price_ton = QDoubleSpinBox()
        self.sp_g_price_ton.setRange(0.0, 100000.0)
        self.sp_g_price_ton.setDecimals(2)
        self.sp_g_price_ton.setValue(450.0)

        self.sp_g_bag = QDoubleSpinBox()
        self.sp_g_bag.setRange(1.0, 200.0)
        self.sp_g_bag.setValue(50.0)

        self.chk_g_active = QCheckBox("صنف نشط (يظهر في شاشة التسجيل)")
        self.chk_g_active.setChecked(True)

        form.addRow("اسم الصنف:", self.txt_g_name)
        form.addRow("رمز الصنف:", code_row)
        form.addRow("نسبة الاستخراج:", self.sp_g_ext)
        form.addRow("السعر بالطن ($):", self.sp_g_price_ton)
        form.addRow("وزن الكيس (كجم):", self.sp_g_bag)
        form.addRow("", self.chk_g_active)

        btns = QHBoxLayout()
        btn_save = QPushButton("حفظ الصنف")
        btn_save.setStyleSheet("background-color: #0F294A; color: #FFFFFF; font-weight: bold; padding: 8px 18px; border-radius: 5px;")
        btn_clear = QPushButton("صنف جديد")
        btn_clear.setStyleSheet("background-color: #334155; color: #FFFFFF; font-weight: bold; padding: 8px 16px; border-radius: 5px;")
        btn_save.clicked.connect(self._on_save)
        btn_clear.clicked.connect(self.clear_form)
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
        self.tbl_grades.cellDoubleClicked.connect(self._on_double_click)
        lay.addWidget(self.tbl_grades)

    def _generate_code(self, name: str, extraction_pct: float) -> str:
        digits = re.findall(r"\d+", name or "")
        ext_num = int(round(extraction_pct)) if extraction_pct > 0 else 0
        existing_codes = {
            str(g.get("code") or "").strip().upper()
            for g in self.db_manager.get_flour_grades(active_only=False)
            if self._editing_grade_id is None or int(g.get("id", -1)) != self._editing_grade_id
        }

        candidates = []
        if digits:
            candidates.append(f"F{digits[0]}")
        if ext_num > 0:
            candidates.append(f"F{ext_num}")
        latin = re.sub(r"[^A-Za-z0-9]", "", name or "").upper()[:4]
        if latin:
            candidates.append(latin)
        candidates.append("FL")

        for base in candidates:
            if base not in existing_codes:
                return base
        idx = 1
        while f"{candidates[0]}_{idx}" in existing_codes:
            idx += 1
        return f"{candidates[0]}_{idx}"

    def _set_code_text(self, code: str) -> None:
        self._syncing_code = True
        try:
            self.txt_g_code.setText(code)
        finally:
            self._syncing_code = False

    def _on_name_changed(self, _text: str) -> None:
        if not self._syncing_code:
            self._maybe_refresh_code()

    def _on_code_edited(self, text: str) -> None:
        if not self._syncing_code:
            self._code_manual_override = bool(text.strip())

    def _regenerate_code(self) -> None:
        self._code_manual_override = False
        self._maybe_refresh_code(force=True)

    def _maybe_refresh_code(self, force: bool = False) -> None:
        if self._code_manual_override and not force:
            return
        if self._editing_grade_id is not None and not force:
            return
        name = self.txt_g_name.text().strip()
        if not name and not force:
            self._set_code_text("")
            return
        self._set_code_text(self._generate_code(name, self.sp_g_ext.value()))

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

    def clear_form(self) -> None:
        self._editing_grade_id = None
        self._code_manual_override = False
        self.txt_g_name.clear()
        self._set_code_text("")
        self.sp_g_ext.setValue(80.0)
        self.sp_g_price_ton.setValue(450.0)
        self.sp_g_bag.setValue(50.0)
        self.chk_g_active.setChecked(True)

    def _on_double_click(self, row: int, _col: int) -> None:
        item = self.tbl_grades.item(row, 0)
        if not item:
            return
        g = item.data(Qt.ItemDataRole.UserRole) or {}
        self._editing_grade_id = int(g["id"])
        self._code_manual_override = True
        self.txt_g_name.setText(str(g.get("name", "")))
        self._set_code_text(str(g.get("code", "")))
        self.sp_g_ext.setValue(float(g.get("extraction_pct", 0.76)) * 100.0)
        self.sp_g_price_ton.setValue(float(g.get("price_per_ton", 0.0)))
        self.sp_g_bag.setValue(float(g.get("bag_weight_kg", 50.0)))
        self.chk_g_active.setChecked(bool(g.get("is_active", 1)))

    def _on_save(self) -> None:
        name = self.txt_g_name.text().strip()
        if not name:
            QMessageBox.warning(self, "تنبيه", "يرجى إدخال اسم صنف الدقيق.")
            return
        code = self.txt_g_code.text().strip().upper() or self._generate_code(name, self.sp_g_ext.value())
        self._set_code_text(code)
        try:
            self.db_manager.upsert_flour_grade(
                {
                    "code": code,
                    "name": name,
                    "extraction_pct": self.sp_g_ext.value() / 100.0,
                    "price_per_ton": self.sp_g_price_ton.value(),
                    "bag_weight_kg": self.sp_g_bag.value(),
                    "is_active": 1 if self.chk_g_active.isChecked() else 0,
                },
                grade_id=self._editing_grade_id,
            )
            self.clear_form()
            self.refresh_grades()
            self.grades_updated.emit()
            QMessageBox.information(self, "تم الحفظ", f"تم حفظ الصنف ({name}) برمز ({code}).")
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", f"تعذر حفظ الصنف:\n{exc}")
